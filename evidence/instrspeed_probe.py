#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long INSTR takes: the VG-8020 against zerobas.

CLEAN-ROOM: a BASIC program times itself with TIME (both machines 50 Hz) and prints the count.

    python3 -u evidence/instrspeed_probe.py

Each row is 300 rounds, in ticks. L$ is 200 letters A and a B; `none` is the loop with `X=1`.
"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "evidence"), os.path.join(REPO, "probes", "lib")]
import flowspeed_probe as flow  # noqa: E402

START = '5 CLEAR1000:C$="HELLO WORLD":D$="W":E$="WORLD":L$=STRING$(200,65)+"B":M$="B":N$="AB":X=0'
ROWS = {
    "none": "X=1",
    "one letter": "X=INSTR(C$,D$)",
    "a word": "X=INSTR(C$,E$)",
    "from 3": "X=INSTR(3,C$,D$)",
    "literals": 'X=INSTR("HELLO","L")',
    "not there": 'X=INSTR(C$,"Z")',
    "B in L$": "X=INSTR(L$,M$)",
    "AB in L$": "X=INSTR(L$,N$)",
}
flow.C = {k: [START, "20 FORI%=1TO300:" + e + ":NEXT"] for k, e in ROWS.items()}

if __name__ == "__main__":
    flow.main()
