#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long arithmetic on real numbers takes: the VG-8020 against zerobas.

CLEAN-ROOM: a typed BASIC program times itself with TIME (both machines 50 Hz) and prints the count.

    python3 -u evidence/floatspeed_probe.py

Each row is 100 rounds of one statement, in ticks, less an empty loop. D, E doubles, S!, T! singles, I% an integer.
"""
import os, re, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl  # noqa: E402
C = {"loop":"","X=D":"X=D","D+E":"X=D+E","D-E":"X=D-E","D+S":"X=D+S!","D*E":"X=D*E","1/3":"X=D/E","D*2":"X=D*2","S*S":"X=S!*T!","S+S":"X=S!+T!","D>E":"X=D>E","-D":"X=-D","INT":"X=INT(D)","SQR":"X=SQR(D)","SIN":"X=SIN(D)","EXP":"X=EXP(D)","LOG":"X=LOG(D)","ATN":"X=ATN(D)","D^2":"X=D^2","D^.5":"X=D^.5","RND":"X=RND(1)","STR$":"X$=STR$(D)","VAL":"X=VAL(V$)","CINT":"X=CINT(D)","I+D":"X=I%+D","FORd":"FOR J=1 TO 3:NEXT"}
def prog(e): return ["CLEAR 500:D=3.1415926535897:E=1.7320508075688:S!=1.2345:T!=6.789:V$=\"123.456\":I%=0:X=0:J=0","TIME=0:FORI%=1TO100:NEXT:T0=TIME",f"TIME=0:FORI%=1TO100:{e}:NEXT:T=TIME-T0",'CLS:PRINT"[";T;"]"']
def run(m):
    ks=list(C); out={}
    def f(k):
        for n,r in zip(ks[k::3],omsx_repl.run_cases(m,[("stored",prog(C[n])) for n in ks[k::3]],batch=False,run_gap=70.0)):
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
