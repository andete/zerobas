#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xfont.asm (the font of the text modes); the case names come from the probe.
    python3 evidence/xfont_decode.py RUNFILE"""
import os
import re
import sys

ASM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "bios", "spec", "xfont.asm")


def main():
    names = re.findall(r"; \d+ (.*)$", open(ASM).read().split("cases:\n")[-1].split("cases_end:")[0], re.M)
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        for side in ("ref ", "ours"):
            m = re.search(rf"CAP {side}: ([0-9a-f]+)", blk)
            if not m:
                continue
            b = bytes.fromhex(m.group(1))
            print("#", blk.splitlines()[0].strip(" ="), side)
            for k, name in enumerate(names):
                r = b[3 + 16 * k: 19 + 16 * k]
                print(f"  {k} {name}: CGPBAS={r[0:2].hex()} SCRMOD={r[2]}"
                      f" sum={r[9] + 256 * r[10]:04X} not the font's={r[11] + 256 * r[12]}")


main()
