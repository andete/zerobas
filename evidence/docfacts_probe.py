#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Small questions the concept pages left open, typed on the VG-8020 and on zerobas; the screens are compared.

Clean-room: typed BASIC in, the text screen out.

  python3 -u evidence/docfacts_probe.py      -> evidence/docfacts_probe.out; exit 0 when only DIFFERS differ
"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl                                    # noqa: E402
import provenance                                   # noqa: E402

CASES = [
    ("what a literal costs through DEF FN", ['10 CLEAR 100:DEF FNA$(X$)=X$', '20 PRINT LEN(FNA$("HELLO")+"")',
     '30 PRINT FRE("")', '40 A$=FNA$("HELLO"):PRINT FRE("")', 'RUN']),
    ("one byte more after CLEAR n,address", ['10 CLEAR 20,&HC000', '20 A$=STRING$(21,"X")', '30 PRINT LEN(A$)', 'RUN']),
    ("a temporary extended by +", ['10 CLEAR 100', '20 X=LEN(MID$("ABCDEF",2,3)+"Q")',
     '30 P=PEEK(&HF69B)+256*PEEK(&HF69C)', '40 X=FRE(""):Q=PEEK(&HF69B)+256*PEEK(&HF69C)', '50 PRINT Q-P', 'RUN']),
    ("CLEAR resets the DEF types", ['DEFINT A:PRINT PEEK(&HF6CA)', 'CLEAR:PRINT PEEK(&HF6CA)']),
    ("NEW resets the DEF types", ['DEFINT A:PRINT PEEK(&HF6CA)', 'NEW', 'PRINT PEEK(&HF6CA)']),
    ("RUN resets the DEF types", ['10 PRINT PEEK(&HF6CA)', 'DEFINT A', 'RUN']),
    ("an edit resets the DEF types", ['DEFINT A', '10 REM', 'PRINT PEEK(&HF6CA)']),
    ("ERR and ERL after an edit", ['10 ERROR 200', 'RUN', '20 REM', 'PRINT ERR;ERL']),
    ("ERR and ERL after RUN", ['10 ERROR 200', 'RUN', '10 PRINT ERR;ERL', 'RUN']),
    ("an armed handler catches a typed error", ['10 ON ERROR GOTO 90', '20 END', '90 PRINT ERR;ERL', 'RUN', 'PRINT 1/0']),
    ("OPEN LPT: FOR APPEND", ['OPEN "LPT:" FOR APPEND AS #1']),
    ("OPEN CRT: FOR APPEND", ['OPEN "CRT:" FOR APPEND AS #1']),
    ("OPEN CRT: with LEN", ['OPEN "CRT:" AS #1 LEN=8']),
    ("DISK words without a disk", ['PRINT DSKF(0)', 'FILES']),
    ("the first fault is the one reported", ['10 ON ERROR GOTO 90', '30 A=1/0+FNB(1)', '40 A="A"*1/0',
     '50 PRINT 1;1/0;2', '60 FOR I=0*(1/0) STEP 2', '80 END', '90 PRINT ERR;ERL:RESUME NEXT', 'RUN']),
]
DIFFERS = {"one byte more after CLEAR n,address"}


def rows(scr):
    if scr is None:
        return None
    r = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)][:-1]
    return [x for x in r if x]


def main():
    cases = CASES
    got = {}
    for m in ("Philips_VG_8020", "zerobas_MSX1_EU"):
        got[m] = [rows(s) for s in omsx_repl.run_cases(m, [("direct", t) for _, t in cases], batch=False,
                                                       reset=("", "SCREEN 0:WIDTH 40"), step=3.0, run_gap=8.0)]
    bad = 0
    with open(os.path.join(REPO, "evidence", "docfacts_probe.out"), "w") as fh:
        fh.write(provenance.header(["Philips_VG_8020", "zerobas_MSX1_EU"]))
        for i, (name, _) in enumerate(cases):
            a, b = got["Philips_VG_8020"][i], got["zerobas_MSX1_EU"][i]
            v = "NOCAP" if a is None or b is None else "SAME" if a == b else "DIFFERS"
            ok = v == ("DIFFERS" if name in DIFFERS else "SAME")
            bad += not ok
            head = f"=== {name}: {v}{'' if ok else ' (UNEXPECTED)'}"
            print(head)
            fh.write(head + "\n" + "\n".join(a or ["<none>"]) + "\n")
            if v == "DIFFERS":
                fh.write("--- zerobas\n" + "\n".join(b) + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
