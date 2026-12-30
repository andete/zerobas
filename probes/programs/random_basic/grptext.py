# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""grptext -- text on the graphics screens SCREEN 2 and 3, PRINT # to GRP:, between the statements of graphics.py: gen(seed, n) -> a BASIC program's text.

The letters come from a font of the program's own in RAM, which CGPNT points at. After each PRINT the graphics cursor is printed as well.
There is no `,` or TAB( : on the originals with a drive the column of a PRINT # is left over from something else.
grptext5.py is the same for SCREEN 4 to 8."""
import graphics

LINES, LIMIT = 16, graphics.LIMIT
HEAD = ["10 CLEAR 1000,&HBFFF:ON ERROR GOTO 9000:DEFINT W-Y:MAXFILES=2:ON ERROR GOTO 9000:DEFINT W-Y,I,J,P,S", '20 A=7:D$="U9R9"',
        "30 P=INP(&HA8)\\64:S=P:IF PEEK(&HFCC1+P)>127 THEN S=128+P+4*(PEEK(&HFCC5+P)\\64)",
        "40 FOR I=0 TO 255:J=&HC000+I*8:POKE J,I:POKE J+1,255-I:POKE J+2,(I*7)AND 255:POKE J+3,129:POKE J+4,(I*37)AND 255:POKE J+5,I XOR 85:POKE J+6,0:POKE J+7,60:NEXT",
        '50 POKE &HF91F,S:POKE &HF920,0:POKE &HF921,&HC0:OPEN"GRP:"AS#1']


def text(s):
    r = s.r

    def item():
        k = r.randrange(12)
        if k < 5:
            return '"' + "".join(r.choice("abcXYZ 012.,") for _ in range(r.choice([1, 2, 3, 5, 9, 30]))) + '"'
        if k == 5:
            return s.c("1", "-1", "12345", ".5", "1/3")
        if k == 6:
            return "STRING$(%d,%d)" % (r.randrange(1, 60), r.randrange(32, 256))
        if k == 7:
            return f"SPC({r.randrange(0, 20)})"
        if k == 8:
            return f"CHR$({s.c(7, 8, 9, 10, 11, 12, 13, 13, 27, 28, 29, 30, 31, 127, 0)})"
        if k == 9:
            return f"CHR$(1)+CHR$({r.randrange(60, 100)})"
        return f"CHR$({r.randrange(32, 256)})"
    k = r.randrange(9)
    if k == 0:
        return f'PRINT#1,USING"{s.c("###", "#.#", "! !", "**##")}";{s.c("5", "-7", "123456")}'
    if k == 1:
        return "PRINT#1," + s.c("", "SPC(3)", "A$")
    return "PRINT#1," + item() + "".join(";" + item() for _ in range(r.randrange(0, 3))) + s.c("", ";", ";")


class T(graphics.T):
    def lines(s):
        out = super().lines()
        end = out.pop()
        for _ in range(s.r.randrange(1, 4)):
            at = s.r.randrange(2, len(out) + 1)
            new = [text(s), "LPRINT PEEK(&HFCB7)+256*PEEK(&HFCB8);PEEK(&HFCB9)+256*PEEK(&HFCBA);"]
            if s.r.random() < .8:
                new.insert(0, s.pset())
                if s.last and s.r.random() < .8 and 0 <= s.last[0] < 256 and 0 <= s.last[1] < s.height - 28:
                    end = f"X0={min(205, s.last[0])}:Y0={s.last[1]}:XD=1:YD=1:GOSUB 800"
            out[at:at] = new
        s.out = out + [end]
        return s.out


def gen(seed, n=LINES, test=T):
    p = graphics.gen(seed + 7000, n, test).split("\r\n")
    return "\r\n".join(HEAD + p[len(graphics.HEAD):])
