# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""printer -- LPRINT mixed with PRINT # to LPT:, LPOS, TAB, SPC, commas, control characters, WIDTH and RND: gen(seed, n) -> a BASIC program's text.

`,` and TAB stay out of PRINT #: the originals count their column from what happens to be in memory; no number straight behind STRING$, and rows that stay below 255 columns (docs/known-differences.md).
A test begins on a new row, prints a few items, with `LPOS(0)` read between them into P$, and prints P$ on a row of its own.
"""
import random
import re

LINES, LIMIT = 60, 300


def gen(seed, n=LINES):
    r = random.Random(seed * 49979687)
    c = lambda *a: r.choice(a)  # noqa: E731

    def item():
        return c(str(r.randrange(-300, 40000)), "%.3f" % r.uniform(-99, 99), "A%", "B!", "C#", "1/3", f'"{"abcdefghij"[:r.randrange(11)]}"', f"STRING$({r.randrange(1, 45)},{r.randrange(65, 91)})", "A$", f"TAB({r.randrange(-3, 100)})",
                 f"SPC({r.randrange(0, 40)})", f"TAB({r.randrange(0, 40)})", f"SPC({r.randrange(0, 9)})", f"CHR$({c(9, 9, 10, 13, 13, 7, 8, 11, 12, 28, 29, 31, 127, r.randrange(128, 256))})", 'CHR$(1)+"A"', "CHR$(13)+CHR$(10)",
                 "RND(1)", "RND(0)", f"RND(-{r.randrange(1, 9999)})", f"INT(RND(1)*{r.randrange(2, 1000)})", "LPOS(0)", "POS(0)", 'HEX$(255)')

    def items(lprint):
        def one():
            x = item()
            while not lprint and "TAB" in x:
                x = item()
            return x
        commas = lambda *a: a if lprint else (";",)  # noqa: E731
        x = one()
        for _ in range(r.randrange(0, 5)):
            x += c(";", ";", " ", *commas(",", ",,", ";,")) + one()
        x = re.sub(r"(STRING\$\(\d+,\d+\)) ", r"\1;", x)
        return x + c("", ";", ";", *commas(",", ","))

    main = []
    for i in range(n):
        b = 100 + 10 * i
        main.append(f'{b} LPRINT:LPRINT"{b}:";:P$="":X=RND(-{b})')
        for k in range(1, r.randrange(2, 5)):
            lprint = r.random() < .5
            main.append(f"{b + k} {'LPRINT ' if lprint else 'PRINT#1,'}{items(lprint)}:P$=P$+STR$(LPOS(0))")
        main.append(f'{b + 9} LPRINT:LPRINT"P";P$')
    head = ['10 CLEAR 2000:ON ERROR GOTO 9000:SCREEN 0:WIDTH 37:A%=7:B!=-3.14159:C#=123456789.012345#:A$="HELLO, YOU":OPEN"LPT:"FOR OUTPUT AS#1']
    return "\r\n".join([*head, *main, f"{100 + 10 * n} END", '9000 P$=P$+"E"+STR$(ERR):RESUME NEXT']) + "\r\n"
