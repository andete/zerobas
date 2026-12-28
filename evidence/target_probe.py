#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: BASIC's published work area read between two statements (evidence/statesweep.py), on machines emulated in openMSX. No ROM
# byte is read, no code is followed; the cells' names are C-BIOS's own list.
"""Which published cells hold the address of a statement's target variable when the statement is done?

    python3 evidence/target_probe.py [--check]      six original machines and ours; --check: ours against evidence/target_probe.out

LET and FOR leave the address of the variable's value in TEMP; READ, INPUT, LINE INPUT, MID$ and SWAP leave it nowhere; NEXT
puts its place in the program there. The maths cells
are not looked at, nor KBFMIN, which holds a constant that looks like an address here."""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import statesweep as S  # noqa: E402

STEPS = ["REM", "READA$", "REM", "READB", "READC%", 'MID$(A$,2,1)="X"', "FORB=1TO2", "NEXT", "FORC%=1TO2:NEXT", "LETB=2", 'LETA$="q"', "LETC%=B",
         'OPEN"S1.TXT"FORINPUTAS#1', "LINEINPUT#1,A$", 'CLOSE:OPEN"S1.TXT"FORINPUTAS#1', "INPUT#1,A$", "INPUT#1,B", "SWAPA$,D$",
         "PRINTVARPTR(B)<0", "E%(2)=5", "FORB=1TO1:LETC%=3:NEXT", "DEFFNA(B)=B+1", "B=FNA(2)", "ERASEE%"]
S.GROUPS["target"] = (['A$="hello":B=1:C%=1:D$="x":DIME%(3)', "DATA abc,12.5,7"], STEPS)
OUT = os.path.join(S.R, "evidence/target_probe.out")
SKIP = {"DAC", "ARG", "HOLD", "HOLD2", "HOLD8", "DECTMP", "DECTM2", "DECCNT", "FBUFFR", "FBUFF", "KBFMIN"}
CELLS = S.cells()


def name(a):
    at, n = [c for c in CELLS if c[0] <= a][-1]
    return n + (f"+{a - at}" if a > at else "")


def rows(machine):
    got, out = S.run(machine, "target"), []
    for i, st in enumerate(STEPS):
        if i not in got:
            out.append(f"{st}: not reached")
            continue
        b = got[i][1]

        def word(a):
            return b[a - S.LO] | b[a - S.LO + 1] << 8
        v, ary = word(0xF6C2), word(0xF6C4)                            # VARTAB, ARYTAB
        at = {v + 3: "A$", v + 9: "B", v + 20: "C%", v + 25: "D$", ary + 12: "E%(2)"}
        out.append(f"{st}: " + (" ".join(f"{name(a)}={at[word(a)]}" for a in range(S.LO, S.HI - 1)
                                         if word(a) in at and name(a).split("+")[0] not in SKIP) or "-"))
    return out


def main():
    ours = [S.GEN[g][1] for g in ("1", "2")]
    refs = [] if "--check" in sys.argv else [m for g in S.GEN for m in S.GEN[g][0]]
    with ThreadPoolExecutor(4) as pool:
        res = dict(zip(refs + ours, pool.map(rows, refs + ours)))
    if refs:
        same = all(res[m] == res[refs[0]] for m in refs)
        want = res[refs[0]]
        print("# command: python3 evidence/target_probe.py\n# " + ("the same on " if same else "NOT the same on ") + ", ".join(refs))
        print("\n".join(want))
        for m in refs:
            for x, y in zip(want, res[m]):
                if x != y:
                    print(f"{m}: {y}")
    else:
        want = [x.rstrip("\n") for x in open(OUT) if x[0] != "#" and not x.startswith(("zerobas", "ALL", "FAIL"))]
    bad = 0
    for m in ours:
        diff = [(x, y) for x, y in zip(want, res[m]) if x != y]
        bad += len(diff) + (len(want) != len(res[m]))
        print(f"{m}: {len(want)} statements, {len(diff)} differences")
        for x, y in diff:
            print(f"   original {x} | ours {y}")
    print("FAIL" if bad else "ALL PASS")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
