#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long the flow of a program takes: the VG-8020 against zerobas.

CLEAN-ROOM: a BASIC program times itself with TIME (both machines 50 Hz) and prints the count.

    python3 -u evidence/flowspeed_probe.py

Each row is one program, in ticks.
"""
import os, re, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402
R = {   # name: (lines, rounds); N = the rounds, timed with TIME
 "FOR/NEXT": ["20 FORI%=1TO2000:NEXT"],
 "FOR/NEXT I": ["20 FORI=1TO1000:NEXT"],
 "NEXT I%": ["20 FORI%=1TO2000:NEXTI%"],
 "nested": ["20 FORI%=1TO100:FORJ%=1TO15:NEXTJ%,I%"],
 "4 lines": ["20 FORI%=1TO500","21 A%=1","22 A%=1","23 NEXT"],
 "GOTO": ["20 I%=I%+1:IFI%<600THEN20"],
 "GOTO far": ["20 I%=I%+1:IFI%>400THEN300","25 GOTO200"]+[f"{n} REM" for n in range(30,190,5)]+["200 GOTO20"],
 "GOSUB": ["20 FORI%=1TO400:GOSUB200:NEXT:GOTO300","200 RETURN"],
 "GOSUB far": ["20 FORI%=1TO300:GOSUB200:NEXT:GOTO300"]+[f"{n} REM" for n in range(30,190,5)]+["200 RETURN"],
 "ON GOTO": ["20 I%=I%+1:IFI%>300THEN300","25 ON3GOTO30,40,50","30 END","40 END","50 GOTO20"],
 "ON GOSUB": ["20 FORI%=1TO300:ON2GOSUB200,210:NEXT:GOTO300","200 RETURN","210 RETURN"],
 "IF false": ["20 FORI%=1TO600:IFI%=0THENA%=1","22 NEXT"],
 "IF ELSE": ["20 FORI%=1TO500:IFI%=0THENA%=1ELSEA%=2","22 NEXT"],
 "colons": ["20 FORI%=1TO300:A%=1:A%=1:A%=1:A%=1:NEXT"],
 "READ": ["20 FORI%=1TO300:RESTORE:READA%:NEXT:GOTO300","30 DATA 5"],
 "trap on": ["15 ONKEYGOSUB400:KEY(1)ON","20 FORI%=1TO500","21 A%=1","22 NEXT","25 GOTO300","400 RETURN"],
}
C = R
def prog(e): return ["1 A%=0:I%=0:J%=0:I=0","10 TIME=0",*e,"300 T=TIME",'310 CLS:PRINT"[";T;"]":END',"RUN"]
def run(m):
    ks=list(C); out={}
    def f(k):
        for n,r in zip(ks[k::3],omsx_repl.run_cases(m,[("direct",prog(C[n])) for n in ks[k::3]],batch=False,run_gap=70.0)):
            x=re.search(r"\[ *(-?\d+) *\]",(r or "").replace("\n","")); out[n]=int(x[1]) if x else None
    with ThreadPoolExecutor(3) as ex: list(ex.map(f,range(3)))
    return out


def main():
    vg, zb = run("Philips_VG_8020"), run("zerobas_MSX1_EU")
    print("row\tVG-8020\tzerobas")
    for k in C:
        print(f"{k}\t{vg[k]}\t{zb[k]}")


if __name__ == "__main__":
    main()
