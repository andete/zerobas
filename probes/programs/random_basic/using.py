# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""using -- LPRINT USING with several fields and values, numbers and strings mixed: gen(seed, n) -> a BASIC program's text.

expressions.py has one field and one value a line; here a format has up to four fields with text between them, more or fewer values than fields, `,` and `;` between
the values and behind them, values from variables of all types and READ, and wrong types.
"""
import random

LINES, LIMIT = 100, 300


def gen(seed, n=LINES):
    r = random.Random(seed * 32452843)
    c = lambda *a: r.choice(a)  # noqa: E731

    def number():
        k = r.randrange(9)
        if k < 2:
            return str(r.randrange(-200, 2000))
        if k == 2:
            return "%.*f" % (r.randrange(1, 8), r.uniform(-1, 1) * 10 ** r.randrange(0, 7))
        if k == 3:
            return "%d.%0*dE%+d" % (r.randrange(0, 10), r.randrange(1, 14), r.randrange(10 ** 6), r.randrange(-30, 30))
        if k == 4:
            return c("9.995", ".5", "-.5", "99.95", "999999.5", ".05", "-.005", "0", "-0", "1E10", "9.99999E9", "123456789012345#", "-99999", "1/3", "2/3#", ".9999999", "&H7FFF")
        return c("A%", "B%", "C!", "D!", "E#", "F#", "G")

    def text():
        return c("A$", "B$", "C$", '"abc"', '""', '"x"', '"long text here"', 'A$+B$')

    def field():
        k = r.randrange(10)
        if k < 7:
            f = c("", "", "", "+", "**", "**", "+**") + "#" * r.randrange(0, 7)
            if r.random() < .25:
                f += "," + "#" * r.randrange(0, 4)
            if r.random() < .55:
                f += "." + "#" * r.randrange(0, 7)
            f += "^" * c(0, 0, 0, 0, 0, 4, 4, 3, 5) + c("", "", "", "", "-", "+", "+-")
            return f, number
        return c("!", "&", "\\ \\", "\\\\", "\\    \\", "@"), text
    main = []
    for i in range(n):
        fields = [field() for _ in range(r.randrange(1, 5))]
        f = c("", "", " ", "x") + "".join(a + c("", " ", " ", "  ", "a", "_#", "_", "%", "/", ", ", "-", "=") for a, _ in fields)
        kinds = [b for _, b in fields]
        values = [(kinds[k % len(kinds)] if r.random() < .97 else c(number, text))() for k in range(max(1, len(kinds) + c(0, 0, 0, 0, -1, 1, 2)))]
        x = values[0] + "".join(c(";", ";", ",") + v for v in values[1:]) + c("", "", "", ";", ",")
        main.append(f'{100 + i} LPRINT"{100 + i}:";:LPRINT {c("", "", "", "5;", A_S, ) if r.random() < .2 else ""}USING {"U$" if r.random() < .05 else chr(34) + f + chr(34)};{x}:LPRINT"|"')
    head = ['10 CLEAR 2000:ON ERROR GOTO 9000:A%=7:B%=-12345:C!=3.14159:D!=-.00271828:E#=123456789.012345#:F#=-1D-20:G=1/3',
            '20 A$="HELLO":B$="-12.5E3":C$="":U$="##.# & "']
    return "\r\n".join([*head, *main, f"{100 + n} END", '9000 LPRINT"E";ERR:RESUME NEXT']) + "\r\n"


A_S = '"q";'
