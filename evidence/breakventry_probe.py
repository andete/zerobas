#!/usr/bin/env python3
# Copyright (c) 2026 the zerobas authors. SPDX-License-Identifier: BSD-2-Clause
# Clean-room: black box. Breakpoints at the addresses the published BREAKV ($F325) chain holds, read at run time,
# report registers, the stack words, the slot registers and the interrupt flag only; no code there is read.
# command: python3 -u evidence/breakventry_probe.py > evidence/AE_breakventry.out
"""D-CTLCBREAKV: the state the MSX-DOS break handler is entered in, on Ctrl-C at PAUSE in a batch.

The dosctl session (the reference DOS disk) makes P.BAT with the line PAUSE, runs it, and types Ctrl-C at the wait.
Once MSX-DOS is up, a timer reads V = word(F325h) and H = word(V) and sets breakpoints at V and at H. Each hit
reports PC, SP, eight stack words, AF BC DE HL IX IY, port A8h, the subslot register (FFFFh, inverted), and IFF.
Ours runs the same session for comparison (it does the warm boot, so it should report no hit at all).

    python3 -u evidence/breakventry_probe.py
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import disk_probe_dosctl as CTL  # noqa: E402
import probe_tmp  # noqa: E402
DS = CTL.DS

DS.SESSION = [
    ("boot", None, 14),
    ("date", "", 5),
    ("mode", "MODE 40", 4),
    ("mkbat", "COPY CON P.BAT", 3),
    ("batline", "PAUSE", 2),
    ("batend", "^Z", 2),
    ("batdone", "", 4),
    ("pause", "P", 5),
    ("pausec", "^C", 5),
    ("pausey", "Y", 5),
]
CTL.NOPROMPT = {"mkbat", "batline", "batend", "pause", "pausec"}

BP = r"""
proc __w16 {a} { expr {[debug read memory $a] + 256 * [debug read memory [expr {($a + 1) & 0xFFFF}]]} }
proc __hit {what} {
  set f [open {LOG} a]
  set sp [reg SP]
  set w ""
  for {set k 0} {$k < 8} {incr k} { append w [format "%04X " [__w16 [expr {$sp + 2 * $k}]]] }
  puts $f [format "HIT %s PC=%04X SP=%04X stack: %s AF=%04X BC=%04X DE=%04X HL=%04X IX=%04X IY=%04X A8=%02X SSL=%02X IFF=%d" \
    $what [reg PC] $sp $w [reg AF] [reg BC] [reg DE] [reg HL] [reg IX] [reg IY] \
    [debug read ioports 0xA8] [expr {[debug read memory 0xFFFF] ^ 255}] [reg iff]]
  close $f
}
after time 30 {
  set v [__w16 0xF325]
  set h [__w16 $v]
  set f [open {LOG} a]; puts $f [format "BREAKV=%04X word(BREAKV)=%04X" $v $h]; close $f
  debug set_bp $v {} {__hit V}
  debug set_bp $h {} {__hit H}
}
"""


def run(machine):
    log = probe_tmp.tmp(f"breakventry_{machine}.txt")
    if os.path.exists(log):
        os.unlink(log)
    orig = DS.tcl
    DS.tcl = lambda out: BP.replace("LOG", log) + orig(out)
    try:
        lines, prn = CTL.run(machine)
    finally:
        DS.tcl = orig
    return lines, (open(log).read().splitlines() if os.path.exists(log) else [])


def main():
    for side, m in CTL.MACHINES:
        screens, hits = run(m)
        print(f"=== {side} {m}")
        for h in hits[:int(os.environ.get("NHITS", "12"))]:
            print("   " + h)
        if len(hits) > 12:
            print(f"   ... {len(hits) - 12} more")
        for tag in ("pausec", "pausey"):
            s = screens.get(tag)
            rows = [r for r in (s[1] if s else []) if r.strip()][-3:]
            print(f"   {tag}: " + " / ".join(r.strip() for r in rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
