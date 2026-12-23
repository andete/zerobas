#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: calls the published CHPUT ($00A2) and CHGMOD ($005F) from our own code in RAM and reads the published cells
# TTYPOS ($F661) and CSRX ($F3DD); no reference ROM byte is read.
"""What CHPUT leaves in TTYPOS: the cursor column counted from 0, for text, wrap and control characters.

usage: python3 evidence/ttypos_probe.py     (about 10 s; exit 1 on a difference)
"""
import concurrent.futures as cf
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402,F401

REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Panasonic_FS-A1WX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU", "zerobas_CBIOS_MSX1_EU", "zerobas_CBIOS_MSX1_JP", "zerobas_CBIOS_MSX2_EU",
        "zerobas_CBIOS_MSX2+_JP", "zerobas_CBIOS_MSXTR_JP_DISK"]
CHARS = ([65] * 3 + [9, 8, 13, 65, 10, 65, 28, 29, 30, 31, 127, 7, 1, 65, 27, 89, 40, 42, 66, 27, 75, 11, 67, 12, 68]
         + [69] * 42 + [8] * 3)
CASES = [(m, w) for m, w in ((0, 40), (0, 37), (1, 32), (1, 29))]

TCL = """set renderer none; set sound_driver null; set throttle off
set o [open {OUT} w]; set C {CASES}; set K {CHARS}; set c -1
proc code {h} { debug write_block memory 0xC000 [binary format H* $h]; reg sp 0xD000; reg pc 0xC000 }
proc case {} { incr ::c; if {$::c>=[llength $::C]} { close $::o; exit }
  lassign [lindex $::C $::c] m w; poke 0xF3AE $w; poke 0xF3AF $w; set ::k -1; puts $::o ""
  code f33100d03e[format %02x $m]cd5f00f318fe
  set ::bp [debug set_bp 0xC009 {} {debug remove_bp $::bp; after time 0.001 key}] }
proc key {} { incr ::k; if {$::k>=[llength $::K]} { case; return }
  poke 0xF661 77; code f33100d0cda200f318fe; reg a [lindex $::K $::k]
  set ::bp [debug set_bp 0xC007 {} back] }
proc back {} { debug remove_bp $::bp; puts -nonewline $::o "[peek 0xF661]:[peek 0xF3DD] "; after time 0.001 key }
# take over at rest only: interrupts on, and page 0 on the main ROM (never halfway through a slot switch)
proc calm {} { if {([reg iff]&1) && [lindex [get_selected_slot 0] 0]==0} case else {after time 0.0007 calm} }
after time 22 calm
after time 90 { close $o; exit }
"""


def run(m):
    td = tempfile.mkdtemp(prefix="tty_")
    out, f = os.path.join(td, "o"), os.path.join(td, "s.tcl")
    open(f, "w").write(TCL.replace("OUT", out).replace("CASES", " ".join("{%d %d}" % c for c in CASES))
                       .replace("CHARS", " ".join(map(str, CHARS))))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", f]), capture_output=True, timeout=110)
    return open(out).read().split("\n")[1:]


def main():
    print("# command: python3 evidence/ttypos_probe.py")
    print("# characters:", " ".join(map(str, CHARS)))
    with cf.ThreadPoolExecutor(8) as p:
        got = dict(zip(REFS + OURS, p.map(run, REFS + OURS)))
    bad = 0
    for i, (mode, width) in enumerate(CASES):
        print(f"SCREEN {mode} width {width}, TTYPOS:CSRX after each, {REFS[0]}:\n  {got[REFS[0]][i]}")
        for m in REFS + OURS:
            pairs = [tuple(map(int, x.split(":"))) for x in got[m][i].split()]
            off = sum(t != x - 1 for t, x in pairs)
            bad += off + (len(pairs) != len(CHARS))
            print(f"  {m:30} {len(pairs)} characters, TTYPOS is not CSRX - 1 after {off}")
    print("RESULT:", "DIFFERENT" if bad else "TTYPOS = CSRX - 1 on every machine")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
