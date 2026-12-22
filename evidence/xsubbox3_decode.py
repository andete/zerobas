#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xsubbox3.asm (the sub-ROM's NVBXLN): per case A, IFF2, the cells after, the $99 log as
register writes (the R#15 selections left out; `addr` a VRAM address), and the $9B log cut into commands of eleven
registers, R#36-R#46: DX DY NX NY CLR ARG CMD.
    python3 evidence/xsubbox3_decode.py RUNFILE [--side ref|ours]"""
import re
import sys

NAMES = [
    "thin 11x2",
    "11x3",
    "11x4",
    "horizontal 31x1",
    "horizontal, reversed",
    "vertical 1x21",
    "vertical, reversed",
    "2 wide",
    "a point",
    "2x2",
    "SCREEN 5 (40,30)-(10,10), ATRBYT 9",
    "SCREEN 5 (-5,10)-(300,250)",
    "SCREEN 5 (10,-5)-(40,30)",
    "SCREEN 6 (-5,10)-(600,250)",
    "SCREEN 5 (300,220)-(400,230): all outside",
    "SCREEN 5 (10,200)-(40,240)",
    "SCREEN 5 (0,0)-(255,211)",
    "SCREEN 5 page 1",
    "SCREEN 5 page 3",
    "SCREEN 8 page 1",
    "SCREEN 6 ATRBYT 7",
    "SCREEN 7 ATRBYT $1B",
    "SCREEN 8 ATRBYT $C3",
    "LOGOPR 4",
    "LOGOPR 5",
    "LOGOPR 13",
    "LOGOPR $1B",
    "SCREEN 2 (10,10)-(40,30)",
    "SCREEN 3 (10,10)-(40,30)",
    "SCREEN 4 (10,10)-(40,30)",
]
CAP0 = 0xC001


def word(b, i):
    return b[i] | b[i + 1] << 8


def command(c):
    if len(c) != 11:
        return "bytes " + c.hex(" ")
    kind = {7: "LINE"}.get(c[10] >> 4, "?")
    return (f"{kind} DX={word(c, 0)} DY={word(c, 2)} NX={word(c, 4)} NY={word(c, 6)} CLR={c[8]:02X} ARG={c[9]:02X}"
            f" CMD={c[10]:02X}")


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1)) + bytes(0x2900)       # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k in range(b[1]):
            r = b[2 + 24 * k: 26 + 24 * k]
            log = [word(r, i) - CAP0 for i in (16, 18, 20, 22)]
            l99, l9b = b[log[0]: log[1]], b[log[2]: log[3]]
            print(f"  {k} {NAMES[k]}: A={r[1]:02X} IFF={r[2]} GX,GY={word(r, 4)},{word(r, 6)}"
                  f" GRPAC={word(r, 8)},{word(r, 10)} CLOC={word(r, 12):04X} CMASK={r[14]:02X}")
            regs = [f"R#{c & 63}={v:02X}" if c & 128 else f"addr({v:02X},{c:02X})" for v, c in zip(l99[::2], l99[1::2])]
            if regs:
                print("     $99: " + " ".join(regs))
            for i in range(0, len(l9b), 11):
                print("     " + command(l9b[i: i + 11]))


if __name__ == "__main__":
    main()
