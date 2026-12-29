# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""pages -- SCREEN 5, 6, 7 and 8 on the MSX2s, with pages and COPY: gen(seed, n) -> a BASIC program's text.

As graphics.py, and also: 512 wide screens, SET PAGE, COPY of a rectangle to another place, page, array or file and back, with directions and logical operations, COLOR=(...), a text with
OPEN"GRP:" is left out (its letters differ). A test reads POINTs of the page it draws on.
"""
import random

import graphics

LINES, LIMIT = 15, 2400
MSX2 = True        # not for the MSX1s


class T(graphics.T):
    modes = (5, 5, 6, 7, 8)
    logic = ("XOR", "OR", "AND", "PSET", "PRESET", "TXOR", "TOR", "TAND", "TPSET", "TPRESET")

    def __init__(s, r):
        super().__init__(r)
        s.wide = 512 if s.mode in (6, 7) else 256
        s.pages = 4 if s.mode in (5, 6) else 2
        s.colours = {6: 4, 8: 256}.get(s.mode, 16)
        s.array = False

    def xy(s, inside=.8):
        x, y = super().xy(inside)
        return (x * 2 + s.r.randrange(2) if s.wide == 512 and abs(x) < 1000 else x), y

    def box(s):
        r = s.r
        w, h = r.randrange(1, r.choice([9, 60, 200])), r.randrange(1, r.choice([9, 60, 120]))
        x, y = r.randrange(0, s.wide - w), r.randrange(0, s.height - h)
        s.focus += [(x, y), (x + w, y + h)]
        a, b = (x, y), (x + w, y + h)
        if r.random() < .2:
            a, b = (x + w, y), (x, y + h)
        if r.random() < .15:
            a, b = b, a
        return a, b

    def copy(s):
        r = s.r
        a, b = s.box()
        page = lambda: s.c("", "", ",%d" % r.randrange(s.pages if r.random() < .95 else 5))  # noqa: E731
        source = f"({a[0]},{a[1]})-{'STEP(%d,%d)' % (b[0] - a[0], b[1] - a[1]) if r.random() < .15 else '(%d,%d)' % b}{page()}"
        x, y = s.xy(.95)
        s.focus += [(x, y), (x + 5, y + 5)]
        dest = f"({x},{y})"
        p = page()
        o = s.op()
        dest += (p or ("," if o else "")) + o
        k = r.randrange(9)
        if k < 5:
            return f"COPY{source} TO {dest}"
        if k == 5:
            s.array = True
            return f"COPY{source} TO Q%"
        if k == 6 and s.array:
            return f"COPY Q%{s.c('', ',0', ',1', ',2', ',3')} TO {dest}"
        if k == 7:
            s.disk = True
            return f'COPY{source} TO "P"'
        if k == 8 and getattr(s, "disk", 0):
            return f'COPY"P"{s.c("", ",0", ",1", ",2", ",3")} TO {dest}'
        return f"COPY{source} TO {dest}"

    def other(s):
        r = s.r
        k = r.randrange(6)
        if k == 0:
            return "CLS"
        if k < 4:
            p = r.randrange(s.pages)
            return f"SET PAGE {s.c(p, 0, '')},{r.randrange(s.pages)}"
        return f"COLOR {r.randrange(s.colours)}" + (f",{r.randrange(s.colours)}" if r.random() < .4 else "")

    def lines(s):
        r = s.r
        s.out = [f"COLOR {r.randrange(1, min(16, s.colours))},{r.randrange(0, min(16, s.colours))}:SCREEN {s.mode}", 'DRAW"A0S4"']
        for p in range(1, s.pages):     # what is on a page before is not the program's
            if p < 2 or r.random() < 1:
                s.out.append(f"SET PAGE 0,{p}:CLS")
        s.out.append("SET PAGE 0,0")
        kinds = [s.pset] + [s.line] * 4 + [s.circle] * 2 + [s.draw] * 2 + [s.paint] + [s.copy] * 7 + [s.other] * 3
        for i in range(r.randrange(2, 12)):
            s.out.append(r.choice(kinds)())
        near = [p for p in s.focus if 0 <= p[0] < s.wide and 0 <= p[1] < s.height]
        for p in sorted(r.sample(range(s.pages), 2)):
            s.out.append(f"SET PAGE 0,{p}")
            if near and r.random() < .6:
                x, y = r.choice(near)
                s.out.append(f"X0={max(0, min(s.wide - 51, x - r.randrange(10, 41)))}:Y0={max(0, min(s.height - 28, y - r.randrange(5, 23)))}:XD=1:YD=1:GOSUB 800")
            else:
                s.out.append(f"X0={r.randrange(5)}:Y0=0:XD={s.wide // 51}:YD=7:GOSUB 800")
        return s.out


def gen(seed, n=LINES):
    r = random.Random(seed * 122949823)
    x = graphics.gen(r.randrange(10 ** 9), n, T)
    return x.replace("DEFINT W-Y", "DEFINT W-Y:DIM Q%(13000)")
