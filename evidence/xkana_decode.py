#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xkana.asm (the sub-ROM's KYKLOK and PUTCHR); the case names come from the probe.
    python3 evidence/xkana_decode.py RUNFILE [--side ref|ours]"""
import os
import re
import sys

ASM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "bios", "spec", "xkana.asm")


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    names = re.findall(r"^ +db .*?; \d+ (.*)$", open(ASM).read().split("cases:\n")[-1], re.M)
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1))
        b += bytes(max(0, 3 + 72 * len(names) - len(b)))    # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k, name in enumerate(names):
            r = b[3 + 72 * k: 83 + 72 * k]
            w = [int.from_bytes(r[i:i + 2], "little") for i in range(71)]
            print(f"  {k} {name}: A={r[0]:02X} F={r[1]:02X} IFF={r[2] >> 7} BC={r[3:5].hex()} DE={r[5:7].hex()}"
                  f" HL={r[7:9].hex()} KANAST={r[9]:02X} MODE={r[10]:02X} R15={r[11]:02X} PUTPNT={r[13]:02X}{r[12]:02X}"
                  f" GETPNT={r[15]:02X}{r[14]:02X} KEYBUF={r[16:58].hex()} CAPST={r[58]:02X}")


if __name__ == "__main__":
    main()
