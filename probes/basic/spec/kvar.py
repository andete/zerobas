#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of VARPTR and USR (docs/keywords/VARPTR.md, USR.md; docs/spec-method.md §3a): one BASIC program a word, from a disk's AUTOEXEC.BAS or
a tape, with ON ERROR and a CLEAR before each case, so that the variables are E, V and what the case makes. An address is measured as its distance from another
variable's. USR calls small routines of our own at $D000, which only change or count what they are given. What is kept: the error and V (-1 before).

    python3 probes/basic/spec/kvar.py [WORD]     both machines, into scratch/KVA_run1.out, and where they differ

Clean room: our own BASIC and machine code in; the printer out. No memory of the machine is read.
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

RUN = "KVA_run1.out"
MACHINES = kstop.MACHINES
# our own routines: what USR0 to USR6 call
ROUTINES = [
    (0xD000, "C9"),  # only returns
    (0xD010, "2A F8 F7 23 22 F8 F7 C9"),  # adds 1 to an integer
    (0xD020, "21 34 12 C9"),  # leaves a number in HL
    (0xD030, "3E 02 32 63 F6 C9"),  # a string becomes the integer that is its descriptor's address
    (0xD040, "21 A0 D0 22 F8 F7 3E 03 32 63 F6 C9"),  # the result is our own string "XYZ" at $D0A0
    (0xD050, "21 B0 D0 34 C9"),  # counts the calls at $D0B0
    (0xD060, "C9 2A F8 F7 23 22 F8 F7 C9"),  # one byte further on it adds 1
    (0xD0A0, "03 A4 D0 00 58 59 5A"),
]
CASES = {
    "VARPTR": [("simple", x) for x in ("V=VARPTR(V)-VARPTR(E)", "A=1.5:V=VARPTR(A)-VARPTR(V)", "A%=3:B=1:V=VARPTR(B)-VARPTR(A%)", "A!=3:B=1:V=VARPTR(B)-VARPTR(A!)", "A#=3:B=1:V=VARPTR(B)-VARPTR(A#)",
                                      'A$="AB":B=1:V=VARPTR(B)-VARPTR(A$)', "A%=1:B%=2:V=VARPTR(B%)-VARPTR(A%)", "B%=1:A%=2:V=VARPTR(B%)-VARPTR(A%)", "AB=2:V=VARPTR(AB)-VARPTR(ABC)", "A1=2:V=VARPTR(A1)-VARPTR(E)",
                                      "A%=1:B%=2:SWAPA%,B%:V=VARPTR(B%)-VARPTR(A%)", "A%=1:V=VARPTR(A%):A%=2:V=VARPTR(A%)-V", "A=1:V=VARPTR(A)-VARPTR(A#)")]
    + [("element", x) for x in ("DIMZ(4):V=VARPTR(Z(1))-VARPTR(Z(0))", "DIMZ(4):V=VARPTR(Z(4))-VARPTR(Z(0))", "DIMZ%(4):V=VARPTR(Z%(1))-VARPTR(Z%(0))", "DIMZ!(4):V=VARPTR(Z!(1))-VARPTR(Z!(0))",
                                "DIMZ$(4):V=VARPTR(Z$(1))-VARPTR(Z$(0))", "DIMZ%(3,4):V=VARPTR(Z%(1,0))-VARPTR(Z%(0,0))", "DIMZ%(3,4):V=VARPTR(Z%(0,1))-VARPTR(Z%(0,0))", "DIMZ%(3,4):V=VARPTR(Z%(3,4))-VARPTR(Z%(0,0))",
                                "V=VARPTR(Z%(10))-VARPTR(Z%(0))", "V=VARPTR(Z%(0,1))-VARPTR(Z%(0,0))", "DIMZ%(4),Y%(4):V=VARPTR(Y%(0))-VARPTR(Z%(0))", "DIMZ%(4),Y%(3,3):V=VARPTR(Y%(0,0))-VARPTR(Z%(0))",
                                "DIMZ%(4):V=VARPTR(Z%(2.9))-VARPTR(Z%(0))", "DIMZ%(4):V=VARPTR(Z%(0))-VARPTR(V)")]
    + [("moves", x) for x in ("DIMZ%(4):V=VARPTR(Z%(0)):Q=1:V=VARPTR(Z%(0))-V", "DIMZ%(4):V=VARPTR(Z%(0)):Q%=1:V=VARPTR(Z%(0))-V", 'DIMZ%(4):V=VARPTR(Z%(0)):Q$="A":V=VARPTR(Z%(0))-V',
                              "DIMZ%(4):V=VARPTR(Z%(0)):DIMY%(4):V=VARPTR(Z%(0))-V", "DIMZ%(4),Y%(2):V=VARPTR(Y%(0)):ERASEZ%:V=VARPTR(Y%(0))-V", "A=1:V=VARPTR(A):Q=1:V=VARPTR(A)-V")]
    + [("missing", x) for x in ("V=VARPTR(Q)", "V=VARPTR(Q$)", "Q=1:V=VARPTR(Q%)", "V=VARPTR(Z%(11))", "V=VARPTR(Z%(-1))", "DIMZ%(4):V=VARPTR(Z%(5))", "DIMZ%(4):V=VARPTR(Z%(1,1))", 'V=VARPTR(Z%("A"))')]
    + [("channel", x) for x in ("V=VARPTR(#2)-VARPTR(#1)", "V=VARPTR(#1)-VARPTR(#0)", "V=VARPTR(#1.9)-VARPTR(#1)", "V=VARPTR(#-.9)-VARPTR(#0)", "A%=2:V=VARPTR(#A%)-VARPTR(#1)", "V=VARPTR(#1+1)-VARPTR(#1)",
                                "V=VARPTR(#3)", "V=VARPTR(#255)", "V=VARPTR(#256)", "V=VARPTR(#-1)", "V=VARPTR(#32768)", 'V=VARPTR(#"A")', "V=VARPTR(#1/0)")]
    + [("form", x) for x in ("V=VARPTR(5)", "V=VARPTR()", "V=VARPTR(E,V)", "V=VARPTR", "V=VARPTR(#)", "V=VARPTR(#1,2)", "V=VARPTR E", "V=VARPTR((E))", "V=VARPTR(E+1)", 'V=VARPTR("A")', "V=VARPTR(TIME)",
                             "VARPTR(E)=5", "V$=VARPTR(E)", "V=VARPTR(E")]
    + [("sign", x) for x in ("V=VARPTR(E)<0", "V=VARPTR(#1)<0", "A%=VARPTR(E):V=A%=VARPTR(E)")],
    "USR": [("argument", x) for x in ("V=USR(5)", "V=USR(-3)", "V=USR(32768)", "V=USR(1.5)", "V=USR(1!)", "A%=300:V=USR(A%)", "V=USR(&HFFFF)", "V=USR0(5)", "V=USR(2+3)", "V=USR((5))", "V=USR(1.23456789012345#)")]
    + [("string", x) for x in ('A$="AB":V=USR3(A$)-VARPTR(A$)', 'DIMA$(3):A$(2)="AB":V=USR3(A$(2))-VARPTR(A$(2))', 'V$=USR("ABC"):V=LEN(V$)', 'V$=USR("ABC")+"D":V=LEN(V$)', 'V=USR("AB")',
                               "V$=USR4(1):V=ASC(V$)", "V$=USR4(1):V=LEN(V$)", 'V$=USR4("A"):V=LEN(V$)', "V=USR4(1)", "V$=USR(1)", "V=LEN(USR4(1))")]
    + [("result", x) for x in ("V=USR1(5)", "V=USR1(-3)", "V=USR1(32767)", "V=USR2(5)", "V=USR2(1.5)", "V=USR1(5)+USR1(6)", "V=USR1(USR1(5))", "V=-USR1(5)", "V=USR1(2)*3", "V=USR(5)^2")]
    + [("once", x) for x in ("V=USR5(1):V=PEEK(&HD0B0)", "V=USR5(1)+USR5(1):V=PEEK(&HD0B0)", 'V=USR5(1)+"A"', "V=USR5(1,2)", "V=USR5(1", "V$=USR5(1)", "USR5(1)")]
    + [("define", x) for x in ("V=USR9(1)", "DEFUSR9=&HD010:V=USR9(4)", "DEFUSR9=53264:V=USR9(4)", "DEFUSR9=-12272:V=USR9(4)", "DEFUSR9=53344.9:V=USR9(4)", "DEFUSR9=-12191.1:V=USR9(4)", "DEF USR 9=&HD010:V=USR9(4)",
                               "DEFUSR9=&HD010:V=USR 9(4)", "DEFUSR9=&HD010:CLEAR300:V=USR9(4)", "DEFUSR0=&HD010:V=USR(4)", "DEFUSR9=65535", "DEFUSR9=-1", "DEFUSR9=65536", "DEFUSR9=70000", "DEFUSR9=-32768",
                               "DEFUSR9=-32769", 'DEFUSR9="A"', "DEFUSR9=1/0")]
    + [("form", x) for x in ("V=USR()", "V=USR(1,2)", "V=USR", "V=USR+1", "V=USR1", "V=USR 5", "V=USR12(3)", "V=USR10(3)", "V=USRA(3)", "DEFUSR", "DEFUSR9", "DEFUSR9=", "DEFUSR9 5", "DEFUSR10=5", "DEFUSRA=5",
                             "DEFUSR9=5,6", "DEFUSR(1)=5", "USR=5", "DEFUSR9=&HD000,DEFUSR=1", 'V=USR1("A"', "V=USR9(1/0)", "V=USR9()")],
}
OUTPUTS = ["err", "value", "calls"]


def program(word, part):
    """the BASIC program of one part of a word's cases; slot 9 starts as the machine has it, at &H475A"""
    out = ["10 CLEAR300,&HCFFF:MAXFILES=2:SCREEN0:WIDTH37:KEYOFF", '20 READA$:IFA$="E"THEN100', '30 READB$:IFB$="E"THEN20', '40 POKEVAL("&H"+A$),VAL("&H"+B$):A$=HEX$(VAL("&H"+A$)+1):GOTO30']
    out += [f"{41 + i} DATA{a:X},{c.replace(' ', ',')},E" for i, (a, c) in enumerate(ROUTINES)]
    out += ["59 DATAE", "60 ONERRORGOTO90:E=0:V=-1:POKE&HD0B0,0:" + ":".join(f"DEFUSR{n or ''}={ROUTINES[n][0]}" for n in range(6)) + ":DEFUSR9=&H475A:RETURN",
            "70 LPRINTE;V;PEEK(&HD0B0):RETURN", "90 E=ERR:RESUMENEXT"]
    for i, (_, s) in enumerate(part):
        out += [f"{100 + 5 * i} CLEAR300:GOSUB60", f"{101 + 5 * i} {s}", f"{102 + 5 * i} GOSUB70"]
    return out + [f'{100 + 5 * len(part)} LPRINT"END":CLS:END']


def measure(job):
    who, word, part = job
    a = basrun.one(dict(MACHINES)[who], program(word, part), {}, 110)
    rows = [r.split() for r in a.printer if r.strip() and r.strip() != "END"]
    if a.error or len(rows) != len(part):
        raise SystemExit(f"kvar: {who} {word}: {len(rows)} of {len(part)} cases; {a.error} {a.screen[-6:]} {a.printer[-3:]}")
    return [{"err": int(r[0]), "value": int(float(r[1])) if float(r[1]) == int(float(r[1])) else float(r[1]), "calls": int(r[2])} for r in rows]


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
    return {who: [NS(src=k, id=f"KVA {k} {i}", kw=k, law=law, text=s, **data[k][who][i]) for k, ss in CASES.items() for i, (law, s) in enumerate(ss)] for who in ("ref", "zb")}


def main(argv):
    got = everything([w for w, _ in MACHINES])
    kauto.write(os.path.join(ROOT, "scratch", RUN), {k: {w: got[w, k] for w, _ in MACHINES} for k in CASES}, __file__)
    for k in argv or CASES:
        for i, (_, s) in enumerate(CASES[k]):
            a, b = got["ref", k][i], got["zb", k][i]
            print(f"{k} {i:3d} {s:60s} {a['err']:3d} {a['value']} {a['calls']}" + ("" if a == b else f"   << zerobas {b}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
