# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: D-DEEPEXPR (2026-10-20) -- stack room inside an expression, per site
(docs/spec-basic-deepexpr-guard.md §8.3).

Near the memory edge a deep expression overwrote the arrays or crashed where the
VG-8020 refuses with Out of memory (evidence/deepexpr_run.out, rows lb1-lb4).
The fix tests the stack at every place the string evaluator recurses, in front of
every expression-time string-heap op, and caps an allocation's ceiling at the live
SP. This file drives each of those pieces on the host Z80, placing the "arrays"
(STREND) right under the stack the way tests/test_control_flow.py pokes the pool:

  U1  stk_room: its threshold equals stk_guard's to the byte, both sides of it;
      registers preserved; Out of memory only on a refusal.
  U2  sh_go_g: with no room the tenant is NOT entered and Out of memory is raised.
  U3  per caller: str_temp_alloc and a snapshot raise ERR 7 (not 14); INSTR and
      FRE("") are right with room and raise without (P3).
  U4  the recursion arms: a 40-deep string paren, a 20-deep LEFT$ source nest and
      a string FN raise ERR 7 and NEVER take the stack below
      STREND -- the property the canary rows measure on the machine.
  U5  the str_eval_plus loop: `+++"X"` is "X", `+++5` declines with the cursor on
      the first `+`, and the depth is the SAME for 1 and 100 `+`.

Oracle basis: the reference's verdicts on these shapes are the probe rows
(evidence/deepexpr_probe.py); this file checks zerobas's own mechanism and its
safety property (no stack write at or below STREND), which no
reference reading can show directly.
"""

import os
import subprocess
import sys

from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main, carry, zero  # noqa: E402

ROM = tp("zb_deepexpr.rom")
SYM = tp("zb_deepexpr.sym")
SUB_ROM = tp("zb_deepexpr_sub.rom")
SUB_SYM = tp("zb_deepexpr_sub.sym")

SRC = 0xC000       # ASCII expression source
TOKBUF = 0xC100    # crunched-token buffer (256 B cleared per case)
SETSRC = 0xC300    # a stable [len][ptr] source descriptor
BODY = 0xC500      # the body SETSRC points at
STUB = 0xC800      # tiny RAM caller stubs
SP_SITE = 0xF380   # Machine.call's SP before it pushes the return sentinel


def build():
    assemble_main(ROM, SYM)
    subprocess.run(["pasmo", "-I", os.path.join(ROOT, "sub"), "--bin",
                    os.path.join(ROOT, "sub", "sub.asm"), SUB_ROM, SUB_SYM],
                   check=True, capture_output=True, cwd=ROOT)


def track_min_sp(m):
    """Wrap the CPU's step so every call reports the lowest SP the MAIN side
    reached (the tenant bridge runs on another core and is not counted)."""
    lo = [0x10000]
    step = m.cpu.step

    def tracked():
        step()
        if m.cpu.sp < lo[0]:
            lo[0] = m.cpu.sp
    m.cpu.step = tracked
    return lo


def run():
    build()
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)
    s = m.sym
    # The string-heap scaffold test_str_engine.py uses: a program end, an empty
    # variable chain, a CLEAR 4096-sized pool, a cold heap.
    m.poke_w(s["PRGEND"], 0x9000)
    m.poke(0x9000, b"\x00\x00")
    m.empty_vars(0x9002)
    m.poke(0x9002, b"\x00\x00")
    m.poke_w(s["POOLSIZE"], 4096)
    m.poke_w(s["STKTOP"], 0xD400)       # the string space: $D400-$E400, below the test's stack
    m.call("heap_reset")

    R = s["STK_EVAL_RESERVE"]
    STREND, STRPTR = s["STREND"], s["STRPTR"]
    TEMPPT, TEMPPOOL = s["TEMPPT"], s["TEMPPOOL"]
    STR_EMPTY = s["STR_EMPTY"]
    OOM, STROOM = s["ERRNO_OOM"], s["ERRNO_STROOM"]
    lo = track_min_sp(m)
    fails = 0

    def check(label, ok, detail=""):
        nonlocal fails
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {label}" + (f"  [{detail}]" if detail and not ok else ""))

    def fresh(ctllim):
        """A statement boundary: no pending fault, an empty temp stack, and the
        'arrays' ending at ctllim."""
        m.raised = 0
        m.poke(s["ERRMARK"], 0)
        m.poke_w(TEMPPT, TEMPPOOL)
        m.poke_w(STREND, ctllim)
        lo[0] = 0x10000

    def tok(text):
        m.poke(SRC, text.encode("ascii") + b"\x00")
        m.mem[TOKBUF:TOKBUF + 256] = b"\x00" * 256
        m.call("tokenise", hl=SRC, de=TOKBUF)

    def desc_bytes(addr):
        n = m.mem[addr]
        p = m.mem[addr + 1] | (m.mem[addr + 2] << 8)
        return bytes(m.mem[p:p + n])

    def str_eval(text, ctllim):
        tok(text)
        fresh(ctllim)
        m.poke_w(STRPTR, 0)
        cpu = m.call("str_eval", hl=TOKBUF)
        ptr = m.mem[STRPTR] | (m.mem[STRPTR + 1] << 8)
        return cpu, ptr

    def num_eval(text, ctllim):
        tok(text)
        fresh(ctllim)
        cpu = m.call("eval", hl=TOKBUF)
        return cpu.de & 0xFFFF

    m.trap_raise_now()      # routines are called, not run (msxtest)
    LOOSE = 0x9100          # STREND far below the stack: every test passes

    # ------------------------------------------------------------------
    print("# --- U1 stk_room: stk_guard's threshold, non-dropping ---")
    # Both called from a 1-instruction RAM stub so the call site's SP is the same:
    # `call <guard>` / `ret`. stk_guard DROPS its frame on a refusal and leaves
    # through ev_f_raise, which raises.
    def stub_call(target):
        a = s[target]
        m.poke(STUB, bytes([0xCD, a & 0xFF, a >> 8, 0xC9]))

    def threshold(target):
        """The LOWEST STREND at which `target` refuses, from the stub."""
        stub_call(target)
        for c in range(SP_SITE - 200, SP_SITE - 60):
            fresh(c)
            cpu = m.call(STUB)
            if m.raised == OOM:
                return c, cpu
        return None, None

    t_room, _ = threshold("stk_room")
    t_guard, _ = threshold("stk_guard")
    check(f"stk_room refuses from STREND ${t_room or 0:04X}, stk_guard from "
          f"${t_guard or 0:04X} -- the same byte", t_room is not None and t_room == t_guard)
    # the boundary itself, both sides, with every register watched
    stub_call("stk_room")
    for c, want_ok in ((t_room - 1, True), (t_room, False)):
        fresh(c)
        cpu = m.call(STUB, a=0x42, bc=0x9ABC, de=0x5678, hl=0x1234)
        kept = cpu.bc == 0x9ABC and cpu.de == 0x5678 and cpu.hl == 0x1234
        if want_ok:
            check("one byte above it: CF set, A/BC/DE/HL kept, ERR 0",
                  carry(cpu) and kept and cpu.a == 0x42 and m.raised == 0,
                  f"CF={carry(cpu)} A={cpu.a} ERR={m.raised}")
        else:
            check("at it: Out of memory is raised", m.raised == OOM, f"ERR={m.raised}")

    # ------------------------------------------------------------------
    print("# --- U2 sh_go_g: the skip contract ---")
    entered = [0]
    sc = s["sc_call"]
    saved = m.traps.get(sc)
    m.trap("sc_call", lambda mm: entered.__setitem__(0, entered[0] + 1))
    fresh(SP_SITE)                     # nothing fits
    cpu = m.call("sh_go_g", a=3, bc=0x9ABC, de=0x5678, hl=0x1234)
    check("refused: tenant not entered, Out of memory raised",
          entered[0] == 0 and m.raised == OOM, f"entered={entered[0]} ERR={m.raised}")
    fresh(LOOSE)
    m.call("sh_go_g", a=3, hl=0)
    check("with room the tenant IS entered (once)", entered[0] == 1, f"entered={entered[0]}")
    if saved is None:
        del m.traps[sc]
    else:
        m.traps[sc] = saved

    # ------------------------------------------------------------------
    print("# --- U3 the callers' publish rules (P1-P3) ---")
    # Making a string needs the sub-ROM, and room for the call, only to collect garbage.
    m.poke(BODY, b"ABC")
    m.poke(SETSRC, bytes([3]))
    m.poke_w(SETSRC + 1, BODY)
    top = m.mem[s["FRETOP"]] | m.mem[s["FRETOP"] + 1] << 8
    for full, want in ((False, 0), (True, OOM)):
        for name, regs in (("str_temp_alloc", {"a": 5}), ("str_own", {})):
            fresh(SP_SITE)
            m.poke_w(STRPTR, SETSRC)
            m.poke_w(s["FRETOP"], 0xD402 if full else top)
            m.call(name, **regs)
            temps = (m.mem[TEMPPT] | m.mem[TEMPPT + 1] << 8) - TEMPPOOL
            check(f"{name}, string space {'full: ERR 7, no temporary' if full else 'free: made'} (P1)",
                  m.raised == want and temps == (0 if full else 3), f"ERR={m.raised} temps={temps}")
    m.poke_w(s["FRETOP"], top)

    def sweep_num(text, want):
        """Every STREND from tight to loose: the value is right with nothing
        pending, or ERR 7 is pending and the value is NOT STR_EMPTY's address."""
        seen_ok = seen_oom = False
        bad = []
        # D-EVALSLOPE (2026-10-20): the window reaches to SP_SITE - 40. The one
        # climber reaches its first factor ~10 B shallower than the old three
        # layers did, so at SP_SITE - 100 `VAL("12")` already had room and this
        # sweep saw no refusal at all -- a geometry that could no longer reach
        # the case it is about, not a change in the case.
        for c in range(SP_SITE - 360, SP_SITE - 40, 3):
            v = num_eval(text, c)
            e = m.raised
            if e == 0:
                seen_ok = True
                if v != want:
                    bad.append((c, v, e))
            elif e == OOM:
                seen_oom = True
                if v == STR_EMPTY:
                    bad.append((c, v, e))
            else:
                bad.append((c, v, e))
        return seen_ok, seen_oom, bad

    for text, want in (('INSTR("ABC","C")', 3), ('VAL("12")', 12), ('LEN("AB"+"CD")', 4)):
        ok_, oom_, bad = sweep_num(text, want)
        check(f"{text}: right with room, ERR 7 without, never {STR_EMPTY} (P3)",
              ok_ and oom_ and not bad, f"ok={ok_} oom={oom_} bad={bad[:3]}")
    fre_ref = num_eval('FRE("")', LOOSE)
    ok_, oom_, bad = sweep_num('FRE("")', fre_ref)
    check(f'FRE(""): {fre_ref} with room, 0 or ERR 7 without, never {STR_EMPTY} (P3)',
          ok_ and oom_ and not bad, f"ok={ok_} oom={oom_} bad={bad[:3]}")

    # ------------------------------------------------------------------
    print("# --- U4 the recursion arms raise ERR 7, stack above STREND ---")
    TIGHT = SP_SITE - 200      # the lb1 shape: ~200 B under the statement
    cpu, ptr = str_eval('((("X")))', LOOSE)
    check('control: ((("X"))) is "X" with room', m.raised == 0 and desc_bytes(ptr) == b"X")
    deep = "(" * 40 + '"X"' + ")" * 40
    cpu, _ = str_eval(deep, TIGHT)
    check("40-deep string paren at ~200 B: Out of memory, "
          f"stack never below STREND (lowest SP ${lo[0]:04X}, STREND ${TIGHT:04X})",
          m.raised == OOM and lo[0] > TIGHT,
          f"HL={cpu.hl:#06x} ERR={m.raised} lowSP={lo[0]:#06x}")
    cpu, ptr = str_eval('LEFT$(LEFT$("ABC",2),1)', LOOSE)
    check('control: LEFT$(LEFT$("ABC",2),1) is "A" with room',
          m.raised == 0 and desc_bytes(ptr) == b"A", f"got {desc_bytes(ptr)!r}")
    nest = "LEFT$(" * 20 + '"ABC"' + ",3)" * 20       # row lb3's depth (SRC holds 256 B)
    cpu, _ = str_eval(nest, TIGHT)
    check("20-deep LEFT$ source nest at ~200 B: Out of memory, stack never below "
          f"STREND (lowest SP ${lo[0]:04X})",
          m.raised == OOM and lo[0] > TIGHT,
          f"ERR={m.raised} lowSP={lo[0]:#06x}")
    cpu, _ = str_eval("FNA$", SP_SITE)
    check("a string FN with no room: Out of memory",
          m.raised == OOM, f"HL={cpu.hl:#06x} ERR={m.raised}")

    # ------------------------------------------------------------------
    print("# --- U5 str_eval_plus is a loop ---")
    cpu, ptr = str_eval('+++"X"', LOOSE)
    check('+++"X" is "X"', m.raised == 0 and desc_bytes(ptr) == b"X")
    cpu, _ = str_eval("+++5", LOOSE)
    check("+++5 is a number: Type mismatch", m.raised == 13, f"ERR={m.raised}")
    str_eval('+"X"', LOOSE)
    one = lo[0]
    cpu, ptr = str_eval("+" * 100 + '"X"', LOOSE)
    check(f"the depth is the same for 1 and 100 '+' (lowest SP ${one:04X} / ${lo[0]:04X})",
          m.raised == 0 and desc_bytes(ptr) == b"X" and lo[0] == one)
    cpu, ptr = str_eval("+" * 120 + '"X"', SP_SITE - 160)
    check("120 '+' at ~160 B: completes, nothing pending, stack above STREND (row lb2)",
          m.raised == 0 and desc_bytes(ptr) == b"X" and m.raised == 0
          and lo[0] > SP_SITE - 160, f"ERR={m.raised}")

    print(f"\n{'ALL PASS' if not fails else f'{fails} FAIL(S)'}")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
