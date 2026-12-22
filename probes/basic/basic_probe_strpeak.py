#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Peak string space per operation: the first length N at which it fails in a pool of 200 bytes.

CLEAN-ROOM: only the observable result (ERR and N, as BASIC prints them) is read, on every machine.

A row's setup and operation run for N = 1, 2, 3 ... with every variable emptied first, so what fails is
the operation's own high water mark: about 200/N strings of N bytes are live at once at that point.

    python3 -u probes/basic/basic_probe_strpeak.py MACHINE [ROW ...]
    python3 -u probes/basic/basic_probe_strpeak.py --gate [ROW ...]

--gate runs zerobas and compares with the VG-8020's answers recorded in evidence/strpeak_run.out: a row
passes when it fails with the same error and at no shorter length, so a program that fits in the string
space there fits here.
"""
import os, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REFERENCE, OURS, JOBS = "Philips_VG_8020", "zerobas_MSX1_EU_DISK", 3
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402
S = 'V$=STRING$(N,"A")'
R = {  # name: (setup, operation)
    "string$":   ("", S),
    "copy":      (S, "W$=V$"),
    "self":      (S, "V$=V$"),
    "left":      (S, "W$=LEFT$(V$,N-1)"),
    "right":     (S, "W$=RIGHT$(V$,N-1)"),
    "mid2":      (S, "W$=MID$(V$,2)"),
    "mid3":      (S, "W$=MID$(V$,2,N)"),
    "leftself":  (S, "V$=LEFT$(V$,N-1)"),
    "midself":   (S, "V$=MID$(V$,2)"),
    "leftleft":  (S, "W$=LEFT$(LEFT$(V$,N),N)"),
    "midright":  (S, "W$=MID$(RIGHT$(V$,N),1)"),
    "lefttmp":   ("", 'W$=LEFT$(STRING$(N,"A"),N)'),
    "midtmp":    ("", 'W$=MID$(STRING$(N,"A"),1)'),
    "leftcat":   (S, 'W$=LEFT$(V$+"X",N)'),
    "cat1":      (S, 'W$=V$+"X"'),
    "catself":   (S, 'V$=V$+"X"'),
    "catq":      (S + ':Q$=STRING$(9,"Q")', "W$=V$+Q$"),
    "catvv":     (S, "W$=V$+V$"),
    "cat3":      (S, 'W$=V$+"X"+"Y"'),
    "cat3v":     (S, "W$=V$+V$+V$"),
    "catleft":   (S, "W$=LEFT$(V$,N)+RIGHT$(V$,N)"),
    "catpre":    (S, 'V$="X"+V$'),
    "catparen":  (S, 'W$=V$+(V$+"X")'),
    "cut1add":   (S, 'V$=MID$(V$,2)+"X"'),
    "arycopy":   ('A$(1)=STRING$(N,"A")', "A$(2)=A$(1)"),
    "aryleft":   ('A$(1)=STRING$(N,"A")', "A$(2)=LEFT$(A$(1),N)"),
    "arycat":    ('A$(1)=STRING$(N,"A")', 'A$(1)=A$(1)+"X"'),
    "arymid":    ('A$(1)=STRING$(N,"A")', "W$=MID$(A$(1),1,N)"),
    "len":       (S, "L=LEN(LEFT$(V$,N))"),
    "cmp":       (S, "L=LEFT$(V$,N)=RIGHT$(V$,N)"),
    "cmpv":      (S, "L=V$=LEFT$(V$,N)"),
    "instr":     (S, "L=INSTR(LEFT$(V$,N),RIGHT$(V$,N))"),
    "val":       (S, "L=VAL(LEFT$(V$,N))"),
    "midset":    (S, "MID$(V$,1)=LEFT$(V$,N)"),
    "swap":      (S, "SWAP V$,W$"),
    "fn":        (S, "W$=FNA$(V$)"),
    "print":     (S, "PRINT LEFT$(V$,N);:CLS"),
    "string$v":  (S, "W$=STRING$(N,V$)"),
    "left3":     (S, "W$=LEFT$(LEFT$(LEFT$(V$,N),N),N)"),
    "left4":     (S, "W$=LEFT$(LEFT$(LEFT$(LEFT$(V$,N),N),N),N)"),
    "tmpcat":    ("", 'W$=STRING$(N,"A")+"X"'),
    "tmpcat2":   ("", 'W$=STRING$(N,"A")+STRING$(N,"B")'),
    "tmpcat3":   ("", 'W$=STRING$(N,"A")+STRING$(N,"B")+STRING$(N,"C")'),
    "cat4":      (S, 'W$=V$+"X"+"Y"+"Z"'),
    "cmpary":    ('A$(1)=STRING$(N,"A")', "L=A$(1)=LEFT$(A$(1),N)"),
    "cmpvv":     (S, "L=V$=V$"),
    "cmptmpv":   (S, "L=LEFT$(V$,N)=V$"),
    "instrv":    (S, "L=INSTR(V$,LEFT$(V$,N))"),
    "leftfn":    (S, "W$=LEFT$(FNA$(V$),N)"),
    "strcat":    (S, "W$=V$+STR$(N)"),
    "midsetv":   (S + ":W$=V$", "MID$(V$,1)=W$"),
    "swapary":   ('A$(1)=STRING$(N,"A")', "SWAP A$(1),A$(2)"),
    "using":     (S, 'PRINT USING"&";LEFT$(V$,N);:CLS'),
}
def prog(setup, op):
    return {
        10: "CLEAR 200:DEFINT L,N:DIM A$(3):DEF FNA$(X$)=X$:ON ERROR GOTO 90",
        20: 'N=N+1:IF N>201 THEN 80 ELSE V$="":W$="":Q$="":A$(1)="":A$(2)=""',
        30: setup or "REM", 40: "S=1:" + op, 50: "S=0:GOTO 20",
        80: 'CLS:PRINT "[C";"NONE]":END',
        90: 'E=ERR:M=N:CLS:PRINT "[C";E;M;S;"]":END'}
def run(mach, names):
    """-> {name: "[C ERR N S ]"}, or the tail of the screen when no answer came."""
    # the runner numbers lines 10, 20, ...: map our targets onto that numbering
    cases = [("stored", [t.replace("THEN 80", "THEN 60").replace("GOTO 90", "GOTO 70")
                         for t in prog(*R[n]).values()]) for n in names]
    out = {}
    for n, raw in zip(names, omsx_repl.run_cases(mach, cases, batch=False, run_gap=30.0)):
        t = " ".join("".join(raw or "").split())
        i = t.rfind("[C")
        out[n] = t[i:t.find("]", i) + 1] if i >= 0 else "<none> " + t[-60:]
    return out


def recorded():
    """-> the reference's rows of evidence/strpeak_run.out."""
    out, here = {}, False
    for ln in open(os.path.join(REPO, "evidence", "strpeak_run.out")):
        if ln.startswith("== "):
            here = ln.split()[1] == REFERENCE
        elif here and "[C" in ln:
            n, v = ln.split(None, 1)
            out[n] = v.strip()
    return out


def fits(ours, ref):
    a, b = ours.split(), ref.split()
    return len(a) == len(b) == 5 and a[1] == b[1] and int(a[2]) >= int(b[2])


def main():
    gate = sys.argv[1] == "--gate"
    mach, names = OURS if gate else sys.argv[1], sys.argv[2:] or list(R)
    with ThreadPoolExecutor(JOBS) as ex:
        got = {}
        for d in ex.map(lambda k: run(mach, names[k::JOBS]), range(JOBS)):
            got.update(d)
    ref, bad = recorded() if gate else {}, 0
    for n in names:
        if not gate:
            print(f"{n:9} {got[n]}")
            continue
        ok = fits(got[n], ref.get(n, ""))
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {n:9} {got[n]:18} {REFERENCE} {ref.get(n, 'no recorded answer')}")
    if gate:
        print(f"{len(names) - bad}/{len(names)} rows fit wherever they fit on the {REFERENCE}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
