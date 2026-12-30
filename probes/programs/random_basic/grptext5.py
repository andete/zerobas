# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""grptext5 -- grptext.py for the MSX2s: SCREEN 4 to 8, with the logical operations."""
import graphics5
import grptext

LINES, LIMIT = 12, grptext.LIMIT
MSX2 = True        # not for the MSX1s


class T(grptext.T):
    modes = (4, 5, 5, 6, 7, 8)
    logic = graphics5.T.logic


def gen(seed, n=LINES):
    return grptext.gen(seed, n, T)
