# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""using2 -- LPRINT USING with formats of any characters, also those above 127, graphic ones, TAB, CR and quotes: gen(seed, n) -> a BASIC program's text.

A format is up to ten marks and characters in any order, so most hold half fields. The answers are printed in hexadecimal by way of the printer, as `[..]`.
"""
import random

LINES, LIMIT = 100, 300
MARKS = ["#", "##", "###", ".", "#.#", ",", "+", "-", "**", "^^^^", "^^^", "_", "!", "\\", "\\  \\", " ", "x", "%", "$", "/"]


def gen(seed, n=LINES):
    r = random.Random(seed * 15487469)
    c = lambda *a: r.choice(a)  # noqa: E731
    main = []
    for i in range(n):
        parts, text = [], ""
        for _ in range(r.randrange(1, 10)):
            if r.random() < .3:
                if text:
                    parts.append(f'"{text}"')
                    text = ""
                parts.append(c(f"CHR$({r.randrange(128, 256)})", f"CHR$({r.randrange(128, 256)})", f"CHR$({c(9, 10, 13, 34, 127, 7, 1, 0)})", f"CHR$(1)+CHR$({r.randrange(65, 96)})", "F$", "W$"))
            else:
                text += r.choice(MARKS)
        if text or not parts:
            parts.append(f'"{text}"')
        number = lambda: c("A%", "B%", "C!", "D!", "E#", str(r.randrange(-200, 2000)), "%.*f" % (r.randrange(1, 5), r.uniform(-99, 99)), "0", "1E10", "-.5", "99.95")  # noqa: E731
        string = lambda: c("A$", "K$", "L$", '""', '"xy"', "CHR$(%d)" % r.randrange(128, 256), "K$+A$")  # noqa: E731
        first, other = (string, number) if any(x in "".join(parts) for x in "!\\") and r.random() < .8 else (number, string)
        x = c(";", ";", ",").join((first if r.random() < .93 else other)() for _ in range(r.randrange(1, 4))) + c("", ";", ",")
        main.append(f'{100 + i} LPRINT"{100 + i}:[";:LPRINT USING {"+".join(parts)};{x}:LPRINT"]"')
    head = ['10 CLEAR 2000:ON ERROR GOTO 9000:A%=7:B%=-12345:C!=3.14159:D!=-.00271828:E#=123456789.012345#',
            '20 A$="HELLO":K$=CHR$(166)+CHR$(177)+CHR$(222):L$=CHR$(1)+"AB":F$="##"+CHR$(128):W$=CHR$(255)+"\\"+CHR$(160)+"\\"']
    return "\r\n".join([*head, *main, f"{100 + n} END", '9000 LPRINT"E";ERR:RESUME NEXT']) + "\r\n"
