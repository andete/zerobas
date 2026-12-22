#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xsc10.asm (the pixels of SCREEN 10); the case names come from the probe.
    python3 evidence/xsc10_decode.py RUNFILE [--side ref|ours]"""
import os
import re
import sys

ASM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "bios", "spec", "xsc10.asm")


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    names = re.findall(r"^ +db .*?; \d+ (.*)$", open(ASM).read().split("cases:\n")[-1], re.M)
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1))
        b += bytes(max(0, 3 + 48 * len(names) - len(b)))
        print("#", blk.splitlines()[0].split("asm ")[-1].strip(" ="), side)
        for k, name in enumerate(names):
            r = b[3 + 48 * k: 51 + 48 * k]
            print(f"  {k} {name}: A={r[0]:02X} F={r[1]:02X} IFF={r[2] >> 7} BC={r[3:5].hex()} DE={r[5:7].hex()}"
                  f" HL={r[7:9].hex()} ATRBYT={r[9]:02X} CLOC={r[10] + 256 * r[11]} CMASK={r[12]}"
                  f" GRPAC={r[13] + 256 * r[14]},{r[15] + 256 * r[16]} row50={r[20:36].hex()}"
                  f" VRAM={r[36] + 256 * r[37] + 65536 * r[38]}/{r[39] + 256 * r[40]:04X} row51={r[41:47].hex()}")


if __name__ == "__main__":
    main()
