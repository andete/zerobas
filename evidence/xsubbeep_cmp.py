#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Compare BEEP's PSG writes (value, order, time) on each reference with C-BIOS's, from an xsubbeep run.
    python3 evidence/xsubbeep_cmp.py RUNFILE"""
import os
import re
import subprocess
import sys

T=subprocess.run(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "xsubbeep_decode.py"), sys.argv[1]],capture_output=True,text=True).stdout
D={}
for m in re.split(r"^## ",T,flags=re.M)[1:]:
    n=m.split(":")[0]; D[n]={}
    for c in re.split(r"^  case ",m,flags=re.M)[1:]:
        t=re.findall(r"R(\d+)=(\w\w)@([\d.]+)",c); ret=re.search(r"return at ([\d.]+)",c)
        D[n][int(c.split(":")[0])]=([x[:2] for x in t],[float(x[2]) for x in t],float(ret[1]),re.search(r"IFF=(\S+)",c)[1],re.search(r"at return : (.*)",c)[1][:41])
N=list(D)
for a,b in zip(N[::2],N[1::2]):
    r=[D[b][k][2]/D[a][k][2] for k in D[a]]
    print(a,len(D[a]),"cases,",sum(len(v[0]) for v in D[a].values()),"writes; other writes in",[k for k in D[a] if D[a][k][0]!=D[b][k][0]],"other IFF/PSG in",[k for k in D[a] if D[a][k][3:]!=D[b][k][3:]],
      f"length x{min(r):.3f}-{max(r):.3f}, a write at most {max(abs(p-q) for k in D[a] for p,q in zip(D[a][k][1],D[b][k][1])):.1f} ms off")
