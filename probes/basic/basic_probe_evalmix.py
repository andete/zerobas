#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Expressions that mix strings and numbers: the value, or which error comes first.

CLEAN-ROOM: typed BASIC in, the text BASIC prints out, on every machine.

    python3 -u probes/basic/basic_probe_evalmix.py MACHINE
    python3 -u probes/basic/basic_probe_evalmix.py --gate

Each expression is used three ways: PRINT, V= and V$=. --gate runs zerobas and compares with the VG-8020's
answers recorded in evidence/evalmix_run.out; every row must be equal.
"""
import os, re, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REFERENCE, OURS, JOBS, PER = "Philips_VG_8020", "zerobas_MSX1_EU_DISK", 3, 21
RECORD = os.path.join(REPO, "evidence", "evalmix_run.out")
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402
E = r'''
"A"+1|1+"A"|"A"-1|"A"*1|1*"A"|"A"^2|2^"A"|"A"\1|"A"MOD1|1MOD"A"|"A"AND1|1AND"A"|1OR"A"|"A"IMP1|NOT"A"|-"A"|+"A"|-A$|+A$|--A$
"A"=1|1="A"|"A"="A"|"A"="A"=-1|"A"="B"-1|"A"="B"+1|"A"="B"*2|"A"="A"AND1|1+"A"="A"|2*"A"="A"|"A"+"B"="AB"|"AB"="A"+"B"|"AB"="A"+"B"=-1|("A"="A")+1|("A")+1|("A")+"B"|(("A"))="A"|("A"+"B")="AB"
"A"+1/0|1/0+"A"|"A"-1/0|"A"*(1/0)|"A"=1/0|1=("A"+1/0)|"A"AND1/0|1AND"A"+1/0|-("A"+1/0)|NOT("A"=1/0)|LEN("A"+1/0)|LEN(1+1/0)
LEN(1)|LEN("A"+"B")|LEN(("A"))|LEN("A"="B")|ASC(1)|VAL(1)|SQR("A")|SQR("4"+1)|ABS("A")|CHR$("A")|STR$("A")|STR$("A"="A")|LEFT$(1,1)|LEFT$("AB","A")|LEFT$("AB"=1,1)|LEFT$(A$=A$,1)|INSTR("AB","B")|INSTR("AB",1)|INSTR(1,"AB",1)|INSTR(1)|STRING$(2,"A"="A")|STRING$(2,"AB")|STRING$("A",2)
A$+B|B+A$|A$(1)+B|B+A$(1)|A$=B|B=A$|A$+|+A$+B$|A$+B$+|A$+*B|A$*|A$=|=A$|(A$|(A$+|A$)|(A$+1|A$ B$|A$ 1|"A""B"|(A$)(B$)|A$+-B$|A$+(B)|A$+NOT B|A$>B$>1|A$>1>B$|1>2>A$
FNS$(1)|FNN(1)+"A"|"A"+FNN(1)|FNS$(1)+1|FNN("A")|FNS$("A")|FNN(1/0)|USR("A")+1|PEEK("A")|A("A")|A$("A")|A(1)+A$(1)|VARPTR(A$)+"A"|INKEY$+1|INKEY$=1|TIME+"A"|"A"+TIME|HEX$("A")|MID$("ABC","A")|MID$(1,1)|RIGHT$("A"+1,1)
1+NOT2|1+NOT2+1|2*NOT1|1+2*NOT1|-NOT1|NOT NOT1|A$+NOT B+1|A$+NOTB+1/0|1-NOT"A"|2^NOT1|"A"=NOT1|B=NOTB|FNT$(1)|FNU(1)|FNT$(1)+"A"|FNU(1)+1|((("A")))+("B")|"A"+("B"="B")|("A"+"B"="AB")+1|"A"<"B"AND"C">"B"|"A"<"B"+1=2|USR1("A")|("A"|"A")|"A"=|"A"+|"A"+)|LEN"A"|LEN("A"|LEN("A",1)|LEFT$("AB"|LEFT$("AB")|LEFT$("AB",1|CHR$(65|CHR$65|MID$("AB")|STRING$(2)|HEX$(|VAL("1"+1)|FRE("A"="B")>0|FRE("A"+1)|POS("A"+1)|POS("A"=1)|INSTR("A"="A","B","B")|INSTR(1,1,"B")|INSTR(1/0,"A")|FNV$("1")|FNV$("1")="1Q"|FNW$("1","2")|FNX("a")|FNX("b")|FNY$("1","2")|FNV$("1"+"2")+FNV$("3")
1+"A"+|1+"A"+)|1-"A"+|2*"A"+|1+"A"+(1/0)|1-"A"+(1/0)|2*"A"+(1/0)|2/"A"+(1/0)|2^"A"+(1/0)|2\"A"+(1/0)|2MOD"A"+(1/0)|-"A"+(1/0)|1+"A"+"B"+(1/0)|1+"A"*(1/0)|1+"A"+1+(1/0)
'''.strip().replace("\n", "|").split("|")
USES = {"PRINT": "PRINT {};", "V=": "V={}:PRINT V;", "V$=": "V$={}:PRINT V$;"}
SETUP = ['CLEAR 500:DIM A(3),A$(3):A$="Q":B$="R":B=2:A$(1)="E":ON ERROR GOTO 900',
         'DEF FNS$(X)="S"+STR$(X):DEF FNN(X)=X+1:DEF FNT$(X)=X:DEF FNU(X)="A":DEF FNV$(P$)=P$+"Q"',
         'DEF FNW$(P$,Q$)=P$+Q$+P$:DEF FNX(P$)=P$="a":DEF FNY$(P$,Q$)=Q$+LEFT$(P$+Q$,1):CLS']
# `A$+NOT B`: the VG-8020 forgets the join and prints -3, but an assignment of it derails its program.
ROWS = [(u, e) for u in USES for e in E if u == "PRINT" or "+NOT" not in e or "$" not in e]


def prog(rows):
    """One line per row: `[number|answer]`. An error prints its number there and goes on behind the row."""
    lines = SETUP + [f'PRINT"[{i}|";:{USES[u].format(e)}:PRINT"]"' for i, (u, e) in rows]
    return lines + ["END"] * (89 - len(lines)) + ['PRINT"E";ERR;"]";:RESUME NEXT']


def run(mach):
    """-> {row number: the answer, blanks squeezed}"""
    rows = list(enumerate(ROWS))
    parts, out = [rows[k:k + PER] for k in range(0, len(rows), PER)], {}

    def some(mine):
        for raw in omsx_repl.run_cases(mach, [("stored", prog(p)) for p in mine], batch=False, run_gap=8.0):
            for i, v in re.findall(r"\[(\d+)\|([^\]]*)\]", "".join((raw or "").split("\n"))):
                out.setdefault(int(i), " ".join(v.split()))
    with ThreadPoolExecutor(JOBS) as ex:
        list(ex.map(some, [parts[k::JOBS] for k in range(JOBS)]))
    return out


def main():
    gate = sys.argv[1] == "--gate"
    got = run(OURS if gate else sys.argv[1])
    if not gate:
        print(f"== {sys.argv[1]}")
        for i, (u, e) in enumerate(ROWS):
            print(f"{u}\t{e}\t{got.get(i, '<none>')}")
        return 0
    want = {tuple(f[:2]): f[2] for f in (ln.rstrip("\n").split("\t") for ln in open(RECORD)) if len(f) == 3}
    bad = 0
    for i, row in enumerate(ROWS):
        g, w = got.get(i, "<none>"), want.get(row, "<not recorded>")
        if g != w:
            bad += 1
            print(f"  DIFFERS {row[0]} {row[1]}: zerobas {g}, VG-8020 {w}")
    print(f"{'PASS' if not bad else 'FAIL'}: {len(ROWS) - bad} of {len(ROWS)} rows equal")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
