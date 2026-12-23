#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""When memory gets tight for CLEAR and MAXFILES (gate: memedge-acceptance), against the VG-8020.

CLEAN-ROOM: typed BASIC and small programs; the screen is what is compared.

    python3 -u probes/basic/basic_probe_memedge.py [ROW...]

STKTOP = HIMEM - 2 - 267 * (MAXFILES + 1) - the string space. CLEAR wants 160 bytes from the program's end to it,
MAXFILES 139. The `c` and `m` rows type a HIMEM just at and just below that edge (and raise it again before reading:
an expression needs room too), the
`for` and `gosub` rows one where the last FOR (150 bytes free) or GOSUB (134) just fits; the others look at what a refused
statement leaves (the `o-` rows: from inside a GOSUB or a FOR): the files are closed and the GOSUB stack is empty, all the rest is as it was.
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_repl  # noqa: E402

SHOW = 'PRINT 1+1;FRE(0);FRE("");PEEK(&HF85F);PEEK(&HF674)+256*PEEK(&HF675)'
RAISE = ["PRINT 7", "CLEAR200,&HF380", SHOW]
CELLS = "PRINT A;PEEK(&HF85F);PEEK(&HF674)+256*PEEK(&HF675)"


def clear(files, strings, himem):
    return [f"MAXFILES={files}", f"CLEAR{strings},{himem}", *RAISE]


def maxfiles(files, strings, himem):
    return [f"CLEAR{strings},{himem}", f"MAXFILES={files}", *RAISE]


ROWS = {
    "c0": clear(0, 200, 33400), "c0-": clear(0, 200, 33399),
    "c1": clear(1, 200, 33667), "c1-": clear(1, 200, 33666),
    "c5": clear(5, 200, 34735), "c5-": clear(5, 200, 34734),
    "c500": clear(1, 500, 33967), "c500-": clear(1, 500, 33966),
    "m2": maxfiles(2, 200, 33913), "m2-": maxfiles(2, 200, 33912),
    "m5": maxfiles(5, 200, 34714), "m5-": maxfiles(5, 200, 34713),
    "m15": maxfiles(15, 200, 37384), "m15-": maxfiles(15, 200, 37383),
    "same": maxfiles(1, 200, 33667),
    "prog": ["10 REM A LINE THAT TAKES ROOM", "CLEAR200,33695", "CLEAR200,33696", *RAISE],
    "prog2": ["10 REM A LINE THAT TAKES ROOM", "CLEAR200,&H8400", "MAXFILES=2", SHOW],
    "big": ["CLEAR30000", SHOW], "big2": ["CLEAR27000", "MAXFILES=9", SHOW, "MAXFILES=3", SHOW],
    "keeps": ["CLEAR500", "MAXFILES=3", "NEW", SHOW, "MAXFILES=0", SHOW, "CLEAR", SHOW],
    "vars": ["CLEAR200,&H8800", 'A=5:B$="X"', "MAXFILES=15", CELLS, "PRINTB$"],
    "trap": ["1 CLEAR200,&H8800", "5 A=5:ONERRORGOTO40", "10 MAXFILES=15", "20 END", '40 PRINT"T";ERR;ERL', "RUN", CELLS],
    "file": ["1 CLEAR200,&H8800", '2 OPEN"LPT:"FOROUTPUTAS#1:A=5', "10 MAXFILES=15", "RUN", 'OPEN"LPT:"FOROUTPUTAS#1', CELLS],
    "cfile": ["1 CLEAR200,&H8800", '2 OPEN"LPT:"FOROUTPUTAS#1:A=5', "10 CLEAR900", "RUN", 'OPEN"LPT:"FOROUTPUTAS#1', CELLS],
    "cont": ["1 CLEAR200,&H8800:A=6:STOP", '2 PRINT"C";A', "RUN", "MAXFILES=15", "CONT"],
    "ccont": ["1 CLEAR200,&H8800:A=6:STOP", '2 PRINT"C";A', "RUN", "CLEAR900", "CONT"],
    "gosub": ["1 CLEAR200,&H8800:GOSUB5", '2 PRINT"BACK":END', "5 ONERRORGOTO7", "6 MAXFILES=15", "7 RETURN", "RUN"],
    "cgosub": ["1 CLEAR200,&H8800:GOSUB5", '2 PRINT"BACK":END', "5 ONERRORGOTO7", "6 CLEAR900", "7 RETURN", "RUN"],
    "rgosub": ["1 CLEAR200,&H8800:A=5:GOSUB5", '2 PRINT"BACK":END', "5 ONERRORGOTO7", "6 CLEAR30000", '7 PRINTA:RETURN', "RUN", CELLS],
    "rfile": ["1 CLEAR200,&H8800", '2 OPEN"LPT:"FOROUTPUTAS#1:A=5', "10 CLEAR30000", "RUN", 'OPEN"LPT:"FOROUTPUTAS#1', CELLS],
    "defint": ["CLEAR200,&H8800", "DEFINTA-Z", "MAXFILES=15", "A=1.5", CELLS],
    "comma": ["CLEAR200,&H8800", "A=5", "MAXFILES=15,2", CELLS],
    "over": ["CLEAR200,&H8800", "A=5", "MAXFILES=16", CELLS],
    "runs": ["1 CLEAR200,34100", '2 A$="AB":FORI=1TO3:B$=B$+A$:NEXT:PRINTB$;1/3;FRE("")', "RUN", "PRINT(1+(2+(3+4)))*2"],
    "chan": ["MAXFILES=2", "PRINTVARPTR(#0);VARPTR(#1);VARPTR(#2)", "CLEAR300,&HC000", "PRINTVARPTR(#0);VARPTR(#2)", "MAXFILES=1",
             "PRINTVARPTR(#1)"],
}
FILL = "1 DIMZ%(60):I=0:J=0:K=0:L=0:M=0"
FREE = 'ERASEZ%:PRINT"F"'
FORS = [f"{n} FOR{v}=1TO2" for n, v in enumerate("IJKLM", 2)]
SUBS = [f"{n} GOSUB{n + 1}" for n in range(2, 10)]


def frames(himem, *lines):
    """An array fills the memory; the last frame just fits or does not: the line the error names."""
    return [FILL, *lines, f"CLEAR200,{himem}", "RUN"]


for _name, _at, _lines in (
        ("for3", 33970, FORS[:3] + ["5 " + FREE]), ("for5", 34042, FORS + ["7 " + FREE]),
        ("gosub4", 33928, SUBS[:4] + ["6 " + FREE]), ("gosub8", 33992, SUBS + ["10 " + FREE]),
        ("forgo", 34024, FORS[:4] + ["6 GOSUB7", "7 " + FREE]), ("gofor", 33962, SUBS[:4] + ["6 FORI=1TO2", "7 " + FREE])):
    ROWS[_name], ROWS[_name + "-"] = frames(_at, *_lines), frames(_at - 1, *_lines)
# What an Out of memory inside a GOSUB leaves: the handler goes on at line 9; a second error says the stack was emptied.
HANDLER = ["7 E=E+1:IFE>1THENPRINT\"EMPTY\";ERR:END:ELSERESUME9", "9 RETURN"]


def oom(statement, first="", himem=34050):
    return [f"1 DIMZ%(60):E=0:B=0:ONERRORGOTO7{first}", "2 GOSUB4", '3 PRINT"BACK";E:END', "4 " + statement, *HANDLER,
            f"CLEAR200,{himem}", "RUN"]


ROWS |= {
    "o-expr": oom("B=" + "(" * 60 + "1" + ")" * 60), "o-dim": oom("DIMX(500)"), "o-auto": oom("A(1)=1:B(1)=1:C(1)=1:D(1)=1"),
    "o-fn": oom("B=FNA(1)", ":DEFFNA(X)=FNA(X)+1"), "o-clear": oom("CLEAR30000"), "o-err7": oom("ERROR7"),
    "o-str": oom("A$=STRING$(250,65)"),
    "o-for": [ln.replace("GOSUB4", "FORI=1TO2").replace("9 RETURN", '9 NEXT:PRINT"N"') for ln in oom("DIMX(500)") if ln[0] != "3"],
    "o-rec": ["5 E=0:D=0:ONERRORGOTO900", "50 GOSUB800", '70 PRINT"T";E:RETURN', "800 D=D+1:GOSUB800",
              '900 E=E+1:IFE>1THENPRINT"EMPTY";ERR:END:ELSERESUME70', "CLEAR200,34050", "RUN"],
}
MACHINES = ("Philips_VG_8020", "zerobas_MSX1_EU")


def reading(a):
    machine, key = a
    text = omsx_repl.run_cases(machine, [("direct", ["NEW", *ROWS[key], ""])], batch=False)[0] or "NO READING"
    text = re.split(r"color +auto", text)[0]
    return " ".join(re.sub(r"\b(Ok|ZB)\b", "", text).split())[-250:]


def main():
    keys = sys.argv[1:] or list(ROWS)
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(reading, [(m, k) for m in MACHINES for k in keys]))
    bad = 0
    for k, a, b in zip(keys, got, got[len(keys):]):
        ok = a == b and "NO READING" not in a and bool(a)
        bad += not ok
        print(f"{k:7s} {'ok  ' if ok else 'DIFF'} VG-8020 [{a}]" + ("" if ok else f"\n        zerobas      [{b}]"))
    print("PASS: tight memory as on the VG-8020" if not bad else f"FAIL: {bad} of {len(keys)} rows")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
