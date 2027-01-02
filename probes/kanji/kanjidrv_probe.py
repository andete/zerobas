#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""kanjidrv_probe.py -- the ROM of CALL KANJI on MSX2+ and turbo R: what BASIC noted at start-up about the sub-ROM's slot.

    python3 probes/kanji/kanjidrv_probe.py REFERENCE...            the answers, for kanjidrv_probe.out
    python3 probes/kanji/kanjidrv_probe.py --check MACHINE...      each machine beside the recorded FS-A1WSX

EXBRSA ($FAF8) is the sub-ROM's slot; SLTATR ($FCC9, one byte a page) says what a ROM offers: $20 CALL statements, $40 device names, $80 a program.
CLEAN-ROOM: typed lines go in, the text screen comes out; only the published work area is read.
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "basic")]
from fmstmt_probe import part  # noqa: E402
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "kanjidrv_probe.out")
CASES = [["S=PEEK(&HFAF8):A=&HFCC9+(SAND3)*16+(SAND12)", 'PRINTHEX$(PEEK(A+1));" ";HEX$(PEEK(A+2))'], ["CALL NOTONE"]]
NAMES = ["pages 1 and 2 of the sub-ROM's slot", "a CALL that no ROM knows"]


def answers(machine):
    return [f"{n}  => {a}" for n, a in zip(NAMES, part((machine, CASES)), strict=True)]


if __name__ == "__main__":
    check, machines = "--check" in sys.argv, [a for a in sys.argv[1:] if not a.startswith("-")]
    if not check: print("# command: python3 probes/kanji/kanjidrv_probe.py " + " ".join(machines))
    want, bad = open(OUT).read().split("== ")[1].split("\n")[1:len(CASES) + 1] if check else [], 0
    for m in machines:
        got = answers(m)
        bad += check and got != want
        print(f"== {m}\n" + "\n".join(got) if not check else f"{m}: {'as the FS-A1WSX' if got == want else f'want {want} got {got}'}")
    sys.exit(1 if bad else 0)
