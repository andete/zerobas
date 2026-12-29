# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""graphics5 -- graphics.py for SCREEN 5 and 8 on the MSX2s: also colours up to 255 in SCREEN 8, lines to y=211, and the logical operations (XOR, TAND, ...).
"""
import graphics

LINES, LIMIT = graphics.LINES, graphics.LIMIT
MSX2 = True        # not for the MSX1s


class T(graphics.T):
    modes = (5, 8)
    logic = ("XOR", "OR", "AND", "PSET", "PRESET", "TXOR", "TOR", "TAND", "TPSET", "TPRESET")


def gen(seed, n=LINES):
    return graphics.gen(seed, n, T)
