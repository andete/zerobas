#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xsubfill.asm (the sub-ROM's NVBXFL): per case S#2's CE and IFF2 after the call, the cells after,
the fill's R#36-R#43 and the first three register writes through $99.
    python3 evidence/xsubfill_decode.py RUNFILE [--side ref|ours]"""
import re
import sys

NAMES = [
    "(10,10)-(20,15)",
    "(20,15)-(10,10)",
    "(20,10)-(10,15)",
    "(10,15)-(20,10)",
    "a point",
    "one row",
    "one row, reversed",
    "one column",
    "one column, reversed",
    "SCREEN 5 (-5,10)-(300,250)",
    "SCREEN 5 (300,250)-(-5,10)",
    "SCREEN 5 (10,-5)-(40,30)",
    "SCREEN 6 (600,250)-(-5,10)",
    "SCREEN 5 (300,220)-(400,230): all outside",
    "SCREEN 8 (0,0)-(255,211)",
    "SCREEN 5 page 1",
    "SCREEN 5 page 3",
    "SCREEN 8 page 1",
    "SCREEN 6 ATRBYT 7",
    "SCREEN 7 ATRBYT $1B",
    "SCREEN 8 ATRBYT $C3",
    "LOGOPR 5",
    "LOGOPR 13",
    "LOGOPR $1B",
    "SCREEN 2 (10,10)-(40,30)",
    "SCREEN 2 (40,30)-(10,10)",
    "SCREEN 3 (10,10)-(40,30)",
    "SCREEN 4 (10,10)-(40,30)",
]


def word(b, i):
    return b[i] | b[i + 1] << 8


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1)) + bytes(0x400)        # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k in range(b[1]):
            r = b[2 + 32 * k: 34 + 32 * k]
            regs = " ".join(f"R#{r[i + 1] & 63}={r[i]:02X}" for i in (24, 26, 28))
            print(f"  {k} {NAMES[k]}: DX={word(r, 16)} DY={word(r, 18)} NX={word(r, 20)} NY={word(r, 22)} {regs} |"
                  f" CE={r[1]} IFF={r[2]} GX,GY={word(r, 4)},{word(r, 6)} GRPAC={word(r, 8)},{word(r, 10)}"
                  f" CLOC={word(r, 12):04X} CMASK={r[14]:02X}")


if __name__ == "__main__":
    main()
