#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""TEMP2 ($F6BC): what an expression leaves there. PEEKs from a program of ours; `P` is where the statement's text begins.

CLEAN-ROOM: only RAM of the work area is read, through PEEK, on the running machine.

    python3 evidence/evalcell_probe.py [MACHINE ...]
"""
import os
import re
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_repl as R  # noqa: E402
# each: a line whose text starts at a known place; the cell is read by the machine-code-free pair of PEEKs of the NEXT statement
EXPRS = ["A=1+2", "A=(1+2*(3+4))", "A=1", "A=B*C-1", "A=1+2+3", "A=-1", 'A$="X"+"Y"', "A=1<2", "A=(1)", "A=SQR(4)+1", "A=1 AND 3"]


def main():
    ms = sys.argv[1:] or ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250"]
    print("# command: python3 evidence/evalcell_probe.py " + " ".join(ms))
    print("# the cell behind each statement, less the address of the statement's first character: how far into the text it points")
    rows = {}
    for m in ms:
        cases = []
        for x in EXPRS:
            # DATA words keep the cell: the first PEEK's own argument is a constant, which needs no operator
            cases.append(("stored", ["%s:D=PEEK(&HF6BC):E=PEEK(&HF6BD)" % x, "PRINT D+256*E-(PEEK(&HF676)+256*PEEK(&HF677));"]))
        for x, r in zip(EXPRS, R.run_cases(m, cases, batch=True, reset=("NEW", "CLS"))):
            t = " ".join(str(r).split())
            g = re.findall(r"RUN\s+(-?\d+)", t) or re.findall(r"(-?\d+) Ok", t)
            rows.setdefault(x, []).append(g[-1] if g else t[-40:])
    print("%-22s " % "statement" + " ".join("%18s" % m for m in ms))
    for x in EXPRS:
        print("%-22s " % x + " ".join("%18s" % v for v in rows[x]))


if __name__ == "__main__":
    main()
