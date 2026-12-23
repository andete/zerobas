#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""PLAY with computed strings in more than one voice: jiffies until PLAY returns, and until the music ends.
CLEAN-ROOM: black box, typed programs and TIME."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(R, "probes", "lib"), os.path.join(R, "probes", "basic")]
import probe_tmp        # noqa: E402,F401
import omsx_repl        # noqa: E402
from concurrent.futures import ThreadPoolExecutor as T_  # noqa: E402

def pr(play): return ["10 PLAY\"T255L64C\":FOR I=0TO1:I=-(PLAY(0)=0):NEXT",'20 A$="CDEFGABCDEFGABCDEFGABCDEFGABCDEFGABCDEFG"',f"30 TIME=0:{play}:T1=TIME","40 IF PLAY(0) THEN 40","50 T2=TIME:PRINT T1;T2"]
C={}
Q='B$="T120L16"+LEFT$(A$,20):'
def pq(pre,play): c=pr(play); c[1]+=":"+pre; return c
C["var3"]=pq(Q[:-1],'PLAY B$,B$,B$')
C["lit3"]=pr('PLAY"T120L16CDEFGABCDEFGABCDEFGA","T120L16CDEFGABCDEFGABCDEFGA","T120L16CDEFGABCDEFGABCDEFGA"')
C["tmp3"]=pr('PLAY"T120L16"+LEFT$(A$,20),"T120L16"+LEFT$(A$,20),"T120L16"+LEFT$(A$,20)')
C["tmp2"]=pr('PLAY"T120L16"+LEFT$(A$,20),"T120L16"+LEFT$(A$,20)')
C["tmp1v"]=pq(Q[:-1],'PLAY"T120L16"+LEFT$(A$,20),B$')
C["vtmp"]=pq(Q[:-1],'PLAY B$,"T120L16"+LEFT$(A$,20)')
C["short3"]=pr('PLAY"T120L16"+LEFT$(A$,4),"T120L16"+LEFT$(A$,4),"T120L16"+LEFT$(A$,4)')
C["left3"]=pr('PLAY LEFT$(A$,8),LEFT$(A$,8),LEFT$(A$,8)')
C["left2"]=pr('PLAY LEFT$(A$,8),LEFT$(A$,4)')
C["dif"]=pr('PLAY"L16"+LEFT$(A$,4),"L32"+LEFT$(A$,4)')
C["mid"]=pr('PLAY"L16"+LEFT$(A$,4)')
def one(a):
    t=omsx_repl.run_cases(a[0],[("direct",["SCREEN0","NEW",*C[a[1]],"CLS","RUN","@WAIT20"])],batch=False,**({"diska": omsx_repl.private_image("disk/empty720.dsk", f"pt_{a[1]}.dsk")} if "CF" in a[0] else {}))[0] or "NONE"
    return " ".join(t.split("color")[0].replace("Ok","").replace("ZB","").replace("RUN","").split())
V=("Philips_VG_8020","National_CF-3300","zerobas_MSX1_EU")
J=[(m,k) for k in C for m in V]
with T_(9) as p: R=dict(zip(J,p.map(one,J)))
for k in C: print(k,[R[m,k] for m in V])
