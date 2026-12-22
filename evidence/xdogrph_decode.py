#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xdogrph.asm (the sub-ROM's DOGRPH, $0085): per case the registers after, the cells, and the
OUTs to $99 (as register writes), $9B and $98 during the call.
    python3 evidence/xdogrph_decode.py RUNFILE [--side ref|ours]"""
import re
import sys

NAMES = [
    "S8 (10,12)-(20,12) horizontal, BC/DE the left end",
    "S8 (20,12)-(10,12) horizontal, BC/DE the right end",
    "S8 (12,9)-(12,15) vertical, BC/DE the top end",
    "S8 (12,15)-(12,9) vertical, BC/DE the bottom end",
    "S8 (10,10)-(15,15) 45 degrees, down-right",
    "S8 (15,15)-(10,10) 45 degrees, the same, swapped",
    "S8 (10,15)-(15,10) 45 degrees, up-right",
    "S8 (10,9)-(12,15) steep, down-right",
    "S8 (12,9)-(10,15) steep, down-left",
    "S8 (10,10)-(10,10) one point",
    "S8 (10,10)-(20,12) LOGOPR $8B: a bit $70 does not have",
    "S8 (10,10)-(20,12) ACPAGE 1",
    "S8 (10,12)-(20,10) ACPAGE 1, GXPOS / GYPOS the top end",
    "S8 (10,10)-(20,12) entered with interrupts on",
    "S8 (10,250)-(20,260) Y past 255",
    "S8 (-5,10)-(20,12) X -5",
    "S8 (10,-3)-(20,12) Y -3",
    "S5 (10,10)-(20,12) SCREEN 5, ACPAGE 2",
    "S5 (20,12)-(10,12) SCREEN 5, ACPAGE 3, horizontal, right end first",
    "S6 (10,10)-(500,12) SCREEN 6, X 500",
    "S7 (500,10)-(10,12) SCREEN 7, X 500, ACPAGE 1",
    "S2 (10,10)-(13,11) SCREEN 2",
    "S2 (13,11)-(10,10) SCREEN 2, swapped",
    "S3 (10,10)-(13,11) SCREEN 3",
    "S4 (10,10)-(13,11) SCREEN 4",
    "S4 (10,10)-(13,10) SCREEN 4, horizontal",
]
CAP0 = 0xC001


def parse99(log):
    out = []
    for v, c in zip(log[::2], log[1::2]):
        out.append(f"R#{c & 63}={v:02X}" if c & 0x80 else f"addr({v:02X},{c:02X})")
    return " ".join(out) + (f" odd:{log[-1]:02X}" if len(log) & 1 else "")


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1))
        b += bytes(0x2000 - len(b))             # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k in range(b[1]):
            r = b[2 + 36 * k: 38 + 36 * k]
            w = [r[i] | r[i + 1] << 8 for i in range(0, 36, 2)]
            print(f"  {k} {NAMES[r[0]]}: A={r[1]:02X} F={r[2]:02X} IFF={r[3]} BC={w[2]:04X} DE={w[3]:04X} HL={w[4]:04X}"
                  f" GX,GY={w[5]},{w[6]} GRPAC={w[7]},{w[8]} CLOC={w[9]:04X} CMASK={r[20]:02X}")
            for name, i in (("$99", 11), ("$9B", 13), ("$98", 15)):
                log = b[w[i] - CAP0: w[i + 1] - CAP0]
                if log:
                    txt = parse99(log) if name == "$99" else log.hex(" ")
                    print(f"     {name} ({len(log)}): {txt[:400]}")


if __name__ == "__main__":
    main()
