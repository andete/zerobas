#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""AUTO, RENUM and the numbered lines: AUTFLG, AUTLIN and AUTINC after each typed line, and what the screen shows.

AUTFLG is AUTO's state: 0, or the character shown behind the number. H lists the hooks of the prompt that ran since the
line before: M = H.MAIN, R = H.READ (before `Ok`), P = H.PINL, I = H.INLI. ZB is the prompt of the zerobas machines.

CLEAN-ROOM: black box. BASIC lines and keys are typed; read are published work-area cells, the screen, and whether a
hook in RAM was called. No ROM byte is read.

usage: autocells_probe.py [MACHINE ...]
"""
import concurrent.futures as cf, re, sys
import runcells_probe as R
MACHINES = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "zerobas_MSX1_EU"]
K = R.STOPKEY
B = "\b" * 4  # rubs out the number and the mark
GROUPS = {
    "AUTO 100,5": ["NEW", "AUTO 100,5", "REM A", "", "REM B", K, "PRINT 1", "AUTO", "REM C", K, "CLS:LIST"],
    "AUTO ., AUTO ,7": ["NEW", "50 REM", "AUTO .", "REM A", K, "AUTO ,7", "REM B", K, "AUTO 20,", "REM", K],
    "the increment stays": ["NEW", "AUTO 20,", "AUTO 100,5", K, "AUTO 20,", K, "AUTO ,", K, "AUTO ,0", "AUTO 10,0", "AUTO 30", K, "AUTO 20,", K],
    "refused": ["NEW", "AUTO 100,5", K, "AUTO 70000", "AUTO A", "AUTO 7,A", "AUTO 7 8", K, "AUTO 7:PRINT 1", K],
    "numbered lines and RENUM": ["NEW", "5 REM", "AUTO 100,5", K, "RENUM 50,,3", "7", "5 REM", "8 REM", "9 GOTO 77", "RENUM", "RENUM 1,2,0", "10 A=1E99", "CLS:LIST"],
    "the mark": ["NEW", "100 REM X", "110 REM Y", "120 REM", "AUTO 100", B + "100 *A", "*B", "*C", "\b* D", "* E", K, "150*F", "CLS:LIST"],
    "blanks behind the mark": ["NEW", "100 REM X", "110 REM Y", "120 REM Z", "AUTO 100", " A", "\b B", "  C", "  D", K, "CLS:LIST"],
    "the number edited": ["NEW", "10 REM X", "20 REM Y", "AUTO 100,5", B + "200 REM A", B + "    ", B + B + "10  ", B + "77 ", B + "PRINT 5", K, "CLS:LIST"],
    "the end of the numbers": ["NEW", "AUTO 65529,1", "REM A", "REM B", "PRINT 1", "AUTO 65529", "", "AUTO 65525,5", "", "AUTO 65000,600", "REM D", "PRINT 2", "CLS:LIST"],
    "an error goes on": ["NEW", "AUTO 100,5", "REM", "105 REM X", "A=1E99", B + "A=1E99", "REM", B + "PRINT 1/0", "AUTO 300", B + "AUTO 7,A", "PRINT 1"],
    "in a program": ["NEW", "10 PRINT\"AB\";:AUTO 30,3:PRINT 2", "20 PRINT 3", "RUN", "REM", B + "RUN", K, "run", K, "PRINT\"X\";:AUTO 40", K, "RUN 20", "CLS:LIST"],
}
R.GROUPS = GROUPS
R.CELLS = {"AUTLIN": 0xF6AB, "AUTINC": 0xF6AD, "AUTFLG": 0xF6AA}
R.EXTRA = " H=$::H"
R.PRE = 'set H "";' + "".join(f" debug set_bp 0x{a} {{}} {{ append ::H {c} }};" for a, c in (("FF0C", "M"), ("FF07", "R"), ("FDDB", "P"), ("FDE5", "I")))


def tidy(ln):
    """AUTFLG was read as a word, its low byte is the cell; the screen from the last `NEW` or `AUTO` on."""
    return re.sub(r"AUTFLG=..(..)", r"AUTFLG=\1", ln)


def main():
    ms = sys.argv[1:] or MACHINES; jobs = [(m, g) for g in GROUPS for m in ms]
    with cf.ThreadPoolExecutor(5) as p: got = dict(zip(jobs, p.map(R.run, jobs)))
    print("# command: python3 evidence/autocells_probe.py" + "".join(" " + a for a in sys.argv[1:]))
    print("# after each typed line: the cells (hex, high byte first), the hooks, then the last lines on the screen")
    for g, steps in GROUPS.items():
        print(f"\n=== {g}")
        for i, s in enumerate(steps):
            print(f"  {(s.encode('unicode_escape').decode() or '(Enter)')}")
            for m in ms: print(f"      {m:22} " + (tidy(got[m, g][i]) if i < len(got[m, g]) else "INCOMPLETE"))


if __name__ == "__main__": main()
