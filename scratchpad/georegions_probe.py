#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW 2.4b-1: each disk-ROM site naming a geometry cell -> the pin its region grows toward, and the zero
fill in front of that pin (the room to grow). Our own ROM and source only; no emulator.
    python3 scratchpad/georegions_probe.py
"""
import re, sys, collections
sys.path.insert(0, "tools")
import check_disk_walls as W
pins = sorted(W.pins("disk")) + [0x8000]
rom = open("build/disk.rom", "rb").read()
def trail(pin):  # zero bytes immediately before pin
    n = 0
    while pin - 1 - n >= 0x4000 and rom[pin - 1 - n - 0x4000] == 0: n += 1
    return n
sym = {}
for ln in open("build/disk.sym"):
    m = re.match(r"(\S+)\s+EQU\s+0*([0-9A-F]+)H", ln)
    if m: sym[m.group(1)] = int(m.group(2), 16)
NAMES = r"FAT_SECPERCLUS|FAT_FATSTART|FAT_FIRSTROOT|FAT_TOTCLUS|FAT_FIRSTDATA|FAT_NUMFATS|FAT_SECPERFAT"
files = ["disk/" + f for f in ("init.asm", "pageenv.asm", "driver.asm", "fat.asm", "kernel.asm", "runtime.asm")]
# the shared bodies are included inside kernel.asm / driver.asm: resolve by the label preceding the include
reg = collections.Counter(); unresolved = []
for f in files + ["basic/fat-prim-body.inc", "basic/fatfits-body.inc"]:
    last = None
    for i, ln in enumerate(open(f), 1):
        m = re.match(r"([A-Za-z_][A-Za-z0-9_]*):", ln)
        if m and m.group(1) in sym and 0x4000 <= sym[m.group(1)] < 0x8000: last = m.group(1)
        code = ln.split(";")[0]
        if re.search(r"\b(" + NAMES + r")\b", code) and "equ" not in code.lower() and not code.strip().startswith("IF"):
            if last is None: unresolved.append(f"{f}:{i}"); continue
            a = sym[last]; nxt = min(p for p in pins if p > a)
            reg[nxt] += 1
for p, n in sorted(reg.items()):
    print(f"region ending at pin ${p:04X}: {n} site(s), room {trail(p)} B")
print("unresolved:", unresolved)
