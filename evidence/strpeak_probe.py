#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Peak string space per operation: the first length N at which it fails in a pool of 200 bytes.

CLEAN-ROOM: only the observable result (ERR and N, as BASIC prints them) is read, on every machine.

A row's setup and operation run for N = 1, 2, 3 ... with every variable emptied first, so what fails is
the operation's own high water mark: about 200/N strings of N bytes are live at once at that point.

    python3 -u evidence/strpeak_probe.py MACHINE [ROW ...]
"""
import os, sys
REPO = os.environ.get("REPO") or os.getcwd()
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
def main():
    mach = sys.argv[1]; names = sys.argv[2:] or list(R)
    cases = [("stored", [t for t in prog(*R[n]).values()]) for n in names]
    # the runner numbers lines 10, 20, ...: map our targets onto that numbering
    fixed = []
    for _, ls in cases:
        ls = [l.replace("THEN 80", "THEN 60").replace("GOTO 90", "GOTO 70") for l in ls]
        fixed.append(("stored", ls))
    slow = dict(boot=14.0, step=4.5) if "CF-3300" in mach else {}
    raws = omsx_repl.run_cases(mach, fixed, batch=False, run_gap=float(os.environ.get("GAP", "30")), **slow)
    for n, raw in zip(names, raws):
        t = " ".join("".join(raw or "").split()); i = t.rfind("[C")
        print(f"{n:9} {t[i:t.find(']', i) + 1] if i >= 0 else '<none> ' + t[-60:]}", flush=True)
    return 0
if __name__ == "__main__": sys.exit(main())
