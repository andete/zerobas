#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What a statement does when something it does not know stands behind it: does it act first, and which error comes?

CLEAN-ROOM: typed programs and their printed answers.

    python3 probes/basic/stmtend_probe.py [MACHINE ...]      (default: Philips_VG_8020 Philips_NMS_8250)
    python3 probes/basic/stmtend_probe.py --check MACHINE    MACHINE against the first column of this file's .out

Each case is a program, numbered from 10 by 10: line 30 is the statement, line 40 or 60 prints the error (0: none) and what the statement
should have changed.
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402

# (the statement, what to print, what to do first)
CASES = [
    ("A=1 B=2", "A;B"), ("A=1)", "A"), ("A=1,", "A"), ('A$="X"Y', "A$"), ("LET A=1 B=2", "A;B"), ("POKE &HE000,1 B", "PEEK(&HE000)", "POKE &HE000,9"),
    ("BEEP X", "1"), ("BEEP 5", "1"), ("CLS 5", "POS(0)", 'PRINT "ABC";'), ("CLS X", "POS(0)", 'PRINT "ABC";'),
    ("SOUND 0,0 X", "1"), ("OUT 144,0 X", "1"), ("WAIT 170,255 X", "1"), ("SWAP A,B C", "A;B", "A=1:B=2"), ("SWAP A,B)", "A;B", "A=1:B=2"),
    ("DIM Q(3) X", "FRE(0)>0"), ("DIM Q(20)X:Q(15)=1", "1"), ("ERASE Q X", "1", "DIM Q(20)"), ("DEFINT A X", "1"), ("DEFINT A)", "1"),
    ("RESTORE 100 X", "1"), ("RESTORE X", "1"), ("READ A X", "A"), ("READ A,", "A"), ("READ A)", "A"), ("DATA 5 X", "1"),
    ("TRON X", "1"), ("TROFF X", "1"), ("GOTO 40 X", "1"), ("GOTO 40:X", "1"), ("GOSUB 70 X", "A"), ("GOSUB 70,", "A"), ("RETURN X", "1"),
    ("ON 1 GOTO 40 X", "1"), ("ON 3 GOTO 40 X", "1"), ("ON 0 GOTO 40,50)", "1"), ("ON 1 GOSUB 70 X", "A"), ("ON ERROR GOTO 0 X", "1"), ("ON ERROR GOTO 60 X", "1"),
    ("FOR I=1 TO 1 X:NEXT", "I"), ("FOR I=1 TO 1)", "I"), ("FOR I=1 TO 1 STEP 2 X", "I"), ("NEXT X)", "X", "FOR X=1 TO 1"), ("NEXT X Y", "X", "FOR X=1 TO 1"),
    ("IF 1 THEN A=2 B=3", "A;B"), ("IF 1 THEN A=2)", "A"), ("IF 0 THEN A=2 B=3", "A;B"), ("IF 1 GOTO 40 X", "1"), ("IF 1 THEN 40 X", "1"),
    ("PRINT 1 B=2)", "1"), ("PRINT TAB(3) 5 X", "1"), ("PRINT)", "1"), ("LPRINT)", "1"), ("PRINT 1)", "POS(0)"),
    ("END X", "1"), ("STOP X", "1"), ("CONT X", "1"), ("NEW X", "1"), ("CLEAR 200 X", "A", "A=7"), ("CLEAR X", "A", "A=7"), ("CLEAR 200,&HE000 X", "A", "A=7"),
    ("CLEAR 200)", "A", "A=7"), ("CLEAR)", "A", "A=7"), ("RUN X", "1"), ("RUN 70 X", "A"), ("LIST X", "1"), ("LIST 30)", "1"), ("RESUME X", "1"), ("RESUME NEXT X", "1"),
    ("ERROR 5 X", "1"), ("ERROR 5)", "1"), ("KEY 1,\"A\" X", "1"), ("KEY OFF X", "1"), ("KEY ON X", "1"), ("KEY LIST X", "1"), ("KEY(1) ON X", "1"), ("KEY(1) ON)", "1"),
    ("STRIG(0) ON X", "1"), ("SPRITE ON X", "1"), ("SPRITE$(0)=\"A\" X", "ASC(SPRITE$(0))"), ("INTERVAL ON X", "1"), ("ON KEY GOSUB 70 X", "1"), ("ON STOP GOSUB 70)", "1"),
    ("ON STRIG GOSUB 70 X", "1"), ("ON SPRITE GOSUB 70 X", "1"), ("ON INTERVAL=9 GOSUB 70 X", "1"),
    ("SCREEN 0 X", "1"), ("SCREEN 0)", "1"), ("COLOR 15 X", "PEEK(&HF3E9)", "COLOR 14"), ("COLOR 15,4,4 X", "PEEK(&HF3E9)", "COLOR 14"), ("COLOR 15)", "PEEK(&HF3E9)", "COLOR 14"),
    ("WIDTH 30 X", "PEEK(&HF3B0)", "WIDTH 37"), ("WIDTH 30,", "PEEK(&HF3B0)", "WIDTH 37"), ("LOCATE 5,5 X", "POS(0)"), ("LOCATE 5,5)", "POS(0)"), ("LOCATE 5,15,0 X", "POS(0)"),
    ("VPOKE 0,1 X", "VPEEK(0)", "VPOKE 0,9"), ("VDP(7)=4 X", "VDP(7)", "VDP(7)=7"), ("BASE(0)=0 X", "BASE(0)"), ("TIME=0 X", "TIME<20", "FOR I=1 TO 99:NEXT"),
    ("MOTOR ON X", "1"), ("MOTOR OFF)", "1"), ("MOTOR X", "1"), ("PLAY \"L64C\" X", "1"), ("PLAY \"L64C\")", "1"),
    ("PSET(1,1) X", "1"), ("LINE(1,1)-(2,2) X", "1"), ("CIRCLE(9,9),3 X", "1"), ("PAINT(1,1) X", "1"), ("DRAW\"U1\" X", "1"),
    ("OPEN\"GRP:\"AS#1 X", "1"), ("OPEN\"GRP:\"FOR OUTPUT AS#1)", "1"), ("CLOSE X", "1"), ("CLOSE#1 X", "1"), ("CLOSE)", "1"), ("MAXFILES=1 X", "A", "A=7"),
    ("DEF FNA(X)=X X", "FNA(4)"), ("DEF USR=0 X", "1"), ("DEF USR=0)", "1"), ("A=VARPTR(A) X", "A>0"), ("MID$(A$,1)=\"Z\" X", "A$", "A$=\"AB\""), ("MID$(A$,1,1)=\"Z\")", "A$", "A$=\"AB\""),
    ("DELETE 50 X", "1"), ("RENUM X", "1"), ("AUTO X", "1"), ("REM X)", "1"), ("' X)", "1"), ("CALL X", "1"), ("=5", "1"), (")", "1"), ("\"A\"", "1"), ("THEN 40", "1"), ("TO", "1"), ("ELSE A=5", "A"), ("::A=5::", "A"),
]


def program(c):
    return ["ON ERROR GOTO 60", c[2] if len(c) > 2 else "REM", c[0], 'PRINT"[ 0";' + c[1] + ';"]":END', "DATA 1,2",
            'PRINT"[";ERR;' + c[1] + ';"]":END', "A=95:RETURN"]


def run(m):
    n = 4 if m.startswith("zerobas") else 3
    out = {}

    def part(cs):
        for again in (2, 1, 0):         # typing goes wrong now and then on a busy host: the harness sees it and gives up
            try:
                rs = omsx_repl.run_cases(m, [("stored", program(c)) for c in cs], batch=True, reset=("NEW", "CLS", "TROFF"), run_gap=4.0)
                break
            except (SystemExit, RuntimeError):
                if not again:
                    raise
        for c, r in zip(cs, rs):
            t = re.sub(r"\s+", " ", r or "")
            t = t.split("A=95:RETURN")[-1]
            t = re.sub(r"^.*?RUN ", "", t)
            out[c[0]] = re.sub(r" *(Ok|ZB)? *((color|A) auto goto list run)? *$", "", t)[:60]
    parts = [CASES[k:k + 14] for k in range(0, len(CASES), 14)]
    with ThreadPoolExecutor(n) as ex:
        list(ex.map(part, parts))
    return out


def main():
    a = sys.argv[1:]
    if a[:1] == ["--check"]:
        want = {}
        for line in open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "stmtend_probe.out")):
            if "\t" in line:
                f = line.rstrip("\n").split("\t")
                want[f[0]] = f[1]
        got, bad = run(a[1]), 0
        for c in CASES:
            if got[c[0]] != want.get(c[0]):
                bad += 1
                print(f"  DIFF {c[0]}: reference {want.get(c[0])!r}, {a[1]} {got[c[0]]!r}")
        print(f"RESULT: {len(CASES)} statements, {bad} different" + ("" if bad else " -- PASS"))
        return 1 if bad else 0
    ms = a or ["Philips_VG_8020", "Philips_NMS_8250"]
    with ThreadPoolExecutor(2) as ex:
        got = list(ex.map(run, ms))
    print("# command: python3 probes/basic/stmtend_probe.py " + " ".join(ms))
    print("# [error, and what the statement should have changed], a column per machine: " + " ".join(ms))
    for c in CASES:
        print("\t".join([c[0]] + [g[c[0]] for g in got]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
