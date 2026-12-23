#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""SWAP with a second variable that does not exist: the error, the memory it took (FRE), both VARPTRs, both values.
VARPTR of a variable that does not exist is an error, so it says whether SWAP created it.

    ZEROBAS_RIG=off python3 evidence/swapnew_probe.py

CLEAN-ROOM: black box, typed lines and the screen."""
import os
import sys

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", d)
                for d in ("lib", "basic")]
import probe_tmp        # noqa: E402,F401
import omsx_repl        # noqa: E402
from concurrent.futures import ThreadPoolExecutor as T   # noqa: E402
M=("Philips_VG_8020","zerobas_MSX1_EU")
Q=chr(34)
C={
'ab':['RUN', 'CLEAR', 'A=1:F=0:F=FRE(0):SWAP A,B', 'PRINT F-FRE(0)', 'PRINT VARPTR(A)', 'PRINT VARPTR(B)', 'PRINT A;B'],
'abnew':['RUN', 'CLEAR', 'F=0:F=FRE(0):SWAP A,B', 'PRINT F-FRE(0)', 'PRINT VARPTR(A)', 'PRINT VARPTR(B)', 'PRINT A;B'],
'anew':['RUN', 'CLEAR', 'B=1:F=0:F=FRE(0):SWAP A,B', 'PRINT F-FRE(0)', 'PRINT VARPTR(A)', 'PRINT VARPTR(B)', 'PRINT A;B'],
'mism':['RUN', 'CLEAR', 'A=1:F=0:F=FRE(0):SWAP A,B$', 'PRINT F-FRE(0)', 'PRINT VARPTR(A)', 'PRINT VARPTR(B$)', 'PRINT A;B$'],
'mismnew':['RUN', 'CLEAR', 'F=0:F=FRE(0):SWAP A,B$', 'PRINT F-FRE(0)', 'PRINT VARPTR(A)', 'PRINT VARPTR(B$)', 'PRINT A;B$'],
'str':['RUN', 'CLEAR', 'A$="X":F=0:F=FRE(0):SWAP A$,B$', 'PRINT F-FRE(0)', 'PRINT VARPTR(A$)', 'PRINT VARPTR(B$)', 'PRINT A$;B$'],
'int':['RUN', 'CLEAR', 'A%=1:F=0:F=FRE(0):SWAP A%,B%', 'PRINT F-FRE(0)', 'PRINT VARPTR(A%)', 'PRINT VARPTR(B%)', 'PRINT A%;B%'],
'third':['RUN', 'CLEAR', 'A=1:F=0:F=FRE(0):SWAP A,B,C', 'PRINT F-FRE(0)', 'PRINT VARPTR(A)', 'PRINT VARPTR(B)', 'PRINT A;B'],
'same':['RUN', 'CLEAR', 'F=0:F=FRE(0):SWAP A,A', 'PRINT F-FRE(0)', 'PRINT VARPTR(A)', 'PRINT VARPTR(A)', 'PRINT A;A'],
'arr':['RUN', 'CLEAR', 'DIMA(3):F=0:F=FRE(0):SWAP A(1),B', 'PRINT F-FRE(0)', 'PRINT VARPTR(A(1))', 'PRINT VARPTR(B)', 'PRINT A(1);B'],
'afterarr':['RUN', 'CLEAR', 'DIMQ(3):A=1:F=0:F=FRE(0):SWAP A,B', 'PRINT F-FRE(0)', 'PRINT VARPTR(A)', 'PRINT VARPTR(B)', 'PRINT A;B'],
'again':['RUN', 'CLEAR', 'A=1:F=0:F=FRE(0):SWAP A,B', 'SWAP A,B', 'PRINT F-FRE(0)', 'PRINT VARPTR(A)', 'PRINT VARPTR(B)', 'PRINT A;B'],
}
def one(a):
    t=omsx_repl.run_cases(a[0],[("direct",["NEW",*C[a[1]],""])],batch=False)[0] or "NONE"
    t=" ".join(t.split("color")[0].split("RUN",1)[-1].split())
    return t.replace("Ok","").replace("ZB","").replace("  "," ").strip()[-190:]
J=[(m,k) for k in C for m in M]
with T(8) as p: R=dict(zip(J,p.map(one,J)))
for k in C:
    a,b=(R[m,k] for m in M); print(f"{k:9s} {'same' if a==b else 'DIFF'} [{a}]"+("" if a==b else f"\n{'':16s}[{b}]"))
