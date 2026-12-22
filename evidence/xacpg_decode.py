#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xacpg.asm (VRAM written with ACPAGE not 0): per case the changed 256-byte pages as address
ranges, the low byte of the first changed address, the four bytes LDIRMV read. Case names come from the probe.
    python3 evidence/xacpg_decode.py RUNFILE [--side ref|ours]"""
import os
import re
import sys

ASM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "bios", "spec", "xacpg.asm")


def ranges(bits):
    out, start = [], None
    for p in range(513):
        on = p < 512 and bits[p // 8] >> (p % 8) & 1
        if on and start is None:
            start = p
        if not on and start is not None:
            out.append(f"{start:03X}00-{p - 1:03X}FF")
            start = None
    return ",".join(out) or "none"


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    names = re.findall(r"; \d+ (.*)$", open(ASM).read().split("cases:\n")[-1].split("cases_end:")[0], re.M)
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {side} ?: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1))
        print("#", blk.splitlines()[0].strip(" =").split(".asm ")[-1], side)
        for k, name in enumerate(names):
            r = b[3 + 72 * k: 75 + 72 * k]
            print(f"  {k} {name}: VRAM={ranges(r)} first={r[64]:02X} read={r[65:69].hex()} SCRMOD={r[69]} ACPAGE={r[70]}")


main()
