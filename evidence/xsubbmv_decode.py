#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xsubbmv.asm (the sub-ROM's BLTMV): per case the carry, IFF2, the block's cells that changed, how many
bytes were written from the destination on, the header and the first 60 data bytes, next to the dots the source holds.
    python3 evidence/xsubbmv_decode.py RUNFILE [--side ref|ours]"""
import re
import sys

# name, SCRMOD, SX, SY, NX, NY, ARG, LOGOP, ACPAGE
CASES = [
    ('SCREEN 5 8x4', 5, 8, 8, 8, 4, 0, 0, 0),
    ('SCREEN 5 7x3', 5, 8, 8, 7, 3, 0, 0, 0),
    ('SCREEN 6 7x3', 6, 8, 8, 7, 3, 0, 0, 0),
    ('SCREEN 7 7x3', 7, 8, 8, 7, 3, 0, 0, 0),
    ('SCREEN 8 3x3', 8, 8, 8, 3, 3, 0, 0, 0),
    ('SCREEN 5 5x1', 5, 8, 8, 5, 1, 0, 0, 0),
    ('SCREEN 6 5x1', 6, 8, 8, 5, 1, 0, 0, 0),
    ('SCREEN 6 6x1', 6, 8, 8, 6, 1, 0, 0, 0),
    ('SCREEN 5 from X 9, 4x2', 5, 9, 8, 4, 2, 0, 0, 0),
    ('SCREEN 6 from X 9, 5x2', 6, 9, 8, 5, 2, 0, 0, 0),
    ('SCREEN 6 from X 11, 8x1', 6, 11, 8, 8, 1, 0, 0, 0),
    ('SCREEN 5 DIX from X 15, 8x2', 5, 15, 8, 8, 2, 4, 0, 0),
    ('SCREEN 5 DIY from Y 11, 4x4', 5, 8, 11, 4, 4, 8, 0, 0),
    ('SCREEN 8 DIX DIY from (11,10), 4x3', 8, 11, 10, 4, 3, 12, 0, 0),
    ('LOGOP $13', 5, 8, 8, 8, 2, 0, 19, 0),
    ('ARG $43', 5, 8, 8, 8, 2, 67, 0, 0),
    ('ACPAGE 1', 5, 8, 8, 8, 2, 0, 0, 1),
    ('SCREEN 5 a dot', 5, 8, 8, 1, 1, 0, 0, 0),
    ('SCREEN 8 a dot', 8, 8, 8, 1, 1, 0, 0, 0),
    ('SCREEN 5 from X 250, 16x2', 5, 250, 8, 16, 2, 0, 0, 0),
    ('SCREEN 8 from X 250, 16x2', 8, 250, 8, 16, 2, 0, 0, 0),
    ('SCREEN 5 DIX from X 3, 8x2', 5, 3, 8, 8, 2, 4, 0, 0),
    ('SCREEN 5 from Y 210, 4x4', 5, 8, 210, 4, 4, 0, 0, 0),
    ('SCREEN 5 DIY from Y 1, 4x4', 5, 8, 1, 4, 4, 8, 0, 0),
    ('NX 257', 5, 8, 8, 257, 1, 0, 0, 0),
    ('NX 256', 5, 8, 8, 256, 1, 0, 0, 0),
]
BITS = {5: 4, 6: 2, 7: 4, 8: 8}


def dots(mode, sx, sy, nx, ny, arg):
    """the source's dots in the command's order, packed most significant first; .. where the row is not preset"""
    v, mem = 0, {}
    width = 256 if mode >= 7 else 128
    for y in list(range(16)) + list(range(208, 216)):
        for i in list(range(32)) + list(range(width - 8, width)):
            v = (v * 5 + 1) & 255
            mem[y, i] = v
    n = 8 // BITS[mode]
    out = []
    for j in range(ny):
        for i in range(nx):
            x, y = sx + (-i if arg & 4 else i), sy + (-j if arg & 8 else j)
            b = mem.get((y, x // n)) if 0 <= x < width * n else None
            out.append(None if b is None else b >> (BITS[mode] * (n - 1 - x % n)) & ((1 << BITS[mode]) - 1))
    res = []
    for i in range(0, len(out), n):
        p = out[i: i + n]
        if None in p:
            res.append("..")
        else:
            res.append(f"{sum(d << BITS[mode] * (n - 1 - k) for k, d in enumerate(p)):02x}")
    return " ".join(res[:60])


def main():
    side = sys.argv[sys.argv.index("--side") + 1] if "--side" in sys.argv else "ref"
    for blk in re.split(r"^===== ", open(sys.argv[1]).read(), flags=re.M)[1:]:
        m = re.search(rf"CAP {'ref ' if side == 'ref' else 'ours'}: ([0-9a-f]+)", blk)
        if not m:
            continue
        b = bytes.fromhex(m.group(1)) + bytes(0xE00)        # biosl_run trims trailing zeros
        if b[0] != 0xA5:
            sys.exit("FAIL: no $A5 sentinel")
        print("#", blk.split("\n", 1)[0].split(".asm ")[-1].split(" =")[0], side)
        for k in range(b[1]):
            r = b[2 + 96 * k: 98 + 96 * k]
            name, mode, sx, sy, nx, ny, arg, lop, _ = CASES[k]
            want = b"".join(w.to_bytes(2, "little") for w in (sx, sy, 0xD200, 0x1234, nx, ny)) + bytes([0x77, arg, lop])
            n = r[20] | r[21] << 8
            block = "kept" if r[4:19] == want else r[4:19].hex(" ")
            print(f"  {k} {name}: carry={r[2]} IFF={r[3]} block {block}; {n} bytes: "
                  f"{r[22:26].hex(' ')} | {r[26: 22 + min(n, 64)].hex(' ')}")
            print(f"       source: {dots(mode, sx, sy, nx, ny, arg)}")


if __name__ == "__main__":
    main()
