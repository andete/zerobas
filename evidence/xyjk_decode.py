#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xyjk.asm (the screen calls in SCREEN 8, 10, 11 and 12); the case names come from the probe.
    python3 evidence/xyjk_decode.py RUNFILE [--side ref|ours]"""
import os
import re
import sys

ASM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "bios", "spec", "xyjk.asm")


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    names = re.findall(r"^ +db .*?; \d+ (.*)$", open(ASM).read().split("cases:\n")[-1], re.M)
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1))
        b += bytes(max(0, 3 + 32 * len(names) - len(b)))    # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k, name in enumerate(names):
            r = b[3 + 32 * k: 35 + 32 * k]
            w = [int.from_bytes(r[i:i + 2], "little") for i in range(31)]
            print(f"  {k} {name}: A={r[0]:02X} F={r[1]:02X} IFF={r[2] >> 7} BC={r[3:5].hex()} DE={r[5:7].hex()}"
                  f" HL={r[7:9].hex()} RG25SAV={r[9]:02X} R25={r[10]:02X} MODE5={r[11] >> 5} SCRMOD={r[12]}"
                  f" RG0-7={w[13]:04X} RG8-9={w[15]:04X} VDP={w[17]:04X} palette={w[19]:04X} cells={w[21]:04X}"
                  f" VRAM={w[23] + 65536 * r[25]}/{w[26]:04X}")


if __name__ == "__main__":
    main()
