#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dskfopen_probe.py -- DSKF with no disk in the drive, before and after a file is opened: does the error keep its number?

    python3 evidence/dskfopen_probe.py > evidence/dskfopen_probe.out

CLEAN-ROOM: typed lines go in, the screen is read back; no ROM byte is read.
"""
import concurrent.futures, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib"), os.path.join(ROOT, "evidence")]
import omsx_repl  # noqa: E402

L=['PRINT DSKF(0)',"@WAIT5",'PRINT ERR','OPEN "CRT:" FOR OUTPUT AS #1','PRINT DSKF(0)',"@WAIT5",'PRINT ERR','CLOSE']
def r(m):
    kw=dict(boot=14.0,reset=("","SCREEN 0")) if m.startswith("National") else {}
    try: s=omsx_repl.run_cases(m,[("direct",L)],batch=False,**kw)[0]
    except BaseException as e: return m,repr(e)[:600]
    s=s if isinstance(s,str) else "\n".join(map(str,s))
    return m," / ".join(x for x in __import__("re").split(r"\s{3,}",s.replace("\0"," ").strip()) if x)
with concurrent.futures.ThreadPoolExecutor(2) as ex:
    for m,s in ex.map(r,["National_CF-3300","zerobas_MSX1_EU_DISK"]): print("==",m); print(s[:1200])
