#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""bootsp_probe.py -- the stack a boot sector of our own is entered on: at the start, at CALL SYSTEM, and how far the disk ROM's own calls go below it.

    python3 evidence/bootsp_probe.py [MACHINE[,ARG...]...]

The disk is ours: a boot sector with a RET at $C01E (dos2k_boot_probe.py's) and a pattern from $C090 to its end. First the start, then `CALL SYSTEM`
typed at the prompt, with $F346 set so that it is allowed. At each entry: the registers, and the lowest and the number of the pattern's bytes that changed.
CLEAN-ROOM: the registers when OUR boot sector is entered, and which bytes of OUR sector the stack has written over; the text screen.
"""
import concurrent.futures
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dos2k_boot_probe as b  # noqa: E402

REFS = ["National_CF-3300", "Philips_VG_8020,-ext,Philips_NMS_1200", "Philips_NMS_8250", "Panasonic_FS-A1WSX"]
b.TCL = b.TCL.replace("%(typed)s", 'after time 24 {lappend ::r "CALL SYSTEM typed:"; __key "POKE&HF346,1:CALL SYSTEM\\r"}').replace('after time %(end)d out', 'after time 34 out')


b.TCL = b.TCL.replace("  lappend ::r $s }", """  set n 0; set lo {}
  for {set a 0xC090} {$a < 0xC200} {incr a} { if {[debug read memory $a] != (($a * 7 + 3) & 255)} { incr n; if {$lo eq {}} { set lo $a } } }
  if {$n} { append s [format " sector changed: %%d bytes, from %%04X" $n $lo] } else { append s " sector whole" }
  lappend ::r $s }""")


def run(m):
    args = m.split(",")
    d = bytearray(b.disk("ours"))
    d[0x90:0x200] = bytes((a * 7 + 3) & 255 for a in range(0xC090, 0xC200))
    b.CASES[m] = (["-machine"] + args, bytes(d), None, None)
    return b.run(m)


if __name__ == "__main__":
    ms = sys.argv[1:] or REFS
    print("# command: python3 evidence/bootsp_probe.py" + "".join(" " + m for m in sys.argv[1:]))
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        for m, r in zip(ms, ex.map(run, ms)):
            print("==", m)
            for x in r:
                print("   " + x)
