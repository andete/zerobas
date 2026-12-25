#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""PAINT's way through a picture (overflow/paint.asm) without an emulator: random screens of 64 by 48 blocks against a plain flood fill.

The BIOS's pixel calls are played by Python, with junk in every register they do not promise to keep. The order of the calls is
evidence/paintorder_probe.py's subject.

A stretch that goes back the other way starts one pixel too far to the left when its run ended at the screen's right edge, so a dot
in the last column can stay as it was: as on the VG-8020 (evidence/paint_random.py). A wall in that column takes that away.

CLEAN-ROOM: our own code, run on a Z80 in Python. No disassembly."""
import os
import random
import subprocess
import sys
from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from msxtest import Machine  # noqa: E402

ROM, SYM = tp("zb_paint_sub.rom"), tp("zb_paint_sub.sym")
W, H, BORDER, PAINT = 64, 48, 5, 7
fails = 0


def check(ok, what):
    global fails
    if not ok:
        fails += 1
        print("FAIL", what)


def picture(r, wall):
    """Lines and dots in the border's colour on an empty screen, and the last column if there is a wall."""
    p = [[0] * W for _ in range(H)]
    for _ in range(r.randint(0, 9)):
        x, y, n = r.randrange(W), r.randrange(H), r.randint(1, 60)
        dx, dy = r.choice([(1, 0), (0, 1), (1, 1), (-1, 1)])
        for _ in range(n):
            if 0 <= x < W and 0 <= y < H:
                p[y][x] = BORDER
            x, y = x + dx, y + dy
    for _ in range(r.choice([0, 0, 5, 300])):
        p[r.randrange(H)][r.randrange(W)] = BORDER
    for row in p:
        row[-1] = BORDER if wall else row[-1]
    return p


def flood(p, x, y):
    todo, q = [(x, y)], [row[:] for row in p]
    while todo:
        x, y = todo.pop()
        if 0 <= x < W and 0 <= y < H and q[y][x] not in (BORDER, PAINT):
            q[y][x] = PAINT
            todo += [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)]
    return q


class Bios:
    """The calls PAINT makes, on the picture p. CLOC holds y and x, CMASK a fixed $80."""

    def __init__(self, m, p):
        self.m, self.p, self.r = m, p, random.Random(1)
        for at, fn in ((0x0105, self.up), (0x010B, self.down), (0x00FF, self.left), (0x010E, self.scalxy), (0x0111, self.mapxyc),
                       (0x0114, self.fetchc), (0x0117, self.storec), (0x0129, self.pntini), (0x012C, self.scanr), (0x012F, self.scanl)):
            m.trap(at, fn)

    def cur(self):
        c = self.m.peek(self.m.addr("CLOC"), 2)
        return c[0], c[1]

    def put(self, x, y):
        self.m.poke(self.m.addr("CLOC"), bytes([x, y]))

    def junk(self, *regs):
        for n in regs:
            setattr(self.m.cpu, n, self.r.randrange(256))

    def carry(self, c):
        self.m.cpu.f = self.m.cpu.f & ~1 | c

    def step(self, dx, dy):
        x, y = self.cur()
        inside = 0 <= x + dx < W and 0 <= y + dy < H
        if inside:
            self.put(x + dx, y + dy)
        self.junk("a")
        self.carry(0 if inside else 1)

    def up(self, _):
        self.step(0, -1)

    def down(self, _):
        self.step(0, 1)

    def left(self, _):
        self.step(-1, 0)

    def scalxy(self, _):
        self.carry(1)

    def mapxyc(self, m):
        self.put(m.cpu.c, m.cpu.e)
        m.poke(m.addr("CMASK"), 0x80)
        self.junk("a", "d", "h", "l")

    def fetchc(self, m):
        m.cpu.l, m.cpu.h = self.cur()
        m.cpu.a = m.peek(m.addr("CMASK"))[0]

    def storec(self, m):
        self.put(m.cpu.l, m.cpu.h)
        m.poke(m.addr("CMASK"), m.cpu.a)

    def pntini(self, m):
        m.poke(m.addr("BRDATR"), m.cpu.a)
        self.carry(0)

    def scanr(self, m):
        x, y = self.cur()
        row, de, n, new = self.p[y], m.cpu.d << 8 | m.cpu.e, 0, 0
        while row[x] == BORDER and de:
            de -= 1
            if de and x == W - 1:
                de = 0
            if de:
                x += 1
        if de:
            m.poke(m.addr("CSAVEA"), bytes([x, y, 0x80]))
            while True:
                n, new, row[x] = n + 1, new | (row[x] != PAINT), PAINT
                if x == W - 1:
                    break
                x += 1
                if row[x] == BORDER:
                    break
        self.put(x, y)
        self.junk("a", "b")
        m.cpu.c, m.cpu.h, m.cpu.l, m.cpu.d, m.cpu.e = int(new), n >> 8, n & 255, de >> 8, de & 255

    def scanl(self, m):
        x, y = self.cur()
        row, n, new = self.p[y], 0, 0
        while x and row[x - 1] != BORDER:
            x -= 1
            n, new, row[x] = n + 1, new | (row[x] != PAINT), PAINT
        self.put(x, y)
        self.junk("a", "b", "d", "e")
        m.cpu.c, m.cpu.h, m.cpu.l = int(new), 0, n


def run():
    pasmo = os.environ.get("PASMO", "pasmo")
    subprocess.run([pasmo, *os.environ.get("PASMOFLAGS", "").split(), "-I", "overflow", "--bin", "overflow/overflow.asm", ROM, SYM], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    painted = edge = 0
    for seed in range(200):
        r, wall = random.Random(seed), seed % 2
        p = picture(r, wall)
        x, y = r.randrange(W), r.randrange(H)
        want = flood(p, x, y)
        m = Machine(ROM, SYM, rom_base=0)
        bios = Bios(m, p)
        m.poke_w(m.addr("GXPOS"), x)
        m.poke_w(m.addr("GYPOS"), y)
        m.poke_w(m.addr("STREND"), 0x9000)
        cpu = m.call("paint_start", max_steps=3_000_000, a=BORDER, h=0x81, l=0x23)
        left = {(i, bios.p[j][i], want[j][i]) for j in range(H) for i in range(W) if bios.p[j][i] != want[j][i]}
        check(not left or not wall and left == {(W - 1, 0, PAINT)}, f"picture {seed}: the painted blocks: {sorted(left)[:5]}")
        edge += bool(left)
        check((cpu.h, cpu.l) == (0x81, 0x23), f"picture {seed}: HL is the text at the end")
        painted += want[y][x] == PAINT
    check(painted > 130 and edge, "most of the pictures are painted, and some have the last column's dot")
    print("test_paint:", "PASS" if not fails else f"FAIL ({fails})")
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
