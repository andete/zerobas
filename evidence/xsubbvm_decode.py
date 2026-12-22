#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Decode probes/bios/spec/xsubbvm.asm (the sub-ROM's BLTVM): per case the carry, IFF2, the block's cells that changed (NX
and NY taken from the array are the rule), and the window after the call; `=` when the window is what a dot by dot model
of LMMC gives.
    python3 evidence/xsubbvm_decode.py RUNFILE [--side ref|ours]"""
import re
import sys

# name, SCRMOD, DX, DY, NX, NY, ARG, LOGOP, ACPAGE, the window's first byte, its first row
CASES = [
    ('SCREEN 5 8x4', 5, 8, 2, 8, 4, 0, 0, 0, 0, 2),
    ('SCREEN 5 7x3', 5, 8, 2, 7, 3, 0, 0, 0, 0, 2),
    ('SCREEN 6 7x3', 6, 8, 2, 7, 3, 0, 0, 0, 0, 2),
    ('SCREEN 7 7x3', 7, 8, 2, 7, 3, 0, 0, 0, 0, 2),
    ('SCREEN 8 3x3', 8, 8, 2, 3, 3, 0, 0, 0, 0, 2),
    ('SCREEN 6 5x1', 6, 8, 2, 5, 1, 0, 0, 0, 0, 2),
    ('SCREEN 5 to X 9, 4x2', 5, 9, 2, 4, 2, 0, 0, 0, 0, 2),
    ('SCREEN 6 to X 9, 5x2', 6, 9, 2, 5, 2, 0, 0, 0, 0, 2),
    ('SCREEN 6 to X 11, 8x1', 6, 11, 2, 8, 1, 0, 0, 0, 0, 2),
    ('SCREEN 5 DIX to X 15, 8x2', 5, 15, 2, 8, 2, 4, 0, 0, 0, 2),
    ('SCREEN 5 DIY to Y 5, 4x4', 5, 8, 5, 4, 4, 8, 0, 0, 0, 2),
    ('SCREEN 8 DIX DIY to (11,4), 4x3', 8, 11, 4, 4, 3, 12, 0, 0, 0, 2),
    ('LOGOP 3', 5, 8, 2, 8, 2, 0, 3, 0, 0, 2),
    ('LOGOP 8', 5, 8, 2, 8, 2, 0, 8, 0, 0, 2),
    ('LOGOP $13', 5, 8, 2, 8, 2, 0, 19, 0, 0, 2),
    ('LOGOP 5', 5, 8, 2, 8, 2, 0, 5, 0, 0, 2),
    ('ARG $43', 5, 8, 2, 8, 2, 67, 0, 0, 0, 2),
    ('ACPAGE 1', 5, 8, 2, 8, 2, 0, 0, 1, 0, 2),
    ('SCREEN 5 a dot', 5, 8, 2, 1, 1, 0, 0, 0, 0, 2),
    ('SCREEN 8 a dot', 8, 8, 2, 1, 1, 0, 0, 0, 0, 2),
    ('SCREEN 5 to X 250, 16x2', 5, 250, 2, 16, 2, 0, 0, 0, 112, 2),
    ('SCREEN 8 to X 250, 16x2', 8, 250, 2, 16, 2, 0, 0, 0, 240, 2),
    ('SCREEN 5 DIX to X 3, 8x2', 5, 3, 2, 8, 2, 4, 0, 0, 0, 2),
    ('SCREEN 5 to Y 210, 4x4', 5, 8, 210, 4, 4, 0, 0, 0, 0, 210),
    ('SCREEN 5 DIY to Y 1, 4x4', 5, 8, 1, 4, 4, 8, 0, 0, 0, 0),
    ('NX 257', 5, 0, 2, 257, 2, 0, 0, 0, 0, 2),
    ('NX 256', 5, 0, 2, 256, 2, 0, 0, 0, 112, 2),
    ('NX 0', 5, 8, 2, 0, 1, 0, 0, 0, 0, 2),
    ('NY 0', 5, 8, 2, 2, 0, 0, 0, 0, 0, 2),
    ('NX 300', 5, 0, 2, 300, 2, 0, 0, 0, 0, 2),
    ('NY 213', 5, 8, 0, 2, 213, 0, 0, 0, 0, 210),
    ('NY 212', 5, 8, 0, 2, 212, 0, 0, 0, 0, 210),
    ('SCREEN 6 NX 513', 6, 0, 2, 513, 1, 0, 0, 0, 0, 2),
]
BITS = {5: 4, 6: 2, 7: 4, 8: 8}


def step(v):
    return (v * 5 + 1) & 255


def model(mode, dx, dy, nx, ny, arg, lop, wb, wy):
    """the window if the dots go one by one, NX to a row, those outside the screen used up but not drawn; None: a byte the
    probe did not preset"""
    v, mem, bits = 0, {}, BITS[mode]
    n, mask, width = 8 // bits, (1 << bits) - 1, 256 if mode >= 7 else 128
    for y in list(range(16)) + list(range(208, 216)):
        for i in list(range(32)) + list(range(width - 8, width)):
            v = step(v)
            mem[y, i] = v
    v, data = 0, []
    for _ in range(1020):
        v = step(v)
        data += [v >> (bits * (n - 1 - k)) & mask for k in range(n)]
    d = iter(data)
    ops = {0: lambda s, t: s, 1: lambda s, t: s & t, 2: lambda s, t: s | t, 3: lambda s, t: s ^ t, 4: lambda s, t: ~s & mask}
    for j in range(ny):
        y = dy + (-j if arg & 8 else j)
        if y < 0:
            break
        for i in range(nx):
            x, s = dx + (-i if arg & 4 else i), next(d)
            if not 0 <= x < width * n:
                continue
            sh = bits * (n - 1 - x % n)
            old = mem.get((y, x // n), 0)
            t, op = old >> sh & mask, lop & 15
            if op & 7 > 4 or op & 8 and s == 0:
                continue
            mem[y, x // n] = old & ~(mask << sh) | ops[op & 7](s, t) << sh
    return [[mem.get((wy + r, wb + k)) for k in range(16)] for r in range(4)]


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
            name, mode, dx, dy, nx, ny, arg, lop, _, wb, wy = CASES[k]
            refused = not 0 < nx <= (512 if mode in (6, 7) else 256) or not 0 < ny <= 212
            if refused:
                nx, ny = 0x3333, 0x1111         # the block's own, as preset
            want = b"".join(w.to_bytes(2, "little") for w in (0xD200, 0x1234, dx, dy, nx, ny)) + bytes([0x77, arg, lop])
            block = ("kept" if refused else "NX NY stored") if r[4:19] == want else r[4:19].hex(" ")
            print(f"  {k} {name}: carry={r[2]} IFF={r[3]} block {block}")
            for y, exp in enumerate(model(mode, dx, dy, 0 if refused else nx, ny, arg, lop, wb, wy)):
                got = r[22 + 16 * y: 38 + 16 * y]
                print(f"     row {wy + y}: {got.hex(' ')}" + (" =" if all(e in (None, g) for e, g in zip(exp, got)) else
                                                                  "   <- not the model's"))


if __name__ == "__main__":
    main()
