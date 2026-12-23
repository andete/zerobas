#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The string collector under stress: strings of 0 to 22 bytes replaced in a scattered order, every one checked
after each collection; the same with no room left for the sort list (`tight`), and with a running FN call.

CLEAN-ROOM: typed BASIC programs, compared by what they print. Six emulators at a time, about a minute.

    python3 -u evidence/gcstress_probe.py
"""
import concurrent.futures
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import omsx_repl  # noqa: E402

MACHINES = ("Philips_VG_8020", "zerobas_MSX1_EU")


def prog(n,pool,extra,rounds=3):
    return ["10 CLEAR%d:DEFINTB-Z:DIMA$(%d),L(%d),C(%d)%s"%(pool,n,n,n,extra),
     "20 R=7:FORK=1TO%d:FORI=0TO%d:R=(R*13+5)MOD251:J=(I*7+K)MOD%d:L(J)=RMOD23:C(J)=65+(R+K)MOD26:A$(J)=\"\":A$(J)=STRING$(L(J),C(J)):NEXT"%(rounds,n,n+1),
     "30 F=FRE(\"\"):S=0:FORI=0TO%d:S=S+LEN(A$(I)):IFA$(I)<>STRING$(L(I),C(I))THENPRINT\"BAD\";K;I"%n,
     "40 NEXT:PRINTK;F+S:NEXT:PRINT\"DONE\"","RUN"]
C=[("n%d"%n,prog(n,p,e)) for n,p,e in ((1,200,""),(2,200,""),(3,300,""),(12,500,""),(60,1700,""),(150,4000,""))]
# hardly any variable space left: FRE(0) eaten by an integer array, so the slow path is used
C.append(("tight",["10 CLEAR1700:DEFINTB-Z:DIMA$(60),L(60),C(60):DIMZ((FRE(0)-420)/2)"]+[x.replace("10 CLEAR1700:DEFINTB-Z:DIMA$(60),L(60),C(60)","15 REM") for x in prog(60,1700,"")]))
C.append(("allvars",["10 CLEAR300:A$=\"ab\"+\"c\":B$=\"de\"+\"f\":DIMC$(2):C$(1)=A$+B$:DEFFNF$(X$)=X$+A$","20 FORI=1TO40:B$=FNF$(B$+C$(1)):B$=LEFT$(B$,4):C$(2)=B$+C$(1):F=FRE(\"\"):NEXT:PRINTA$;B$;C$(1);C$(2);F","RUN"]))


def run(job):
    machine, case = job
    gap = 150.0 if case[0] in ("n60", "n150", "tight") else 20.0
    got = omsx_repl.run_cases(machine, [case], batch=False, run_gap=gap, timeout=300)[0]
    text = " ".join((got or "").split()).rsplit("RUN", 1)[-1]
    return re.split(r" (?:Ok|ZB)\b| color auto", text)[0].strip()[-100:]


with concurrent.futures.ThreadPoolExecutor(6) as pool:
    jobs = [(m, c) for c in C for m in MACHINES]
    got = list(pool.map(run, jobs))
for k, c in enumerate(C):
    a, b = got[2 * k], got[2 * k + 1]
    print(f"{c[0]:8} {'SAME' if a == b and a else 'DIFF'} | {a} | {b}")
