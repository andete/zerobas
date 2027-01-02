#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: typed programs of our own and the screen they leave; nothing of a ROM is read.
"""Short programs whose screen has to be the reference's: rows that belong to no larger test.

usage: basicrows_probe.py MACHINE ...           one column per machine
       basicrows_probe.py --check MACHINE ...   compare with basicrows_probe.out (both references are alike in every row)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import omsx_repl  # noqa: E402

NEXT = "A=PEEK(&H8001)+256*PEEK(&H8002)"            # the address of the second line
THIRD = NEXT + ":A=PEEK(A)+256*PEEK(A+1)"
CURSOR = ["30 E$=CHR$(27)+\"J\":FOR I=0 TO 4:READ Y:KEY OFF:POKE &HF3B1,N:IF K THEN KEY ON", "40 GOSUB 80:PRINT CHR$(10);:A(I)=CSRLIN:GOSUB 80:PRINT CHR$(28);:B(I)=POS(0)+9*CSRLIN",
          "50 GOSUB 80:PRINT E$;:C(I)=CSRLIN:NEXT:POKE &HF3B1,24:CLS", "60 PRINT \"RUN\":FOR I=0 TO 4:PRINT A(I);B(I);C(I);:NEXT:END", "80 POKE &HF3DC,Y:POKE &HF3DD,PEEK(&HF3B0):RETURN"]
ROWS = {
    # a search for a line ends at the first one with a higher number
    "line: its own number raised": [f"10 {NEXT}:POKE A+3,9", "20 GOTO 40", "30 REM", "40 PRINT 777", "RUN"],
    "line: one between raised": [f"10 {THIRD}:POKE A+3,9", "20 GOTO 40", "30 REM", "40 PRINT 777", "RUN"],
    "line: one between lowered": [f"10 {THIRD}:POKE A+2,1", "20 GOTO 40", "30 REM", "40 PRINT 777", "RUN"],
    "line: the first raised": ["10 GOTO 30", "20 PRINT 777:END", "30 POKE &H8004,9", "40 GOTO 20", "RUN"],
    # nothing can be read from a screen
    "GRP: INPUT#": ['10 OPEN"GRP:"AS#1', "20 INPUT#1,A$", "RUN"],
    "GRP: INPUT# a number": ['10 OPEN"GRP:"AS#1', "20 INPUT#1,A", "RUN"],
    "GRP: LINE INPUT#": ['10 OPEN"GRP:"AS#1', "20 LINE INPUT#1,A$", "RUN"],
    "CRT: INPUT#": ['10 OPEN"CRT:"AS#1', "20 INPUT#1,A$", "RUN"],
    "CRT: INPUT$": ['10 OPEN"CRT:"AS#1', "20 PRINT INPUT$(1,#1)", "RUN"],
    "CRT: EOF": ['10 OPEN"CRT:"AS#1', "20 PRINT EOF(1)", "RUN"],
    # the cursor when the screen has another number of lines ($F3B1): a line feed below the bottom row moves it up a row
    "cursor: 20 lines": [*CURSOR, "20 N=20:DATA 19,20,21,22,25", "RUN"],
    "cursor: 20 lines and the keys": [*CURSOR, "20 N=20:K=1:DATA 18,19,20,21,24", "RUN"],
    "cursor: one line and the keys": [*CURSOR, "20 N=1:K=1:DATA 0,1,2,5,0", "RUN"],
    "cursor: CSRLIN is signed": ["10 POKE &HF3DC,0:A=CSRLIN:POKE &HF3DC,200:B=CSRLIN:POKE &HF3DC,9:PRINT A;B", "RUN"],
}


def run(machine):
    got = omsx_repl.run_cases(machine, [("direct", v) for v in ROWS.values()], batch=False)
    # what stands behind the typed RUN, without the prompt and the key labels
    text = [" ".join((g or "no answer RUN").split()).split("RUN")[-1].split(" color auto")[0] for g in got]
    return {n: t.removesuffix(" Ok").removesuffix(" ZB").strip() for n, t in zip(ROWS, text)}


def main(argv):
    if argv[0] != "--check":
        got = [run(m) for m in argv]
        for n in ROWS:
            print(f"{n:30}| " + " | ".join(g[n] for g in got))
        return 0
    want = {}
    for line in open(os.path.join(HERE, "..", "..", "evidence", "basicrows_probe.out")):
        if " | " in line:
            n, w = line.split("|")[:2]
            want[n.strip()] = w.strip()
    assert set(want) == set(ROWS), "basicrows_probe.out has other rows"
    bad = 0
    for m in argv[1:]:
        got = run(m)
        for n, w in want.items():
            if got[n] != w:
                bad += 1
                print(f"{m} {n}: {got[n]!r}, the reference {w!r}")
    print(f"basicrows: {len(want) * (len(argv) - 1) - bad} of {len(want) * (len(argv) - 1)} as the references")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
