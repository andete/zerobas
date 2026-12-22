#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xsubcls2.asm (the sub-ROM's CLS): per case the interrupt state, the cells and the four VRAM
windows, `left` where the preset $5A is still there.
    python3 evidence/xsubcls2_decode.py RUNFILE [--side ref|ours]"""
import re
import sys

# name, the windows' addresses
CASES = [
    ('SCREEN 0, DI', (0, 952, 960, 2048)),
    ('SCREEN 1, DI', (6144, 6904, 6912, 8192)),
    ('SCREEN 2, DI', (0, 6136, 8192, 14328)),
    ('SCREEN 3, DI', (0, 1528, 1536, 2048)),
    ('SCREEN 4, DI', (0, 6136, 8192, 14328)),
    ('SCREEN 5, DI', (0, 27128, 27136, 32768)),
    ('SCREEN 6, DI', (0, 27128, 27136, 32768)),
    ('SCREEN 7, DI', (0, 54264, 54272, 65536)),
    ('SCREEN 8, DI', (0, 54264, 54272, 65536)),
    ('SCREEN 0, EI', (0, 952, 960, 2048)),
    ('SCREEN 1, EI', (6144, 6904, 6912, 8192)),
    ('SCREEN 2, EI', (0, 6136, 8192, 14328)),
    ('SCREEN 3, EI', (0, 1528, 1536, 2048)),
    ('SCREEN 4, EI', (0, 6136, 8192, 14328)),
    ('SCREEN 5, EI', (0, 27128, 27136, 32768)),
    ('SCREEN 6, EI', (0, 27128, 27136, 32768)),
    ('SCREEN 7, EI', (0, 54264, 54272, 65536)),
    ('SCREEN 8, EI', (0, 54264, 54272, 65536)),
    ('SCREEN 5 BAKCLR $0F', (0, 27128, 27136, 32768)),
    ('SCREEN 5 BAKCLR $4A', (0, 27128, 27136, 32768)),
    ('SCREEN 6 BAKCLR $01', (0, 27128, 27136, 32768)),
    ('SCREEN 6 BAKCLR $02', (0, 27128, 27136, 32768)),
    ('SCREEN 6 BAKCLR $04', (0, 27128, 27136, 32768)),
    ('SCREEN 6 BAKCLR $08', (0, 27128, 27136, 32768)),
    ('SCREEN 6 BAKCLR $4A', (0, 27128, 27136, 32768)),
    ('SCREEN 7 BAKCLR $4A', (0, 54264, 54272, 65536)),
    ('SCREEN 8 BAKCLR $FF', (0, 54264, 54272, 65536)),
    ('SCREEN 5 ACPAGE 1', (0, 32768, 59896, 59904)),
    ('SCREEN 5 ACPAGE 3 DPPAGE 2', (0, 65536, 98304, 125432)),
    ('SCREEN 5 DPPAGE 1', (0, 27128, 32768, 59896)),
    ('SCREEN 7 ACPAGE 1', (0, 65536, 119800, 119808)),
    ('SCREEN 5 192 lines', (24568, 24576, 27128, 27136)),
    ('SCREEN 8 192 lines', (49144, 49152, 54264, 54272)),
    ('SCREEN 8 LOGOPR 3', (0, 54264, 54272, 65536)),
    ('SCREEN 0 80 columns', (0, 1912, 1920, 2048)),
    ('SCREEN 0 80 columns, 212 to 216 cells on', (2056, 2144, 2152, 2280)),
    ('SCREEN 0 LINLEN 37', (0, 952, 960, 2048)),
    ('SCREEN 0 LINLEN 41', (952, 960, 1912, 1920)),
    ('SCREEN 0 NAMBAS $2000', (0, 952, 8192, 9144)),
    ('SCREEN 0 TXTNAM $2000', (0, 952, 8192, 9144)),
    ('SCREEN 2 GRPCGP $2000', (0, 6136, 8192, 14328)),
    ('SCREEN 3 MLTCGP $1000', (0, 1528, 4096, 5624)),
    ('SCREEN 0 key line on', (0, 952, 960, 2048)),
    ('SCREEN 0 key line off', (0, 952, 960, 2048)),
    ('SCRMOD 9 in SCREEN 5', (0, 27128, 27136, 32768)),
    ('SCRMOD $FF in SCREEN 5', (0, 27128, 27136, 32768)),
    ('SCRMOD 10 in SCREEN 8', (0, 54264, 54272, 65536)),
    ('SCRMOD 12 in SCREEN 8', (0, 54264, 54272, 65536)),
    ('SCRMOD 9 in SCREEN 7', (0, 120, 128, 54264)),
    ('SCRMOD 9 in SCREEN 2', (0, 6136, 8192, 14328)),
    ('SCRMOD 5 in SCREEN 7', (0, 120, 128, 54264)),
]


def short(b):
    return "left" if b == b"\x5a" * len(b) else f"{b[0]:02x}" if len(set(b)) == 1 else b.hex()


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1)) + bytes(0x0F00)       # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k in range(b[1]):
            r = b[2 + 64 * k: 66 + 64 * k]
            name, wins = CASES[k]
            lt = r[8:32]
            ltt = "left" if lt == b"\x77" * 24 else "24..1" if lt == bytes(range(24, 0, -1)) else lt.hex()
            print(f"  {k} {name}: IFF={r[1]} CSRY={r[2]} CSRX={r[3]} CNSDFG={r[4]:02X} LOGOPR={r[5]:02X} BAKCLR={r[6]:02X}"
                  f" SCRMOD={r[7]} LINTTB {ltt} | "
                  + ", ".join(f"{a:05X} {short(r[32 + 8 * i: 40 + 8 * i])}" for i, a in enumerate(wins)))


if __name__ == "__main__":
    main()
