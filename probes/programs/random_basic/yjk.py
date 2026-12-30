# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""yjk -- SCREEN 10, 11 and 12 on the MSX2+ and the turbo R: gen(seed, n) -> a BASIC program's text.

As pages.py, which draws, copies and changes pages, with SET SCROLL and a change of the screen mode that keeps the picture as well.
"""
import random

import graphics
import pages

LINES, LIMIT = 15, 2400
MSX2P = True        # only the machines with these modes


class T(pages.T):
    modes = (10, 11, 12)

    def __init__(s, r):
        super().__init__(r)
        s.pages = 2
        s.colours = 16 if s.mode == 10 else 256

    def draw(s):
        return super().draw().replace("Q", "")      # an error stops the line that is still drawn, at a dot that depends on the time

    def other(s):
        r = s.r
        k = r.randrange(8)
        if k < 2:
            return "SET SCROLL " + ",".join(str(x) for x in (r.choice([r.randrange(512), 0, 511, 512, -1]), r.randrange(-1, 257), r.randrange(3), r.randrange(3))[:r.randrange(1, 5)])
        if k == 2:
            s.mode = r.choice([8, 10, 11, 12])
            return f"SCREEN {s.mode}"
        return super().other()

    def lines(s):
        out = []
        for x in super().lines():       # as in draw(): wait for the copy
            out += [x, "GOSUB 790"] if x.startswith("COPY") else [x]
        return out


def gen(seed, n=LINES):
    r = random.Random(seed * 86028121)
    x = graphics.gen(r.randrange(10 ** 9), n, T)
    return x.replace("DEFINT W-Y", "DEFINT W-Y:DIM Q%(13000)").replace("\r\n800 ", "\r\n790 IF VDP(-2)AND 1 THEN 790 ELSE RETURN\r\n800 ")
