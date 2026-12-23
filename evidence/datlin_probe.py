#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What the VG-8020 keeps in DATPTR ($F6C8) and DATLIN ($F6A3) around READ and RESTORE.

CLEAN-ROOM: typed BASIC reads two published work-area words with PEEK; no ROM byte is read.

    python3 -u evidence/datlin_probe.py

The VG-8020 stores DATPTR when the READ statement ends, so an error in it leaves the position where the
statement began. The rows of NEXT show it: an error is passed over and D is read after it.

Each row of ROWS prints DATLIN and DATPTR's distance from the program's start (TXTTAB, $F676). The rows that
raise an error read both in the handler. zerobas is the second column.
"""
import os, re, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402

MACHINES = ("Philips_VG_8020", "zerobas_MSX1_EU")
SHOW = '90 L=PEEK(&HF6A3)+256*PEEK(&HF6A4):P=PEEK(&HF6C8)+256*PEEK(&HF6C9)-PEEK(&HF676)-256*PEEK(&HF677):?"[";L;P;ERR;"]":END'
DATA = ["200 DATA 5,6", '210 DATA "A" ,7:REM', "220 DATA XY"]
HEAD = "10 ON ERROR GOTO 90"
ROWS = {
    "run": ["20 GOTO 90"],
    "one": ["20 READ A:GOTO 90"],
    "two": ["20 READ A,B:GOTO 90"],
    "string": ["20 READ A,B,A$:GOTO 90"],
    "four": ["20 READ A,B,A$,C:GOTO 90"],
    "all": ["20 READ A,B,A$,C,C$:GOTO 90"],
    "refused": ["20 READ A,B,C:GOTO 90"],
    "refused far": ["20 RESTORE 220:READ C:GOTO 90"],
    "restore": ["20 READ A,B,A$:RESTORE:GOTO 90"],
    "restore 210": ["20 READ A:RESTORE 210:GOTO 90"],
    "out": ["20 READ A,B,A$,C,C$,D$:GOTO 90"],
    "out after 220": ["20 RESTORE 220:READ C$,D$:GOTO 90"],
    "ERROR 5": ["20 READ A,B:ERROR 5"],
    "ERROR 5, RESTORE": ["20 RESTORE 210:READ A$:ERROR 5"],
    "division": ["20 READ A,B:A=1/0"],
    "Overflow in A%": ["20 RESTORE 230:READ A,A%:GOTO 90", "230 DATA 1,99999"],
    "overflow": ["20 RESTORE 230:READ A,A%:GOTO 90", "230 DATA 1,1E99"],
    "refused 2nd": ["20 RESTORE 230:READ A,A%:GOTO 90", "230 DATA 1,X"],
}
NEXT = {
    "out, own statement": ["20 READ A", "25 READ B,C", "200 DATA 5,6"],
    "out, last item read": ["20 READ A", "25 READ B", "26 READ C", "200 DATA 5,6"],
    "refused 2nd item": ["20 READ A", "25 READ B,C", "200 DATA 5,6,X,8"],
    "overflow 2nd item": ["20 READ A", "25 READ B,C%", "200 DATA 5,6,99999,8"],
    "bad subscript": ["20 READ A", "25 READ B,C(99)", "200 DATA 5,6,7,8"],
    "after RESTORE": ["20 RESTORE 210:READ A", "25 READ B,C", "200 DATA 5", "210 DATA 6,7"],
}


def run(m):
    cases = [("direct", ["NEW", HEAD, *p[:1], SHOW, *DATA, *p[1:], "RUN"]) for p in ROWS.values()]
    cases += [("direct", ["NEW", "10 ON ERROR GOTO 90", *p, '30 E=ERR:READ D:?"[";D;"]":END', "90 IF ERL=30 THEN ?\"[\";-1;\"]\":END",
                          "95 RESUME NEXT", "RUN"]) for p in NEXT.values()]
    out = omsx_repl.run_cases(m, cases, batch=False, reset=("", "SCREEN 0"), run_gap=8.0)
    found = [re.search(r"\[([- 0-9]+)\]", (r or "").replace("\n", "")) for r in out]
    return [" ".join(x[1].split()) if x else "NONE" for x in found]


if __name__ == "__main__":
    with ThreadPoolExecutor(2) as ex:
        vg, zb = ex.map(run, MACHINES)
    print(f"{'row (DATLIN, DATPTR, ERR)':28s}{'VG-8020':>16s}{'zerobas':>16s}")
    for k, a, b in zip([*ROWS, *NEXT], vg, zb):
        print(f"{k:28s}{a:>16s}{b:>16s}{'' if a == b else '   differs'}")
