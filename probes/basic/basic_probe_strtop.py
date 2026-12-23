#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Where a string's bytes lie (gate: strtop-acceptance): the same addresses as on the VG-8020.

CLEAN-ROOM: BASIC programs print VARPTR's pointer and the published cells FRETOP, STKTOP and MEMSIZ.

    python3 -u probes/basic/basic_probe_strtop.py [ROW...]

FRETOP is the last free byte: the first string ends at MEMSIZ itself, the last one that fits starts one above
STKTOP. The rows also collect garbage, let temporaries go, fill the space to the last byte and move it
(CLEAR, MAXFILES).
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_repl  # noqa: E402

DEFS = ["2 DEFFNW(N)=PEEK(N)+256*PEEK(N+1)", "3 DEFFNP(V)=FNW(V+1)-FNW(&HF672)", "4 DEFFNF(X)=FNW(&HF69B)-FNW(&HF672)"]
ROWS = {
    "cells": ["10 PRINTFNW(&HF69B);FNW(&HF672);FNW(&HF674)"],
    "first": ['10 A$=STRING$(50,"X"):PRINTFNP(VARPTR(A$));FNF(0)'],
    "three": ['10 A$=STRING$(50,"X"):B$=A$+"Y":C$=MID$(B$,2,9):PRINTFNP(VARPTR(A$));FNP(VARPTR(B$));FNP(VARPTR(C$));FNF(0)'],
    "bytes": ['10 A$=STRING$(3,"X")+"YZ":M=FNW(&HF672):PRINTPEEK(M);PEEK(M-1);PEEK(M-4);FNF(0)'],
    "again": ['10 FORI=1TO5:A$=STRING$(9,"X"):NEXT:PRINTFNP(VARPTR(A$));FNF(0)'],
    "collect": ['10 A$=STRING$(9,"X"):B$=STRING$(7,"Y"):A$=STRING$(5,"Z"):X=FRE(""):PRINTFNP(VARPTR(A$));FNP(VARPTR(B$));FNF(0);A$;B$'],
    "nocol": ['10 X=FRE(""):PRINTFNF(0);X'],
    "temp": ['10 X=LEN(STRING$(30,"X")):PRINTFNF(0)'],
    "temp2": ['10 A$=LEFT$(STRING$(30,"X"),4):PRINTFNP(VARPTR(A$));FNF(0)'],
    "print": ['10 PRINTSTRING$(3,"X");CHR$(65):PRINTFNF(0)'],
    "full": ['10 A$=STRING$(200,"X"):PRINTFNP(VARPTR(A$));FNF(0);FNW(&HF69B)-FNW(&HF674);FRE("")'],
    "over": ['5 ONERRORGOTO20', '10 A$=STRING$(201,"X")', '20 PRINTERR;FNF(0)'],
    "clear": ['1 CLEAR500', '10 A$=STRING$(250,"X"):B$=STRING$(250,"Y"):PRINTFNP(VARPTR(A$));FNP(VARPTR(B$));FNF(0);FRE("")'],
    # Right after CLEAR n,address the VG-8020's FRETOP is MEMSIZ + 1, until a collection (todo D-CLEARTOP).
    "himem": ['1 CLEAR300,&HC000', '10 X=FRE(""):A$=STRING$(9,"X"):PRINTFNP(VARPTR(A$));FNW(&HF672);FNF(0)'],
    "files": ['1 MAXFILES=3', '10 A$=STRING$(9,"X"):PRINTFNP(VARPTR(A$));FNW(&HF672);FNF(0)'],
    "array": ['10 DIMQ$(3):FORI=0TO3:Q$(I)=STRING$(I+1,65+I):NEXT:PRINTFNP(VARPTR(Q$(0)));FNP(VARPTR(Q$(3)));FNF(0)'],
    "midst": ['10 A$=STRING$(9,"X"):MID$(A$,3,2)="ab":PRINTA$;FNP(VARPTR(A$));FNF(0)'],
    "swap": ['10 A$=STRING$(9,"X"):B$=STRING$(4,"Y"):SWAPA$,B$:PRINTFNP(VARPTR(A$));FNP(VARPTR(B$));FNF(0)'],
    "tight": ['1 CLEAR20', '10 A$=STRING$(10,"X"):B$=STRING$(5,"Y"):A$="":C$=STRING$(15,"Z"):PRINTFNP(VARPTR(B$));FNP(VARPTR(C$));FNF(0);B$;C$'],
}
MACHINES = ("Philips_VG_8020", "zerobas_MSX1_EU")


def run(machine, keys):
    progs = []
    for k in keys:
        first = [ln for ln in ROWS[k] if re.match(r"1 (CLEAR|MAX)", ln)]
        progs.append(("direct", ["NEW", *first, *DEFS, *(ln for ln in ROWS[k] if ln not in first), "RUN", ""]))
    out = omsx_repl.run_cases(machine, progs, batch=False)
    texts = [(r or "NO READING").split("RUN", 1)[-1].replace("Ok", "") for r in out]
    return [" ".join(re.split(r"(?:\bZB\s+)?color +auto", t)[0].split()) for t in texts]


def main():
    keys = sys.argv[1:] or list(ROWS)
    with ThreadPoolExecutor(2) as pool:
        ref, ours = [f.result() for f in [pool.submit(run, m, keys) for m in MACHINES]]
    bad = 0
    for k, a, b in zip(keys, ref, ours):
        ok = a == b and bool(re.search(r"\d", a)) and "NO READING" not in a
        bad += not ok
        print(f"{k:8s} {'ok  ' if ok else 'DIFF'} VG-8020 [{a}]" + ("" if ok else f"  zerobas [{b}]"))
    print("PASS: strings lie where the VG-8020 puts them" if not bad else f"FAIL: {bad} row(s)")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
