#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The variable table's bytes, and which error a bad subscript gives.

CLEAN-ROOM: only the machine's own work-area RAM (the table between VARTAB, ARYTAB and STREND, read by
BASIC's PEEK) and the error numbers BASIC prints are read, on every machine.

    python3 -u probes/basic/basic_probe_vartab.py MACHINE [ROW ...]
    python3 -u probes/basic/basic_probe_vartab.py --gate [ROW ...]

--gate runs zerobas and compares with the VG-8020's answers recorded in evidence/vartab_run.out; every row
must be equal. The same program runs on both, so a string's pointer into the program text is equal too.
"""
import os, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REFERENCE, OURS, JOBS = "Philips_VG_8020", "zerobas_MSX1_EU_DISK", 3
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402
SCALARS, ARRAYS = ("F6C2", "F6C4"), ("F6C4", "F6C6")
T = {  # name: (setup, the table to read)
    "scalars":   ('I=258:B!=1.5:CD#=2.5:E$="hey":F9%=3', SCALARS),
    "names":     ("LANE=1:L2=2:L=3:L$=\"q\":L!=4", SCALARS),
    "deffn":     ("DEF FNA(Y)=Y+1:DEF FNB$(Z$)=Z$", SCALARS),
    "int1":      ("DIM A%(2):A%(1)=258", ARRAYS),
    "single2":   ("DIM B!(1,2):B!(1,0)=1.5", ARRAYS),
    "string1":   ('DIM S$(1):S$(1)="hey"', ARRAYS),
    "three":     ("DIM C%(1,2,3):C%(1,0,2)=5", ARRAYS),
    "auto":      ("AB%(3)=7", ARRAYS),
    "two":       ("DIM P%(1),Q#(1):Q#(0)=2", ARRAYS),
    "erased":    ("DIM P%(1),Q%(2),R%(1):R%(1)=9:ERASE Q%", ARRAYS),
    "newscalar": ("DIM P%(1):P%(1)=6:W=3", ARRAYS),
}
E = ['X=A(-1,1/0)', 'X=A(1/0,-1)', 'X=A(9,-1)', 'X=A(-1,9)', 'X=A(9,1/0)', 'X=A(-1)', 'X=A(9)', 'X=A(1,1,-1)',
     'X=N(1,-1)', 'X=N(-1,1/0)', 'X=N(1/0,1)', 'DIM M(-1,1/0)', 'DIM M(1/0,-1)', 'DIM A(1,-1)', 'DIM A(1/0)',
     'DIM A(1)', 'DIM M(200,-1)', 'DIM M(20000)', 'DIM M(255,255,255)', 'DIM M(20000,-1)', 'X=N(1,1,1,1,1)',
     'X=N(1,1,1,1,-1)', 'X=N(11,1,1,1,1)', 'X=N(11)', 'X=N(11,11)', 'X=A(40000,1)', 'X=A(1,1', 'X=A(1 1)',
     'X=A()', 'X=A(,1)', 'X=A(1,)', 'X=A("a",-1)', 'X=A(-1,"a")', 'X=A(-.5,1)', 'X=A(2.9,1)', 'ERASE Q',
     'ERASE A(1)', 'A(-1,1)=1/0', 'A(9,9)=1/0', 'A(1,1)=A(9,9)', 'DIM M(32767)', 'DIM M%(16000)',
     'DIM M(0),M(0)', 'DIM M$(21845)', 'DIM M$(21844)', 'DIM M%(32766)']
ROWS = {**{n: ("table",) + v for n, v in T.items()}, **{s: ("error", s) for s in E}}


def prog(row):
    if row[0] == "error":
        return ["DIM A(2,2):ON ERROR GOTO 30", "GOTO 40", "E=ERR:RESUME NEXT",
                f'CLS:E=0:{row[1]}:PRINT "[C";E;"]"', "END"]
    a, b = row[2]
    return ["DEFINT I:X%=0:QQ=0:ZZ=0:" + row[1],
            f"QQ=PEEK(&H{a})+256*PEEK(&H{a}+1):ZZ=PEEK(&H{b})+256*PEEK(&H{b}+1)-QQ",
            'CLS:PRINT "[C";ZZ;":";',
            'FOR X%=0 TO ZZ-1:PRINT RIGHT$("0"+HEX$(PEEK(QQ+X%)),2);:NEXT:PRINT "]"', "END"]


def run(mach, names):
    """-> {row: "[C ... ]"} without spaces, or the tail of the screen when no answer came."""
    out = {}
    cases = [("stored", prog(ROWS[n])) for n in names]
    for n, raw in zip(names, omsx_repl.run_cases(mach, cases, batch=False, run_gap=8.0)):
        t = "".join("".join(raw or "").split())
        i = t.rfind("[C")
        out[n] = t[i:t.find("]", i) + 1] if i >= 0 and "]" in t[i:] else "<none>" + t[-60:]
    return out


def recorded():
    """-> the reference's rows of evidence/vartab_run.out."""
    out, here = {}, False
    for ln in open(os.path.join(REPO, "evidence", "vartab_run.out")):
        if ln.startswith("== "):
            here = ln.split()[1] == REFERENCE
        elif here and "\t" in ln:
            n, v = ln.rstrip("\n").split("\t")
            out[n] = v
    return out


def main():
    gate = sys.argv[1] == "--gate"
    mach, names = OURS if gate else sys.argv[1], sys.argv[2:] or list(ROWS)
    got = {}
    with ThreadPoolExecutor(JOBS) as ex:
        for d in ex.map(lambda k: run(mach, names[k::JOBS]), range(JOBS)):
            got.update(d)
    if not gate:
        print(f"== {mach}")
        for n in names:
            print(f"{n}\t{got[n]}")
        return 0
    ref, bad = recorded(), 0
    for n in names:
        ok = got[n] == ref.get(n)
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {n:18} {got[n]}" + ("" if ok else f"  {REFERENCE} {ref.get(n, 'no recorded answer')}"))
    print(f"{len(names) - bad}/{len(names)} rows equal the {REFERENCE}'s")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
