# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The smallest K at which `DIM A%(INT((FRE(0)-K)/2))` fits, at both parities of FRE(0): VG-8020 and zerobas.

CLEAN-ROOM: typed BASIC in, the text screen out.
"""
import os
import sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "basic"))
import basic_probe_dimedge as d, omsx_repl
from concurrent.futures import ThreadPoolExecutor
def c(k,pad): return ["NEW",f"10 CLEAR 200:X=0:X=INT((FRE(0)-{k})/2):DIM A%(X)"+":"*pad,'20 PRINT"[";"FIT";"]":END',"RUN"]
K=list(range(96,118)); C=[(k,p) for p in(0,1) for k in K]
def go(m):
    r=omsx_repl.run_cases(m,[("direct",c(*x)) for x in C],batch=False,run_gap=4.0); f=lambda x:"".join("".join(x or "").split())
    return ["r" if "memoryin10" in f(x) else "F" for x in r]
with ThreadPoolExecutor(2) as ex:
    for m,r in zip((d.REF,d.ZB),ex.map(go,(d.REF,d.ZB))): print(m,[next((k for (k,p),v in zip(C,r) if p==q and v=="F"),None) for q in(0,1)])
