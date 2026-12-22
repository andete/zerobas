#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xsubgpp3.asm (the sub-ROM's GRPPRT with the probe's own font): per case the registers and cells
after the call, and the window with the bytes left as preset ($5A) shown as `..`; rows wholly left are not printed.
    python3 evidence/xsubgpp3_decode.py RUNFILE [--side ref|ours]"""
import re
import sys

# name, the window's first row
CASES = [
    ('SCREEN 5 (10,20)', 19),
    ('SCREEN 5 X 11', 19),
    ('SCREEN 6 (10,20), FORCLR 7', 19),
    ('SCREEN 6 X 11', 19),
    ('SCREEN 7 X 11', 19),
    ('SCREEN 8 FORCLR $C3', 19),
    ('SCREEN 5 FORCLR $C3', 19),
    ('LOGOPR 3', 19),
    ('LOGOPR 8, BAKCLR 0', 19),
    ('LOGOPR 8, FORCLR 0', 19),
    ('LOGOPR $13', 19),
    ('SCREEN 5 X 247', 19),
    ('SCREEN 5 X 248', 19),
    ('SCREEN 5 X 249', 19),
    ('SCREEN 5 X 255', 19),
    ('SCREEN 6 X 248', 19),
    ('SCREEN 6 X 503', 19),
    ('SCREEN 6 X 504', 19),
    ('SCREEN 6 X 506', 19),
    ('SCREEN 7 X 506', 19),
    ('SCREEN 8 X 248', 19),
    ('X 256', 19),
    ('X -3', 19),
    ('Y 212', 211),
    ('Y -3', 0),
    ('Y 207', 206),
    ('(250,203)', 202),
    ('(250,204)', 203),
    ('CR at (10,20)', 19),
    ('CR at (10,204)', 203),
    ('LF', 19),
    ('BS', 19),
    ('$1F', 19),
    ('$7F', 19),
    ('$00', 19),
    ('$01', 19),
    ("$01 'A'", 19),
    ('$01 $0D', 19),
    ('ACPAGE 1', 275),
    ('192 lines, (250,183)', 182),
    ('192 lines, (250,184)', 183),
    ('192 lines, Y 187', 186),
    ('SCREEN 2', 0),
    ('SCREEN 2 X 250', 0),
    ('SCREEN 2 CR', 0),
    ('SCREEN 3', 0),
    ('SCREEN 4', 0),
]


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1)) + bytes(0x1700)       # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k in range(b[1]):
            r = b[2 + 112 * k: 114 + 112 * k]
            name, row = CASES[k]
            v = [r[i] | r[i + 1] << 8 for i in (4, 6, 10, 12)]
            print(f"  {k} {name}: A^={r[1]:02X} BC/DE/HL {'changed' if r[2] else 'kept'} IFF={r[3]} GRPAC={v[0]},{v[1]}"
                  f" ATRBYT={r[8]:02X} GRPHED={r[9]:02X} GX,GY={v[2]},{v[3]}")
            for y in range(12):
                p = r[16 + 8 * y: 24 + 8 * y]
                if p != b"\x5a" * 8:
                    print(f"     row {row + y}: " + " ".join(".." if x == 0x5A else f"{x:02x}" for x in p))


if __name__ == "__main__":
    main()
