#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long some fifty statements and functions take: the VG-8020 against zerobas.

CLEAN-ROOM: BASIC programs time themselves with TIME (both machines 50 Hz) and print the count.

    python3 -u evidence/stmtspeed_probe.py

200 rounds of each statement, in ticks, the loop included (`none` is the loop with `Y=1`); the drawing
statements run in SCREEN 2 for as many rounds as DRAWN gives. `<<<` marks a row where zerobas is slower.
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "evidence"), os.path.join(REPO, "probes", "lib")]
import flowspeed_probe as flow  # noqa: E402

START = '5 CLEAR1000:DEFINTI-K:A$="HELLO WORLD":B$="AB":DIMK(20),Q$(20):J=5:X=1.5:Y=0:Z$=""'
STATEMENTS = {
    'none': 'Y=1',
    'LEFT$': 'Z$=LEFT$(A$,3)',
    'MID$': 'Z$=MID$(A$,3,4)',
    'RIGHT$': 'Z$=RIGHT$(A$,3)',
    'CHR$': 'Z$=CHR$(65)',
    'ASC': 'Y=ASC(A$)',
    'A$+B$': 'Z$=A$+B$',
    'A$=B$ cmp': 'Y=A$=B$',
    'HEX$': 'Z$=HEX$(J)',
    'STRING$': 'Z$=STRING$(9,65)',
    'SPACE$': 'Z$=SPACE$(9)',
    'Q$(J)=': 'Q$(J)=B$',
    'K(J)=': 'K(J)=J',
    '=K(J)': 'Y=K(J)',
    'PEEK': 'Y=PEEK(0)',
    'POKE': 'POKE-6000,0',
    'VPEEK': 'Y=VPEEK(0)',
    'VPOKE': 'VPOKE0,32',
    'AND': 'Y=JAND3',
    'MOD': 'Y=JMOD3',
    '\\': 'Y=J\\3',
    'PRINT': 'LOCATE0,5:PRINT"HELLO"',
    'PRINT J': 'LOCATE0,5:PRINTJ;',
    'PRINT X': 'LOCATE0,5:PRINTX;',
    'PRINT TAB': 'LOCATE0,5:PRINTTAB(9);',
    'LOCATE': 'LOCATE0,5',
    'USING': 'LOCATE0,5:PRINTUSING"##.#";X;',
    'SWAP': 'SWAPJ,K(3)',
    'INKEY$': 'Z$=INKEY$',
    'STICK': 'Y=STICK(0)',
    "REM '": "'X",
    'IF AND': 'IFJ=5ANDY=0THENX=1',
    'TIME': 'Y=TIME',
    'CINT': 'J=CINT(X)',
    'OUT': 'OUT255,0',
    'INP': 'Y=INP(168)',
    'SOUND': 'SOUND8,0',
    'CSRLIN': 'Y=CSRLIN',
    'VARPTR': 'Y=VARPTR(J)',
    'ERROR': 'Y=ERR',
}
DRAWING = {
    'PSET': 'PSET(I,50)',
    'LINE h': 'LINE(0,50)-(200,50)',
    'LINE d': 'LINE(0,0)-(200,150)',
    'LINE B': 'LINE(10,10)-(90,90),7,B',
    'LINE BF': 'LINE(10,10)-(90,40),7,BF',
    'CIRCLE': 'CIRCLE(100,90),40',
    'POINT': 'Y=POINT(I,50)',
    'PUT SPR': 'PUTSPRITE0,(I,50),8,0',
    'DRAW': 'DRAW"BM50,50R20D20L20U20"',
}
DRAWN = {'PSET': 200, 'LINE h': 20, 'LINE d': 8, 'LINE B': 8, 'LINE BF': 8, 'CIRCLE': 3, 'POINT': 200, 'PUT SPR': 200, 'DRAW': 20}

CASES = {k: [START, "20 FORI=1TO200:" + e + ":NEXT"] for k, e in STATEMENTS.items()}
CASES["REM '"] = [START, "20 FORI=1TO200", "21 'X", "22 NEXT"]
for k, e in DRAWING.items():
    CASES[k] = [START, "8 SCREEN2:TIME=0", f"20 FORI=1TO{DRAWN[k]}:{e}:NEXT",
                '21 T=TIME:SCREEN0:PRINT"[";T;"]":END']


def main():
    flow.C = CASES
    vg, zb = flow.run("Philips_VG_8020"), flow.run("zerobas_MSX1_EU")
    print("row\tVG-8020\tzerobas")
    for k in CASES:
        slow = vg[k] is not None and zb[k] is not None and zb[k] > vg[k]
        print(f"{k}\t{vg[k]}\t{zb[k]}" + ("\t<<<" if slow else ""))


if __name__ == "__main__":
    main()
