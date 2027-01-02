#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""disk_probe_diff — ONE parameterized differential probe for the Tier-2 DOS-boot hunt.

Replaces the per-hypothesis "write a new disk_probe_dosboot_*.py" reflex (57 and
counting). Every one of those did the same shape — boot OURS + boot STOCK, anchor on
a shared event, capture {regs | memory | call-sequence}, diff — so this is that shape,
once, with flags. Built on omsx_session.OmsxRun (the validated boot/trace mechanism).

It encodes two method guardrails as MECHANISM, not discipline you have to remember:

  * ANCHOR + ALIGNMENT GUARD (win #1). Every capture is anchored on a shared logical
    event (the Nth time PC hits an address, or the Nth call to a target). Before it
    prints a diff, it PROVES both machines reached the SAME logical anchor. If one side
    looped / never reached occurrence N, the diff is flagged MISALIGNED and NOT
    presented as a real divergence — the exact mistake (mid-stream / mis-aligned-
    checkpoint snapshots) that funded ~half the Tier-2 reframes.
    A misaligned `capture` further reports WHOSE fault the miss was, and says so in the
    exit code (docs/archive/spec-rdblk-anchor-flake.md §4.2): **2 = LOGICAL** (the machine ran
    its full emulated timeline and genuinely never hit the anchor — fix --nth/keys/--at)
    versus **3 = APPARATUS** (the emulator never finished: wedged and host-killed,
    crashed, or never launched — says nothing about the subject, re-run it). Before this
    split a host-side SIGKILL was laundered into a subject-shaped "never reached the
    anchor" verdict, which is how GET(RDBLK) became an intermittent gate row.

  * FALSIFY-FIRST friendly (win #2). `capture --expect` lets you assert what the diff
    SHOULD be and get a PASS/FAIL — so the cheap disproving experiment is a one-liner.

Modes
  callseq  Trace a sequence of calls (default: BDOS $0005 after COMMAND.COM $0100) on
           both machines and report the first divergent index. The bdosseq generalization.
  capture  Stop at the Nth occurrence of an address on both machines; diff regs and an
           optional memory range, with the alignment guard.

Examples
  # Reproduce the known n=3 BDOS divergence (trust check):
  python3 probes/disk/disk_probe_diff.py callseq --diska ~/Documents/msx/msx/disks/test.dsk

  # Diff regs+work-area at COMMAND.COM's $0100 entry (2nd $0100 hit):
  python3 probes/disk/disk_probe_diff.py capture --at 0x0100 --nth 2 \
      --mem 0xF100:0x300 --diska ~/Documents/msx/msx/disks/test.dsk

The DOS disk is COPIED to a tmp file before use (openMSX can write back to a .dsk); the original
is never touched. Pass --no-copy to override.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import os as _zbo, sys as _zbs
_zbs.path.insert(0, _zbo.path.join(_zbo.path.dirname(_zbo.path.dirname(
    _zbo.path.abspath(__file__))), "lib"))
# 🎯 the project temp root, as a side effect of import (probe_tmp.py).
import probe_tmp  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from omsx_session import (OmsxRun, OURS_MACHINE, STOCK_MACHINE,  # noqa: E402
                          HB_INTERVAL)

# MSX-DOS 1 BDOS function names (function number in C) — public ABI, no oracle bytes.
BDOS = {
    0x00: "TERM0", 0x01: "CONIN", 0x02: "CONOUT", 0x03: "AUXIN", 0x04: "AUXOUT",
    0x05: "LSTOUT", 0x06: "DIRIO", 0x07: "DIRIN", 0x08: "INNOE", 0x09: "STROUT",
    0x0A: "BUFIN", 0x0B: "CONST", 0x0C: "CPMVER", 0x0D: "DSKRST", 0x0E: "SELDSK",
    0x0F: "FOPEN", 0x10: "FCLOSE", 0x11: "SFIRST", 0x12: "SNEXT", 0x13: "FDEL",
    0x14: "RDSEQ", 0x15: "WRSEQ", 0x16: "FMAKE", 0x17: "FREN", 0x18: "LOGIN",
    0x19: "CURDRV", 0x1A: "SETDTA", 0x1B: "ALLOC", 0x21: "RDRND", 0x22: "WRRND",
    0x23: "FSIZE", 0x24: "SETRND", 0x26: "WRBLK", 0x27: "RDBLK",  # $25 unused in the DOS-1 surface
    0x28: "WRZER", 0x2A: "GDATE", 0x2B: "SDATE", 0x2C: "GTIME", 0x2D: "STIME",
    0x2E: "VERIFY", 0x2F: "RDABS", 0x30: "WRABS",
}

# Per-run disk-copy policy. Every _runner() gets its OWN fresh copy of the source
# disk (unless --no-copy) so a WRITE exerciser never lets one machine boot an image
# the OTHER machine already mutated — the old copy-ONCE-then-run-both scheme did
# exactly that (soundness landmine, 2026-07-04). Set from --no-copy in main().
_COPY_DISK = True
_TMP_DISKS: list[str] = []
_DISK_OWNER: dict[str, str] = {}   # fresh copy -> the machine that ran it (--keep-disks)


def _runner(machine: str, diska: str | None, symfile: str) -> OmsxRun:
    if diska and _COPY_DISK:
        fresh = tempfile.mktemp(suffix=".dsk")
        shutil.copy2(diska, fresh)
        _TMP_DISKS.append(fresh)
        _DISK_OWNER[fresh] = machine
        diska = fresh
    return OmsxRun(machine=machine, diska=diska, symfile=symfile)


def _plug_prefix(args, log: str | None = None) -> str:
    """Tcl (prepended to `arm`, so it runs at init before boot) that plugs the
    openMSX `simpl` printer into the printerport and points the printer log at a
    file. With NO printer plugged the printerport presents a status the stock
    list-device poll may block on forever; plugging `simpl` lets that poll
    complete. Clean-room: this is emulator hardware config, not stock code."""
    if not getattr(args, "plug_printer", False):
        return ""
    dev = getattr(args, "printer_device", "simpl")
    return (f'set printerlogfilename "{log or args.printer_log}"\n'
            f'catch {{ plug printerport {dev} }}\n')


def _printer_logs(args) -> dict:
    """capture's per-side printer logs: {who: path}, each emptied first; {} without --plug-printer."""
    if not getattr(args, "plug_printer", False):
        return {}
    logs = {who: f"{args.printer_log}.{who}" for who in ("stock", "ours")}
    for path in logs.values():
        if os.path.exists(path):
            os.unlink(path)
    return logs


def _printer_verdict(logs: dict) -> None:
    """Print whether the two sides' printers received the same bytes. The gate reads PRINTER DIFFERS."""
    if not logs:
        return
    got = {who: (open(p, "rb").read() if os.path.exists(p) else b"") for who, p in logs.items()}
    s, o = got["stock"], got["ours"]
    if s == o:
        print(f"\n  printer: stock {len(s)} B, ours {len(o)} B: IDENTICAL")
        return
    k = next((i for i in range(min(len(s), len(o))) if s[i] != o[i]), min(len(s), len(o)))
    print(f"\n  PRINTER DIFFERS: stock {len(s)} B, ours {len(o)} B, first at byte {k}")
    print(f"    stock: {s[max(0, k - 8):k + 24]!r}")
    print(f"    ours : {o[max(0, k - 8):k + 24]!r}")


# ---- mode: callseq -------------------------------------------------------------
def _poke_bp(poke_at: int, poke_nth: int,
             pokes: list[tuple[int, int]] | None,
             poke_regs: list[tuple[str, int]] | None) -> str:
    """A one-shot poke breakpoint: at the poke_nth hit of poke_at (after armed),
    inject memory writes and/or register overrides into OURS, then disarm itself.
    The falsify-first primitive — 'if this value were right, does ours converge?'"""
    if not pokes and not poke_regs:
        return ""
    mem_tcl = "".join(f"\n    debug write memory {a:#06x} {v:#04x}" for a, v in (pokes or []))
    reg_tcl = "".join(f"\n    reg {r} {v:#06x}" for r, v in (poke_regs or []))
    return f"""
set ::pn 0
set ::poked 0
debug set_bp {poke_at:#06x} {{}} {{
  if {{!$::armed || $::poked}} return
  incr ::pn
  if {{$::pn < {poke_nth}}} return
  set ::poked 1{mem_tcl}{reg_tcl}
  emit [format "POKE applied at {poke_at:#06x} #%d t=%.6f" $::pn [machine_info time]]
}}
"""


def _callseq_arm(arm_addr: int, arm_cond: str, log_addr: int, maxhits: int,
                 poke: str = "") -> str:
    return f"""
set ::armed 0
set ::n 0
set ::poked 0
debug set_bp {arm_addr:#06x} {{}} {{
  if {{ {arm_cond} }} {{ set ::armed 1 }}
}}
{poke}
debug set_bp {log_addr:#06x} {{}} {{
  if {{!$::armed}} return
  incr ::n
  set sp [reg SP]
  set ret [expr {{[debug read memory $sp] | ([debug read memory [expr {{($sp+1)&0xFFFF}}]] << 8)}}]
  emit [format "CALL n=%d C=%02X B=%02X A=%02X DE=%04X HL=%04X ret=%04X t=%.6f" \\
    $::n [expr {{[reg BC]&0xFF}}] [expr {{([reg BC]>>8)&0xFF}}] [expr {{([reg AF]>>8)&0xFF}}] [reg DE] [reg HL] $ret [machine_info time]]
  if {{$::n >= {maxhits}}} {{ exit }}
}}
"""


def _parse_call(line: str) -> dict | None:
    if not line.startswith("CALL "):
        return None
    rec: dict = {}
    for tk in line.split()[1:]:
        if "=" not in tk:
            continue
        k, v = tk.split("=", 1)
        rec[k] = float(v) if k == "t" else int(v, 16 if k in ("C", "B", "A", "DE", "HL", "ret") else 10)
    rec["fn"] = BDOS.get(rec.get("C", -1), "??")
    return rec


def _fmt_call(r: dict) -> str:
    return (f"n={r['n']:<2} C={r['C']:02X} {r['fn']:<6} A={r.get('A',0):02X} "
            f"B={r['B']:02X} DE={r['DE']:04X} HL={r['HL']:04X} ret={r['ret']:04X} t={r['t']:.4f}")


def mode_callseq(args) -> int:
    arm_cond = args.arm_cond or f"[debug read memory {args.arm_check_addr:#06x}] == {args.arm_check_val:#04x}"
    body = 'emit [format "DONE armed=%d n=%d poked=%d" $::armed $::n [expr {$::poked + 0}]]; exit'
    pokes = []
    for p in (args.poke or []):
        a, _, v = p.partition(":")
        pokes.append((int(a, 0), int(v, 0)))
    poke_regs = []
    for p in (args.poke_reg or []):
        r, _, v = p.partition(":")
        poke_regs.append((r.upper(), int(v, 0)))
    # falsify-first pokes go into OURS only; stock stays the oracle.
    poke_tcl = _poke_bp(args.poke_at, args.poke_nth, pokes, poke_regs)
    arm_ours = _callseq_arm(args.at, arm_cond, args.log, args.maxhits, poke_tcl)
    arm_stock = _callseq_arm(args.at, arm_cond, args.log, args.maxhits)

    def seq_for(machine):
        arm = _plug_prefix(args) + (arm_ours if machine == OURS_MACHINE else arm_stock)
        raw = _runner(machine, args.diska, args.symfile).run_job_raw(
            body, settle=args.settle, timeout=args.timeout, arm=arm,
            keys=args.keys, keys_at=args.keys_at, keys2=args.keys2, keys2_at=args.keys2_at)
        return [c for c in (_parse_call(l) for l in raw) if c], raw

    tag = f" [POKE @{args.poke_at:#06x}: {pokes+poke_regs}]" if (pokes or poke_regs) else ""
    print(f"=== callseq: calls to {args.log:#06x} after arm@{args.at:#06x} ({arm_cond}){tag} ===")
    ours, ours_raw = seq_for(OURS_MACHINE)
    stock, _ = seq_for(STOCK_MACHINE)
    if pokes or poke_regs:
        applied = any("POKE applied" in l for l in ours_raw)
        print(f"  poke {'APPLIED' if applied else '** NOT APPLIED (anchor never hit while armed) **'} on ours")
    print(f"  ours:  {len(ours)} calls    stock: {len(stock)} calls\n")

    # ALIGNMENT GUARD: walk the shared prefix; the divergence is meaningful only because
    # both sides matched up to it.
    keyset = ("C", "DE", "B", "ret")
    n = min(len(ours), len(stock))
    first_div = None
    for i in range(n):
        o, s = ours[i], stock[i]
        same = all(o[k] == s[k] for k in keyset)
        mark = "  " if same else ">>"
        print(f"{mark} [{i+1:>2}] STOCK {_fmt_call(s)}")
        print(f"{mark}      OURS  {_fmt_call(o)}")
        if not same and first_div is None:
            first_div = i + 1
    if first_div is None and len(ours) != len(stock):
        first_div = n + 1
    # TAIL: when one side ran longer (the other blocked at a console-input wait, or
    # one derailed), the shared-prefix loop above can't show what the longer side did
    # past the split. Dump that tail so a spinning-ours vs blocked-stock split is
    # visible (e.g. is ours just re-polling BUFIN, or derailing into other calls?).
    longer, who = (ours, "OURS") if len(ours) > len(stock) else (stock, "STOCK")
    if len(ours) != len(stock):
        print(f"--- {who}-only tail (other side stopped at n={n}; "
              f"blocked at a wait or fewer calls) ---")
        for i in range(n, len(longer)):
            print(f"   [{i+1:>2}] {who:<5} {_fmt_call(longer[i])}")
        print()
    print()
    if first_div is None:
        print(f"ALIGNED, NO DIVERGENCE in {n} shared calls.")
    else:
        print(f"FIRST DIVERGENCE at call n={first_div} "
              f"(shared identical prefix = {first_div-1} calls).")
    return 0


# ---- mode: capture -------------------------------------------------------------
def _capture_arm(at_addr: int, nth: int, mem: tuple[int, int] | None,
                  arm_addr: int | None = None, arm_cond: str | None = None,
                  at_cond: str | None = None) -> str:
    # at_cond (opt-in): a Tcl condition on the ANCHOR breakpoint itself. An anchor below
    # $4000 also fires when page 0 is switched to the main ROM inside a BDOS call (the
    # breakpoint is by address, not by slot): D-DOSLADDER D7's `done` at $0288 "hit"
    # mid-FMAKE on the CF-3300, and the block read was then not the program's memory.
    # `--at-cond '![pc_in_slot 0]'` counts only hits in the program's own RAM.
    atc = "{" + at_cond + "}" if at_cond else "{}"
    block = ""
    if mem:
        base, length = mem
        block = f"""
  set s "BLOCK_{base:04X}_"
  for {{set i 0}} {{$i < {length}}} {{incr i}} {{
    set s "$s[format %02X [debug read memory [expr {{({base} + $i) & 0xFFFF}}]]]"
  }}
  emit $s
"""
    # Arm gate (OPT-IN, off by default -- preserves every existing `capture --at X
    # --nth N` repro unchanged). Some anchors (e.g. a mid-program self-loop) can
    # collide with an unrelated busy-poll loop that happens to share the same
    # address before the target program is even loaded (found running BDOSX.COM's
    # `done` loop: COMMAND.COM's own BUFIN idle wait hit an arbitrary offset
    # hundreds of times before the real program ever ran). Gating the counter on
    # "the resident program at $0100 is the one we expect" (checked via a fixed
    # byte, same convention `trace`/`callseq`/`callwatch` already use) fixes this
    # without touching --at's existing un-gated semantics for every other caller.
    if arm_cond:
        arm = arm_addr if arm_addr is not None else 0x0100
        return f"""
set ::armed 0
debug set_bp {arm:#06x} {{}} {{
  if {{ {arm_cond} }} {{ set ::armed 1 }}
}}
set ::cn 0
debug set_bp {at_addr:#06x} {atc} {{
  if {{!$::armed}} return
  incr ::cn
  if {{$::cn < {nth}}} return
  emit [ctx ANCHOR]
{block}
  exit
}}
"""
    return f"""
set ::cn 0
debug set_bp {at_addr:#06x} {atc} {{
  incr ::cn
  if {{$::cn < {nth}}} return
  emit [ctx ANCHOR]
{block}
  exit
}}
"""


def _regs_from(recs) -> dict | None:
    for r in recs:
        if r.get("tag") == "ANCHOR":
            return r
    return None


# A run's own TERMINAL sentinels: it hit the anchor, or it reached --settle, or it
# reached settle+safety, or its body raised. Reaching ANY of them proves the emulator
# ran its whole emulated timeline under its own steam.
_TERMINAL_TAGS = ("ANCHOR", "NO-ANCHOR", "TIMEOUT-SAFETY", "ERROR")


def _miss_class(recs, run) -> tuple[str, str]:
    """Classify a capture side as LOGICAL or APPARATUS (spec-rdblk-anchor-flake.md §4.2).

    THE POINT OF THE SPLIT: a subject/anchor defect (program hangs, keys mistyped, wrong
    --nth) still lets the emulated clock advance, so NO-ANCHOR or TIMEOUT-SAFETY ALWAYS
    fires. Only the emulator failing to FINISH — wedged and host-killed, crashed, or
    never launched — can leave no terminal sentinel at all. "No sentinel" is therefore
    not a guess about the host; it is a state only the host can produce.

    The heartbeat is the primary, MEASURED signal (it also locates the stall in emulated
    time); the sentinel test is the cheap second check, and it covers the one case no
    heartbeat can — an emulator that exited on its own without reaching anything."""
    if getattr(run, "last_killed", False):
        # The stall point is located to within ONE beat of HOST time. At ~134x realtime
        # a 0.25 s beat spans ~30 emulated seconds, so this is a coarse HINT, not a
        # precise instrument — the beat number is printed so that is visible.
        where = ("emulated clock last observed at t=%.4f (beat %s; sampled every %.2fs "
                 "host, so the machine may have run further before stopping)"
                 % (run.last_emul_t, run.last_beat_n, HB_INTERVAL)
                 if run.last_emul_t is not None
                 else "NO heartbeat ever arrived — it never got as far as running")
        extra = ("  ** AND THE KILL DID NOT TAKE — survivor process **"
                 if getattr(run, "last_zombie", False) else "")
        return "APPARATUS", (f"host-killed on {run.last_kill_reason} after "
                             f"{run.last_wall:.1f}s host time; {where}{extra}")
    if not any(r.get("tag") in _TERMINAL_TAGS for r in recs):
        return "APPARATUS", (f"emulator exited on its own (rc={getattr(run, 'last_rc', None)}) "
                             f"after {getattr(run, 'last_wall', 0.0):.1f}s without reaching "
                             f"ANY terminal sentinel — it never ran its emulated timeline")
    return "LOGICAL", ("ran its full emulated timeline and genuinely never hit the "
                       "anchor — a real anchor/keys/--nth defect")


def _replay_note(recs) -> str:
    """The .omr `reverse savereplay` wrote on a logical miss, for the report."""
    for r in recs:
        if str(r.get("tag", "")) == "REPLAY":
            return str(r.get("path", ""))
    return ""


def _block_from(recs, base) -> list[int] | None:
    tag = f"BLOCK_{base:04X}_"
    for r in recs:
        if str(r.get("tag", "")).startswith(tag):
            hexpart = r["tag"].split("_", 2)[2]
            return [int(hexpart[i:i+2], 16) for i in range(0, len(hexpart), 2)]
    return None


def mode_capture(args) -> int:
    mem = None
    if args.mem:
        b, _, l = args.mem.partition(":")
        mem = (int(b, 0), int(l, 0))
    arm_cond = args.arm_cond
    if arm_cond is None and args.arm_check_val is not None:
        arm_cond = f"[debug read memory {args.arm_check_addr:#06x}] == {args.arm_check_val:#04x}"
    at_cond = args.at_cond
    # 🔴 A LOW ANCHOR FIRES INSIDE THE ROM, AND AGAIN (2026-11-10 D-DOSLADDER D7, 2026-12-02 BDOSXG at $0215):
    # the guard was opt-in and the second time nobody opted in -- the "block" read was the reference's ROM.
    # Now by DEFAULT: an anchor below $4000 counts only hits outside slot 0, and an arm check below $4000 is
    # guarded the same way (Tcl `&&` short-circuits: no ROM byte is read). --no-slot-guard opts out.
    if not getattr(args, "no_slot_guard", False):
        if at_cond is None and args.at < 0x4000:
            at_cond = "![pc_in_slot 0]"
        if arm_cond is not None and args.arm_cond is None and args.arm_check_addr < 0x4000:
            arm_cond = "![pc_in_slot 0] && " + arm_cond
    arm = _capture_arm(args.at, args.nth, mem, args.arm_addr, arm_cond, at_cond)
    plogs = _printer_logs(args)

    def _body(replay_path: str) -> str:
        """The --settle body. A side that reaches settle WITHOUT hitting the anchor is a
        LOGICAL miss — and `reverse start` has been recording the whole run — so dump the
        timeline as a replayable .omr before quitting. The flake then stops vanishing:
        `reverse loadreplay` + `reverse goto` can interrogate where the run actually was
        (did the keys land? was the prompt up?). Deliberately NOT attempted for the
        APPARATUS class: a wedged emulator runs no Tcl callback at all, which is exactly
        why the heartbeat — written from outside the failing moment — carries that case."""
        return (f'emit "NO-ANCHOR"; '
                f'if {{[catch {{reverse savereplay {replay_path}}} zbr]}} '
                f'{{ emit "REPLAY-ERR $zbr" }} else {{ emit "REPLAY path=$zbr" }}; '
                f'exit')

    def cap_for(machine):
        """Returns (records, run) — the run carries HOW it ended (omsx_session §4.1c)."""
        run = _runner(machine, args.diska, args.symfile)
        who = "ours" if machine == OURS_MACHINE else "stock"
        if plogs:
            run.side_outs = [plogs[who]]
        swap = ""
        if getattr(args, "swap_image", "") == "eject":   # D-DISKCONTRACT gap 2: empty the drive, no image
            swap = "eject"
        elif getattr(args, "swap_image", ""):          # a fresh copy per machine: the run may write it
            swap = tempfile.mktemp(suffix=".dsk")
            shutil.copy2(args.swap_image, swap)
            _TMP_DISKS.append(swap)
        recs = run.run_job(
            _body(tempfile.mktemp(prefix=f"zb_replay_{who}_")),
            settle=args.settle, timeout=args.timeout,
            arm=(_plug_prefix(args, plogs[who]) if plogs else "") + arm,
            keys=args.keys, keys_at=args.keys_at, keys2=args.keys2, keys2_at=args.keys2_at,
            swap_at=getattr(args, "swap_at", 0.0), swap_image=swap)
        return recs, run

    print(f"=== capture: regs{'+mem' if mem else ''} at occurrence #{args.nth} of {args.at:#06x} ===")

    # One-sided mode: dump a single machine's regs/mem at the anchor (no diff, no
    # alignment guard). For black-box contract pinning where the OTHER side diverges
    # before the anchor (e.g. a stock-only return-contract read). Clean-room-safe: it
    # reads registers + DATA memory (never decodes code), same allowed class as `both`.
    if getattr(args, "machine", "both") in ("ours", "stock"):
        m = OURS_MACHINE if args.machine == "ours" else STOCK_MACHINE
        recs, run = cap_for(m)
        regs = _regs_from(recs)
        who = "OURS" if args.machine == "ours" else "STOCK"
        if regs is None:
            # Wording kept verbatim: disk_bdos_cbios_selfcheck.py matches on
            # "never reached occurrence". The CLASS is new information after it.
            print(f"\n*** {who} never reached occurrence #{args.nth} of {args.at:#06x} "
                  f"(looped / wrong --nth). ***")
            klass, why = _miss_class(recs, run)
            print(f"  class: {klass} — {why}")
            if rep := _replay_note(recs):
                print(f"  replay saved: {rep}")
            return 3 if klass == "APPARATUS" else 2
        print(f"  {who} reached anchor  t={regs['t']:.4f}\n")
        print(f"  reg   {who}")
        for k in ("PC", "SP", "AF", "BC", "DE", "HL", "IX", "IY"):
            print(f"  {k:<5} {regs.get(k, 0):04X}")
        if mem:
            base = mem[0]
            b = _block_from(recs, base)
            if b:
                print(f"\n  memory {base:#06x}+{mem[1]}: "
                      f"{' '.join('%02X' % x for x in b)}")
        return 0

    (o_recs, o_run), (s_recs, s_run) = cap_for(OURS_MACHINE), cap_for(STOCK_MACHINE)
    o_regs, s_regs = _regs_from(o_recs), _regs_from(s_recs)

    # ALIGNMENT GUARD — refuse to diff captures that aren't at the same logical point.
    # ⚠️ THE REFUSAL IS UNCONDITIONAL AND STAYS THAT WAY. Classifying the miss below
    # adds information about WHY; it never softens the refusal, and no path here may
    # reach the memory/reg diff. That guard is the only reason the 2026-07-30 GET(RDBLK)
    # flake was legible instead of a fabricated 0-byte "converged" reading.
    if o_regs is None or s_regs is None:
        print("\n*** MISALIGNED — diff NOT meaningful ***")
        print(f"  stock reached anchor: {'YES t=%.4f' % s_regs['t'] if s_regs else 'NO (looped / never hit occurrence #%d)' % args.nth}")
        print(f"  ours  reached anchor: {'YES t=%.4f' % o_regs['t'] if o_regs else 'NO (looped / never hit occurrence #%d)' % args.nth}")
        klass = "LOGICAL"
        for who, recs, run, regs in (("stock", s_recs, s_run, s_regs),
                                     ("ours ", o_recs, o_run, o_regs)):
            if regs is not None:
                continue
            k, why = _miss_class(recs, run)
            print(f"  {who} miss class: {k} — {why}")
            if rep := _replay_note(recs):
                print(f"  {who} replay saved: {rep}")
            if k == "APPARATUS":
                klass = "APPARATUS"
        if klass == "APPARATUS":
            print("  -> APPARATUS: the emulator did not complete its own emulated\n"
                  "     timeline, so this says NOTHING about the subject. Re-run; if it\n"
                  "     recurs, suspect the host.")
        else:
            print("  A side that never reached the anchor means the comparison is between\n"
                  "  different logical points. Fix the anchor (lower --nth, pick an event\n"
                  "  both sides reach) before trusting any memory/reg diff. [win #1]")
        return 3 if klass == "APPARATUS" else 2

    dt = abs(o_regs["t"] - s_regs["t"])
    print(f"  ALIGNED: both hit occurrence #{args.nth}  (stock t={s_regs['t']:.4f}, ours t={o_regs['t']:.4f}, dt={dt:.4f})\n")
    print("  reg   STOCK  OURS")
    diffs = []
    for k in ("PC", "SP", "AF", "BC", "DE", "HL", "IX", "IY"):
        s, o = s_regs.get(k), o_regs.get(k)
        mark = "  " if s == o else ">>"
        if s != o:
            diffs.append(k)
        print(f"{mark}{k:<5} {s:04X}   {o:04X}")

    if mem:
        base = mem[0]
        ob, sb = _block_from(o_recs, base), _block_from(s_recs, base)
        if ob and sb:
            md = [(base + i, sb[i], ob[i]) for i in range(min(len(ob), len(sb))) if sb[i] != ob[i]]
            # the block's first 64 bytes, both sides, ALWAYS: an agreeing row must still
            # show WHAT it agreed on (a case that agrees can agree on a failure)
            print(f"\n  head stock: {' '.join(f'{b:02X}' for b in sb[:64])}")
            print(f"  head ours : {' '.join(f'{b:02X}' for b in ob[:64])}")
            print(f"\n  memory {base:#06x}+{mem[1]}: {len(md)} of {min(len(ob),len(sb))} bytes differ")
            for addr, s, o in md[:48]:
                print(f"    {addr:04X}: stock={s:02X} ours={o:02X}")
            if len(md) > 48:
                print(f"    ... (+{len(md)-48} more)")
            if md:
                # every differing byte, as address RUNS -- the listing above stops at 48
                runs, a0, prev = [], md[0][0], md[0][0]
                for addr, _, _ in md[1:]:
                    if addr != prev + 1:
                        runs.append((a0, prev))
                        a0 = addr
                    prev = addr
                runs.append((a0, prev))
                print("    diff runs: " + ", ".join(f"{a:04X}" if a == b else f"{a:04X}-{b:04X}" for a, b in runs))

    print(f"\n  register diffs: {', '.join(diffs) if diffs else 'NONE'}")
    _printer_verdict(plogs)
    if args.expect:
        ok = (args.expect == "same" and not diffs) or (args.expect == "diff" and diffs)
        print(f"\n  EXPECT={args.expect} -> {'PASS' if ok else 'FAIL'}  [falsification check, win #2]")
        return 0 if ok else 1
    return 0


# ---- mode: trace ---------------------------------------------------------------
def _trace_arm(arm_addr: int, arm_cond: str, at_addr: int, nth: int, steps: int,
               pokes: list[tuple[int, int]] | None = None) -> str:
    poke_tcl = "".join(
        f"\n  debug write memory {a:#06x} {v:#04x}" for a, v in (pokes or []))
    return f"""
set ::armed 0
set ::cn 0
set ::tn 0
set ::tracing 0
debug set_bp {arm_addr:#06x} {{}} {{
  if {{ {arm_cond} }} {{ set ::armed 1 }}
}}
debug set_bp {at_addr:#06x} {{}} {{
  if {{!$::armed || $::tracing}} return
  incr ::cn
  if {{$::cn < {nth}}} return
  set ::tracing 1{poke_tcl}
  debug condition create -command {{
    incr ::tn
    emit [ctx [format "T%03d" $::tn]]
    if {{$::tn >= {steps}}} {{ exit }}
  }}
}}
"""


def _trace_seq(recs) -> list[dict]:
    return [r for r in recs if str(r.get("tag", "")).startswith("T")]


def _find_resync(ours, stock, i, j, window=80):
    """From a fork at (ours[i], stock[j]), find the nearest re-convergence: the
    (i+a, j+b) with smallest a+b where the PCs match again. Returns (ni, nj, pc) or
    None. Lets PC-diffing skip a by-design relocation detour (ours' $E7xx hook vs
    stock's $Dxxx hook) and resume at the common return point."""
    for d in range(1, 2 * window + 1):
        for a in range(0, min(d, window) + 1):
            b = d - a
            if b < 0 or b > window:
                continue
            if i + a >= len(ours) or j + b >= len(stock):
                continue
            if ours[i + a].get("PC") == stock[j + b].get("PC"):
                return (i + a, j + b, ours[i + a].get("PC"))
    return None


def _resync_walk(ours, stock, window=80):
    """Walk both PC streams, recording each fork and where it re-converges. Returns a
    list of dicts: {'fork_o','fork_s','pc_o','pc_s', 'resync_pc','resync_o','resync_s'}
    (resync_* None if it never re-converges within the window = a real divergence)."""
    i = j = 0
    events = []
    while i < len(ours) and j < len(stock):
        if ours[i].get("PC") == stock[j].get("PC"):
            i += 1
            j += 1
            continue
        ev = {"fork_o": i, "fork_s": j,
              "pc_o": ours[i].get("PC"), "pc_s": stock[j].get("PC")}
        rs = _find_resync(ours, stock, i, j, window=window)
        if rs is None:
            ev["resync_pc"] = None
            events.append(ev)
            break
        ni, nj, pc = rs
        ev.update(resync_pc=pc, resync_o=ni, resync_s=nj)
        events.append(ev)
        i, j = ni, nj
    return events


def mode_trace(args) -> int:
    arm_cond = args.arm_cond or f"[debug read memory {args.arm_check_addr:#06x}] == {args.arm_check_val:#04x}"
    body = 'emit [format "DONE armed=%d tracing=%d tn=%d" $::armed $::tracing $::tn]; exit'
    pokes = []
    for p in (args.poke or []):
        a, _, v = p.partition(":")
        pokes.append((int(a, 0), int(v, 0)))
    arm_plain = _trace_arm(args.at, arm_cond, args.anchor, args.nth, args.steps)
    arm_poked = _trace_arm(args.at, arm_cond, args.anchor, args.nth, args.steps, pokes)

    def trace_for(machine):
        # pokes are injected into OURS only (the unit under test); stock stays the oracle.
        arm = arm_poked if (pokes and machine == OURS_MACHINE) else arm_plain
        recs = _runner(machine, args.diska, args.symfile).run_job(
            body, settle=args.settle, timeout=args.timeout, arm=arm,
            keys=args.keys, keys_at=args.keys_at, keys2=args.keys2, keys2_at=args.keys2_at)
        return _trace_seq(recs)

    print(f"=== trace: {args.steps} instrs from occurrence #{args.nth} of {args.anchor:#06x} "
          f"(arm@{args.at:#06x}: {arm_cond}) ===")
    ours, stock = trace_for(OURS_MACHINE), trace_for(STOCK_MACHINE)
    print(f"  ours: {len(ours)} instrs   stock: {len(stock)} instrs")

    # ALIGNMENT GUARD: both traces must start at the same PC (the anchor instruction).
    if not ours or not stock:
        print("\n*** MISALIGNED — a side never reached the anchor (looped / wrong --nth). [win #1]")
        return 2
    if ours[0].get("PC") != stock[0].get("PC"):
        print(f"\n*** MISALIGNED — traces start at different PC "
              f"(stock {stock[0]['PC']:04X}, ours {ours[0]['PC']:04X}); not the same logical point. [win #1]")
        return 2

    if args.regdump:
        def _rv(rec, reg):
            af = rec.get("AF", 0)
            if reg == "A":
                return af >> 8
            if reg == "F":
                return af & 0xFF
            return rec.get(reg, 0)
        reg = args.regdump.upper()
        n = min(len(ours), len(stock))
        # walk only while PCs stay aligned (same code path); stop at the first PC fork.
        fork = next((i for i in range(n) if ours[i].get("PC") != stock[i].get("PC")), n)
        firstdiv = next((i for i in range(fork)
                         if _rv(ours[i], reg) != _rv(stock[i], reg)), None)
        wid = 2 if reg in ("A", "F") else 4
        print(f"\n  regdump {reg}: {fork} PC-aligned steps "
              f"(PC fork at step {fork+1 if fork < n else 'none'}).")
        print(f"  step  PC    {'dis':<26} stock{reg:<3} ours{reg}")
        for i in range(fork):
            o, s = ours[i], stock[i]
            sv, ov = _rv(s, reg), _rv(o, reg)
            mark = ">>" if sv != ov else "  "
            print(f"{mark}{i+1:>4}  {o['PC']:04X}  {str(o.get('dis',''))[:26]:<26} "
                  f"{sv:0{wid}X}    {ov:0{wid}X}")
        if firstdiv is None:
            print(f"\n  {reg} IDENTICAL across all {fork} aligned steps "
                  f"(divergence is in another register or beyond the PC fork).")
        else:
            i = firstdiv
            sb = stock[i - 1] if i else stock[0]
            print(f"\n  -> first {reg} divergence at step {i+1} (PC {ours[i]['PC']:04X}). "
                  f"The instruction BEFORE it ({sb['PC']:04X} {sb.get('dis','')}) set/read it.\n"
                  f"     stock {reg}={_rv(stock[i],reg):0{wid}X}  ours {reg}={_rv(ours[i],reg):0{wid}X}. "
                  f"Inspect what that instruction READ. [data divergence]")
        return 0

    if args.resync:
        # Re-convergence walk: report every fork and whether it rejoins (relocation
        # detour) or is a real divergence — skips by-design $E7xx-vs-$Dxxx hooks.
        events = _resync_walk(ours, stock, window=args.window)
        if not events:
            print(f"\n  ALIGNED, NO PC DIVERGENCE in {min(len(ours),len(stock))} instrs.")
            return 0
        print(f"\n  re-convergence walk ({len(events)} fork(s)):\n")
        real = None
        for k, ev in enumerate(events, 1):
            so, ss = stock[ev["fork_s"]], ours[ev["fork_o"]]
            # Pre-fork PCs are aligned; show OUR side's dis (clean-room: ours is our own
            # artifact and obeys the PC>=0x4000 gate; stock dis is suppressed = "-").
            caller = ours[ev["fork_o"] - 1] if ev["fork_o"] else ss
            print(f"  fork {k}: at {caller['PC']:04X} {str(caller.get('dis',''))[:24]:<24} "
                  f"-> stock {ev['pc_s']:04X} / ours {ev['pc_o']:04X}")
            if ev["resync_pc"] is None:
                print(f"          NO re-convergence within window -> REAL DIVERGENCE (blocker).")
                real = ev
                break
            print(f"          re-converges at {ev['resync_pc']:04X} "
                  f"(detour: stock {ev['resync_s']-ev['fork_s']} instrs, "
                  f"ours {ev['resync_o']-ev['fork_o']} instrs) -> benign relocation")
        if real is None:
            print(f"\n  all forks re-converged: ours and stock are behaviorally equivalent\n"
                  f"  across {min(len(ours),len(stock))} traced instrs (only by-design\n"
                  f"  relocation differs). The next real blocker is beyond --steps={args.steps}.")
        else:
            cps = ours[real["fork_o"] - 1] if real["fork_o"] else ours[real["fork_o"]]
            print(f"\n  -> REAL blocker: caller {cps['PC']:04X} {cps.get('dis','')}; "
                  f"stock->{real['pc_s']:04X} ours->{real['pc_o']:04X}. Inspect what it reads.")
        return 0

    n = min(len(ours), len(stock))
    fork = next((i for i in range(n) if ours[i].get("PC") != stock[i].get("PC")), None)
    if fork is None:
        print(f"\n  ALIGNED, NO PC DIVERGENCE in {n} instrs "
              f"(the fork is later, or data-only — widen --steps or diff regs).")
        return 0

    lo = max(0, fork - 6)
    print(f"\n  first PC divergence at trace step {fork+1} (shared prefix = {fork} instrs):\n")
    print("  step  STOCK PC  dis                          | OURS PC  dis")
    for i in range(lo, min(fork + 2, n)):
        s, o = stock[i], ours[i]
        mark = ">>" if s.get("PC") != o.get("PC") else "  "
        print(f"{mark}{i+1:>4}  {s['PC']:04X}     {str(s.get('dis',''))[:26]:<26} | "
              f"{o['PC']:04X}    {str(o.get('dis',''))[:26]}")
    sb = ours[fork - 1] if fork else ours[0]  # aligned pre-fork PC; ours' dis (clean-room)
    print(f"\n  branch instruction (last common step {fork}): {sb['PC']:04X}  {sb.get('dis','')}")
    print(f"  flags/regs there — stock AF={sb.get('AF',0):04X}  ours AF={ours[fork-1].get('AF',0):04X}")
    print("  -> inspect what that instruction (and the few before it) READ; that memory is\n"
          "     the divergent cell. Next: capture --at <reader PC> --mem <cell>. [win #2]")
    return 0


# ---- mode: iowrite -------------------------------------------------------------
def _iowrite_arm(arm_addr: int, arm_cond: str, anchor: int, port: int, maxhits: int) -> str:
    # Arm at arm_addr; start logging at the first `anchor` hit (after armed); then log the
    # value written to I/O `port` for each `out`. The value is in A (out (n),a / out (c),a both
    # source A). Logs PC + A + the VDP addr latch bytes so a VRAM-data divergence is visible.
    return f"""
set ::armed 0
set ::watching 0
set ::wn 0
debug set_bp {arm_addr:#06x} {{}} {{
  if {{ {arm_cond} }} {{ set ::armed 1 }}
}}
debug set_bp {anchor:#06x} {{}} {{
  if {{$::armed && !$::watching}} {{ set ::watching 1 }}
}}
debug set_watchpoint write_io {port:#04x} {{}} {{
  if {{!$::watching}} return
  incr ::wn
  emit [format "IOW n=%d PC=%04X A=%02X t=%.6f" $::wn [reg PC] [expr {{[reg AF] >> 8}}] [machine_info time]]
  if {{$::wn >= {maxhits}}} {{ exit }}
}}
debug set_watchpoint write_io 0x99 {{}} {{
  if {{!$::watching}} return
  emit [format "IOA PC=%04X A=%02X" [reg PC] [expr {{[reg AF] >> 8}}]]
}}
"""


def mode_iowrite(args) -> int:
    arm_cond = args.arm_cond or f"[debug read memory {args.arm_check_addr:#06x}] == {args.arm_check_val:#04x}"
    body = 'emit [format "DONE armed=%d watching=%d wn=%d" $::armed $::watching $::wn]; exit'
    arm = _iowrite_arm(args.at, arm_cond, args.anchor, args.port, args.maxhits)

    def seq_for(machine):
        raw = _runner(machine, args.diska, args.symfile).run_job_raw(
            body, settle=args.settle, timeout=args.timeout, arm=arm,
            keys=args.keys, keys_at=args.keys_at, keys2=args.keys2, keys2_at=args.keys2_at)
        data, addr_evt = [], []
        for l in raw:
            if l.startswith("IOW "):
                d = {}
                for tk in l.split()[1:]:
                    k, _, v = tk.partition("=")
                    d[k] = float(v) if k == "t" else int(v, 16 if k in ("PC", "A") else 10)
                data.append(d)
            elif l.startswith("IOA "):
                d = {tk.split("=")[0]: int(tk.split("=")[1], 16) for tk in l.split()[1:]}
                addr_evt.append(d)
        return data, addr_evt

    machines = {"both": [STOCK_MACHINE, OURS_MACHINE], "ours": [OURS_MACHINE],
                "stock": [STOCK_MACHINE]}[args.machine]
    print(f"=== iowrite: writes to port {args.port:#04x} (+addr latch $99) after anchor "
          f"{args.anchor:#06x} (arm@{args.at:#06x}) ===")
    for m in machines:
        data, addr_evt = seq_for(m)
        who = "OURS " if m == OURS_MACHINE else "STOCK"
        chars = "".join(chr(r["A"]) if 32 <= r["A"] < 127 else "." for r in data)
        print(f"  {who}: {len(data)} data writes | as text: |{chars}|")
        print(f"        data : {' '.join('%02X' % r['A'] for r in data)}")
        # reconstruct address-latch pairs (low then high|0x40) -> VRAM base address
        pairs = []
        i = 0
        while i + 1 < len(addr_evt):
            lo, hi = addr_evt[i]["A"], addr_evt[i + 1]["A"]
            pairs.append(((hi & 0x3F) << 8) | lo)
            i += 2
        print(f"        addr$99 ({len(addr_evt)} writes) bases: "
              f"{' '.join('%04X' % a for a in pairs[:24])}")
        # distinct PCs that issued data writes (the writer instruction)
        wpcs = sorted({r["PC"] for r in data})
        print(f"        data-writer PCs: {' '.join('%04X' % p for p in wpcs[:12])}")
    return 0


# ---- mode: ioport --------------------------------------------------------------
# Black-box I/O-port tracer: watch read_io AND write_io on a set of ports, gated to
# "after the armed program is loaded". Built for list-device (LSTOUT / AUXIN /
# AUXOUT) characterisation — a status-poll is a tight READ loop on a status port, so
# counting reads/PCs shows WHICH port a hung call is spinning on; data output is a
# WRITE stream (value in A). Records PC + port + direction + value(writes) + time
# only (allowed black-box side-effects; no instruction decode).
def _ioport_arm(arm_addr: int, arm_cond: str, anchor: int, ports: list[int],
                maxhits: int) -> str:
    read_wps = "\n".join(
        f"""debug set_watchpoint read_io {p:#04x} {{}} {{
  if {{!$::watching}} return
  incr ::rn
  emit [format "IOR port=%02X PC=%04X rn=%d t=%.6f" {p} [reg PC] $::rn [machine_info time]]
  if {{$::rn >= {maxhits}}} {{ emit "RCAP"; exit }}
}}""" for p in ports)
    write_wps = "\n".join(
        f"""debug set_watchpoint write_io {p:#04x} {{}} {{
  if {{!$::watching}} return
  incr ::wn
  emit [format "IOW port=%02X PC=%04X A=%02X wn=%d t=%.6f" {p} [reg PC] [expr {{[reg AF] >> 8}}] $::wn [machine_info time]]
}}""" for p in ports)
    return f"""
set ::armed 0
set ::watching 0
set ::rn 0
set ::wn 0
debug set_bp {arm_addr:#06x} {{}} {{
  if {{ {arm_cond} }} {{ set ::armed 1 }}
}}
debug set_bp {anchor:#06x} {{}} {{
  if {{$::armed && !$::watching}} {{ set ::watching 1 }}
}}
{read_wps}
{write_wps}
"""


def mode_ioport(args) -> int:
    ports = [int(p, 0) for p in args.ports.split(",")]
    arm_cond = args.arm_cond or f"[debug read memory {args.arm_check_addr:#06x}] == {args.arm_check_val:#04x}"
    body = 'emit [format "DONE armed=%d watching=%d rn=%d wn=%d" $::armed $::watching $::rn $::wn]; exit'
    arm = _plug_prefix(args) + _ioport_arm(args.at, arm_cond, args.anchor, ports, args.maxhits)

    def trace_for(machine):
        raw = _runner(machine, args.diska, args.symfile).run_job_raw(
            body, settle=args.settle, timeout=args.timeout, arm=arm,
            keys=args.keys, keys_at=args.keys_at, keys2=args.keys2, keys2_at=args.keys2_at)
        reads, writes, done = [], [], None
        for l in raw:
            if l.startswith("IOR "):
                d = {tk.split("=")[0]: tk.split("=")[1] for tk in l.split()[1:]}
                reads.append(d)
            elif l.startswith("IOW "):
                d = {tk.split("=")[0]: tk.split("=")[1] for tk in l.split()[1:]}
                writes.append(d)
            elif l.startswith("DONE"):
                done = l
        return reads, writes, done, raw

    machines = {"both": [STOCK_MACHINE, OURS_MACHINE], "ours": [OURS_MACHINE],
                "stock": [STOCK_MACHINE]}[args.machine]
    print(f"=== ioport: read_io/write_io on ports {[hex(p) for p in ports]} after anchor "
          f"{args.anchor:#06x} (arm@{args.at:#06x}); plug-printer={bool(args.plug_printer)} ===")
    for m in machines:
        reads, writes, done, raw = trace_for(m)
        who = "OURS " if m == OURS_MACHINE else "STOCK"
        capped = any(l == "RCAP" for l in raw)
        # per-port read counts + distinct reader PCs
        rports: dict[str, int] = {}
        rpcs: dict[str, set] = {}
        for r in reads:
            rports[r["port"]] = rports.get(r["port"], 0) + 1
            rpcs.setdefault(r["port"], set()).add(r["PC"])
        print(f"  {who}: {len(reads)} reads{' (CAPPED — tight poll)' if capped else ''}, "
              f"{len(writes)} writes | {done}")
        for pt in sorted(rports):
            print(f"        READ  port {pt}: {rports[pt]}x  reader-PCs={sorted(rpcs[pt])[:8]}")
        if writes:
            wstream = " ".join(w["A"] for w in writes)
            wchars = "".join(chr(int(w["A"], 16)) if 32 <= int(w["A"], 16) < 127 else "." for w in writes)
            wpcs = sorted({w["PC"] for w in writes})
            for pt in sorted({w["port"] for w in writes}):
                cnt = sum(1 for w in writes if w["port"] == pt)
                print(f"        WRITE port {pt}: {cnt}x  writer-PCs={wpcs[:8]}")
            print(f"        write values: {wstream}")
            print(f"        write as text: |{wchars}|")
    return 0


# ---- mode: readwatch -----------------------------------------------------------
# Causality probe (§8.65 guard): does the code READ a specific work-area cell on its
# failing path? Sets a read_mem watchpoint per byte of a DATA range (never a code
# region — reading stock's resident-routine bytes = reference disasm ✗), gated to
# "during func-9" (C==9 at $0005 until the next $0005). Records reader PC + address +
# value only (the allowed black-box kind: PC/pointer/data, no instruction decode).
def _readwatch_arm(arm_addr: int, arm_cond: str, addrs: list[int],
                   gate_func9: bool, maxhits: int, in_func: int = 9) -> str:
    addr_list = " ".join(f"{a:#06x}" for a in addrs)
    gate = "if {!$::in9} return\n" if gate_func9 else ""
    return f"""
set ::armed 0
set ::in9 0
set ::callno 0
set ::rn 0
debug set_bp {arm_addr:#06x} {{}} {{
  if {{ {arm_cond} }} {{ set ::armed 1 }}
}}
debug set_bp 0x0005 {{}} {{
  if {{!$::armed}} return
  incr ::callno
  if {{ ([reg BC]&0xFF) == {in_func} }} {{ set ::in9 1 }} else {{ set ::in9 0 }}
}}
foreach a {{ {addr_list} }} {{
  debug set_watchpoint read_mem $a {{}} [format {{
    if {{!$::armed}} return
    {gate}    incr ::rn
    emit [format "RD A=%%04X PC=%%04X V=%%02X in9=%%d call=%%d t=%%.6f" \\
      %d [reg PC] [debug read memory %d] $::in9 $::callno [machine_info time]]
    if {{$::rn >= {maxhits}}} {{ exit }}
  }} $a $a]
}}
"""


def mode_readwatch(args) -> int:
    base, _, length = args.range.partition(":")
    base, length = int(base, 0), int(length, 0)
    if length > 64:
        sys.exit("readwatch: range capped at 64 bytes (per-byte watchpoints); narrow it")
    addrs = [base + i for i in range(length)]
    arm_cond = args.arm_cond or f"[debug read memory {args.arm_check_addr:#06x}] == {args.arm_check_val:#04x}"
    body = 'emit [format "DONE armed=%d rn=%d" $::armed $::rn]; exit'
    arm = _readwatch_arm(args.at, arm_cond, addrs, args.gate_func9, args.maxhits,
                         in_func=args.in_func)

    def reads_for(machine):
        raw = _runner(machine, args.diska, args.symfile).run_job_raw(
            body, settle=args.settle, timeout=args.timeout, arm=arm,
            keys=args.keys, keys_at=args.keys_at, keys2=args.keys2, keys2_at=args.keys2_at)
        out = []
        for l in raw:
            if not l.startswith("RD "):
                continue
            d = {}
            for tk in l.split()[1:]:
                k, _, v = tk.partition("=")
                d[k] = float(v) if k == "t" else int(v, 16 if k in ("A", "PC", "V") else 10)
            out.append(d)
        return out

    machines = {"both": [STOCK_MACHINE, OURS_MACHINE], "ours": [OURS_MACHINE],
                "stock": [STOCK_MACHINE]}[args.machine]
    gate = f" (gated: during func-{args.in_func:#x} only)" if args.gate_func9 else ""
    print(f"=== readwatch: reads of {base:#06x}:{length:#x} after arm@{args.at:#06x}{gate} ===")
    for m in machines:
        reads = reads_for(m)
        who = "OURS " if m == OURS_MACHINE else "STOCK"
        # per-cell: which addresses were read, by which reader PCs, sample value
        by_addr: dict[int, dict] = {}
        for r in reads:
            e = by_addr.setdefault(r["A"], {"count": 0, "pcs": set(), "V": r["V"]})
            e["count"] += 1
            e["pcs"].add(r["PC"])
        print(f"  {who}: {len(reads)} gated reads across {len(by_addr)} cell(s)")
        for a in sorted(by_addr):
            e = by_addr[a]
            pcs = " ".join("%04X" % p for p in sorted(e["pcs"])[:8])
            print(f"    {a:04X}: reads={e['count']:<4} V={e['V']:02X}  readerPCs={pcs}")
    return 0


# ---- mode: writewatch ----------------------------------------------------------
# Causality probe, write-side mirror of readwatch (M21 §5 item 1): classify WHO
# writes a DATA cell — kernel RAM region (>= $C000, the relocated MSX-DOS-1 kernel)
# vs page-1 disk-ROM region ($4000-$7FFF, either stock's or ours) — by the writer's
# PC, not by decoding any instruction. Same allowed black-box class as readwatch:
# PC/address/value only. Use to pin exactly which FCB fields (e.g. $D403+n) the
# KERNEL fills itself vs which are left for the page-1 FOPEN-fill entry ($4462).
def _writewatch_arm(arm_addr: int, arm_cond: str, addrs: list[int],
                    gate_func9: bool, maxhits: int, in_func: int = 9) -> str:
    addr_list = " ".join(f"{a:#06x}" for a in addrs)
    gate = "if {!$::in9} return\n" if gate_func9 else ""
    return f"""
set ::armed 0
set ::in9 0
set ::callno 0
set ::wn 0
debug set_bp {arm_addr:#06x} {{}} {{
  if {{ {arm_cond} }} {{ set ::armed 1 }}
}}
debug set_bp 0x0005 {{}} {{
  if {{!$::armed}} return
  incr ::callno
  if {{ ([reg BC]&0xFF) == {in_func} }} {{ set ::in9 1 }} else {{ set ::in9 0 }}
}}
foreach a {{ {addr_list} }} {{
  debug set_watchpoint write_mem $a {{}} [format {{
    if {{!$::armed}} return
    {gate}    incr ::wn
    emit [format "WR A=%%04X PC=%%04X V=%%02X in9=%%d call=%%d BC=%%04X DE=%%04X HL=%%04X t=%%.6f" \\
      %d [reg PC] [debug read memory %d] $::in9 $::callno [reg BC] [reg DE] [reg HL] [machine_info time]]
    if {{$::wn >= {maxhits}}} {{ exit }}
  }} $a $a]
}}
"""


def _writer_region(pc: int) -> str:
    if 0x4000 <= pc <= 0x7FFF:
        return "PAGE1"
    if pc >= 0xC000:
        return "KERNEL"
    if pc <= 0x3FFF:
        return "MAINROM/BIOS"
    return "OTHER"


def mode_writewatch(args) -> int:
    base, _, length = args.range.partition(":")
    base, length = int(base, 0), int(length, 0)
    if length > 64:
        sys.exit("writewatch: range capped at 64 bytes (per-byte watchpoints); narrow it")
    addrs = [base + i for i in range(length)]
    arm_cond = args.arm_cond or f"[debug read memory {args.arm_check_addr:#06x}] == {args.arm_check_val:#04x}"
    body = 'emit [format "DONE armed=%d wn=%d" $::armed $::wn]; exit'
    arm = _writewatch_arm(args.at, arm_cond, addrs, args.gate_func9, args.maxhits,
                          in_func=args.in_func)

    def writes_for(machine):
        raw = _runner(machine, args.diska, args.symfile).run_job_raw(
            body, settle=args.settle, timeout=args.timeout, arm=arm,
            keys=args.keys, keys_at=args.keys_at, keys2=args.keys2, keys2_at=args.keys2_at)
        out = []
        for l in raw:
            if not l.startswith("WR "):
                continue
            d = {}
            for tk in l.split()[1:]:
                k, _, v = tk.partition("=")
                d[k] = float(v) if k == "t" else int(v, 16 if k in ("A", "PC", "V", "BC", "DE", "HL") else 10)
            out.append(d)
        return out

    machines = {"both": [STOCK_MACHINE, OURS_MACHINE], "ours": [OURS_MACHINE],
                "stock": [STOCK_MACHINE]}[args.machine]
    gate = f" (gated: during func-{args.in_func:#x} only)" if args.gate_func9 else ""
    print(f"=== writewatch: writes to {base:#06x}:{length:#x} after arm@{args.at:#06x}{gate} ===")
    for m in machines:
        writes = writes_for(m)
        who = "OURS " if m == OURS_MACHINE else "STOCK"
        print(f"  {who}: {len(writes)} gated writes (in call order)")
        for w in writes:
            region = _writer_region(w["PC"])
            print(f"    t={w['t']:.4f}  {w['A']:04X}:={w['V']:02X}  "
                  f"writerPC={w['PC']:04X} ({region})  BC={w.get('BC',0):04X} "
                  f"DE={w.get('DE',0):04X} HL={w.get('HL',0):04X}  call#{w['call']}")
        # per-cell summary: which region(s) wrote it, final value
        by_addr: dict[int, dict] = {}
        for w in writes:
            e = by_addr.setdefault(w["A"], {"count": 0, "regions": set(), "last": None})
            e["count"] += 1
            e["regions"].add(_writer_region(w["PC"]))
            e["last"] = w["V"]
        print(f"  --- per-cell summary ({len(by_addr)} cell(s) written) ---")
        for a in sorted(by_addr):
            e = by_addr[a]
            print(f"    {a:04X}: writes={e['count']:<3} final={e['last']:02X}  "
                  f"by={'+'.join(sorted(e['regions']))}")
    return 0


# ---- mode: callwatch -----------------------------------------------------------
# "Which of OUR OWN page-1 disk-ROM routines does the func-9 output loop invoke?"
# The $F368/$F36B pair maps our disk ROM into page 1 so the kernel can CALL a
# resident routine that physically lives at $4000-$7FFF (M5.6 §2 / workarea-map §2).
# On stock that routine is stock's; on ours it is OUR code — so watching WHICH of our
# page-1 addresses executes (and how often), gated to during-func-9, is fully
# clean-room-safe (our own code, execution/entry-PC counts — the allowed black-box
# kind). It decodes NOTHING on the stock side and no relocated-kernel bytes.
#
# Mechanism: a single read_mem RANGE watchpoint over $4000:0x4000 fires on the opcode
# FETCH (toolbox note: read_mem watchpoints fire on fetch). We record the FIRST fetch
# of each contiguous run (an entry point) — i.e. a fetch whose PC is not sequential
# after the previous page-1 fetch — as a called/entered routine, with its hit count.
def _callwatch_arm(arm_addr: int, arm_cond: str, lo: int, hi: int,
                   gate_func9: bool, maxhits: int, in_func: int = 9,
                   per_call: bool = False) -> str:
    gate = "if {!$::in9} return\n  " if gate_func9 else ""
    # --per-call: only a call's FIRST entry is emitted (and counted against maxhits) --
    # one BDOS call's sector I/O alone enters hundreds of times
    once = "if {$::callno == $::lastcall} return\n  set ::lastcall $::callno\n  " if per_call else ""
    return f"""
set ::armed 0
set ::in9 0
set ::callno 0
set ::rn 0
set ::fn -1
set ::lastcall -1
set ::prevpc -99
debug set_bp {arm_addr:#06x} {{}} {{
  if {{ {arm_cond} }} {{ set ::armed 1 }}
}}
debug set_bp 0x0005 {{}} {{
  if {{!$::armed}} return
  incr ::callno
  set ::fn [expr {{[reg BC]&0xFF}}]
  if {{ ([reg BC]&0xFF) == {in_func} }} {{ set ::in9 1 }} else {{ set ::in9 0 }}
}}
debug set_watchpoint read_mem {{{lo:#06x} {hi:#06x}}} {{}} {{
  if {{!$::armed}} return
  {gate}set pc [reg PC]
  set entry [expr {{$pc != ($::prevpc + 1) && $pc != $::prevpc}}]
  set ::prevpc $pc
  if {{!$entry}} return
  {once}incr ::rn
  emit [format "ENTRY PC=%04X in9=%d call=%d fn=%d t=%.6f" $pc $::in9 $::callno $::fn [machine_info time]]
  if {{$::rn >= {maxhits}}} {{ exit }}
}}
"""


def mode_callwatch(args) -> int:
    lo, _, hi = args.range.partition(":")
    lo = int(lo, 0)
    hi = int(hi, 0) if hi else 0x7FFF
    arm_cond = args.arm_cond or f"[debug read memory {args.arm_check_addr:#06x}] == {args.arm_check_val:#04x}"
    body = 'emit [format "DONE armed=%d rn=%d" $::armed $::rn]; exit'
    arm = _callwatch_arm(args.at, arm_cond, lo, hi, args.gate_func9, args.maxhits,
                         in_func=args.in_func, per_call=getattr(args, "per_call", False))

    def entries_for(machine):
        raw = _runner(machine, args.diska, args.symfile).run_job_raw(
            body, settle=args.settle, timeout=args.timeout, arm=arm,
            keys=args.keys, keys_at=args.keys_at, keys2=args.keys2, keys2_at=args.keys2_at)
        out = []
        for l in raw:
            if not l.startswith("ENTRY "):
                continue
            d = {}
            for tk in l.split()[1:]:
                k, _, v = tk.partition("=")
                d[k] = float(v) if k == "t" else int(v, 16 if k == "PC" else 10)
            out.append(d)
        return out

    machines = {"both": [STOCK_MACHINE, OURS_MACHINE], "ours": [OURS_MACHINE],
                "stock": [STOCK_MACHINE]}[args.machine]
    gate = f" (gated: during func-{args.in_func:#x} only)" if args.gate_func9 else ""
    print(f"=== callwatch: page-1 entry-PCs in {lo:#06x}..{hi:#06x} after arm@{args.at:#06x}{gate} ===")
    for m in machines:
        ent = entries_for(m)
        who = "OURS " if m == OURS_MACHINE else "STOCK"
        by_pc: dict[int, int] = {}
        for e in ent:
            by_pc[e["PC"]] = by_pc.get(e["PC"], 0) + 1
        print(f"  {who}: {len(ent)} entries across {len(by_pc)} distinct PC(s)")
        if getattr(args, "per_call", False):
            # D-ENTRYTIERS step 3 (2026-11-08): the FIRST page-1 PC each BDOS call
            # entered -- the kernel's own entry into this ROM for that function, in
            # call order. A canonical entry never planted shows as a PC that is not a
            # label of ours (D-WRZER $47D1, D-AUXOUT $5474, D-AUXIN $546E).
            seen = set()
            for ev in ent:
                c = ev.get("call", 0)
                if c == 0 or c in seen:
                    continue
                seen.add(c)
                print(f"    FIRST call={c} fn=${ev.get('fn', 0) & 0xFF:02X} PC={ev['PC']:04X}")
            continue
        for pc in sorted(by_pc):
            print(f"    {pc:04X}: entered {by_pc[pc]}x")
    return 0


# ---- mode: screen --------------------------------------------------------------
def _screen_body() -> str:
    # Read SCRMOD ($FCAF) + LINLEN ($F3B0), then the VDP name table. SCREEN 0 (text 40)
    # name table = VRAM $0000, 40x24; SCREEN 1 = $1800, 32x24. Renders printable ASCII,
    # '.' for control/non-printable. Direct observation of the console — what's on screen.
    return r"""
set scrmod [debug read memory 0xFCAF]
set linlen [debug read memory 0xF3B0]
set r2 [debug read "VDP regs" 2]
set base [expr {($r2 & 0x7F) << 10}]
emit [format "MODE scrmod=%02X linlen=%02X r2=%02X namebase=%04X" $scrmod $linlen $r2 $base]
set cols [expr {$scrmod == 1 ? 32 : 40}]
# The cursor's work-area cells: CSRSW (display switch), CSRY / CSRX (1-based, logical: the
# screen's left margin is not counted), CURSAV (the character under a drawn cursor).
emit [format "CUR csrsw=%02X csry=%02X csrx=%02X cursav=%02X" [debug read memory 0xFCA9] \
  [debug read memory 0xF3DC] [debug read memory 0xF3DD] [debug read memory 0xFBCC]]
for {set row 0} {$row < 24} {incr row} {
  set s ""
  for {set c 0} {$c < $cols} {incr c} {
    set b [debug read "VRAM" [expr {$base + $row*$cols + $c}]]
    if {$b >= 32 && $b < 127} { set s "$s[format %c $b]" } else { set s "$s." }
  }
  emit [format "ROW%02d |%s|" $row $s]
}
# Raw hex of the first 3 name-table rows (reveals char-code transforms vs ASCII).
for {set row 0} {$row < 3} {incr row} {
  set h ""
  for {set c 0} {$c < $cols} {incr c} {
    set h "$h[format %02X [debug read {VRAM} [expr {$base + $row*$cols + $c}]]]"
  }
  emit [format "HEX%02d %s" $row $h]
}
# Locate the banner anywhere in VRAM 0..0x3FFF: scan for "MSX" (4D 53 58).
for {set a 0} {$a < 0x4000} {incr a} {
  if {[debug read "VRAM" $a] == 0x4D &&
      [debug read "VRAM" [expr {$a+1}]] == 0x53 &&
      [debug read "VRAM" [expr {$a+2}]] == 0x58} {
    emit [format "FOUND-MSX at VRAM %04X" $a]
  }
}
exit
"""


def mode_screen(args) -> int:
    machines = [STOCK_MACHINE, OURS_MACHINE]
    if args.machine == "ours":
        machines = [OURS_MACHINE]
    elif args.machine == "stock":
        machines = [STOCK_MACHINE]
    for m in machines:
        raw = _runner(m, args.diska, args.symfile).run_job_raw(
            _screen_body(), settle=args.settle, timeout=args.timeout,
            keys=args.keys, keys_at=args.keys_at, keys2=args.keys2, keys2_at=args.keys2_at)
        who = "OURS " if m == OURS_MACHINE else "STOCK"
        mode = next((l for l in raw if l.startswith("MODE")), "MODE ?")
        print(f"=== screen: {who} ({m})  [{mode}]  settle={args.settle}s ===")
        rows = [l for l in raw if l.startswith("ROW")]
        cur = next((l for l in raw if l.startswith("CUR")), None)
        if cur:
            print("  " + cur)
        if not rows:
            print("  (no screen rows captured — boot may not have settled)")
        for l in rows:
            print("  " + l)
        extra = [l for l in raw if l.startswith(("CUR", "HEX", "FOUND"))]
        for l in extra:
            print("  " + l)
        print()
    return 0


# ---- cli -----------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)

    def common(p):
        p.add_argument("--diska", help="DOS disk (copied to tmp unless --no-copy)")
        p.add_argument("--no-copy", action="store_true", help="use --diska in place (risks mutation)")
        p.add_argument("--no-slot-guard", action="store_true", dest="no_slot_guard",
                       help="capture: do NOT add the default '![pc_in_slot 0]' guard to an anchor / arm check below $4000")
        p.add_argument("--keep-disks", default="", dest="keep_disks",
                       help="a directory: keep each machine's copy of --diska as <dir>/<machine>.dsk after the run "
                            "(D-DISKCONTRACT gap 8: what a run WROTE to the image, compared afterwards)")
        p.add_argument("--symfile", default="build/disk.omsx.sym")
        p.add_argument("--settle", type=float, default=35.0)
        p.add_argument("--timeout", type=float, default=220.0)
        p.add_argument("--keys", default="",
                       help=r"keystrokes to inject via the emulated keyboard (openMSX `type`; "
                            r"use \r for Enter) — the black-box way to drive console input")
        p.add_argument("--keys-at", type=float, default=0.0, dest="keys_at",
                       help="emulated time (s) at which to inject --keys (default 0; "
                            "set < --settle so keys land before the snapshot)")
        p.add_argument("--keys2", default="",
                       help="optional SECOND keystroke burst, independently timed via "
                            "--keys2-at (default off, byte-unchanged when omitted) — for "
                            "staging console input after a program's own disk activity "
                            "is done, since ours drops type-ahead typed during disk I/O "
                            "(tier2-bdos-remaining-spec.md §3)")
        p.add_argument("--keys2-at", type=float, default=0.0, dest="keys2_at",
                       help="emulated time (s) at which to inject --keys2")
        p.add_argument("--swap-image", default="", dest="swap_image",
                       help="a disk image to put in drive A at --swap-at (capture only; "
                            "D-DISKCONTRACT gap 7: a disk SWAP, default off; `eject` empties the drive instead -- gap 2)")
        p.add_argument("--swap-at", type=float, default=0.0, dest="swap_at",
                       help="emulated time (s) of the --swap-image swap")
        p.add_argument("--plug-printer", action="store_true", dest="plug_printer",
                       help="plug openMSX `simpl` printer into printerport at init (+ log to "
                            "--printer-log) — for LSTOUT/AUX list-device characterisation; the "
                            "list device then presents READY so a stock poll can complete")
        p.add_argument("--printer-log", default=probe_tmp.tmp("printer.log"), dest="printer_log",
                       help="printerlogfilename target when --plug-printer is set (default: a file of this process's own, "
                            "so that two runs at once do not empty each other's log)")
        p.add_argument("--printer-device", default="simpl", dest="printer_device",
                       help="openMSX printerport pluggable when --plug-printer is set "
                            "(e.g. simpl, logger, msx-printer, epson-printer)")

    c = sub.add_parser("callseq", help="diff a call sequence; report first divergence")
    common(c)
    c.add_argument("--at", type=lambda x: int(x, 0), default=0x0100, help="arm address")
    c.add_argument("--arm-check-addr", type=lambda x: int(x, 0), default=0x0102)
    c.add_argument("--arm-check-val", type=lambda x: int(x, 0), default=0x05,
                   help="arm when [arm-check-addr]==this (default: COMMAND.COM @ $0100)")
    c.add_argument("--arm-cond", default=None, help="raw Tcl arm predicate (overrides --arm-check-*)")
    c.add_argument("--log", type=lambda x: int(x, 0), default=0x0005, help="address to log calls to")
    c.add_argument("--maxhits", type=int, default=40)
    c.add_argument("--poke", action="append", metavar="ADDR:VAL",
                   help="inject mem write into OURS at --poke-at (falsify-first); repeatable")
    c.add_argument("--poke-reg", action="append", metavar="REG:VAL",
                   help="override a register in OURS at --poke-at (e.g. BC:0x0101); repeatable")
    c.add_argument("--poke-at", type=lambda x: int(x, 0), default=0x0100,
                   help="address at which to apply pokes (default $0100)")
    c.add_argument("--poke-nth", type=int, default=1, help="apply at this hit of --poke-at (after armed)")

    p = sub.add_parser("capture", help="diff regs+mem at the Nth occurrence of an address")
    common(p)
    p.add_argument("--at", type=lambda x: int(x, 0), required=True, help="anchor address")
    p.add_argument("--nth", type=int, default=1, help="stop at this occurrence")
    p.add_argument("--at-cond", default=None,
                   help="Tcl condition on the anchor breakpoint (e.g. '![pc_in_slot 0]': "
                        "count only hits outside the main ROM's slot)")
    p.add_argument("--mem", default=None, help="memory range BASE:LEN (e.g. 0xF100:0x300)")
    p.add_argument("--machine", choices=("both", "ours", "stock"), default="both",
                   help="both (default, diff+alignment guard) or one side (one-sided black-box "
                        "regs/mem dump — for contract pinning when the other side diverges first)")
    p.add_argument("--expect", choices=("same", "diff"), help="assert reg-diff outcome (PASS/FAIL)")
    p.add_argument("--arm-addr", type=lambda x: int(x, 0), default=0x0100,
                   help="address to test the arm condition at (default $0100, program load)")
    p.add_argument("--arm-check-addr", type=lambda x: int(x, 0), default=0x0102,
                   help="byte address to fingerprint the resident program (default $0102)")
    p.add_argument("--arm-check-val", type=lambda x: int(x, 0), default=None,
                   help="arm the --at counter only once [--arm-check-addr]==this; OPT-IN "
                        "(unset = no arm, the original unconditional --at/--nth behaviour). "
                        "Use when --at can collide with an unrelated busy loop before the "
                        "program you care about is even loaded (e.g. a self-loop address)")
    p.add_argument("--arm-cond", default=None, help="raw Tcl arm predicate (overrides --arm-check-*)")

    t = sub.add_parser("trace", help="forward instruction trace from an anchor; report first PC fork")
    common(t)
    t.add_argument("--at", type=lambda x: int(x, 0), default=0x0100, help="arm address")
    t.add_argument("--arm-check-addr", type=lambda x: int(x, 0), default=0x0102)
    t.add_argument("--arm-check-val", type=lambda x: int(x, 0), default=0x05)
    t.add_argument("--arm-cond", default=None, help="raw Tcl arm predicate (overrides --arm-check-*)")
    t.add_argument("--anchor", type=lambda x: int(x, 0), required=True,
                   help="start tracing at the Nth occurrence of this addr after arm")
    t.add_argument("--nth", type=int, default=1)
    t.add_argument("--steps", type=int, default=120, help="instructions to trace")
    t.add_argument("--poke", action="append", metavar="ADDR:VAL",
                   help="inject mem write into OURS at the anchor (falsify-first); repeatable")
    t.add_argument("--resync", action="store_true",
                   help="re-convergence walk: skip benign relocation detours, find the next REAL fork")
    t.add_argument("--regdump", default=None, metavar="REG",
                   help="aligned-PC register-divergence walk: with PCs identical (same code), "
                        "report the first step where REG (e.g. A, AF, BC) differs ours-vs-stock, "
                        "plus a full ours-side dump of REG per step. Finds DATA divergence the "
                        "fork logic is blind to.")
    t.add_argument("--window", type=int, default=80,
                   help="resync re-convergence search window (instrs); raise to bridge long inter-slot detours")

    s = sub.add_parser("screen", help="render the VDP text screen (VRAM name table) as text")
    common(s)
    s.add_argument("--machine", choices=("both", "ours", "stock"), default="both",
                   help="which machine(s) to dump (default both)")

    w = sub.add_parser("iowrite", help="log the byte stream written to an I/O port (e.g. VDP data $98)")
    common(w)
    w.add_argument("--at", type=lambda x: int(x, 0), default=0x0100, help="arm address")
    w.add_argument("--arm-check-addr", type=lambda x: int(x, 0), default=0x0102)
    w.add_argument("--arm-check-val", type=lambda x: int(x, 0), default=0x05)
    w.add_argument("--arm-cond", default=None, help="raw Tcl arm predicate")
    w.add_argument("--anchor", type=lambda x: int(x, 0), default=0x5454,
                   help="start logging at the first hit of this addr after arm (default $5454 CONOUT)")
    w.add_argument("--port", type=lambda x: int(x, 0), default=0x98, help="I/O port to watch (default $98 VDP data)")
    w.add_argument("--maxhits", type=int, default=80)
    w.add_argument("--machine", choices=("both", "ours", "stock"), default="both")

    ip = sub.add_parser("ioport", help="trace read_io+write_io on ports (list-device / LSTOUT/AUX poll)")
    common(ip)
    ip.add_argument("--at", type=lambda x: int(x, 0), default=0x0100, help="arm address")
    ip.add_argument("--arm-check-addr", type=lambda x: int(x, 0), default=0x0102)
    ip.add_argument("--arm-check-val", type=lambda x: int(x, 0), default=0x05)
    ip.add_argument("--arm-cond", default=None, help="raw Tcl arm predicate")
    ip.add_argument("--anchor", type=lambda x: int(x, 0), default=0x0100,
                    help="start watching at the first hit of this addr after arm (default $0100 program load)")
    ip.add_argument("--ports", default="0x90,0x91",
                    help="comma list of I/O ports to watch (default 0x90,0x91 = MSX printer status/strobe,data)")
    ip.add_argument("--maxhits", type=int, default=300, help="cap on total reads (a tight poll caps here)")
    ip.add_argument("--machine", choices=("both", "ours", "stock"), default="both")

    r = sub.add_parser("readwatch", help="watch DATA-cell reads gated to during-func-9 (causality probe)")
    common(r)
    r.add_argument("--at", type=lambda x: int(x, 0), default=0x0100, help="arm address")
    r.add_argument("--arm-check-addr", type=lambda x: int(x, 0), default=0x0102)
    r.add_argument("--arm-check-val", type=lambda x: int(x, 0), default=0x05)
    r.add_argument("--arm-cond", default=None, help="raw Tcl arm predicate")
    r.add_argument("--range", required=True, help="DATA range BASE:LEN (<=64 B; NEVER a code region)")
    r.add_argument("--in-func", type=lambda x: int(x, 0), default=9, dest="in_func",
                   help="BDOS function code (C) to gate on while in flight (default 9=STROUT; "
                        "e.g. 0x0E=SELDSK for M17)")
    r.add_argument("--gate-func9", action="store_true", default=True,
                   help="only record reads while the --in-func BDOS call is in flight (default on)")
    r.add_argument("--no-gate", dest="gate_func9", action="store_false",
                   help="record all reads regardless of func-9 gating")
    r.add_argument("--maxhits", type=int, default=400)
    r.add_argument("--machine", choices=("both", "ours", "stock"), default="both")

    ww = sub.add_parser("writewatch",
                        help="watch DATA-cell WRITES gated to during-func-N; classify writer PC "
                             "region (PAGE1 disk-ROM vs KERNEL RAM vs MAINROM/BIOS) — write-side "
                             "mirror of readwatch, for kernel-vs-page-1 division-of-labor questions")
    common(ww)
    ww.add_argument("--at", type=lambda x: int(x, 0), default=0x0100, help="arm address")
    ww.add_argument("--arm-check-addr", type=lambda x: int(x, 0), default=0x0102)
    ww.add_argument("--arm-check-val", type=lambda x: int(x, 0), default=0x05)
    ww.add_argument("--arm-cond", default=None, help="raw Tcl arm predicate")
    ww.add_argument("--range", required=True, help="DATA range BASE:LEN (<=64 B; NEVER a code region)")
    ww.add_argument("--in-func", type=lambda x: int(x, 0), default=9, dest="in_func",
                    help="BDOS function code (C) to gate on while in flight (default 9=STROUT; "
                         "e.g. 0x0F=FOPEN for M21)")
    ww.add_argument("--gate-func9", action="store_true", default=True,
                    help="only record writes while the --in-func BDOS call is in flight (default on)")
    ww.add_argument("--no-gate", dest="gate_func9", action="store_false",
                    help="record all writes regardless of func gating")
    ww.add_argument("--maxhits", type=int, default=400)
    ww.add_argument("--machine", choices=("both", "ours", "stock"), default="both")

    c = sub.add_parser("callwatch",
                       help="enumerate OUR page-1 routines the func-9 loop invokes (clean-room: our code)")
    common(c)
    c.add_argument("--at", type=lambda x: int(x, 0), default=0x0100, help="arm address")
    c.add_argument("--arm-check-addr", type=lambda x: int(x, 0), default=0x0102)
    c.add_argument("--arm-check-val", type=lambda x: int(x, 0), default=0x05)
    c.add_argument("--arm-cond", default=None, help="raw Tcl arm predicate")
    c.add_argument("--range", default="0x4000:0x7FFF",
                   help="page-1 code range LO:HI (default our whole disk-ROM page 1)")
    c.add_argument("--in-func", type=lambda x: int(x, 0), default=9, dest="in_func",
                   help="BDOS function code (C) to gate on while in flight (default 9=STROUT; "
                        "e.g. 0x0E=SELDSK for M17)")
    c.add_argument("--gate-func9", action="store_true", default=True)
    c.add_argument("--no-gate", dest="gate_func9", action="store_false")
    c.add_argument("--maxhits", type=int, default=400)
    c.add_argument("--machine", choices=("both", "ours", "stock"), default="ours",
                   help="default OURS: enumerating stock's page-1 routine set is not needed and near the disasm line")
    c.add_argument("--per-call", action="store_true",
                   help="print the FIRST page-1 PC each BDOS call entered, with its function "
                        "(D-ENTRYTIERS step 3: an unplanted canonical entry lands mid-routine)")

    args = ap.parse_args()

    global _COPY_DISK
    if getattr(args, "diska", None):
        if not os.path.exists(args.diska):
            sys.exit(f"DOS disk not found: {args.diska}")
        # _runner() now copies PER machine (see _COPY_DISK) so ours/stock never
        # share a mutable image; --no-copy keeps the caller's disk (one-sided runs).
        _COPY_DISK = not args.no_copy
    try:
        return {"callseq": mode_callseq, "capture": mode_capture, "trace": mode_trace,
                "screen": mode_screen, "iowrite": mode_iowrite, "ioport": mode_ioport,
                "readwatch": mode_readwatch, "writewatch": mode_writewatch,
                "callwatch": mode_callwatch}[args.mode](args)
    finally:
        for d in _TMP_DISKS:
            if os.path.exists(d):
                if getattr(args, "keep_disks", "") and d in _DISK_OWNER:
                    os.makedirs(args.keep_disks, exist_ok=True)
                    shutil.copy2(d, os.path.join(args.keep_disks, _DISK_OWNER[d] + ".dsk"))
                os.unlink(d)


if __name__ == "__main__":
    raise SystemExit(main())
