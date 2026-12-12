# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# D-COPYMOTOR: split a SLOTLOG by the page-case markers; keep only real FDC command writes (the interface slot selected
# in the page written). python3 pcsplit.py <slotlog> <interface slot, e.g. 3-1>

import sys, collections
f, islot = sys.argv[1], sys.argv[2]           # islot: the interface's primary slot ("3-1" CF, "1-X" NMS)
win_page = {"7F": 1, "BF": 2, "P3": 0, "P7": 1, "PB": 2, "3": 0, "7": 1, "B": 2}
case = "pre"; rows = collections.OrderedDict()
for ln in open(f):
    p = ln.split()
    if len(p) < 3 or p[0] == "T0" or p[1] == "TICK": continue
    if p[1] == "MARK":
        case = p[2][2:]; rows.setdefault(case, collections.Counter()); continue
    w = p[1]; slots = dict(x.split("=") for x in p[3:7]); regs = dict(x.split("=") for x in p[7:])
    if w not in win_page or slots[f"p{win_page[w]}"] != islot: continue   # data written into RAM there, not the FDC
    cl = {"c=8": "read", "c=10": "write", "c=5": "step", "c=1": "seek", "c=13": "irq", "c=0": "restore"}.get(p[2], p[2])
    k = f"{cl:7s} at {w}  p1={slots['p1']} p2={slots['p2']}  PC=${regs['PC']} HL page {int(regs['HL'],16)>>14}"
    rows.setdefault(case, collections.Counter())[k] += 1
names = {"1":"RD $1000 (p0)","2":"RD $3F00 (p0->1)","3":"RD $5000 (p1)","4":"RD $7F00 (p1->2)","5":"RD $9000 (p2)",
         "11":"WR $1000 (p0)","12":"WR $3F00 (p0->1)","13":"WR $5000 (p1)","14":"WR $7F00 (p1->2)","15":"WR $9000 (p2)","238":"end"}
for c, ctr in rows.items():
    if c == "pre": continue
    print(f"-- case {c}: {names.get(c, c)}")
    for k, v in ctr.items(): print(f"   {v:3d}  {k}")
