# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""mix3 -- mix.py for the MSX2+ and the turbo R: also SCREEN 10 to 12 and SET SCROLL."""
import graphics5
import mix
import settings3

LINES, LIMIT = 16, 2400
MSX2P = True        # for the MSX2+ and the turbo R


class T(mix.T, settings3.T):
    drawing = graphics5.T
    modes, widths, bases, regs = settings3.T.modes, settings3.T.widths, settings3.T.bases, settings3.T.regs
    wait = "GOSUB 890"
    start = ("13 SCREEN 5:FOR I=0 TO 3:SET PAGE 0,I:CLS:NEXT:SCREEN 0", "890 IF VDP(-2)AND 1 THEN 890", "891 RETURN")


def gen(seed, n=LINES):
    return mix.gen(seed, n, T)
