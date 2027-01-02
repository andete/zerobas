#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""LSET, RSET, MID$()= and FIELD on a string that is a constant in the program: is it copied first, and what is left after an error.

CLEAN-ROOM: our own BASIC program on the originals and on ours; FRE("") shows whether a copy was made.

  python3 probes/cartridge/lsetown_probe.py --record     the originals -> evidence/lsetown_probe.out
  python3 probes/cartridge/lsetown_probe.py --check [OURS ...]
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "evidence", "lsetown_probe.out")
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
# LSET A$=A$ is not here: the originals read the new place before the text is in it
CASES = ['LSET A$="X"', 'RSET A$="X"', "LSET A$=5", "LSET A$", "LSET A$=", 'LSET A$=""', "LSET A$=STRING$(256,65)", "LSET A$=B$", 'LSET A$="LONGERTEXT"',
         'LSET E$="X"', 'LSET D$="X"', 'MID$(A$,2,0)="XY"', "MID$(A$,1)=STRING$(256,65)", 'MID$(A$,9)="X"', 'MID$(A$,0)="X"', 'MID$(A$,1,300)="X"',
         "MID$(A$,1)=5", "MID$(A$,1", "MID$(A$", "MID$(A$,1)", 'MID$(A$,"X")="A"', 'MID$(A$,2)=""', 'MID$(E$,1)="X"', 'MID$(D$,1)="X"',
         "FIELD#1,2 AS A$", "FIELD#1,1 AS A$", "FIELD#1,1 AS B$,1 AS A$"]


def program():
    lines = ["10 MAXFILES=1:ON ERROR GOTO 900", '15 OPEN"T"AS#1 LEN=1', '20 DATA "DATAS"']
    for k, c in enumerate(CASES):
        n = 100 + 10 * k
        lines += [f'{n} E=0:A$="HELLO":B$="PQ":E$="":RESTORE:READ D$:Q=FRE("")', f"{n + 2} {c}", f"{n + 4} GOSUB 800"]
    return "\n".join(lines + ["700 END", '800 F=Q-FRE(""):LPRINT F;E;LEN(A$);LEN(B$);',
                              '810 IF E<>50 AND LEN(A$)>1 THEN LPRINT A$;"/";D$;', '820 LPRINT "/":A$="":B$="":RETURN', "900 E=ERR:RESUME NEXT"]) + "\n"


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = ["refs"] if record else sys.argv[2:] or OURS
    r = subprocess.run([sys.executable, os.path.join(HERE, "..", "lib", "basrun.py"), "-", *machines], input=program(), capture_output=True, text=True)
    blocks = [b for b in r.stdout.split("== ")[1:]]
    rows = [[x.strip() for x in b.split("printer:")[-1].split("\n") if x.strip().endswith("/")] for b in blocks]
    if len(blocks) != 1 or len(rows[0]) != len(CASES):
        print(r.stdout[-1500:], r.stderr[-500:], "the machines differ, or lines are missing", sep="\n")
        return 1
    got = [f"{c}: {a}" for c, a in zip(CASES, rows[0])]
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/lsetown_probe.py --record\n# string space used, error, LEN(A$), LEN(B$), A$/the DATA line's string/\n"
                    f"# the same on: {blocks[0].splitlines()[0]}\n" + "\n".join(got) + "\n")
        print(open(OUT).read())
        return 0
    want = [x.rstrip("\n") for x in open(OUT) if not x.startswith("#")]
    bad = [f"want {w}, got {g}" for w, g in zip(want, got) if w != g]
    print(*bad, f"lsetown: {len(got) - len(bad)} of {len(got)} as the originals", sep="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
