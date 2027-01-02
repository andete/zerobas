#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""graphline_probe.py -- graphic characters (CHR$(1) and a letter) on a screen line that Enter takes: what BASIC gets.

    python3 probes/basic/graphline_probe.py MACHINE...           # the answers of the first machine, and of the others where they differ
    python3 probes/basic/graphline_probe.py --check MACHINE...   # against the recorded answers, evidence/graphline_probe.out

CLEAN-ROOM: typed lines go in; the text on the screen is read back, and with PEEK our own program's text.
"""
import concurrent.futures, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fmstmt_probe import part  # noqa: E402
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "graphline_probe.out")
JAPAN = str.maketrans("月火", "☺☻")          # the same codes in the Japanese letters
S, UP = "SCREEN0:WIDTH39", "\x1e" * 3
ALL = "FOR I=0 TO 31:PRINT CHR$(1);CHR$(I+64);:NEXT"
CODES = 'CLS:FOR I=&H8005 TO &H80%s:?HEX$(PEEK(I));" ";:NEXT'
END = ["", "", "", "CLS:FOR I=0 TO 300:IF PEEK(&H8008+I)THEN NEXT", "CLS:PRINT I;PEEK(&H8007+I);PEEK(&H8006+I);PEEK(&H8005+I)"]
CASES = {
    "in a string: LEN and the codes": [S, 'CLS:PRINT"A$=";CHR$(34);CHR$(1);CHR$(65);"Z";CHR$(34)', UP, "CLS:PRINT LEN(A$);ASC(A$);ASC(MID$(A$,2))"],
    "in a string, stored": [S, 'CLS:PRINT"10 A$=";CHR$(34);CHR$(1);CHR$(80);CHR$(1);CHR$(95);CHR$(34)', UP, CODES % "0F"],
    "in REM, stored": [S, 'CLS:PRINT"10 REM ";CHR$(1);CHR$(65);"Z"', UP, CODES % "0C"],
    "all 32 in a comment": [S, f'CLS:PRINT"10 \'";:{ALL}:PRINT"Z"', UP, "", CODES % "48"],
    "in a name": [S, 'CLS:PRINT"10 A";CHR$(1);CHR$(65);"B"', UP, CODES % "08"],
    "character 0 at the end": [S, 'CLS:PRINT"10 \'AB";CHR$(1);CHR$(64);CHR$(1);CHR$(64)', UP, CODES % "0B"],
    "characters 255 and 127": [S, 'CLS:PRINT"10 \'AB";CHR$(255);"C";CHR$(127);"D"', UP, CODES % "0D"],
    "the longest line, even: length and the last three": [S, f'CLS:PRINT"10 \'";:FOR J=1 TO 6:{ALL}:NEXT:PRINT"Z"', UP * 3, *END],
    "the longest line, odd": [S, f'CLS:PRINT"10 \'A";:FOR J=1 TO 6:{ALL}:NEXT:PRINT"Z"', UP * 3, *END],
    "in INPUT": [S, '10 CLS:PRINT:PRINT"  ";CHR$(1);CHR$(66);"C":LOCATE 0,1:INPUT A$:PRINT LEN(A$);ASC(A$)', "RUN", ""],
    "in LINE INPUT": [S, '10 CLS:PRINT CHR$(1);CHR$(66);"C":LOCATE 0,0:LINE INPUT A$:PRINT LEN(A$);ASC(A$)', "RUN", ""],
    "LIST gives them back": [S, 'CLS:PRINT"10 PRINT";CHR$(34);CHR$(1);CHR$(65);"Z";CHR$(34)', UP, "CLS:LIST", "RUN"],
}


def main():
    check = sys.argv[1:2] == ["--check"]
    ms = [a for a in sys.argv[1:] if a != "--check"]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        got = dict(zip(ms, (dict(zip(CASES, r)) for r in ex.map(lambda m: part((m, list(CASES.values()))), ms))))
    if check:
        want = dict(x.rstrip("\n").split(" => ", 1) for x in open(OUT) if " => " in x and x[0] not in "#-")
        bad = 0
        for m in ms:
            d = [n for n in CASES if got[m][n].translate(JAPAN) != want.get(n)]
            for n in d:
                print(f"DIFFERS {m}: {n}\n    recorded {want.get(n)}\n    now      {got[m][n]}")
            print(f"{'FAIL' if d else 'PASS'} {m}: {len(CASES) - len(d)} of {len(CASES)} as recorded")
            bad += len(d)
        return 1 if bad else 0
    print("# command: python3 probes/basic/graphline_probe.py " + " ".join(ms))
    bad = 0
    for n in CASES:
        print(f"{n} => {got[ms[0]][n]}")
        for m in ms[1:]:
            if got[m][n] != got[ms[0]][n]:
                bad += 1
                print(f"-- {m}: {n} => {got[m][n]}")
    print(f"== {len(CASES)} cases, {bad} answers of another machine differ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
