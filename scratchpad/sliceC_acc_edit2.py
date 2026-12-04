#!/usr/bin/env python3
"""Slice C: a REF_FOR row starts with SCREEN 0:WIDTH 40 on BOTH sides -- the CF-3300 boots SCREEN 1 and the scrape
reads the text plane (scratchpad/AE_sliceC_fmtrow.out: an instrument fault; xstep2.py's reset). Anchored; refuses."""
import sys

P = "probes/disk/foreignbasic_acceptance.py"
s = open(P).read()
old = '        cases, reset = [("direct", list(lines))], ("", "CLS")\n'
new = ('        cases, reset = [("direct", list(lines))], ("", "CLS")\n'
       '        if name in REF_FOR:                             # the CF-3300 boots SCREEN 1: the scrape reads SCREEN 0\n'
       '            reset = ("", "SCREEN 0:WIDTH 40", "CLS")    # (both sides alike; scratchpad/AE_sliceC_fmtrow.out)\n')
n = s.count(old)
if n != 1:
    sys.exit(f"REFUSING: anchor found {n}x")
open(P, "w").write(s.replace(old, new))
print(f"{P}: 1 edit")
