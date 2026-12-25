# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Unit test: assorted statement front-ends run through the executor, no emulator.

Covers statement handlers reached via the dispatcher that the other tests
bypass by calling internals directly:
  - PRINT  (ex_print + exp_* + print_number): captured CHPUT stream
  - GOTO   (ex_goto, the bare statement form)
  - CLEAR  (ex_clear / clr_himem: records HIMEM)
  - WIDTH  (ex_width -> scr_width, overflow/scrstmt.asm, zerobas-overflow page 1:
             sets LINLEN, re-inits via CHGMOD)
  - DELETE / RENUM / AUTO  (statement heads in overflow/pgmedit.asm, zerobas-overflow
             page 1, calling the overflow ROM's lineedit tenant back through p1cb;
             AUTO ends as a state of the prompt: AUTFLG, AUTLIN, AUTINC)

Method: store a small program, run it through run_prog (each statement goes
through exec -> exec_stmt -> the handler), trap BREAKX (never pressed) and the
screen BIOS, capture CHPUT, then assert on the captured output / variables /
sysvars.

Oracle: documented MSX-BASIC PRINT formatting (leading space + digits + trailing
space; ';' joins with no spacing; CR/LF ends the line unless a trailing
separator suppresses it), GOTO control flow, and the CLEAR/WIDTH side effects
documented in clear.asm / screen.asm, not the ROM's own output.
"""

import os
from _tmp import tp
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from msxtest import MAIN_BASE, Machine, assemble_main  # noqa: E402

ROM = tp("zb_stmt.rom")
SYM = tp("zb_stmt.sym")
SRC = 0xC000
TOKB = 0xC100


def build():
    assemble_main(ROM, SYM)


def run_prog_cap(m, lines):
    """Run a program, capturing the CHPUT stream; screen BIOS stubbed out."""
    m.trap("BREAKX", lambda mm: setattr(mm.cpu, "f", mm.cpu.f & ~0x01))
    for b in ("CHGMOD", "CHGCLR", "CLS", "ERAFNK", "DSPFNK"):
        m.trap(b, lambda mm: None)
    out = m.capture_chput()
    m.call("new_prog")
    for lineno, body in lines:
        m.poke(SRC, body.encode("ascii") + b"\x00")
        m.mem[TOKB:TOKB + 192] = b"\x00" * 192
        m.call("tk_state0", hl=SRC, de=TOKB)
    # `store_line` bounds the store against `SL_CEIL`, which `dl_store`
    # publishes on the real machine. These tests call `store_line` directly, so
    # they supply it: left 0, every store is refused as OOM and the abort
    # funnel runs `ld sp,(SAVSTK)` with SAVSTK=0 (msxtest.StackLost). TXTMAX is
    # the value the code compares against.
        m.poke_w(m.sym["SL_CEIL"], m.sym["TXTMAX"])
        m.call("store_line", bc=lineno, hl=TOKB)
    m.call("run_prog")
    return bytes(out)


def var(m, name):
    """The variable `name` (a letter, at the type DEFTBL gives it) as an int16; 0 if there is none."""
    letter = ord(name.upper())
    cpu = m.call("var_load_fac", b=letter, c=0, a=m.peek(m.sym["DEFTBL"] + letter - ord("A"))[0])
    return m.call("fac_to_int_strict", de=cpu.de).de


def run():
    build()
    fails = 0

    def check(label, got, want):
        nonlocal fails
        ok = got == want
        fails += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {label}: got {got!r}"
              + ("" if ok else f"  want {want!r}"))

    # --- NEW as a statement --------------------------------------------------
    # `stmt_table` must carry NEW_TOKEN: a program reaching `NEW` must not fall
    # through to a Syntax error. Measured on the VG-8020, `10 PRINT"[A]":NEW`
    # prints `[A]` then `Ok`, and a following `20 LIST` prints nothing, so NEW
    # erases the program and stops. This row pins the printing half only; the
    # erase is a machine-level assertion, since run_prog runs a program poked
    # in directly.
    check('PRINT then NEW', run_prog_cap(Machine(ROM, SYM, rom_base=MAIN_BASE),
                                         [(10, 'PRINT "A":NEW')]),
          b"A\r\n")

    # --- PRINT (ex_print): documented MSX integer format + separators --------
    # Non-negative number: leading space (sign slot) + digits + trailing space.
    check("PRINT 42", run_prog_cap(Machine(ROM, SYM, rom_base=MAIN_BASE), [(10, "PRINT 42")]),
          b" 42 \r\n")
    # String literal printed verbatim, then CR/LF.
    check('PRINT "HI"', run_prog_cap(Machine(ROM, SYM, rom_base=MAIN_BASE), [(10, 'PRINT "HI"')]),
          b"HI\r\n")
    # ';' joins with no extra spacing (each number keeps its own framing).
    # Items after the first numeric one must still print (exp_num guards the
    # token cursor against print_number's HL clobber).
    check("PRINT 1;2", run_prog_cap(Machine(ROM, SYM, rom_base=MAIN_BASE), [(10, "PRINT 1;2")]),
          b" 1  2 \r\n")
    check("PRINT 1;2;3", run_prog_cap(Machine(ROM, SYM, rom_base=MAIN_BASE), [(10, "PRINT 1;2;3")]),
          b" 1  2  3 \r\n")
    # number followed by a string literal (cursor survives the number -> string).
    check('PRINT 7;"HI"', run_prog_cap(Machine(ROM, SYM, rom_base=MAIN_BASE), [(10, 'PRINT 7;"HI"')]),
          b" 7 HI\r\n")
    # Trailing ';' suppresses the closing newline.
    check('PRINT "X";', run_prog_cap(Machine(ROM, SYM, rom_base=MAIN_BASE), [(10, 'PRINT "X";')]),
          b"X")
    # Bare PRINT prints an empty line.
    check("PRINT (bare)", run_prog_cap(Machine(ROM, SYM, rom_base=MAIN_BASE), [(10, "PRINT")]),
          b"\r\n")

    # --- GOTO (ex_goto, bare statement form) ---------------------------------
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)
    run_prog_cap(m, [(10, "GOTO 30"), (20, "A=1"), (30, "A=2")])
    check("GOTO skips line 20 (A)", var(m, "A"), 2)

    # --- CLEAR <n>,<himem> (ex_clear / clr_himem records HIMEM) --------------
    # `CLEAR ,himem` (string space omitted) is a Syntax error on the VG-8020
    # and the CF-3300 (docs/spec-basic-clrfix.md), so it must not set HIMEM;
    # the second argument is tested with the legal two-argument form.
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)
    run_prog_cap(m, [(10, "CLEAR 200,&HABCD")])
    himem = m.mem[m.sym["HIMEM"]] | (m.mem[m.sym["HIMEM"] + 1] << 8)
    check("CLEAR 200,&HABCD sets HIMEM", himem, 0xABCD)

    # The refusal is pinned too: HIMEM must be untouched.
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)
    m.mem[m.sym["HIMEM"]] = 0x34
    m.mem[m.sym["HIMEM"] + 1] = 0x12
    run_prog_cap(m, [(10, "CLEAR ,&HABCD")])
    himem = m.mem[m.sym["HIMEM"]] | (m.mem[m.sym["HIMEM"] + 1] << 8)
    check("CLEAR ,&HABCD leaves HIMEM alone (Syntax error)", himem, 0x1234)

    # --- WIDTH n (ex_width sets LINLEN) --------------------------------------
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)
    run_prog_cap(m, [(10, "WIDTH 32")])
    check("WIDTH 32 sets LINLEN", m.mem[m.sym["LINLEN"]], 32)

    # --- DELETE / RENUM / AUTO: their heads run in an overflow ROM tenant ----------
    # overflow/pgmedit.asm (zerobas-overflow page 1), reached through ex_scr, calling
    # main's le_call_op back through p1cb, which reaches the lineedit tenant
    # through the ROM-1 bridge again (nested).
    # The oracle is the measured rules the code encodes (docs/spec-basic-delete.md
    # R-D2 / R-D8, docs/spec-basic-editverb.md R-RN8 / R-RN9 / R-AU6 / R-AU8),
    # not the ROM's own output. A raise inside p1cb would leave the nested
    # harness call's stack band (raise_error resets SP), so it is trapped there.
    class Raised(Exception):
        pass

    def edit_machine():
        m1 = Machine(ROM, SYM, rom_base=MAIN_BASE)

        def raise_trap(mm):
            raise Raised(mm.cpu.a)
        m1.trap("raise_error", raise_trap)
        return m1

    def has_line(m1, n):
        return bool(m1.call("find_line_bc", bc=n).f & 0x01)

    m = edit_machine()
    out = run_prog_cap(m, [(10, "DELETE 20"), (20, "PRINT 2"), (30, "PRINT 3")])
    check("DELETE 20 removes line 20, keeps 10 and 30, and stops the run (R-D8)",
          (has_line(m, 10), has_line(m, 20), has_line(m, 30), out),
          (True, False, True, b""))

    m = edit_machine()
    try:
        run_prog_cap(m, [(10, "DELETE 25"), (20, "PRINT 2"), (30, "PRINT 3")])
        got = "no error"
    except Raised as e:
        got = e.args[0]
    check("DELETE 25 (no such high line) raises ERR 5, deletes nothing (R-D2)",
          (got, has_line(m, 20), has_line(m, 30)), (5, True, True))

    m = edit_machine()
    out = run_prog_cap(m, [(1, "RENUM:GOTO 77")])
    check("RENUM reports `Undefined line 77 in 1` and renumbers 1 -> 10 (R-RN8/9)",
          (out, has_line(m, 1), has_line(m, 10)),
          (b"Undefined line 77 in 1\r\n", False, True))

    m = edit_machine()
    out = run_prog_cap(m, [(10, "AUTO 100,5"), (20, "PRINT 2")])
    word = lambda n: int.from_bytes(m.peek(m.sym[n], 2), "little")
    cells = lambda: (m.mem[m.sym["AUTFLG"]], word("AUTLIN"), word("AUTINC"))
    check("AUTO 100,5 sets AUTFLG, AUTLIN and AUTINC and ends the run without a prompt (R-AU9)",
          (out, cells(), m.mem[m.sym["PRMWANT"]]), (b"", (0x20, 100, 5), 0))
    out = m.capture_chput()
    m.call("auto_num")
    free = bytes(out)
    m.poke_w(m.sym["AUTLIN"], 20)
    out = m.capture_chput()
    m.call("auto_num")
    check("the number of the next line, and `*` behind one that exists (R-AU6)",
          (free, bytes(out), m.mem[m.sym["AUTFLG"]]), (b"100 ", b"20*", ord("*")))

    def typed(text):
        m.poke(m.sym["LINEBUF"], text + b"\x00")
        m.call("dispatch_line")
        return cells()
    check("a line without text is not stored under AUTO, the number goes on (R-AU7)",
          (typed(b"20*"), has_line(m, 20)), ((ord("*"), 25, 5), True))
    check("AUTO's own `*` and one blank are not part of the line", (typed(b"25* REM X"), has_line(m, 25)),
          ((ord("*"), 30, 5), True))
    check("past 65529 AUTO ends", typed(b"65529 REM"), (0, 65534, 5))
    check("a numbered line sets AUTLIN without AUTO too", typed(b"40 REM"), (0, 45, 5))

    # --- LET / FOR create their scalar target before the right side ----------
    # Measured on the VG-8020 (evidence/letnew_probe.py ->
    # evidence/letnew_run.out): FRE(0) inside `X=...FRE(0)...` with X new
    # reads the new entry already spent -- 11 B for a double, 5 int, 7 single,
    # 6 for a string's entry, 11 for `FOR I=FRE(0)`, 0 on every `.pre` twin.
    # FRE(0)'s live-stack tenant does not run on these test machines, so the
    # witness is VARPTR, which finds and never creates: VARPTR(X) inside X's own
    # right side is Illegal function call unless X already exists.
    def run1(lines):
        m1 = Machine(ROM, SYM, rom_base=MAIN_BASE)
        m1.string_space(200)    # the cold-boot string space (init)
        return run_prog_cap(m1, lines)

    check("LET X (double) exists before its RHS",
          run1([(10, "X=VARPTR(X):PRINT X=VARPTR(X)")]), b"-1 \r\n")
    check("LET X% exists before its RHS",
          run1([(10, "X%=VARPTR(X%):PRINT X%=VARPTR(X%)")]), b"-1 \r\n")
    check("LET X! exists before its RHS",
          run1([(10, "X!=VARPTR(X!):PRINT X!=VARPTR(X!)")]), b"-1 \r\n")
    check("the LET keyword, X#",
          run1([(10, "LET X#=VARPTR(X#):PRINT X#=VARPTR(X#)")]), b"-1 \r\n")
    check("LET A$ exists (empty) before its RHS",
          run1([(10, 'A$=STR$(VARPTR(A$))+MID$(A$,1):PRINT VAL(A$)=VARPTR(A$)')]),
          b"-1 \r\n")
    # Both arms of the string store, on a new and on an existing target: a
    # program literal by reference, a computed RHS by copy.
    check("string LET: by reference and by copy, new and existing",
          run1([(10, 'A$="AB":A$=A$+"C":B$="Q":B$=B$+B$:PRINT A$;B$;LEN(A$)')]),
          b"ABCQQ 3 \r\n")
    check("FOR I exists before its start expression",
          run1([(10, "FOR I=0*VARPTR(I) TO 0:NEXT:PRINT I")]), b" 1 \r\n")
    check("FOR I% exists before its start expression",
          run1([(10, "FOR I%=0*VARPTR(I%) TO 0:NEXT:PRINT I%")]), b" 1 \r\n")

    # Implied by the reference's order (inferred, not measured): an error
    # raised by the right side leaves the target created, at zero.
    check("an erroring RHS leaves the new target standing at 0",
          run1([(10, "ON ERROR GOTO 30"), (20, "Z=1/0"),
                (30, "PRINT Z;VARPTR(Z)<>0:END")]),
          b" 0 -1 \r\n")

    # An existing target is untouched: same entry, same address, the store
    # lands in it, and the chain holds one entry per name in creation order
    # (X then P, 11 B each), never a second X.
    m = Machine(ROM, SYM, rom_base=MAIN_BASE)
    out = run_prog_cap(m, [(10, "X=5:P=VARPTR(X):X=X+1:X%=2:X%=X%*3"),
                           (20, "PRINT X;VARPTR(X)=P;X%")])
    check("existing targets: value, address, int", out, b" 6 -1  6 \r\n")
    base = m.mem[m.sym["VARTAB"]] | (m.mem[m.sym["VARTAB"] + 1] << 8)
    end = m.mem[m.sym["ARYTAB"]] | (m.mem[m.sym["ARYTAB"] + 1] << 8)
    chain, a = [], base
    while a < end:
        t = m.mem[a]
        chain.append((chr(m.mem[a + 1]) + (chr(m.mem[a + 2]) if m.mem[a + 2] else ""), t))
        a += 3 + t
    check("existing targets: the chain is X, P, X% -- one entry each",
          chain, [("X", 8), ("P", 8), ("X", 2)])

    print()
    print("ALL PASS — PRINT/GOTO/CLEAR/WIDTH match documented statement behaviour"
          if not fails else f"{fails} CHECK(S) FAILED")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
