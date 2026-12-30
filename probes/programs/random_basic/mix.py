# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""mix -- the statements of settings.py and of graphics.py in one program: gen(seed, n) -> a BASIC program's text.

A drawing statement may come in any mode, also a text mode, and after any setting. After each test come the cells and registers of settings.py, the graphics cursor and DRAW's cells,
and on a drawing screen the sum of 40 POINTs. mix2.py is the same for the MSX2s, mix3.py for the MSX2+ and the turbo R."""
import random

import graphics
import settings

LINES, LIMIT = 20, 1800
WORK = "F3F2,FCB3,FCB4,FCB5,FCB6,FCB7,FCB8,FCB9,FCBA,FCBB,FCBC,FCBD".split(",")


class T(settings.T):
    drawing = graphics.T

    def __init__(self, seed):
        super().__init__(seed)
        self.g = self.drawing(random.Random(seed * 7 + 1))

    def statement(self):
        if self.r.random() < .5:
            x = self.r.choice([self.g.pset, self.g.pset, self.g.line, self.g.line, self.g.circle, self.g.draw, self.g.draw, self.g.paint, self.g.other])()
            return x + (":" + self.wait if self.wait and x.startswith(("LINE", "PAINT")) else "")
        return super().statement()

    wait = ""
    start = ()


def gen(seed, n=LINES, kind=T):
    p = settings.gen(seed + 900, n, kind).split("\r\n")
    out = []
    for x in p:
        if x.startswith("830 "):
            out += [f"{825 + k} " + ":".join(f"LPRINT PEEK(&H{c});" for c in WORK[6 * k:6 * k + 6]) for k in (0, 1)]
            out.append("830 M=PEEK(&HFCAF):IF M<2 THEN 835")
            out.append("832 S!=0:FOR Y=3 TO 180 STEP 25:FOR X=5 TO 250 STEP 54:S!=S!+POINT(X,Y)*(X+Y):NEXT:NEXT:LPRINT\"D\";S!;:RETURN")
        else:
            out.append(x)
        if x.startswith("10 "):
            out += ['12 A=7:D$="U9R9"'] + list(kind.start)
    return "\r\n".join(out)
