#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xsubini.asm (CHGMOD, INITXT, INIT32, INIGRP, INIMLT); the case names come from the probe.
    python3 evidence/xsubini_decode.py RUNFILE [--side ref|ours]"""
import os
import re
import sys

PROBE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "bios", "spec", "xsubini.asm")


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
            r = b[3 + 88 * k: 91 + 88 * k]
            w = [r[i] | r[i + 1] << 8 for i in range(0, 88, 1) if i < 87]
            print(f"  {k} {name}: A={r[0]:02X} F={r[1]:02X} IFF={r[2] >> 7} R0-7={r[4:12].hex(' ')}"
                  f" R8-14={r[12:19].hex(' ')} copies={r[19:27].hex(' ')} / {r[27:34].hex(' ')} R18-23={r[34:40].hex(' ')}"
                  f" bases={w[40]:04X} {w[42]:04X} {w[44]:04X} {w[46]:04X} SCRMOD,OLDSCR,LINLEN={r[48]},{r[49]},{r[50]}"
                  f" CSR={r[51]},{r[52]} pages={r[53]},{r[54]} TXTCOL={w[55]:04X} ASPCT={w[57]:04X} {w[59]:04X}"
                  f" VRAM={' '.join(str(w[61 + 2 * i]) for i in range(8))} sums={w[77]:04X} {w[79]:04X}"
                  f" sprites={r[81:87].hex(' ')}")


if __name__ == "__main__":
    main()
