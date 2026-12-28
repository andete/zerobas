#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: only what BASIC writes to the video chip's ports is read. No disassembly.
"""PAINT in SCREEN 5 and up: the runs it paints and their order, ours against the NMS 8250.

    python3 evidence/paintorder2_probe.py [PICTURES]    default 16: random lines and boxes, then PAINT

The order matters: at the screen's right edge a pocket can stay unpainted, and which run gets there first decides."""
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(R, d) for d in ("probes/lib", "tools", "probes/dos2", "evidence")]
import screensweep as sweep  # noqa: E402

LOG = r"""
set ::r17 0
set ::on 0
debug set_watchpoint read_io 0x99 {} { unset -nocomplain ::l99 }
debug set_watchpoint write_io 0x99 {} {
  if {![info exists ::l99]} { set ::l99 $::wp_last_value; return }
  if {($::wp_last_value & 0xC0) == 0x80} {
    set q [expr {$::wp_last_value & 63}]
    if {$q == 17} { set ::r17 [expr {$::l99 & 63}] }
    if {$q == 46} { command $::l99 }
  }
  unset ::l99
}
debug set_watchpoint write_io 0x9B {} { if {$::r17 == 46} { command $::wp_last_value }; incr ::r17 }
proc command v {
  if {!$::on || ($v & 0xF0) == 0x60} return
  set g {}
  foreach i {36 37 38 40 41} { lappend g [debug read "VDP regs" $i] }
  lassign $g a b y c d
  puts $::o "C [expr {$a + 256 * $b}] $y [expr {$c + 256 * $d}]"
}
proc look {} {"""


def picture(n):
    r = random.Random(n)
    out = [f"LINE({r.randint(0, 255)},{r.randint(0, 211)})-({r.randint(0, 255)},{r.randint(0, 211)}),{r.choice([13, 13, 10, 6])}{r.choice(['', ',B'])}"
           for _ in range(26)]
    return out + [f"PAINT({r.randint(0, 255)},{r.randint(0, 211)}),10{r.choice(['', ',13'])}"]


def main():
    count = int(sys.argv[1]) if sys.argv[1:] else 16
    for n in range(count):
        sweep.GROUPS[f"p{n}"] = ("2", "SCREEN5", picture(n))
    sweep.TCL = sweep.TCL.replace("proc look {} {", LOG).replace("  set ::prev $l\n", "  set ::prev $l\n  set ::on [expr {$l == 152}]\n")
    jobs = [(m, f"p{n}") for n in range(count) for m in ("Philips_NMS_8250", "zerobas_MSX2_EU_DISK")]
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(lambda j: sweep.run(*j, log=True), jobs))
    bad = 0
    for n in range(count):
        a, z = got[2 * n], got[2 * n + 1]
        k = next((i for i, (x, y) in enumerate(zip(a, z)) if x != y), min(len(a), len(z)))
        same = a == z                                                    # no runs: it starts on the border
        bad += not same
        print(f"picture {n}: {len(a)} runs, " + ("the same" if same else f"different from run {k} on: {a[k:k + 3]} / {z[k:k + 3]}"))
    print("ALL PASS" if not bad else f"FAIL: {bad}")
    return bad and 1


if __name__ == "__main__":
    sys.exit(main())
