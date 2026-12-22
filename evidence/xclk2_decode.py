#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xclk2.asm (the sub-ROM's REDCLK / WRTCLK, recorded as relations to the clock IC's ports) and
mark the cases that break the pages' rules: MODE after = (MODE before AND $0C) OR the block; REDCLK's A and F those of
AND $0F on the named register.
    python3 evidence/xclk2_decode.py RUNFILE [--side ref|ours]"""
import re
import sys


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1))
        b += bytes(0x400 - len(b))              # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k in range(102):
            c, m0, m1, a, f, rb, rc, keep, iff, held = b[2 + 10 * k: 12 + 10 * k]
            odd = []
            if m1 != (m0 & 12 | c >> 4 & 3):
                odd.append("MODE")
            if k < 72 and a:
                odd.append("A")
            if k < 72 and f:
                odd.append("F")
            what = (f"A^port={a:02X} F^flags={f:02X}" if k < 72 else f"A={a:02X} F={f:02X} register={held:X}")
            print(f"  {k} {'REDCLK' if k < 72 else 'WRTCLK'} C={c:02X} MODE {m0:X}->{m1:X} {what} B^={rb:02X} C^={rc:02X}"
                  f" DE/HL {'changed' if keep else 'kept'} IFF={iff}" + (f"   <- {' '.join(odd)}" if odd else ""))


if __name__ == "__main__":
    main()
