# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""mix2 -- mix.py for the MSX2s: modes to 8, the logical operations, SET."""
import graphics5
import mix
import settings2

LINES, LIMIT = 16, 2400
MSX2 = True        # not for the MSX1s


class T(mix.T, settings2.T):
    drawing = graphics5.T
    modes, widths, bases, regs = settings2.T.modes, settings2.T.widths, settings2.T.bases, settings2.T.regs
    wait = "GOSUB 890"
    start = ("13 SCREEN 5:FOR I=0 TO 3:SET PAGE 0,I:CLS:NEXT:SCREEN 0", "890 IF VDP(-2)AND 1 THEN 890", "891 RETURN")


def gen(seed, n=LINES):
    return mix.gen(seed, n, T)
