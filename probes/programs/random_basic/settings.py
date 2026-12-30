# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""settings -- SCREEN with all its arguments, WIDTH, COLOR, KEY, VDP()= and CLS in any order: gen(seed, n) -> a BASIC program's text.

After each test the published cells of the screen, the colours and the tape speed are printed, BASE() and VDP(), POS(0) and CSRLIN, and a sum over the text on a text screen.
settings2.py adds what the MSX2 has: SET, more modes, COLOR= and the clock chip's bytes."""
import random

LINES, LIMIT = 20, 1200
CELLS = ("F3AE,F3AF,F3B0,F3B1,F3B2,F3DB,F3DE,F3DC,F3DD,F3DF,F3E0,F3E1,F3E2,F3E3,F3E4,F3E5,F3E6,F3E9,F3EA,F3EB,FCAF,FCB0,F417,FCA9,FCAA,F406,F407,F408,F409,F40A").split(",")


class T:
    modes, lines = (0, 0, 1, 1, 2, 3), 24
    widths = (40, 39, 37, 32, 29, 20, 1, 10, 0, 41, 80, 255)
    bases, regs = 19, (0, 1, 2, 3, 4, 5, 6, 7)

    def __init__(self, seed):
        self.r = random.Random(seed * 15485863)

    def c(self, *a):
        return self.r.choice(a)

    def opt(self, *a):
        """arguments of which any may be left out: the last one given is not empty"""
        n = self.r.randrange(1, len(a) + 1)
        x = [str(self.c(*v)) if i == n - 1 or self.r.random() < .5 else "" for i, v in enumerate(a[:n])]
        return ",".join(x)

    def screen(self):
        return "SCREEN " + self.opt(self.modes * 3 + (9, -1), (0, 1, 2, 3, 4), (0, 1, 1, 5), (1, 2, 3, 0), (0, 1, 7))

    def statement(self):
        k = self.r.randrange(12)
        if k < 4:
            return self.screen()
        if k < 6:
            return f"WIDTH {self.c(*self.widths)}"
        if k < 8:
            return "COLOR " + self.opt((1, 4, 15, 8, 0, 16), (2, 7, 11, 0, 255), (3, 9, 6, 0, 16, -1))
        if k == 8:
            return self.c("KEY ON", "KEY OFF", "CLS", "KEY 1,\"ab\"", "KEY 5,\"\"", "KEY 10,CHR$(1)+\"c\"")
        if k == 9:
            return self.c("VDP(7)=%d" % self.r.randrange(256), "PRINT\"ab\";", "LOCATE 5,20", "LOCATE,,1", "LOCATE 3,3,0", "PRINT CHR$(27);\"x4\";", "PRINT CHR$(27);\"y4\";", "COLOR")
        if k == 10:
            return self.c("PRINT CHR$(12);", "PSET(9,9),5", "POKE &HF3AE,%d" % self.c(30, 38), "POKE &HF3AF,%d" % self.c(28, 31))
        return self.extra()

    def extra(self):
        return self.screen()

    def tail(self):
        return []


def gen(seed, n=LINES, kind=T):
    t = kind(seed)
    out = ["10 CLEAR 500:DEFINT A-Z:ON ERROR GOTO 900:COLOR 15,4,4:SCREEN 1:WIDTH 32:SCREEN 0:WIDTH 40:KEY OFF"]
    subs = []
    for i in range(n):
        at = 10000 + 20 * i
        out.append(f'{100 + i} LPRINT"{100 + i}:";:GOSUB {at}:GOSUB 800:LPRINT')
        body = [t.statement() for _ in range(t.r.randrange(1, 6))] + ["RETURN"]
        subs += [f"{at + k} {x}" for k, x in enumerate(body)]
    out.append(f"{100 + n} SCREEN 0:WIDTH 40:KEY OFF:COLOR 15,4,4:CLS:END")
    out += ["800 LPRINT POS(0);CSRLIN;\"C\";",
            *(f"{801 + k // 11} " + ":".join(f"LPRINT PEEK(&H{x});" for x in CELLS[k:k + 11]) for k in range(0, len(CELLS), 11)),
            f"805 LPRINT\"B\";:FOR I=0 TO {t.bases}:X!=BASE(I):LPRINT X!;:NEXT:LPRINT\"V\";",
            "810 " + ":".join(f"LPRINT VDP({k});" for k in t.regs[:12])]
    if len(t.regs) > 12:
        out.append("811 " + ":".join(f"LPRINT VDP({k});" for k in t.regs[12:]))
    out += t.tail()
    out += ["830 M=PEEK(&HFCAF):IF M>1 THEN RETURN", "835 W=40+M*-8:IF M=0 AND PEEK(&HF3B0)>40 THEN W=80",
            "840 S!=0:B!=BASE(M*5):FOR Y=0 TO 23 STEP 23:FOR X=0 TO W-1:S!=S!+(VPEEK(B!+Y*W+X)-32)*(X+1):NEXT:LPRINT\"T\";S!;:NEXT:RETURN",
            '900 LPRINT"E";ERR;:RESUME NEXT']
    return "\r\n".join(sorted(out + subs, key=lambda x: int(x.split(" ")[0]))) + "\r\n"
