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
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "probes", "lib"))
import omsx_repl  # noqa: E402

NEXT = "A=PEEK(&H8001)+256*PEEK(&H8002)"            # the address of the second line
THIRD = NEXT + ":A=PEEK(A)+256*PEEK(A+1)"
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
}


def run(machine):
    got = omsx_repl.run_cases(machine, [("direct", v) for v in ROWS.values()], batch=False)
    # what stands behind the typed RUN, without the prompt and the key labels
    text = [" ".join((g or "no answer RUN").split()).split("RUN", 1)[-1].split(" color auto")[0] for g in got]
    return {n: t.removesuffix(" Ok").removesuffix(" ZB").strip() for n, t in zip(ROWS, text)}


def main(argv):
    if argv[0] != "--check":
        got = [run(m) for m in argv]
        for n in ROWS:
            print(f"{n:30}| " + " | ".join(g[n] for g in got))
        return 0
    want = {}
    for line in open(os.path.join(HERE, "basicrows_probe.out")):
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
