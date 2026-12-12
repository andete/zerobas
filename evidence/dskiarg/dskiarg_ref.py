#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How DSKI$ converts its drive and sector arguments on the CF-3300: fractions, negatives, five-digit floats.
Reuses probes/disk/diskbasic_probe_dskio.py's driver; the answer is the printed sector start or the error number."""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "disk")); sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import diskbasic_probe_dskio as d, probe_sides
RD = '30 P=PEEK(&HF351)+256*PEEK(&HF352)'
def row(tag, expr):
    return (tag, [f'20 A$=DSKI$({expr})', RD, f'40 PRINT"[{tag}";PEEK(P);PEEK(P+1);PEEK(P+2);"]":END'])
d.CASES = [row("s7", "0,7"), row("s7f9", "0,7.9"), row("s7f5", "0,7.5"), row("sm1", "0,-1"), row("s1e4", "0,1E4"),
           row("s40k", "0,40000"), row("s70k", "0,70000"), row("s9999f", "0,9999.5"), row("d09", "0.9,7"),
           row("d1e4", "1E4,7"), row("dm1", "-1,7"), row("s1e4i", "0,10000")]
side = sys.argv[1] if len(sys.argv) > 1 else "cf3300"
out, _ = d.read(side, probe_sides.sides(side)[side])
for k, v in out.items(): print(f"{side} {k:7s} {v}")
