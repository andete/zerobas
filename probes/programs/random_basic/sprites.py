# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""sprites -- PUT SPRITE, SPRITE$ and the sprite trap in SCREEN 1, 2 and 3: gen(seed, n) -> a BASIC program's text.

A test sets the screen mode and the sprites' size, gives a few sprites a shape of the test's own, and then does up to nine PUT SPRITE, SPRITE$ and
SCREEN statements, with places outside the screen, STEP, holes and wrong values. It prints the entries of eight planes in the sprite table, the length and a sum
of three shapes, whether two sprites touched (the trap came) and the number of the plane too many on a line.
sprites2.py is the same for SCREEN 4 to 8.
"""
import random

LINES, LIMIT = 20, 900
HEAD = ["10 CLEAR 2000:ON ERROR GOTO 9000:DEFINT A-Z:ON SPRITE GOSUB 850"]
TAIL = ["800 T=TIME+2:N=0", "805 IF T>TIME THEN 805 ELSE T=TIME+4:SPRITE ON", "810 IF T>TIME THEN 810 ELSE SPRITE OFF:LPRINT N;",
        "820 S=VDP(8)AND 95:IF S AND 64 THEN LPRINT S;", "830 RETURN", "850 SPRITE OFF:N=1:RETURN",
        "860 Q=0:FOR I=1 TO LEN(A$):Q=(Q*3+ASC(MID$(A$,I)))MOD 9973:NEXT:LPRINT LEN(A$);Q;:RETURN",
        '9000 LPRINT"E";ERR:RESUME NEXT']


class T:
    modes = (1, 2, 3)

    def __init__(s, r):
        s.r = r
        s.mode = r.choice(s.modes)
        s.near = r.randrange(20, 200), r.randrange(20, 150)

    def shape(s):
        r = s.r
        n = r.choice([8, 8, 32, 32, 32, r.randrange(0, 40)])
        k = r.randrange(4)
        if k == 0:
            return f"STRING$({n},{r.randrange(256)})"
        if k == 1:
            return f"STRING$({r.randrange(33)},{r.randrange(256)})+STRING$({r.randrange(33)},{r.randrange(256)})"
        return "STRING$(32,255)" if k == 2 else "+".join(f"CHR$({r.randrange(256)})" for _ in range(r.randrange(1, 12)))

    def number(s, top):
        r = s.r
        return r.choice([-1, top, top + 1, 255, 256]) if r.random() < .05 else r.randrange(top)

    def plane(s):
        return s.number(32) if s.r.random() < .3 else s.number(8)

    def put(s):
        r = s.r
        k = r.random()
        if k < .55:
            at = f"({s.near[0] + r.randrange(-12, 12)},{s.near[1] + r.randrange(-12, 12)})"
        elif k < .7:
            at = f"STEP({r.randrange(-60, 60)},{r.randrange(-60, 60)})"
        elif k < .8:
            at = ""
        else:
            at = f"({r.choice([-33, -32, -31, -1, 0, 254, 255, 256, 300, r.randrange(-400, 400)])},{r.choice([-33, -32, -17, -16, -1, 0, 190, 207, 208, 209, 215, 216, 217, 255, 256, r.randrange(-300, 300)])})"
        more = [str(s.number(16)) if r.random() < .8 else "", str(s.number(64 if r.random() < .4 else 8))][:r.randrange(3)]
        if not at:
            more = more[:1]         # a pattern without a place goes to the y, and the x is old memory
        while more and not more[-1]:
            more.pop()
        return f"PUT SPRITE {s.plane()}," + ",".join([at, *more])

    def set(s):
        return f"SPRITE$({s.number(64 if s.r.random() < .3 else 8)})={s.shape()}"

    def size(s):
        return f"SCREEN {s.r.choice(['', s.mode, s.mode])},{s.number(4)}"

    def kinds(s):
        return [s.put] * 12 + [s.set] * 4 + [s.size]

    def tables(s):
        r = s.r
        for p in sorted(r.sample(range(8), 6) + r.sample(range(8, 32), 2)):
            yield f"P=BASE({5 * s.mode + 3})+{4 * p}:LPRINT VPEEK(P);VPEEK(P+1);VPEEK(P+2);VPEEK(P+3);"

    def lines(s):
        r = s.r
        out = [f"COLOR 15,{r.randrange(16)},{r.randrange(16)}:SCREEN {s.mode},{r.randrange(4)}"]
        out += [f"SPRITE$({i})={s.shape()}" for i in r.sample(range(8), r.randrange(1, 4))]
        out += [r.choice(s.kinds())() for _ in range(r.randrange(1, 10))]
        out.append("GOSUB 800")
        out += s.tables()
        out += [f"A$=SPRITE$({i}):GOSUB 860" for i in r.sample(range(8), 3)]
        return out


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
