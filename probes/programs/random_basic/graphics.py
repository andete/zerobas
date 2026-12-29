# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""graphics -- random graphics in SCREEN 2 and 3: gen(seed, n) -> a BASIC program's text.

A test is a subroutine (GOSUB from line 100+i): COLOR and SCREEN, then 1 to 7 of PSET, PRESET, LINE (B, BF, from the last point), CIRCLE (with arc and
aspect), PAINT, DRAW, COLOR, CLS, with coordinates outside the screen too, with STEP, and with wrong values. An error prints E and its number and
the program goes on. Then it reads 51 x 28 POINTs and prints a sum
of these colours for each of the 28 rows, so a row that differs says where to look. Four tests in ten read places all over the screen (every 5th x, every 7th
or 8th y); the others read every pixel of a window on something that was drawn, such as a circle's edge: X0,Y0 is its corner and XD,YD the steps, in the
test's last line.

Only POINT is used, no VRAM and no letters. A program always ends: its loops have fixed bounds.
graphics5.py is the same for SCREEN 5 and 8.
"""
import math
import random

LINES = 20
LIMIT = 2400        # seconds of the machine's time
HEAD = ["10 CLEAR 1000:ON ERROR GOTO 9000:DEFINT W-Y", '20 A=7:D$="U9R9"']


class T:
    """one test"""
    modes = (2, 3)
    logic = ()

    def __init__(s, r):
        s.r = r
        s.out = []
        s.focus = []
        s.mode = r.choice(s.modes)
        s.colours = 256 if s.mode == 8 else 16
        s.height = 212 if s.mode >= 5 else 192

    def c(s, *a):
        return s.r.choice(a)

    def xy(s, inside=.75):
        r = s.r
        if r.random() < inside:
            return r.randrange(256), r.randrange(s.height)
        if r.random() < .8:
            return r.randrange(-120, 380), r.randrange(-120, 320)
        big = [-32768, -1000, -1, 0, 255, 256, s.height - 1, s.height, 1000, 32767] + ([32768, 40000] if r.random() < .1 else [])
        return r.choice(big), r.choice(big)

    def at(s, inside=.75):
        if s.r.random() < .15:
            s.last = None
            return "STEP(%d,%d)" % (s.r.randrange(-90, 90), s.r.randrange(-70, 70))
        x, y = s.xy(inside)
        s.last = x, y
        s.focus.append((x, y))
        return "(%s,%s)" % (x if s.r.random() < .97 else "%d.5" % x, y)

    def col(s):
        r = s.r
        return str(r.choice([s.colours, 16, -1, 255, 256]) if r.random() < .03 else r.randrange(s.colours) if r.random() < .8 else r.randrange(16))

    def opt(s, *a):
        """[,a[,b...]] with holes, as BASIC allows"""
        a = [x if s.r.random() < .75 else "" for x in a[:s.r.randrange(len(a) + 1)]]
        while a and a[-1] == "":
            a.pop()
        return "".join("," + x for x in a)

    def op(s):
        return "," + s.r.choice(s.logic) if s.logic and s.r.random() < .4 else ""

    def pset(s):
        c = s.col()
        o = s.op()
        return s.c("PSET", "PSET", "PRESET") + s.at() + ("," + c + o if o or s.r.random() < .8 else "")

    def line(s):
        r = s.r
        a = s.at(.6) if r.random() < .7 else ""
        k = r.randrange(6)
        c = s.col()
        o = s.op()
        shape = "," + s.c("B", "BF") if k < 3 else ""
        if o and not shape:
            shape = ","
        if shape:
            return f"LINE{a}-{s.at(.6)},{c if o or r.random() < .85 else ''}{shape}{o}"
        return f"LINE{a}-{s.at(.6)}" + (f",{c}" if r.random() < .85 else "")

    def circle(s):
        r = s.r
        rad = str(r.randrange(0, 40) if r.random() < .5 else r.randrange(0, 130) if r.random() < .9 else s.c(-5, 200, 400, 1000, "9.6"))
        ang = lambda: s.c("0", "%.2f" % r.uniform(0, 6.28), "%.2f" % r.uniform(0, 6.28), "-%.2f" % r.uniform(0, 6.28), "3.14159", "6.28318", "7")  # noqa: E731
        asp = s.c("%.2f" % r.uniform(0, 1), "%.2f" % r.uniform(1, 4), "1", "0", "1.4", "10", ".5")
        at = s.at()
        more = s.opt(s.col(), ang(), ang(), asp)
        if s.last and float(rad) < 300:
            s.focus.pop()
            ratio = float(more.split(",")[4]) if more.count(",") == 4 else 1
            for _ in range(3):
                z = r.uniform(0, 6.28)
                s.focus.append((int(s.last[0] + float(rad) * math.cos(z) * min(1, 1 / max(ratio, .01))), int(s.last[1] + float(rad) * math.sin(z) * min(1, ratio))))
        return f"CIRCLE{at},{rad}{more}"

    def paint(s):
        return "PAINT" + s.at(.93) + s.opt(s.col(), s.col())

    def draw(s):
        r = s.r
        p = []
        for _ in range(r.randrange(1, 9)):
            k = r.randrange(22)
            if k < 12:
                p.append(s.c("", "", "", "B", "N") + r.choice("UDLREFGH") + (str(r.randrange(0, 60)) if r.random() < .9 else s.c("", "=A;", "300", "-9")))
            elif k < 15:
                x, y = s.xy()
                p.append(s.c("", "B", "N") + "M" + (f"{x},{y}" if r.random() < .5 and x >= 0 and y >= 0 else "%+d,%+d" % (r.randrange(-60, 60), r.randrange(-60, 60))))
            elif k == 15:
                p.append("A" + s.c("0", "1", "2", "3", "4", "=A;"))
            elif k == 16:
                p.append("S" + str(r.choice([1, 2, 3, 4, 5, 8, 12, 0, 255, r.randrange(1, 30)])))
            elif k < 20:
                p.append("C" + s.col())
            elif k == 20:
                p.append("XD$;")
            else:
                p.append(s.c(";", " ", "Q", "u5", "M9"))
        return 'DRAW"' + "".join(p) + '"'

    def other(s):
        k = s.r.randrange(4)
        if k == 0:
            return "CLS"
        return f"COLOR {s.r.randrange(s.colours)}" + (f",{s.r.randrange(s.colours)}" if s.r.random() < .4 else "")

    def lines(s):
        r = s.r
        s.out = [f"COLOR {r.randrange(1, 16)},{r.randrange(0, 16)}:SCREEN {s.mode}"]
        # DRAW's angle and scale stay from test to test: set them
        s.out.append('DRAW"A0S4"')
        kinds = [s.pset] * 2 + [s.line] * 5 + [s.circle] * 5 + [s.draw] * 4 + [s.paint] * 3 + [s.other]
        for i in range(r.randrange(1, 8)):
            s.out.append(r.choice(kinds)())
        near = [p for p in s.focus if 0 <= p[0] < 256 and 0 <= p[1] < s.height]
        if near and r.random() < .6:
            x, y = r.choice(near)
            s.out.append(f"X0={max(0, min(205, x - r.randrange(10, 41)))}:Y0={max(0, min(s.height - 28, y - r.randrange(5, 23)))}:XD=1:YD=1:GOSUB 800")
        else:
            s.out.append(f"X0={r.randrange(5)}:Y0=0:XD=5:YD={7 if s.height == 192 else 8}:GOSUB 800")
        return s.out


TAIL = ["800 FOR Y=Y0 TO Y0+27*YD STEP YD:Q!=0:W=0:FOR X=X0 TO X0+50*XD STEP XD:W=W+1:Q!=Q!+POINT(X,Y)*W:NEXT:LPRINT Q!;:NEXT:RETURN",
        '9000 LPRINT"E";ERR:RESUME NEXT']


def gen(seed, n=LINES, test=T):
    r = random.Random(seed * 104729)
    main, subs = [], []
    for i in range(n):
        at = 10000 + 100 * i
        main.append(f'{100 + i} LPRINT"{100 + i}:";:GOSUB {at}:LPRINT')
        for x in test(r).lines():
            subs.append(f"{at} {x}")
            at += 1
        subs.append(f"{at} RETURN")
    return "\r\n".join(HEAD + main + [f"{100 + n} SCREEN 0:END"] + TAIL + subs) + "\r\n"
