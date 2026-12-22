#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xsubcc2.asm (CHGCLR through the sub-ROM's and the main ROM's entry): per case the interrupt
state, the cells, R#7 / R#12 / R#13 with the copies of the first two, and the VRAM windows (`left` = still $5A).
    python3 evidence/xsubcc2_decode.py RUNFILE [--side ref|ours]"""
import re
import sys

# name, the windows' addresses
CASES = [
    ('SCREEN 0', (8192, 8216, 8224)),
    ('SCREEN 1', (8192, 8216, 8224)),
    ('SCREEN 2', (8192, 8216, 8224)),
    ('SCREEN 3', (8192, 8216, 8224)),
    ('SCREEN 4', (8192, 8216, 8224)),
    ('SCREEN 5', (8192, 8216, 8224)),
    ('SCREEN 6', (8192, 8216, 8224)),
    ('SCREEN 7', (8192, 8216, 8224)),
    ('SCREEN 8', (8192, 8216, 8224)),
    ('SCREEN 0, 80 columns', (8192, 8216, 8224)),
    ('SCREEN 0 EI', (8192, 8216, 8224)),
    ('SCREEN 5 EI', (8192, 8216, 8224)),
    ('SCREEN 0, A 5', (8192, 8216, 8224)),
    ('SCREEN 5, A 0', (8192, 8216, 8224)),
    ('SCREEN 5, A 8', (8192, 8216, 8224)),
    ('SCREEN 8, A 1', (8192, 8216, 8224)),
    ('SCREEN 6 BDRCLR 1', (8192, 8216, 8224)),
    ('SCREEN 6 BDRCLR $0E', (8192, 8216, 8224)),
    ('SCREEN 1 T32COL $2100', (8192, 8448, 8480)),
    ('SCREEN 1 T32COL $3FF0', (0, 16368, 16384)),
    ('SCRMOD 9 in SCREEN 5', (8192, 8216, 8224)),
    ('SCRMOD 10 in SCREEN 8', (8192, 8216, 8224)),
    ('SCRMOD 12 in SCREEN 8', (8192, 8216, 8224)),
    ('SCRMOD $80 in SCREEN 5', (8192, 8216, 8224)),
    ('SCRMOD $81 in SCREEN 5', (8192, 8216, 8224)),
    ('SCRMOD $FF in SCREEN 5', (8192, 8216, 8224)),
    ('SCREEN 0 $FF $FF $FF', (8192, 8216, 8224)),
    ('main SCREEN 0', (8192, 8216, 8224)),
    ('main SCREEN 1', (8192, 8216, 8224)),
    ('main SCREEN 2', (8192, 8216, 8224)),
    ('main SCREEN 3', (8192, 8216, 8224)),
    ('main SCREEN 4', (8192, 8216, 8224)),
    ('main SCREEN 5', (8192, 8216, 8224)),
    ('main SCREEN 6', (8192, 8216, 8224)),
    ('main SCREEN 7', (8192, 8216, 8224)),
    ('main SCREEN 8', (8192, 8216, 8224)),
    ('main SCREEN 0, 80 columns', (8192, 8216, 8224)),
    ('main SCREEN 0 EI', (8192, 8216, 8224)),
    ('main SCREEN 5 EI', (8192, 8216, 8224)),
    ('main SCREEN 0, A 5', (8192, 8216, 8224)),
    ('main SCREEN 5, A 0', (8192, 8216, 8224)),
    ('main SCREEN 5, A 8', (8192, 8216, 8224)),
    ('main SCREEN 8, A 1', (8192, 8216, 8224)),
    ('main SCREEN 6 BDRCLR 1', (8192, 8216, 8224)),
    ('main SCREEN 6 BDRCLR $0E', (8192, 8216, 8224)),
    ('main SCREEN 1 T32COL $2100', (8192, 8448, 8480)),
    ('main SCREEN 1 T32COL $3FF0', (0, 16368, 16384)),
    ('main SCRMOD 9 in SCREEN 5', (8192, 8216, 8224)),
    ('main SCRMOD 10 in SCREEN 8', (8192, 8216, 8224)),
    ('main SCRMOD 12 in SCREEN 8', (8192, 8216, 8224)),
    ('main SCRMOD $80 in SCREEN 5', (8192, 8216, 8224)),
    ('main SCRMOD $81 in SCREEN 5', (8192, 8216, 8224)),
    ('main SCRMOD $FF in SCREEN 5', (8192, 8216, 8224)),
    ('main SCREEN 0 $FF $FF $FF', (8192, 8216, 8224)),
]


def short(b):
    return "left" if b == b"\x5a" * len(b) else f"{b[0]:02x}" if len(set(b)) == 1 else b.hex()


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1)) + bytes(0x0A00)       # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k in range(b[1]):
            r = b[2 + 40 * k: 42 + 40 * k]
            name, wins = CASES[k]
            print(f"  {k} {name}: IFF={r[1]} FOR/BAK/BDR={r[2]:02X}/{r[3]:02X}/{r[4]:02X} SCRMOD={r[5]:02X} R7={r[8]:02X} ({r[6]:02X})"
                  f" R12={r[9]:02X} ({r[7]:02X}) R13={r[10]:02X} | "
                  + ", ".join(f"{a:04X} {short(r[16 + 8 * i: 24 + 8 * i])}" for i, a in enumerate(wins)))


if __name__ == "__main__":
    main()
