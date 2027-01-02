#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: a BASIC program of our own runs on the machines; what it prints is recorded.
"""arrbracket_probe.py -- square brackets around an array's subscripts: where BASIC takes [ for ( and ] for ).

    python3 probes/cartridge/arrbracket_probe.py --record          the originals into arrbracket_probe.out
    python3 probes/cartridge/arrbracket_probe.py --check [OURS]    ours against them
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cartentry_probe  # noqa: E402

LINES = [
    'DIM A[3],B(3]:LPRINT "DIM"', "A[1]=5:LPRINT A(1]", "A(2)=6:LPRINT A[2)", "DIM C[2,3]:C[1,2]=7:LPRINT C(1,2)", "LPRINT A[A[1]-4]", "LPRINT [1+2]",
    "LPRINT ABS[-1]", "DEF FNA[X]=X+1:LPRINT FNA(1)", "DEF FNB(X)=X+1:LPRINT FNB[3]", 'S$[1]="AB":LPRINT S$[1];S$(1]', "LPRINT MID$[S$(1),1,1]",
    "READ A[3]:LPRINT A(3):DATA 9", "SWAP A[1],A[2]:LPRINT A(1);A(2)", "LPRINT VARPTR(A[2])-VARPTR(A(1))", "X=1:LPRINT X [1]", "X [1]=4:LPRINT X(1 ]",
    "LPRINT A{1}", "LPRINT A[11]", "LPRINT A[1", "LPRINT A(1", 'DIM D[2:LPRINT "D"', "LPRINT TAB[3];1", "LPRINT USR[1]", "LPRINT STRING$[3,65]",
    "DIM P%[2]:LPRINT P%[1];P%(0]", 'IF A[1]=6THENLPRINT"OK"', 'LINE[1,1]-(2,2)', "LPRINT VPEEK[1]", "FOR A[1]=1 TO 2:LPRINT 1:NEXT", 'ERASE A:LPRINT "E"']
PROGRAM = "5 CLEAR 500:ON ERROR GOTO 900\n" + "\n".join(f"{10 * k + 10} {x}" for k, x in enumerate(LINES)) + '\n800 END\n900 LPRINT "ERR";ERR;"line";ERL:RESUME NEXT\n'
CASES = {"square brackets": PROGRAM}

if __name__ == "__main__":
    sys.exit(cartentry_probe.main(CASES, os.path.join(cartentry_probe.ROOT, "evidence", "arrbracket_probe.out"), "arrbracket_probe.py"))
