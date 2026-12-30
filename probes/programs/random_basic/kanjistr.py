# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""kanjistr -- the ten kanji string statements (CALL KLEN, KMID, KINSTR, KTYPE, KEXT, AKCNV, KACNV, JIS, SJIS, KNJ): gen(seed, n) -> a BASIC program's text.

A$, B$ and C$ only ever hold whole characters: ASCII, half-width katakana, and Shift-JIS characters that exist. X$ may end or begin in the middle of one, and goes only to
the statements that count. KACNV never gets other bytes: an original answers those with something arbitrary."""
import random

LINES, LIMIT = 40, 900
MSX2P = True        # for the MSX2+ and the turbo R
HEAD = ["10 CLEAR 3000:ON ERROR GOTO 9000:DEFINT N,T,Q"]
TAIL = ["800 LPRINT LEN(X$);:FOR Q=1 TO LEN(X$):LPRINT RIGHT$(\"0\"+HEX$(ASC(MID$(X$,Q))),2);:NEXT:LPRINT\"/\";:RETURN", '9000 LPRINT"E";ERR;:RESUME NEXT']


class T:
    def __init__(s, r):
        s.r = r

    def c(s, *a):
        return s.r.choice(a)

    def char(s):
        r = s.r
        k = r.randrange(10)
        if k < 3:
            return [r.choice(b"ABCabc 019-.,!?")]
        if k < 5:
            return [r.choice([0xB1, 0xB6, 0xCA, 0xCB, 0xDE, 0xDF, 0xDE, 0xA1, 0xB0, r.randrange(0xA1, 0xE0)])]
        if k == 5:
            return [0x82, r.choice([r.randrange(0x4F, 0x59), r.randrange(0x60, 0x7A), r.randrange(0x81, 0x9B)])]
        if k == 6:
            return [0x82, r.randrange(0x9F, 0xF2)]
        if k == 7:
            return [0x83, r.choice([x for x in range(0x40, 0x97) if x != 0x7F])]
        return [r.randrange(0x89, 0x98), r.choice([x for x in range(0x40, 0xFD) if x != 0x7F])]

    def text(s, most=8):
        """an expression for whole characters"""
        b = [x for _ in range(s.r.randrange(0 if s.r.random() < .2 else 1, most)) for x in s.char()]
        return "+".join(f"CHR$(&H{x:02X})" for x in b[:17]) if len(b) < 9 else s.data(b)

    def data(s, b):
        out, run = [], ""
        for x in b:
            if 33 <= x < 127 or x == 32:
                run += chr(x)
            else:
                if run:
                    out.append(f'"{run}"')
                    run = ""
                out.append(f"CHR$(&H{x:02X})")
        return "+".join(out + ([f'"{run}"'] if run else []))

    def v(s):
        return s.c("A$", "B$", "C$")

    def pos(s):
        return s.c(1, 1, 2, 2, 3, 4, 5, 7, 9, 0, 255, 256, -1, '"A"') if s.r.random() < .3 else s.r.randrange(1, 9)

    def kind(s):
        return s.c("", "", ",0", ",1", ",2", ",3", ",-1") if s.r.random() < .3 else s.c("", ",0", ",1", ",2")

    def code(s):
        r = s.r
        k = r.randrange(6)
        if k < 3:
            return f"{r.randrange(0x30, 0x50):02X}{r.randrange(0x21, 0x7F):02X}"
        if k < 5:
            return f"{r.randrange(0x89, 0x98):02X}{r.randrange(0x80, 0xFD):02X}"
        return s.c("", "3", "30", "302", "30212", "G021", "3 21", "a4a2", "3a2b")

    def show(s, v):
        return f"X$={v}:GOSUB 800"

    def lines(s):
        r = s.r
        out = [f"{v}={s.text() or chr(34) * 2}" for v in ("A$", "B$", "C$")]
        for _ in range(r.randrange(3, 9)):
            k = r.randrange(16)
            a, b, w = s.v(), s.v(), s.v()
            if k == 0:
                out.append(f"N=-9:CALL KLEN(N,{a}{s.kind()}):LPRINT N;")
            elif k < 4:
                out += [f"CALL KMID({b},{a},{s.pos()}{s.c('', ',' + str(s.pos()))})", s.show(b)]
            elif k < 6:
                out.append(f"N=-9:CALL KINSTR(N,{s.c('', '', str(s.pos()) + ',')}{a},{b}):LPRINT N;")
            elif k == 6:
                out.append(f"T=-9:CALL KTYPE(T,{a},{s.pos()}):LPRINT T;")
            elif k == 7:
                out += [f"CALL KEXT({b},{a},{s.c(0, 1, 1, 0, 2)})", s.show(b)]
            elif k < 10:
                out += [f"CALL AKCNV({b},{a})", s.show(b)]
            elif k < 12:
                out += [f"CALL KACNV({b},{a})", s.show(b)]
            elif k == 12:
                out += ['X$="?":' + f"CALL {s.c('JIS', 'SJIS')}(X$,{a}):GOSUB 800"]
            elif k == 13:
                out += [f'CALL KNJ({b},"{s.code()}")', s.show(b)]
            elif k == 14:
                out += [f"X$={s.c('LEFT$', 'RIGHT$')}({a},{r.randrange(1, 9)}):N=-9:CALL KLEN(N,X${s.kind()}):LPRINT N;:T=-9:CALL KTYPE(T,X$,{r.randrange(1, 6)}):LPRINT T;", "GOSUB 800"]
            else:
                out.append(f"{a}={b}+{w}" if r.random() < .8 else f"FOR Q=1 TO {r.randrange(3, 7)}:{a}={a}+{a}:NEXT")
        return out


def gen(seed, n=LINES):
    r = random.Random(seed * 7937)
    main, subs = [], []
    for i in range(n):
        at = 10000 + 100 * i
        main.append(f'{100 + i} LPRINT"{100 + i}:";:GOSUB {at}:LPRINT')
        subs += [f"{at + k} {x}" for k, x in enumerate(T(r).lines() + ["RETURN"])]
    return "\r\n".join(HEAD + main + [f"{100 + n} END"] + TAIL + subs) + "\r\n"
