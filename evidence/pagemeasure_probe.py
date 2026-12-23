#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Small readings, the VG-8020 against zerobas: number constants, the maths functions' last digits, an empty FOR, the
sprite size in RG1SAV after SCREEN m,n, and what a program does after CSAVE and SAVE "CAS:".

    ZEROBAS_RIG=off python3 evidence/pagemeasure_probe.py

CLEAN-ROOM: black box, typed programs and the screen."""
import os
import sys

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", d)
                for d in ("lib", "basic")]
import probe_tmp        # noqa: E402,F401
import omsx_repl        # noqa: E402
from concurrent.futures import ThreadPoolExecutor as T   # noqa: E402
M=("Philips_VG_8020","zerobas_MSX1_EU")
E={"oct":"&O177777","hex8000":"&H8000","exp-30":"EXP(-1E30)","exp-129":"EXP(-300)","exp-lo":"EXP(-148)","cos157e14":"COS(1.57E14)","cos1e15":"COS(1E15)","cos1e14":"COS(1E14)","sin1e15":"SIN(1E15)","tan1e15":"TAN(1E15)","sin1":"SIN(1)","sin.5":"SIN(.5)","sin2":"SIN(2)","cos1":"COS(1)","tan1":"TAN(1)","atn1":"ATN(1)","log2":"LOG(2)","exp1":"EXP(1)","sqr2":"SQR(2)","pow":"2^.5","sin3":"SIN(3)","sin.1":"SIN(.1)","cos.3":"COS(.3)"}
C={k:["1 PRINT\"<\";"+v+";\">\":END","RUN"] for k,v in E.items()}
C["for0"]=["1 FORI=1TO0:PRINT\"B\";:NEXT:PRINT\"<\";I;\">\"","RUN"]
C["for-2"]=["1 FORI=1TO5STEP-1:PRINT\"B\";:NEXT:PRINT\"<\";I;\">\"","RUN"]
C["fnself"]=["1 DEFFNA(X)=FNA(X)+1:ONERRORGOTO3","2 PRINTFNA(1)","3 PRINT\"<\";ERR;\">\":END","RUN"]
C["octA"]=["1 A=&O177777:PRINT\"<\";A;\">\"","RUN"]
C.update({f"s{m},{n}":["1 SCREEN%d,%d:A=PEEK(&HF3E0):B=PEEK(&HF3DF):SCREEN0:PRINT\"<\";A;B;\">\":END"%(m,n),"RUN"] for m in (1,2,3) for n in (0,1,2,3)})
C.update({"csave":["10 A=5","20 CSAVE\"X\"","30 PRINT\"<AFTER\";A;\">\"","RUN","@WAIT20","PRINT\"[\";A;\"]\""],"csave line":["10 A=5","20 CSAVE\"X\":PRINT\"<SAME LINE>\"","30 PRINT\"<AFTER\";A;\">\"","RUN","@WAIT20"],"csave gosub":["10 GOSUB20:PRINT\"<BACK>\":END","20 CSAVE\"X\":RETURN","RUN","@WAIT20"],"csave cont":["10 A=5","20 CSAVE\"X\"","30 PRINT\"<AFTER\";A;\">\"","RUN","@WAIT20","CONT"],"csave direct":["10 A=5","CSAVE\"X\":PRINT\"<D>\"","@WAIT20"],"save cas":["10 A=5","20 SAVE\"CAS:X\":PRINT\"<SAME>\"","30 PRINT\"<AFTER\";A;\">\"","RUN","@WAIT20"]})
def one(a):
    t=omsx_repl.run_cases(a[0],[("direct",["NEW",*C[a[1]],*([] if any("CAS" in x or "CSAVE" in x for x in C[a[1]]) else [""])])],batch=False)[0] or "NONE"
    t=" ".join(t.split("RUN")[-1].split("color")[0].split()); return t.replace("Ok","").replace("ZB","").strip()[-90:]
J=[(m,k) for k in C for m in M]
with T(8) as p: R=dict(zip(J,p.map(one,J)))
for k in C:
    a,b=(R[m,k] for m in M); print(f"{k:12s} {'same' if a==b else 'DIFF'} [{a}] [{b}]")
