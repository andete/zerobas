#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2eight -- how many disk interfaces fit in one machine: up to six of them, by way of two slot expanders.

    python3 probes/dos2/dos2eight.py --record                kernel 2.20's answers, to evidence/dos2k_eight_220.out
    python3 probes/dos2/dos2eight.py --rom build/dos2.rom    ours, compared with them
    python3 probes/dos2/dos2eight.py --dos1                  without a DOS 2 ROM, to evidence/dos2k_eight_dos1.out

An NMS 8250 (one drive, the last in the row) with Sony HBD-F1s in front of it, each with one drive and two letters. The drives and the slots in
DRVTBL ($FB21), the timer entries in DRVINT ($FB29), HIMEM, and the screen. There are eight letters: with four interfaces H: is a disk drive and
there is no RAM disk, and a fifth interface is left out. Without a DOS 2 ROM the memory is used up before that.
CLEAN-ROOM: published cells and the screen.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.dirname(os.path.abspath(__file__))]
from dos2calls import fat12_add, omsx_preflight, omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401

DOS1 = "--dos1" in sys.argv
REF = os.path.join(ROOT, "evidence", "dos2k_eight_dos1.out" if DOS1 else "dos2k_eight_220.out")
KERNEL = [] if DOS1 else ["-cart", sys.argv[sys.argv.index("--rom") + 1], "-romtype", "MSXDOS2"] if "--rom" in sys.argv else ["-ext", "msxdos2"]
ROWS = ([(n, ["PRINT FRE(0)"]) for n in range(1, 6)] if DOS1 else
        [(1, ["FILES"]), (2, ['FILES"H:"', "CALL RAMDISK(100)", 'FILES"H:"', 'FILES"G:"']), (2, ["CALL RAMDISK(100)", 'FILES"I:"']), (3, ['FILES"H:"', "", 'FILES"G:"', ""]),
         (3, ["CALL RAMDISK(100)", 'FILES"H:"', ""]), (3, ["A=1:CALL RAMDISK(,A):PRINT A", "PRINT DSKF(8)", ""]), (4, ['FILES"H:"', "", 'FILES"I:"']), (5, ["FILES"])])
START, STEP = 38, 9


def run(row):
    n, commands = row
    with tempfile.TemporaryDirectory() as td:
        out, tcl, dsk = (os.path.join(td, x) for x in ("o", "t", "a"))
        img = bytearray(open(os.path.join(ROOT, "disk", "empty720.dsk"), "rb").read())
        fat12_add(img, "BUILT-IN", "TXT", b"hello\r\n\x1a")
        open(dsk, "wb").write(img)
        s = "set renderer none; set sound_driver null; set throttle off\n" + omsx_repl.key_proc() + "diska {%s}\n" % dsk
        s += "proc h {a n} { binary scan [debug read_block memory $a $n] H* x; return $x }\n"
        s += 'after time %d {set ::cells "DRVTBL [h 0xFB21 8] DRVINT [h 0xFB29 12] HIMEM [h 0xFC4B 1][h 0xFC4A 1]"}\n' % (START - 1)
        for i, k in enumerate(commands):
            s += 'after time %d {__key "%s\\r"}\n' % (START + i * STEP, k.replace('"', '\\"'))
        s += """after time %d { set o [open {%s} w]; puts $o $::cells
 catch {puts $o [get_screen]}; close $o; exit }\n""" % (START + len(commands) * STEP, out)
        open(tcl, "w").write(s)
        subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", "Philips_NMS_8250", *["-ext", "slotexpander"] * 2, *KERNEL,
                                               *["-ext", "Sony_HBD-F1"] * n, "-script", tcl]), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=100)
        lines = open(out, encoding="latin1").read().split("\n") if os.path.exists(out) else ["did not run"]
    lines = ["".join(c if " " <= c < "\x7f" else "." for c in x).strip() for x in lines]
    return "\n".join(["== %d and the machine's own: %s" % (n, "; ".join(c for c in commands if c))] + [x for x in lines if x and not x.startswith("color")])


with concurrent.futures.ThreadPoolExecutor(3) as ex:
    got = list(ex.map(run, ROWS))
if "--record" in sys.argv or DOS1:
    open(REF, "w").write("# command: python3 probes/dos2/dos2eight.py %s\n" % ("--dos1" if DOS1 else "--record") + "\n".join(got) + "\n")
    print(open(REF).read(), end="")
else:
    want = ["== " + x.rstrip("\n") for x in open(REF).read().split("\n== ")[1:]]
    bad = [(w, g) for w, g in zip(want, got) if w != g]
    for w, g in bad:
        print("kernel 2.20:\n%s\nours:\n%s\n" % (w, g))
    print("dos2eight: %d of %d cases as kernel 2.20" % (len(got) - len(bad), len(want)))
    sys.exit(bool(bad) or len(want) != len(got))
