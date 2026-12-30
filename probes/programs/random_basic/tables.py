# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""tables -- BASE(n)= between the statements of settings.py: gen(seed, n) -> a BASIC program's text.

A program moves the video tables of all modes about and then changes the mode, the width and the colours, draws a dot or a sprite and prints. What is compared are BASE(),
the published cells, the registers and the POINT of the dots, not the text: letters may lie where a table was moved to. tables2.py is the same for the MSX2s."""
import settings

LINES, LIMIT = 20, 1200
STEP = (1024, 8192, 2048, 128, 2048, 1024, 8192, 2048, 128, 2048, 1024, 8192, 8192, 128, 2048, 1024, 8192, 2048, 128, 2048)


class T(settings.T):
    def base(self):
        n = self.r.randrange(self.bases + 1)
        step = self.step(n)
        k = self.r.random()
        a = step * self.r.randrange(0, 16384 // step) if k < .7 else self.c(0, 1, 64, 100, 1023, 4096, 6144, 8191, 8192, 12288, 16383, 16384, 32767, -1, 65535)
        return f"BASE({n if self.r.random() < .97 else self.c(-1, self.bases + 1, 255)})={a}"

    def step(self, n):
        return STEP[n]

    def statement(self):
        k = self.r.randrange(10)
        if k < 5:
            return self.base()
        if k == 5:
            return self.c("IF PEEK(&HFCAF)>1 THEN PSET(9,9),5:LPRINT POINT(9,9);", "PUT SPRITE 3,(5,6),7,1", "SPRITE$(1)=\"abc\"", "PRINT\"x\"", "CLS:LPRINT POS(0);", "LOCATE 3,4:LPRINT CSRLIN;")
        return super().statement()



def gen(seed, n=LINES, kind=T):
    p = settings.gen(seed + 500, n, kind).split("\r\n")
    # no sum over the text; and the tables go back before the program ends
    p = ["830 RETURN" if x.startswith("830 ") else x for x in p if not x.startswith(("835 ", "840 "))]
    p = ["10 CLEAR 500:DEFINT A-Z:ON ERROR GOTO 900:DIM B!(80):FOR I=0 TO %d:B!(I)=BASE(I):NEXT" % kind.bases if x.startswith("10 ") else x for x in p]
    p.insert(1, "15 COLOR 15,4,4:SCREEN 1:WIDTH 32:SCREEN 0:WIDTH 40:KEY OFF")
    end = next(i for i, x in enumerate(p) if x.startswith(f"{100 + n} "))
    p[end] = f"{100 + n} FOR I=0 TO {kind.bases}:BASE(I)=B!(I):NEXT:SCREEN 1:SCREEN 0:WIDTH 40:KEY OFF:COLOR 15,4,4:CLS:END"
    return "\r\n".join(p)
