# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""play -- random PLAY strings: gen(seed, n) -> a BASIC program's text.

A test plays one to three strings and prints the error, or T and how long the music took (in 1/60 or 1/50 s, compared with some room), and what the sound chip's tone,
noise, volume and envelope registers hold when it has ended, read with INP(&HA2). The timer interrupt can select another register in between, so a value counts when it
comes five times in a row, with a random pause after a wrong one: without it the loop can run in step with the interrupt for ever. The first test in each line starts with BEEP, which sets PLAY back. The strings in two and three voices are constants, and
a wrong one is only given in the first voice: the rest is in docs/known-differences.md.
"""
import random
import re

LINES, LIMIT = 20, 1500


def same(x, y):
    if x is None or y is None:
        return x == y
    a, b = (re.findall(r"T *(\d+)", z) for z in (x, y))
    if re.sub(r"T *\d+", "T", x) != re.sub(r"T *\d+", "T", y):
        return False
    return all(abs(int(p) - int(q)) <= 9 + .01 * int(p) for p, q in zip(a, b))


def gen(seed, n=LINES):
    r = random.Random(seed * 49979687)
    c = lambda *a: r.choice(a)  # noqa: E731

    def mml(wrong, long=9):
        p = [c("T255", "T240L16", "L32T255", "L64")]
        for _ in range(r.randrange(1, long)):
            k = r.randrange(20)
            if k < 9:
                p.append(r.choice("ABCDEFG") + c("", "", "#", "+", "-") + c("", "", "8", "16", "32", "64", "24", "7") + c("", "", "", ".", ".."))
            elif k == 9:
                p.append("R" + c("", "16", "64", "8."))
            elif k == 10:
                p.append(f"N{r.randrange(0, 97)}")
            elif k < 13:
                p.append(f"O{r.randrange(1, 9)}")
            elif k == 13:
                p.append(f"L{r.randrange(8, 65)}")
            elif k == 14:
                p.append(f"T{r.randrange(150, 256)}")
            elif k == 15:
                p.append(f"V{r.randrange(16)}")
            elif k == 16:
                p.append(f"S{r.randrange(16)}" + c("", f"M{r.randrange(1, 3000)}"))
            elif k == 17:
                p.append(f"M{r.choice([1, 255, 256, 9999, 65535, 32768])}")
            elif k == 18:
                p.append(c(" ", "c32", "o4", "v=A;", "L=A%;", "N=A;", "XA$;", "O=B(1);", "r64") if long == 9 else "o5")
            elif wrong:
                p.append(c("H", "O0", "O9", "V16", "S16", "M0", "M65536", "T31", "T256", "L0", "L65", "N97", "A65", "R0", "R65", "C0", "V=", "V=A", "X", "XA$", "=A;", "<", ">", "E#", "B#", "F-", "C-", "AA#64#", "O-1", "V+3", "V 9",
                           "N", "O", "L", "T", "V=Z$;", "XZ;", "A&", "3", "@", "A.64", "S=A;", "M=C;", "T300", "XB$;", "Y7,5", "C 16", "L 32"))
        return '"' + "".join(p) + '"'
    main, subs = [], []
    for i in range(n):
        at = 10000 + 10 * i
        voices = [mml(True)] if r.random() < .6 else [mml(False, 6) for _ in range(r.randrange(2, 4))]
        if r.random() < .1:
            voices = [c('""', '"T255"', '"T255",', '"T255",""', ',"T255"', 'A$', 'A$+"C"', '"T255C","","C64"', '"T255R64","T255R64","T255C64","C"', "5")]
        main.append(f'{100 + i} LPRINT"{100 + i}:";:GOSUB {at}:LPRINT')
        subs += [f'{at} BEEP:SOUND 8,0:TIME=0:PLAY {",".join(voices)}', f"{at + 1} GOSUB 800", f"{at + 2} RETURN"]
    tail = ['800 IF PLAY(0) THEN 800', '810 LPRINT"T";TIME;:RESTORE:FOR K=1 TO 12:READ R:V=-1:W=0', '820 OUT &HA0,R:Q=INP(&HA2):IF Q=V THEN W=W+1 ELSE V=Q:W=0:FOR J=0 TO 9*RND(1):NEXT', '830 IF W<4 THEN 820', '840 LPRINT V;:NEXT:RETURN',
            "850 DATA 0,1,2,3,4,5,6,8,9,10,11,12", '9000 LPRINT"E";ERR;:RESUME NEXT']
    head = ['10 CLEAR 500:ON ERROR GOTO 9000:DIM B(3)', '20 A=12:A%=48:A$="C32E32":B(1)=6:B$="H":C=500:Z=5:Z$="5"']
    return "\r\n".join([*head, *main, f"{100 + n} END", *tail, *subs]) + "\r\n"
