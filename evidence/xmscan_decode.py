#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xmscan.asm (the main ROM's SCANR / SCANL): per case the registers and cells after, the OUTs
to $99 (as register writes, the R#15 selections left out), $9B and $98 during the call, and in SCREEN 2-4 the block row after ('.' = 0, '#' = $F).
    python3 evidence/xmscan_decode.py RUNFILE [--side ref|ours]"""
import re
import sys

NAMES = [
    "main SCANR from 60: the run all ATRBYT",
    "main SCANR from 60: ATRBYT at 80",
    "main SCANR from 60: ATRBYT at the start",
    "main SCANR from 60: ATRBYT at 60-70",
    "main SCANR from 60: ATRBYT at 99",
    "main SCANR from 60: ATRBYT past the border, 110",
    "main SCANR from 60: no border to the right",
    "main SCANR from 60: no border, all ATRBYT",
    "main SCANR from 60: no border, ATRBYT at 255",
    "main SCANR from 60: border from 60 to 255, DE 1000",
    "main SCANR from 60: border at 255",
    "main SCANR from 255: start X 255",
    "main SCANR from 255: start X 255 on the border, DE 5",
    "main SCANR from 60: DE $FFC4",
    "main SCANR from 60: DE $FFC3",
    "main SCANR from 0: start X 0, DE $FFFF",
    "main SCANR from 0: start X 0, DE $FFFE",
    "main SCANR from 60: skip 60-62, ATRBYT 63-99, DE 4",
    "main SCANR from 60: ACPAGE 1",
    "main SCANR from 60: LOGOPR 3",
    "main SCANR from 60: BRDATR = ATRBYT",
    "main SCANR from 61: SCREEN 5 page 2, 61 to 98",
    "main SCANR from 60: SCREEN 5, 60 to 99",
    "main SCANR from 300: SCREEN 6, no border",
    "main SCANR from 300: SCREEN 6, border at 400",
    "main SCANR from 301: SCREEN 7 page 1, 301 to 409",
    "main SCANL from 60: the run all ATRBYT",
    "main SCANL from 60: ATRBYT at 45",
    "main SCANL from 60: ATRBYT at 59",
    "main SCANL from 60: ATRBYT at 31",
    "main SCANL from 60: ATRBYT at 50-59",
    "main SCANL from 60: no border to the left",
    "main SCANL from 60: no border, all ATRBYT",
    "main SCANL from 0: start X 0",
    "main SCANL from 1: start X 1",
    "main SCANL from 60: border at 59",
    "main SCANL from 60: after SCANR",
    "main SCANL from 60: ACPAGE 1, LOGOPR 3",
    "main SCANL from 60: BRDATR = ATRBYT",
    "main SCANL from 61: SCREEN 5 page 2, 31 to 60",
    "main SCANL from 301: SCREEN 7 page 1, no border",
    "main SCANL from 0: SCREEN 8, DE $1234",
    "main SCANR from 60: SCREEN 5, LOGOPR 3",
    "main SCANR from 60: ATRBYT at 80, B 0",
    "main SCANR from 60: ATRBYT past the border, 110, B 0",
    "main SCANL from 60: ATRBYT at 45, B 0",
    "main SCANL from 61: SCREEN 5 page 2, 31 to 60, B 0",
    "main SCANR from 60: SCREEN 5, 60 to 99, B 0",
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
        b += bytes(0x2600 - len(b))             # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k in range(b[1]):
            r = b[2 + 64 * k: 66 + 64 * k]

            def w(o):
                return r[o] | r[o + 1] << 8
            print(f"  {k} {NAMES[r[0]]}: IFF={r[3]} C={r[4]:02X} DE={w(6):04X} HL={w(8)}"
                  f" CLOC={w(10):04X} CMASK={r[12]:02X} CSAVEA={w(13):04X} CSAVEM={w(15):04X}")
            for name, o in (("$99", 18), ("$9B", 22), ("$98", 26)):
                log = b[w(o) - CAP0: w(o + 2) - CAP0]
                if log:
                    txt = parse99(log) if name == "$99" else log.hex(" ")
                    print(f"     {name} ({len(log)}): {txt[:700]}")
            if any(r[32:]):
                print("     row " + "".join(".123456789ABCDE#"[n] for v in r[32:] for n in (v >> 4, v & 15)))


if __name__ == "__main__":
    main()
