#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The arithmetic of DRAW and PLAY (overflow/mcl.asm) without an emulator: S and A of DRAW, PLAY's tones and its lengths.

The numbers are measurements: DRAW's in evidence/g6_draw_notes.md and evidence/mclread_probe.out, the tones and lengths in
docs/audio-slice3-characterization.md and evidence/playrate_grid_3way.out. How the strings are read is
evidence/mclread_probe.py's and evidence/playwait_probe.py's subject.

CLEAN-ROOM: our own code, run on a Z80 in Python, against measured values. No disassembly."""
import os
import subprocess
import sys
from _tmp import tp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from msxtest import Machine  # noqa: E402

ROM, SYM = tp("zb_mcl_sub.rom"), tp("zb_mcl_sub.sym")

# PSG periods measured on the VG-8020, octave 1 to 8 from C to B, and N96
REF_PERIODS = [
    3421, 3228, 3047, 2876, 2715, 2562, 2419, 2283, 2155, 2034, 1920, 1812,   # O1
    1711, 1614, 1524, 1438, 1358, 1281, 1210, 1142, 1078, 1017,  960,  906,   # O2
     855,  807,  762,  719,  679,  641,  605,  571,  539,  509,  480,  453,   # O3
     428,  404,  381,  360,  339,  320,  302,  285,  269,  254,  240,  227,   # O4
     214,  202,  190,  180,  170,  160,  151,  143,  135,  127,  120,  113,   # O5
     107,  101,   95,   90,   85,   80,   76,   71,   67,   64,   60,   57,   # O6
      53,   50,   48,   45,   42,   40,   38,   36,   34,   32,   30,   28,   # O7
      27,   25,   24,   22,   21,   20,   19,   18,   17,   16,   15,   14,   # O8
      13,                                                                      # C9
]

# U<n> with S: how far down it goes on the VG-8020 (the product is a word)
SCALE = {(32767, 4): -1, (32768, 4): 0, (33000, 4): 232, (40000, 4): 7232, (65535, 4): -1,
         (10, 3): 7, (10, 5): 12, (2, 5): 2, (-10, 3): -7, (10, 0): 10}
# a step and the angle -> the step drawn
TURN = [((0, -10), 0, (0, -10)), ((0, -10), 1, (-10, 0)), ((0, -10), 2, (0, 10)), ((0, -10), 3, (10, 0)),
        ((10, -10), 1, (-10, -10)), ((10, 0), 1, (0, -10))]


def signed(v):
    return v - 0x10000 if v & 0x8000 else v


def scaled(n, s):
    p = signed(n * s & 0xFFFF)
    return int(p / 4) if s else signed(n & 0xFFFF)


def ticks(tempo, length, dots):
    """Measured: 12000 / (T * L), cut off; the first dot adds half of it, each next one half of the last addend, rounded up at the
    first and as the shift leaves it after; at least 5."""
    t = add = 12000 // (tempo * length)
    for _ in range(dots):
        t += add // 2 + (add & 1)
        add //= 2
    return max(5, t)


def run():
    subprocess.run(["pasmo", "-I", "overflow", "--bin", "overflow/overflow.asm", ROM, SYM], cwd=ROOT, check=True, capture_output=True)
    m = Machine(ROM, SYM, rom_base=0)

    def neg_de(mm):                         # the main ROM's
        mm.cpu.de = -mm.cpu.de & 0xFFFF
    m.trap("neg_de", neg_de)
    bad = n = 0

    def check(ok, what):
        nonlocal bad, n
        n += 1
        if not ok:
            bad += 1
            print("FAIL", what)

    cases = {**{(k, s): scaled(k, s) for k in (0, 1, 2, 7, 10, 100, 1000, 9000, 20000, -1, -2, -5, -10) for s in (0, 1, 2, 3, 4, 5, 7, 9, 255)}, **SCALE}
    for (k, s), want in cases.items():
        m.poke(m.addr("DRWSCL"), [s])
        got = signed(m.call("dr_scale", de=k & 0xFFFF).de)
        check(got == want, f"DRAW: {k} at S{s} is {got}, not {want}")

    m.trap("p1cb", lambda mm: line.append((signed(mm.cpu.bc), signed(mm.cpu.de))))
    for (dx, dy), a, (wx, wy) in TURN:
        for flag, drawn, kept in ((0, True, True), (0x80, False, True), (0x40, True, False), (0xC0, False, False)):
            line = []
            m.poke_w(m.addr("GRPACX"), 100)
            m.poke_w(m.addr("GRPACY"), 90)
            m.poke(m.addr("DRWANG"), [a])
            m.poke(m.addr("DRWFLG"), [flag])
            m.call("dr_step", hl=dx & 0xFFFF, de=dy & 0xFFFF)
            to = (100 + wx, 90 + wy)
            last = tuple(int.from_bytes(bytes(m.peek(m.addr(c), 2)), "little") for c in ("GRPACX", "GRPACY"))
            check(line == ([to] if drawn else []) and last == (to if kept else (100, 90)), f"DRAW: {dx},{dy} at A{a}, flags {flag:02X}: {line} {last}")

    ix = 0xD000
    dots = []

    def getc(mm):
        mm.cpu.a = ord(".") if dots and dots.pop() else 0
        mm.cpu.f = mm.cpu.f & ~0x40 | (0 if mm.cpu.a else 0x40)
    m.trap("mcl_getc", getc)
    for tempo in (32, 60, 97, 120, 200, 255):
        for length in (1, 2, 3, 4, 8, 16, 33, 64):
            for d in range(4):
                m.poke(ix + 16, [length])
                m.poke(ix + 17, [tempo])
                want = ticks(tempo, length, d)
                for given in (0, length):
                    dots[:] = [1] * d
                    got = m.call("pl_ticks", de=given, ix=ix).hl
                    check(got == want, f"PLAY: T{tempo} L{length} and {d} dots: {got} ticks, not {want}")

    tone = []
    m.trap("pl_ticks", lambda mm: None)
    m.trap("pl_packet", lambda mm: tone.append(mm.cpu.de))
    for k, want in enumerate(REF_PERIODS):
        tone.clear()
        m.call("pl_tone", a=k // 12, bc=(k % 12 + 1) << 8, de=0, ix=ix)
        check(tone == [want], f"PLAY: note {k}: period {tone}, not {want}")
        if k:
            tone.clear()
            m.call("pl_n", de=k, ix=ix)
            check(tone == [want], f"PLAY: N{k}: period {tone}, not {want}")
    print(f"test_mcl: {n} checks, {bad} failed")
    return bad


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
