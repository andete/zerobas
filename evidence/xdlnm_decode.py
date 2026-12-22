#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xdlnm.asm (the sub-ROM's DELLNO and INSLNO, the main ROM's EOL); the case names come from the probe.
    python3 evidence/xdlnm_decode.py RUNFILE [--side ref|ours]"""
import os
import re
import sys

ASM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "bios", "spec", "xdlnm.asm")


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    names = re.findall(r"^ +db .*?; \d+ (.*)$", open(ASM).read().split("cases:\n")[-1], re.M)
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1))
        b += bytes(max(0, 3 + 80 * len(names) - len(b)))    # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k, name in enumerate(names):
            r = b[3 + 80 * k: 83 + 80 * k]
            w = [int.from_bytes(r[i:i + 2], "little") for i in range(79)]
            vram = " ".join(f"{i}:{w[46 + 4 * i]}/{w[48 + 4 * i]:04X}" for i in range(8) if w[46 + 4 * i])
            print(f"  {k} {name}: A={r[0]:02X} F={r[1]:02X} IFF={r[2] >> 7} BC={r[3:5].hex()} DE={r[5:7].hex()}"
                  f" HL={r[7:9].hex()} CSR={r[9]},{r[10]} CNSDFG={r[11]:02X} LINLEN={r[12]} FBB1={r[13]:02X}"
                  f" LINTTB={r[14:38].hex()} FBCA={r[38:40].hex()} VRAM={vram or 'untouched'}")


if __name__ == "__main__":
    main()
