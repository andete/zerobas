# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""screen80 -- screen.py for the MSX2s, with WIDTH up to 80."""
import screen

LINES, LIMIT = screen.LINES, 3000
MSX2 = True        # not for the MSX1s


def gen(seed, n=LINES):
    return screen.gen(seed, n, (80, 80, 79, 41, 60, 40))
