# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# D-COPYMOTOR: classify each address of a pmap.tcl dump by its use across the page-case calls (addresses only):
#   P  a call reads it WITHOUT writing it in that call, and an earlier phase (boot / a call) wrote it
#   S  written and read otherwise (every reading call also writes it: scratch within a call, or boot only)
#   W  written, never read as data;  -  not touched after power-on's RAM test is counted (boot writes alone are W)
# python3 psum.py <dump> [lo hi]
import sys
fn = sys.argv[1]
lo, hi = (int(sys.argv[2], 16), int(sys.argv[3], 16)) if len(sys.argv) > 3 else (0xE000, 0xF37F)
d = {}
for ln in open(fn):
    k, _, v = ln.strip().partition(" ")
    d[k] = v.split()
order = ["boot"] + [x for x in d["ORD"] if x != "238"] + ["238"]
idx = {m: i for i, m in enumerate(dict.fromkeys(order))}
W, R = {}, {}
for e in d["W"]:
    m, a = e.split(":"); W.setdefault(int(a), set()).add(idx.get(m, 0))
for e in d["R"]:
    m, a = e.split(":"); R.setdefault(int(a), set()).add(idx.get(m, 0))
cls = {}
for a in range(lo, hi + 1):
    w, r = W.get(a, set()), R.get(a, set())
    if any(ri >= 1 and ri not in w and any(wi < ri for wi in w) for ri in r):
        c = "P"                                       # a call reads it without writing it; an earlier phase did
    elif r and w:
        c = "S"
    elif w:
        c = "W"
    elif r:
        c = "R"
    else:
        c = "-"
    cls[a] = c
runs = []
for a in range(lo, hi + 1):
    if runs and runs[-1][2] == cls[a] and runs[-1][1] == a - 1:
        runs[-1][1] = a
    else:
        runs.append([a, a, cls[a]])
for a, b, c in runs:
    print(f"  {c}  ${a:04X}-${b:04X}  {b - a + 1:4d}")
