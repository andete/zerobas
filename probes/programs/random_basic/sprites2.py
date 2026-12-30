# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""sprites2 -- sprites.py for SCREEN 4 to 8 on the MSX2s: gen(seed, n) -> a BASIC program's text.

COLOR SPRITE(n)=colour and COLOR SPRITE$(n)=the sixteen lines' colours are in it as well; of each plane that is printed a sum of its sixteen colour bytes too.
"""
import random

import sprites

LINES, LIMIT = 12, 900
MSX2 = True        # not for the MSX1s


class T(sprites.T):
    modes = (4, 5, 6, 7, 8)

    def colour(s):
        return f"COLOR SPRITE({s.plane()})={s.r.choice([s.number(16), s.number(16), s.number(128)])}"

    def plane(s):
        """not 29 to 31: there the originals lose what a PUT SPRITE leaves out (docs/known-differences.md)"""
        p = super().plane()
        return p - 12 if str(p) in ("29", "30", "31") else p

    def colours(s):
        r = s.r
        return f"COLOR SPRITE$({s.plane()})=" + r.choice([s.shape(), f"STRING$({r.randrange(18)},{r.randrange(16)})", f"STRING$(16,{r.choice([15, 32, 64, 79, 128, 143])})"])

    def kinds(s):
        return super().kinds() + [s.colour] * 3 + [s.colours] * 5

    def tables(s):
        a = f"BASE({5 * s.mode + 3})"
        for x in super().tables():
            p = int(x.split("+")[1].split(":")[0]) // 4
            y, xs = x.split("LPRINT ")[0] + "Y=VPEEK(P):LPRINT Y;:IF Y<>217 THEN LPRINT VPEEK(P+1);", x.split(":")[0]
            yield y                                      # a plane never placed holds old memory
            yield xs + ":LPRINT VPEEK(P+2);"             # the fourth byte means nothing in these modes
            yield f"Q=0:FOR I=0 TO 15:Q=(Q*3+VPEEK({a}+{16 * p - 512}+I))MOD 9973:NEXT:LPRINT Q;"


def gen(seed, n=LINES):
    r = random.Random(seed * 86028121)
    return sprites.gen(r.randrange(10 ** 9), n, T)
