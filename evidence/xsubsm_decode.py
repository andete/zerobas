#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xsubsm.asm (SETTXT, SETT32, SETGRP, SETMLT); the case names come from the probe's table.
    python3 evidence/xsubsm_decode.py RUNFILE [--side ref|ours]"""
import os
import re
import sys

PROBE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "bios", "spec", "xsubsm.asm")


def main():
    names = re.findall(r"^ +db .*; \d+ (.*)$", open(PROBE).read(), flags=re.M)
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1)) + bytes(0x3000)       # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k, name in enumerate(names):
            r = b[3 + 42 * k: 45 + 42 * k]
            print(f"  {k} {name}: A={r[0]:02X} F={r[1]:02X} IX,IY={r[2] >> 2 & 3} IFF={r[2] >> 7} cells={r[3]}"
                  f" R0-7={r[4:12].hex(' ')} R8-14={r[12:19].hex(' ')} copies={r[19:27].hex(' ')} / {r[27:34].hex(' ')}"
                  f" R18-23={r[34:40].hex(' ')} R26={r[40]:02X}")


if __name__ == "__main__":
    main()
