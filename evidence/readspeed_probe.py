#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Where READ's time goes: ticks per program, the VG-8020 against zerobas.

CLEAN-ROOM: a BASIC program times itself with TIME and prints the count.

    python3 -u evidence/readspeed_probe.py
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import omsx_repl  # noqa: E402

D="100 DATA "+",".join(["5"]*60)
C={"empty loop":["20 FORI%=1TO300:NEXT"],
 "RESTORE only":["20 FORI%=1TO300:RESTORE:NEXT","30 DATA 5"],
 "RESTORE:READ":["20 FORI%=1TO300:RESTORE:READA%:NEXT:GOTO300","30 DATA 5"],
 "RESTORE:READ far":["20 FORI%=1TO300:RESTORE:READA%:NEXT:GOTO300"]+[f"{n} REM" for n in range(30,190,5)]+["200 DATA 5"],
 "READ x60 %":["20 FORI%=1TO5:RESTORE:FORJ%=1TO60:READA%:NEXTJ%,I%:GOTO300",D],
 "READ x60 A":["20 FORI%=1TO5:RESTORE:FORJ%=1TO60:READA:NEXTJ%,I%:GOTO300",D],
 "READ x60 $":["20 FORI%=1TO5:RESTORE:FORJ%=1TO60:READA$:NEXTJ%,I%:GOTO300",D],
 "loop x60":["20 FORI%=1TO5:RESTORE:FORJ%=1TO60:NEXTJ%,I%:GOTO300",D],
 "READ 10 lines":["20 FORI%=1TO30:RESTORE:FORJ%=1TO10:READA%:NEXTJ%,I%:GOTO300"]+[f"{100+n} DATA 5" for n in range(10)]}
def prog(e): return ["1 A%=0:I%=0:J%=0:A=0:I=0","10 TIME=0",*e,"300 T=TIME",'310 CLS:PRINT"[";T;"]":END',"RUN"]
def run(m): return [int(x[1]) if (x:=re.search(r"\[ *(-?\d+) *\]",(r or "").replace("\n",""))) else None for r in omsx_repl.run_cases(m,[("direct",prog(e)) for e in C.values()],batch=False,run_gap=30.0)]
if __name__ == "__main__":
    a,b=run("Philips_VG_8020"),run("zerobas_MSX1_EU")
    for n,x,y in zip(C,a,b): print(f"{n:18} VG {x}  ours {y}")
