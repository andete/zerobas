# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How many bytes of stack are in use when FRE(0) runs, for 138 expressions and statements.

    python3 evidence/frestack_probe.py [MACHINE...]        the table
    python3 evidence/frestack_probe.py --check MACHINE     (frestack-acceptance) one machine against evidence/frestack_probe.out

CLEAN-ROOM: each line is typed on the machine with FRE(USR9(0)) for every FRE(0) in it. USR9 is a RET of our own at $E000,
and the stack pointer is read when it is reached. No ROM byte is read.

FRE(0) counts down to the stack pointer, so what an expression keeps on the stack is missing from its value. The numbers
are the bytes more than in `A=FRE(0)`.
"""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import probe_tmp  # noqa: E402,F401  (temporary files go to the project's own folder)
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import tempfile  # noqa: E402

SETUP = ['CLEAR500:DEFINTN:DIMR(2),W(2,2),T$(2):A=0:B=0:I%=1:S!=1:D#=1:N=1:B$="":K$="AB"', 'POKE&HE000,201:DEFUSR9=&HE000:DEFUSR=&HE000:WIDTH37']
EXPR = """(FRE(0)) ((FRE(0))) 0+FRE(0) FRE(0)+0 1*FRE(0) 9/FRE(0) 2^(FRE(0)*0) 0+1*FRE(0) 0+0+FRE(0) 0+(0+(0+FRE(0))) -FRE(0) -(-FRE(0)) 1-(1-FRE(0))
I%+FRE(0) S!+FRE(0) D#+FRE(0) D#*FRE(0) 1.5+FRE(0) 1.5#+FRE(0) N-FRE(0) 0=FRE(0) 1<FRE(0) 1>=FRE(0) 1<>FRE(0) S!<FRE(0) D#>FRE(0) I%+1=FRE(0) (0=FRE(0))
NOT(FRE(0)>9) NOTFRE(0)*0 1AND(FRE(0)>9) 1OR(FRE(0)>9) 1XOR(FRE(0)>9) 1EQV(FRE(0)>9) 1IMP(FRE(0)>9) 1MOD(FRE(0)>9) 1\\(FRE(0)>9) S!AND(FRE(0)>9) 0OR1ANDFRE(0)*0
ABS(FRE(0)) INT(ABS(FRE(0))) SGN(FRE(0)) SQR(FRE(0)) CINT(FRE(0)*0) CDBL(FRE(0)) PEEK(FRE(0)) VPEEK(FRE(0)*0) STICK(FRE(0)*0) POS(FRE(0)) INP(FRE(0)*0) EOF(FRE(0)*0)
VAL(STR$(FRE(0))) LEN(STR$(FRE(0))) ASC(STR$(FRE(0))) LEN(HEX$(FRE(0))) LEN(CHR$(FRE(0)*0)) LEN(SPACE$(FRE(0)*0)) VAL(""+STR$(FRE(0))) VAL("1"+"2"+STR$(FRE(0))) LEN(K$+STR$(FRE(0)))
LEN(LEFT$(K$,FRE(0)*0)) LEN(RIGHT$(K$,FRE(0)*0)) LEN(MID$(K$,FRE(0)*0+1)) LEN(MID$(K$,1,FRE(0)*0)) LEN(LEFT$(STR$(FRE(0)),1)) LEN(STRING$(FRE(0)*0,65)) LEN(STRING$(2,FRE(0)*0+65)) INSTR(FRE(0)*0+1,K$,"A") INSTR(STR$(FRE(0)),"A") INSTR(K$,STR$(FRE(0)))
R(FRE(0)*0) R(1+FRE(0)*0) W(FRE(0)*0,1) W(1,FRE(0)*0) R(R(FRE(0)*0)) (STR$(FRE(0))="A") (K$=STR$(FRE(0))) (K$<STR$(FRE(0))) FRE(FRE(0)) FRE(STR$(FRE(0))) POINT(FRE(0)*0,1) POINT(1,FRE(0)*0) VARPTR(R(FRE(0)*0)) USR(FRE(0))
FRE(1)-FRE(0) FRE("")-FRE(0) TIME-FRE(0) ERL-FRE(0) ERR-FRE(0) BASE(0)-FRE(0) VDP(0)-FRE(0) CSRLIN-FRE(0) &HFFFF-FRE(0) VARPTR(B)-FRE(0) VAL("1")-FRE(0) LEN(K$)-FRE(0) PEEK(0)-FRE(0) INT(1.5#)-FRE(0) INT(1.5!)-FRE(0) SGN(2#)-FRE(0) SQR(4!)-FRE(0) ABS(-1!)-FRE(0) (1!+1!)-FRE(0)""".split("\n")
EXPR = [e for l in EXPR for e in re.findall(r'(?:"[^"]*"|\S)+', l)]
STMT = """PRINTFRE(0)|PRINT0;FRE(0)|PRINT(FRE(0))|PRINTTAB(FRE(0)*0)|PRINTSPC(FRE(0)*0)|PRINTUSING"#";FRE(0)*0|IFFRE(0)THENB=1|IFFRE(0)=0THENB=1|IF1THENB=FRE(0)|R(0)=FRE(0)|R(FRE(0)*0)=1|W(1,1)=FRE(0)|B$=STR$(FRE(0))|LETB=FRE(0)
FORI=FRE(0)TO9:NEXT|FORI=1TOFRE(0)*0:NEXT|FORI=1TO1STEPFRE(0):NEXT|ONFRE(0)*0GOTO5|POKE&HE001,FRE(0)*0|POKEFRE(0)*0+57345,0|VPOKEFRE(0)*0,0|OUT255,FRE(0)*0|COLORFRE(0)*0+15|LOCATEFRE(0)*0|WIDTHFRE(0)*0+37|SOUND9,FRE(0)*0|MID$(K$,FRE(0)*0+1)="A"|MID$(K$,1)=STR$(FRE(0))|DEFFNA(X)=FRE(0)+X:B=FNA(1)|DEFFNA(X)=X:B=FNA(FRE(0))|SWAPR(FRE(0)*0),B|DIMZ9(FRE(0)*0)|ERRORFRE(0)*0+5|KEY1,STR$(FRE(0))|CLEARFRE(0)*0+500""".replace("\n", "|").split("|")
ROWS = [("A=" + e) for e in EXPR] + STMT
# What ours still holds in these, where the references hold the number in the .out file.
KNOWN = {"A=POINT(FRE(0)*0,1)": 16, "A=POINT(1,FRE(0)*0)": 18, "A=VARPTR(R(FRE(0)*0))": 18, "PRINTTAB(FRE(0)*0)": -2, "PRINTSPC(FRE(0)*0)": -2,
         'PRINTUSING"#";FRE(0)*0': -2, "R(FRE(0)*0)=1": 6, "FORI=1TOFRE(0)*0:NEXT": -4, "FORI=1TO1STEPFRE(0):NEXT": -4, "ONFRE(0)*0GOTO5": -4,
         "POKE&HE001,FRE(0)*0": 2, "OUT255,FRE(0)*0": 4, "COLORFRE(0)*0+15": 28, "WIDTHFRE(0)*0+37": 26, "SWAPR(FRE(0)*0),B": 6, "DIMZ9(FRE(0)*0)": 4,
         "ERRORFRE(0)*0+5": 0, "KEY1,STR$(FRE(0))": 38, "CLEARFRE(0)*0+500": -2}
TCL = """set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false
set f [open {%s} w]; fconfigure $f -buffering line; set on 0
debug set_bp 0xE000 {} {if {$on} {puts $f "S [reg SP]"}}
"""


def run(m):
    d = tempfile.mkdtemp()
    out, tcl = os.path.join(d, "o"), os.path.join(d, "t.tcl")
    s, t = [TCL % out, omsx_repl.key_proc()], 8.0 if m.startswith("zerobas") else 24.0
    def key(x):
        nonlocal t
        while x:
            s.append("after time %g {__key {%s}}" % (t, x[:36]))
            x, t = x[36:], t + .4
        s.append('after time %g {__key "\\r"}' % t)
        t += .8
    for x in SETUP:
        key(x)
    for i, x in enumerate(["A=FRE(0)"] + ROWS):
        s.append("after time %g {puts $f {R %d}; set on 1}" % (t, i))
        key(x.replace("FRE(0)", "FRE(USR9(0))"))
        s.append("after time %g {set on 0}" % (t - .05))
        if i % 12 == 0:
            s.append('after time %g {__key "\\f"}' % t)
            t += .2
    s.append("after time %g {close $f; exit}" % t)
    with open(tcl, "w") as f:
        f.write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", tcl]), capture_output=True, timeout=600)
    g, k = {}, None
    with open(out) as f:
        for x in f:
            a, v = x.split()
            if a == "R":
                k = int(v)
            else:
                g.setdefault(k, int(v))
    return [g[0] - g[i + 1] if i + 1 in g else None for i in range(len(ROWS))]


def main():
    a = sys.argv[1:]
    if a[:1] == ["--check"]:
        want = {}
        for x in open(os.path.join(HERE, "frestack_probe.out")):
            p = x.rstrip("\n").split(None, 2)
            if len(p) == 3 and not x.startswith("#") and re.fullmatch(r"-?\d+|None", p[0]):
                want[p[2]] = p[0]
        n = 0
        for r, v in zip(ROWS, run(a[1])):
            if str(KNOWN.get(r, want.get(r))) != str(v):
                n += 1
                print(f"  DIFF {r}: reference {want.get(r)}, {a[1]} {v}, listed {KNOWN.get(r)}")
        print(f"RESULT: {len(ROWS)} lines, {len(KNOWN)} listed as different, {n} not as expected" + ("" if n else " -- PASS"))
        return 1 if n else 0
    ms = a or ["Philips_VG_8020", "Philips_NMS_8250"]
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(run, ms))
    print("# command: python3 evidence/frestack_probe.py " + " ".join(ms))
    print("# bytes of stack more than in A=FRE(0), a column per machine: " + " ".join(ms))
    for i, r in enumerate(ROWS):
        print(" ".join(f"{g[i]!s:>5}" for g in got) + "  " + r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
