#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Disk ROM size map (2026-12-03, for Joost's question: catalog what the 16 KB holds before carving more).
Every label in $4000..$7FFF of build/disk.sym is sized to the next label; each is attributed to the source file that
defines it (disk/*.asm and the basic/*.inc files they include); zero runs in front of pins are counted as PAD.
Prints: bytes per source file, bytes per feature family (name prefixes), and the largest routines.
  python3 scratchpad/disk_sizemap.py [--top 40]"""
import argparse
import collections
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("--top", type=int, default=40)
a = ap.parse_args()

rom = open(os.path.join(REPO, "build/disk.rom"), "rb").read()
labels = {}
for ln in open(os.path.join(REPO, "build/disk.sym")):
    m = re.match(r"(\S+)\s+EQU\s+0?([0-9A-F]+)H", ln)
    if m:
        v = int(m.group(2), 16)
        if 0x4000 <= v < 0x8000:
            labels.setdefault(v, m.group(1))
addrs = sorted(labels)

srcs = [os.path.join("disk", f) for f in os.listdir(os.path.join(REPO, "disk")) if f.endswith((".asm", ".inc"))]
srcs += [os.path.join("basic", f) for f in os.listdir(os.path.join(REPO, "basic")) if f.endswith(".inc")]
where = {}
for s in srcs:
    for ln in open(os.path.join(REPO, s), errors="replace"):
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):", ln)
        if m:
            where.setdefault(m.group(1), s)

FAMILIES = [
    ("BASIC hook handlers (hk_*)", r"^(hk|hke|hkk|hkn|hkf|hkd|hkc|hka|hkdf|hfx|hfa|hfm|hof|hrunc|hsy|hkt)_"),
    ("MSX-DOS BDOS kernel (k_*, bdos_*, canonical entries)", r"^(k_|bdos|bd_|bdc|bb_|bbx|fren|fdel|fmake|fopen|fclose|frnd|frl|frp|rrnd|wrrnd|rdrnd|wrz|wrblk|wrseq|rdseq|rdblk|srd|swr|sfirst|snext|seq|dout|din|getdpb|gdp|dta|setdta|dpp|dsk_chan|fcb|fx_|fopen)"),
    ("FAT / directory engine (fat_*, dir*, img_*, clus*)", r"^(fat|ff_|ffds|dir|dirscan|img|clus|chain|alloc|cl_|fn_|name|fname|dsk_dir|frem|wh_|wzp|wzg|wfk|k47b2)"),
    ("disk driver / FDC (fdc_*, dskio_*, dsk*, phydio)", r"^(fdc|dskio|dsk|dr_|dxe|drv|dsel|dsl|dsb|dsp|phy|p1|blit|wa_seg|seek|sect|rdsec|wr_s|rs_|dbuf|dbf|dbt|mnt)"),
    ("FORMAT (fmt*, choice, dfmt)", r"^(fmt|dfmt|choice|form|frm_|mkfs)"),
    ("boot / INIT / DOS environment (init*, boot*, install*, br*, int_h*)", r"^(init|boot|install|ibh|br|int_h|set_ramad|layout|claim|ig_|bd_step|bd_nosig|bdate|res_|f365|f37d)"),
    ("BASIC channel / file statement engine (copy, files, field, get/put, load/save)", r"^(copy|cpy|files|fld|field|lrset|get|put|gp_|ld_|load|save|bsave|bload|chan|fch|hdl|tok|rnd)"),
]


def family(name):
    for fam, rx in FAMILIES:
        if re.match(rx, name, re.I):
            return fam
    return "other / unclassified"


per_file = collections.Counter()
per_fam = collections.Counter()
routines = []
pad_total = 0
for i, v in enumerate(addrs):
    end = addrs[i + 1] if i + 1 < len(addrs) else 0x8000
    body = rom[v - 0x4000:end - 0x4000]
    # trailing zeros in front of the next label count as pad when the next label is a pinned address
    z = len(body) - len(body.rstrip(b"\x00"))
    size = len(body) - z
    pad_total += z
    name = labels[v]
    f = where.get(name, "?")
    per_file[f] += size
    per_fam[family(name)] += size
    routines.append((size, name, f, v))

print(f"disk ROM 16384 B: {sum(per_file.values())} B in labelled code/data, {pad_total} B zero runs "
      f"(pads, incl. the $7FC0 FDC window)\n")
print("BY SOURCE FILE")
for f, n in per_file.most_common():
    print(f"  {n:6d}  {f}")
print("\nBY FEATURE FAMILY (label-name prefixes; rough)")
for f, n in per_fam.most_common():
    print(f"  {n:6d}  {f}")
print(f"\nLARGEST {a.top} LABELLED SPANS")
for size, name, f, v in sorted(routines, reverse=True)[:a.top]:
    print(f"  {size:5d}  ${v:04X}  {name:28s} {f}  [{family(name)}]")
