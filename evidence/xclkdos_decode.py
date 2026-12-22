#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: decodes our own probe's capture (registers and the clock chip's registers).
"""The references' lines of xclkdos: python3 probes/bios/biosl_run.py probes/bios/spec/xclkdos.asm --row msx2all | python3 evidence/xclkdos_decode.py"""
import re
import sys

NAMES = ("GDATE as started", "GTIME as started", "GDATE", "GTIME", "SDATE 2001-02-28", "GDATE", "STIME 21:43:05.50", "GTIME",
         "SDATE month 13", "GDATE", "STIME hour 24", "GTIME", "GDATE past midnight", "GTIME", "GDATE chip 00-00",
         "GDATE chip 02-30", "SDATE 2085-06-15", "GDATE", "file stamp (DE, HL)")
print("# command: python3 probes/bios/biosl_run.py probes/bios/spec/xclkdos.asm --row msx2all | python3 evidence/xclkdos_decode.py")
for block in re.split(r"^===== ", sys.stdin.read(), flags=re.M)[1:]:
    m = re.search(r"CAP ref : *(\w+)", block)
    if not m:
        continue
    print("== " + block.split(": ", 1)[1].split(" vs ")[0])
    cap = bytes.fromhex(m[1]).ljust(19 * 64, b"\0")
    for i, name in enumerate(NAMES):
        r = cap[64 * i:64 * i + 64]
        c = r[8:21]
        print(f"  {name:20} A={r[0]:02X} F={r[1]:02X} BC={r[3]:02X}{r[2]:02X} DE={r[5]:02X}{r[4]:02X} HL={r[7]:02X}{r[6]:02X}"
              f"  chip {c[12]}{c[11]}-{c[10]}{c[9]}-{c[8]}{c[7]} day {c[6]} {c[5]}{c[4]}:{c[3]}{c[2]}:{c[1]}{c[0]} mode {r[21]:X}")
