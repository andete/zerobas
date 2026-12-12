# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# D-COPYMOTOR: summarise mkmap.tcl dumps per page-case marker as address ranges. python3 mksum.py <dump>...

import sys, collections
def rng(xs):
    xs=sorted(xs); out=[]
    for x in xs:
        if out and x==out[-1][1]+1: out[-1][1]=x
        else: out.append([x,x])
    return " ".join(f"${a:04X}-${b:04X}" if a!=b else f"${a:04X}" for a,b in out) or "-"
for fn in sys.argv[1:]:
    d={}
    for ln in open(fn):
        k,_,v=ln.strip().partition(" ")
        d[k]=v.split()
    print("=====", fn.rsplit("/",1)[-1], " markers in order:", " ".join(d.get("ORD",[])[1::2]))
    for kind in ("MW","MX"):
        per=collections.OrderedDict()
        for e in d.get(kind,[]):
            m,a=e.split(":"); per.setdefault(m,set()).add(int(a))
        for m,xs in per.items():
            print(f"  {kind} mk={m:4s} {rng(xs)}")
