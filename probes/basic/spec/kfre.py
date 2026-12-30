#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of FRE and FN (docs/keywords/FRE.md, FN.md; docs/spec-method.md §3a): one BASIC program a word, from a disk's AUTOEXEC.BAS or a tape,
with ON ERROR and a CLEAR before each case, so that the variables are E, V, B and C and what the case makes. Free memory is measured as the difference with what
`B=FRE(0)` read just before. What is kept: the error and V (-1 before).

    python3 probes/basic/spec/kfre.py [WORD]     both machines, into scratch/KFR_run1.out, and where they differ

Clean room: our own BASIC in; the printer out.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [HERE, os.path.join(ROOT, "probes", "lib")]
import basrun  # noqa: E402
import kauto  # noqa: E402  (its run files: a `# command:` line and JSON)
import kstop  # noqa: E402

RUN = "KFR_run1.out"
MACHINES = kstop.MACHINES


def open_(x):
    """free memory where the expression x reads it, less than `B=FRE(0)`"""
    return ("open", f"B=FRE(0):C={x}:V=B-C")


def within(x):
    """the same where only a small number survives: ~ is a number that is less than 100 by what is in use"""
    return ("within", x.replace("~", "FRE(0)-B+100"))


CASES = {
    "FRE": [("number", f"B=FRE(0):C=FRE({x}):V=B-C") for x in ("0", "1", "-1", "255", "99999", "1.5", "E", "Q")]
    + [("pool", x) for x in ('V=FRE("")', 'V=FRE("ABCDE")', 'A$="AB":V=FRE(A$)', 'V=FRE(CHR$(65))', 'A$=STRING$(100,"A"):V=FRE("")', 'A$="ABC":V=FRE("")', 'A$="AB"+"C":V=FRE("")', 'A$="AB"+"C":A$="":V=FRE("")',
                             'A$="AB"+"C":B$=A$:V=FRE("")', 'A$="AB"+"C":A$=A$+"D":V=FRE("")', 'DIMA$(3):A$(1)="AB"+"C":V=FRE("")', 'B=FRE(0):A$="AB"+"C":C=FRE(0):V=B-C', 'V=FRE("")-FRE("")')]
    + [("store", f"B=FRE(0):{x}:C=FRE(0):V=B-C") for x in ("A=1", "A%=1", "A!=1", 'A$="A"', "DIMZ(0)", "DIMZ(9)", "DIMZ%(9)", "DIMZ!(9)", "DIMZ$(9)", "DIMZ%(1,2)", "Z(1)=1", "C=1", "DEFFNA(X)=X", "DEFFNA=1",
                                                      "DIMZ(9):ERASEZ", "FORI%=1TO2", "FORI=1TO2", "FORI!=1TO2", "DEFUSR9=1")]
    + [open_(x) for x in ("(FRE(0))", "((FRE(0)))", "-(-FRE(0))", "ABS(FRE(0))", "INT(FRE(0))", "ABS(INT(FRE(0)))", "0+FRE(0)", "0!+FRE(0)", "0#+FRE(0)", "FRE(0)+0", "0+0+FRE(0)", "0+0*FRE(0)+FRE(0)", "1*FRE(0)",
                          "B-B+FRE(0)", "0+(FRE(0))", "0+ABS(FRE(0))", "VAL(STR$(FRE(0)))", "0OR FRE(0)", "FRE(0)OR 0", "FRE(FRE(0))", "FRE((0))", "0-(0-FRE(0))", "FRE(0)^1", "(0>1)+FRE(0)")]
    + [within(x) for x in ("V=LEN(LEFT$(L$,~))", "V=LEN(RIGHT$(L$,~))", "V=201-LEN(MID$(L$,~))", "V=LEN(MID$(L$,1,~))", 'V=INSTR(~,L$,"A")', 'V=INSTR(M$,CHR$(~))+59', 'V=INSTR(1,M$,CHR$(~))+59',
                           'V=LEN(STRING$(~,"A"))', "V=ASC(STRING$(2,~))", "V=LEN(SPACE$(~))", "V=ASC(CHR$(~))", 'V=ASC(MID$("A"+CHR$(~),2))', "V=(~)", "V%=~:V=V%", "V!=~:V=V!")]
    + [within(x) for x in ('V=1:FORI=40TO90:B=FRE(0):V=V-I*(CHR$(I)=CHR$(~)):NEXT', "FORI=1TO~:NEXT:V=I-1", "FORI=0TO1STEP~:NEXT:V=I", "FORI=~TO1:NEXT:V=I-1", "DIMZ%(200):FORI=0TO200:Z%(I)=I:NEXT:B=FRE(0):V=Z%(~)",
                           "DIMZ%(200,1):FORI=0TO200:Z%(I,1)=I:NEXT:B=FRE(0):V=Z%(~,1)", "DIMZ%(1,200):FORI=0TO200:Z%(1,I)=I:NEXT:B=FRE(0):V=Z%(1,~)", "DIMZ%(200):B=FRE(0):Z%(~)=1:FORI=0TO200:V=V+I*Z%(I):NEXT:V=V+1")]
    + [("function", x.replace("~", "FRE(0)-B+100")) for x in ("DEFFNA=~:B=FRE(0):V=FNA", "DEFFNA(X)=~:B=FRE(0):V=FNA(1)", "DEFFNA(X)=X:B=FRE(0):V=FNA(~)", "DEFFNA(X,Y)=X:B=FRE(0):V=FNA(~,2)",
                           "DEFFNA(X,Y)=Y:B=FRE(0):V=FNA(2,~)", "DEFFNA(X,Y,Z)=Z:B=FRE(0):V=FNA(2,3,~)", "DEFFNA(X%)=X%:B=FRE(0):V=FNA(~)", "DEFFNA(X)=~:DEFFNB(X)=FNA(X):B=FRE(0):V=FNB(1)",
                           "DEFFNA(X)=X:DEFFNB(X)=X:B=FRE(0):V=FNA(FNB(~))", "DEFFNA(X)=X:DEFFNB(X)=FNA(~):B=FRE(0):V=FNB(1)", "DEFFNA(X)=(~):B=FRE(0):V=ABS(FNA(1))")]
    + [("statement", x.replace("~", "FRE(0)-B+100")) for x in ("POKE&HD000,~:V=PEEK(&HD000)", "VPOKE16000,~:V=VPEEK(16000)", "VPOKE15900+~,77:FORI=0TO20:V=V-I*(VPEEK(15980+I)=77):VPOKE15980+I,0:NEXT:V=V+81", "IF~=104THENV=104",
                           "GOSUB95", "ON~-100GOSUB91,92,93,94,96", "LOCATE~-80:V=POS(0)+80", "LOCATE0,~-90:V=CSRLIN+90:LOCATE0,0", "TIME=~:V=TIME",
                           "COLOR~-90:V=PEEK(&HF3E9)+90:COLOR15", "COLOR15,~-90:V=PEEK(&HF3EA)+90:COLOR15,4", "KEY1,CHR$(~):V=PEEK(&HF87F)", "PRINTTAB(~-80);:V=POS(0)+80:PRINT", "PRINTSPC(~-80);:V=POS(0)+80:PRINT",
                           "BASE(16)=64*(~):V=BASE(16)/64", "VDP(7)=~:V=VDP(7)", "B$=L$:MID$(B$,~)=CHR$(66):V=INSTR(B$,CHR$(66))")]
    + [("form", x) for x in ("V=FRE", "V=FRE()", "V=FRE(0,1)", "V=FRE(1/0)", 'V=FRE("","")', "V=FRE 0", "V$=FRE(0)", "FRE(0)=1", "V=FRE(0")],
    "FN": [("value", x) for x in ("DEFFNA(X)=X*X+1:V=FNA(3)", "DEFFNA=7:V=FNA", "DEFFNA%(X)=X+.7:V=FNA%(1)", "DEFFNA!(X)=X/3:V=FNA!(1)", "DEFFNA#(X)=X/3:V=FNA#(1)", 'DEFFNA$(X)="AB":V=LEN(FNA$(1))',
                                  "DEFFNA(X%)=X%:V=FNA(1.7)", "DEFFNA(X!)=X!:V=FNA(1/3)", 'DEFFNA$(X$)=X$+"!":V=LEN(FNA$("AB"))', "DEFFNA(X$)=LEN(X$):V=FNA(\"ABC\")", "DEFFNAB(X)=X:V=FNABC(4)", "DEFFNA(XYZ)=XY:V=FNA(4)",
                                  "A=9:DEFFNA(X)=X:V=FNA(4)+A", "DIMA(3):A(1)=9:DEFFNA(X)=X:V=FNA(1)+A(1)", "DEF FN A(X)=X:V=FN A(4)", "DEFFNA(X)=X:V=-FNA(4)*2", "DEFFNA(X)=X:DEFFNA(X)=X+1:V=FNA(4)",
                                  "DEFFNA(X)=X:DEFFNA%(X)=X+1:V=FNA(4)*10+FNA%(4)", 'DEFFNA$(X)="A:B":V=LEN(FNA$(1))', "DEFFNA(X,Y,Z)=X*100+Y*10+Z:V=FNA(1,2,3)", "DEFFNA(X)=TIME*0+X:V=FNA(4)", "DEFFNA%(X)=X:V=FNA%(40000)")]
    + [("private", x) for x in ("X=5:DEFFNA(X)=X+1:V=FNA(2)*10+X", "X=5:DEFFNA(X)=X/0:V=FNA(2):V=X", "Y=3:DEFFNA(X)=X+Y:V=FNA(2)", "X%=5:DEFFNA(X)=X+X%:V=FNA(2)", "DEFFNA(X)=X:V=VARPTR(X)-VARPTR(C)",
                                "DEFFNA(X,Y)=0:V=VARPTR(Y)-VARPTR(X)", "X=5:DEFFNA(X)=X:V=X", "DEFFNA(X)=X:V=X", "X=5:DEFFNA(X)=X:V=FNA(X+1)", "X=1:Y=2:DEFFNA(X,Y)=X*10+Y:V=FNA(Y,X)", "DEFFNA(X)=Y:Y=8:V=FNA(1)",
                                "DEFFNA(X,X)=X:V=FNA(1,2)", 'X$="Q":DEFFNA$(X$)=X$+X$:V=LEN(FNA$("AB"))*10+LEN(X$)')]
    + [("nested", x) for x in ("DEFFNA(X)=X+1:V=FNA(FNA(FNA(1)))", "DEFFNA(X)=X+1:DEFFNB(X)=FNA(X*2)+X:V=FNB(5)", "DEFFNA(X)=X+Y:DEFFNB(Y)=FNA(1):Y=7:V=FNB(5)", "DEFFNA(X)=FNA(X):V=FNA(1)", "DEFFNA=FNA:V=FNA",
                               'DEFFNA$(X$)=X$+"A":V=LEN(FNA$(FNA$("B")))')]
    + [("missing", x) for x in ("V=FNZ(1)", "V=FNZ", "DEFFNA(X)=X:CLEAR500:GOSUB60:V=FNA(1)", "DEFFNA(X)=X:V=FNA%(1)", "V=FNZ(1/0)", 'V=FNZ("A")', "V$=FNZ(1)", "B=FRE(0):V=FNZ(1):C=FRE(0):V=B-C", "Z=1:V=FNZ(1)")]
    + [("arguments", x) for x in ("DEFFNA(X)=X:V=FNA(1,2)", "DEFFNA(X)=X:V=FNA", "DEFFNA(X)=X:V=FNA()", "DEFFNA=7:V=FNA(1)", "DEFFNA(X,Y)=X:V=FNA(1)", 'DEFFNA(X)=X:V=FNA("A")', "DEFFNA(X$)=1:V=FNA(1)", "DEFFNA(X)=X:V=FNA(1/0)",
                                  "DEFFNA$(X)=\"A\":V=FNA$(1)", "DEFFNA(X)=\"A\":V=FNA(1)", "DEFFNA$(X)=X:V$=FNA$(1)", "DEFFNA(X%)=X%:V=FNA(40000)", "DEFFNA(A,B,C,D,F,G,H,I,J)=J:V=FNA(1,2,3,4,5,6,7,8,9)",
                                  "DEFFNA(A,B,C,D,F,G,H,I,J,K)=J:V=E:V=FNA(1,2,3,4,5,6,7,8,9,10)")]
    + [("define", x) for x in ("DEFFNA(X)=X+*2:V=E:V=FNA(1)", "DEFFNA(X)=1/0:V=E:V=FNA(1)", "DEFFN1(X)=X:V=E", "DEFFN=1:V=E", "DEFFN:V=E", "DEFFNA(X:V=E", "DEFFNA(X)X:V=E", "DEFFNA(X)=:V=E:V=FNA(1)", "DEFFNA()=1:V=E:V=FNA",
                               "DEFFNA(1)=1:V=E", "DEFFNA(X,)=1:V=E", "DEFFNA(X)=X)+1:V=E:V=FNA(1)", "DEFFNA(X)=X,5:V=E:V=FNA(1)", "DEFFNA:V=E:V=FNA", "DEFFNA(X)X:V=E:V=FNA(1)", "DEFFNA 5:V=E:V=FNA", "DEFFNA(C(1))=1:V=E:V=FNA(1)", "DEFFNA(Z(1))=1:V=VARPTR(Z(1))-VARPTR(Z(0))",
                               "DEFFNA(Z(11))=1:V=E", "FNA(1)=5:V=E", "LETFNA=5:V=E", "DEFA=5:V=E", "V=FN", "V=FN1(1)", "DEFFNA(X)=X:V=FNA(1")]
    + [("memory", x) for x in ("B=FRE(0):DEFFNA(X)=X:V=FNA(1):C=FRE(0):V=B-C", "B=FRE(0):DEFFNA=1:V=FNA:C=FRE(0):V=B-C", 'B=FRE(0):DEFFNA$(X$)=X$:C=LEN(FNA$("A")):C=FRE(0):V=B-C', "B=FRE(0):DEFFNA%(X%)=1:C=FRE(0):V=B-C",
                               "X=1:DEFFNA(X)=X:B=FRE(0):DEFFNA(X)=X+1:C=FRE(0):V=B-C", "DEFFNA(X)=FRE(0):B=FRE(0):C=FNA(1):V=B-C", "DEFFNA=FRE(0):B=FRE(0):C=FNA:V=B-C", "DEFFNA(X,Y)=FRE(0):B=FRE(0):C=FNA(1,2):V=B-C",
                               "DEFFNA(X)=FRE(0):DEFFNB(X)=FNA(X):B=FRE(0):C=FNB(1):V=B-C", "DEFFNA(X%)=FRE(0):B=FRE(0):C=FNA(1):V=B-C", "DEFFNA(X$)=FRE(0):B=FRE(0):C=FNA(\"A\"):V=B-C")],
}
OUTPUTS = ["err", "value"]


def before(law):
    """what a case of this law starts with"""
    return 'M$="' + "".join(map(chr, range(60, 110))) + '":L$=STRING$(200,"A"):I=0:B=FRE(0):' if law in ("within", "statement") else ""


def program(word, part):
    """the BASIC program of one part of a word's cases"""
    out = ["10 CLEAR500,&HCFFF:SCREEN0:WIDTH37:KEYOFF:GOTO100", '60 ONERRORGOTO90:E=0:V=-1:B=0:C=0:RETURN', "70 LPRINTE;V:RETURN", "90 E=ERR:RESUMENEXT", "95 V=FRE(0)-B+100:RETURN", "96 V=100:RETURN"] + [f"{n} V={n + 5}:RETURN" for n in (91, 92, 93, 94)]
    for i, (law, s) in enumerate(part):
        first = before(law)
        out += [f"{100 + 5 * i} CLEAR500:GOSUB60", f"{101 + 5 * i} {s}", f"{102 + 5 * i} GOSUB70"] + ([f"{100 + 5 * i} CLEAR500:GOSUB60:{first[:-1]}"] if first else [])
    return out + [f'{100 + 5 * len(part)} LPRINT"END":CLS:END']


def measure(job):
    who, word, part = job
    a = basrun.one(dict(MACHINES)[who], program(word, part), {}, 110)
    rows = [r.split() for r in a.printer if r.strip() and r.strip() != "END"]
    if a.error or len(rows) != len(part):
        raise SystemExit(f"kfre: {who} {word}: {len(rows)} of {len(part)} cases; {a.error} {a.screen[-6:]} {a.printer[-3:]}")
    return [{"err": int(r[0]), "value": int(float(r[1])) if float(r[1]) == int(float(r[1])) else float(r[1])} for r in rows]


def everything(whos):
    jobs = [(w, k, CASES[k][i:i + 60]) for w in whos for k in CASES for i in range(0, len(CASES[k]), 60)]
    out = {}
    with ThreadPoolExecutor(8) as ex:
        for (w, k, _), got in zip(jobs, ex.map(measure, jobs)):
            out.setdefault((w, k), []).extend(got)
    return out


def live_copy(run_file, td):
    """tools/spec_live.py's hook: zerobas measured again, into a copy of the run file; the reference's side stays as committed."""
    data = kauto.read(run_file)
    for (who, word), got in everything(["zb"]).items():
        if got != data[word][who]:
            print(f"  live {os.path.basename(run_file)} {word}: zerobas CHANGED since the committed run")
        data[word][who] = got
    live = os.path.join(td, os.path.basename(run_file))
    kauto.write(live, data, __file__)
    return live


def load(run=RUN):
    data = kauto.read(os.path.join(ROOT, "evidence", run))
    return {who: [NS(src=k, id=f"KFR {k} {i}", kw=k, law=law, text=s, **data[k][who][i]) for k, ss in CASES.items() for i, (law, s) in enumerate(ss)] for who in ("ref", "zb")}


def main(argv):
    got = everything([w for w, _ in MACHINES])
    kauto.write(os.path.join(ROOT, "scratch", RUN), {k: {w: got[w, k] for w, _ in MACHINES} for k in CASES}, __file__)
    for k in argv or CASES:
        for i, (_, s) in enumerate(CASES[k]):
            a, b = got["ref", k][i], got["zb", k][i]
            print(f"{k} {i:3d} {s:66s} {a['err']:3d} {a['value']}" + ("" if a == b else f"   << zerobas {b}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
