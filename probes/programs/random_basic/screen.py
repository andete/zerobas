# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""screen -- PRINT on the text screens: gen(seed, n) -> a BASIC program's text.

A test sets SCREEN 0 or 1 and a WIDTH (on an MSX2 up to 80, with screen80.py), then LOCATE, PRINT with `,` `;` TAB( SPC( and USING, control characters and ESC sequences, long texts that wrap and scroll,
KEY ON and OFF, CLS. POS(0) and CSRLIN are printed on the way; then the character codes of the 24 rows are read with VPEEK and a sum for each row is printed.
It reads codes, no letter shapes.
"""
import random

LINES, LIMIT = 12, 1800


def gen(seed, n=LINES, widths=(40, 39, 37, 32, 20, 24, 36, 9, 5)):
    r = random.Random(seed * 86028121)
    c = lambda *a: r.choice(a)  # noqa: E731

    def item():
        k = r.randrange(16)
        if k < 4:
            return '"' + "".join(r.choice("abcdefXYZ 0123.,") for _ in range(r.randrange(0, 14))) + '"'
        if k < 6:
            return str(c(1, -1, 12345, .5, "1/3", "1E20", 1234567890123))
        if k == 6:
            return f"STRING${(r.randrange(1, 120), r.randrange(65, 91))}".replace(" ", "")
        if k == 7:
            return f"TAB({r.randrange(-1, 90) if r.random() < .9 else 255})"
        if k == 8:
            return f"SPC({r.randrange(0, 60)})"
        if k == 9:
            return f"CHR$({c(7, 8, 9, 10, 11, 12, 13, 28, 29, 30, 31, 127, 9, 10, 13, 8)})"
        if k == 10:
            return "CHR$(27)+" + c('"A"', '"B"', '"C"', '"D"', '"H"', '"J"', '"K"', '"L"', '"M"', '"j"', '"l"', '"E"', '"x5"', '"y5"', f'"Y"+CHR$({32 + r.randrange(24)})+CHR$({32 + r.randrange(40)})', '"Z"')
        if k == 11:
            return f"CHR$(1)+CHR$({r.randrange(64, 96)})"
        if k == 12:
            return f"CHR$({r.randrange(128, 256)})"
        return c('"a"', '"-"', '"  "', '""')
    main, subs = [], []
    for i in range(n):
        at = 10000 + 50 * i
        body = [f"SCREEN {c(0, 0, 0, 1)}:WIDTH {c(*widths)}:" + c("KEY OFF", "KEY OFF", "KEY ON") + ":" + c("", "CLS", "CLS", "PRINT CHR$(12);")]
        for _ in range(r.randrange(3, 14)):
            k = r.randrange(12)
            if k < 7:
                x = item() + "".join(c(";", ";", ",") + item() for _ in range(r.randrange(0, 4))) + c("", "", ";", ",")
                body.append("PRINT " + x)
            elif k < 9:
                body.append(f"LOCATE {c('', r.randrange(0, 42), r.randrange(0, 20))}{c('', ',' + str(r.randrange(0, 26)), ',' + str(r.randrange(0, 24)), ',' + str(r.randrange(20, 24)))}")
            elif k == 9:
                body.append(c("LPRINT POS(0);CSRLIN;", "LPRINT POS(0);CSRLIN;", "KEY OFF", "KEY ON", "CLS", "WIDTH %d" % c(*widths), f'PRINT USING"{c("###", "#.#", "& &", "**##")}";{r.randrange(99)}' if r.random() < 0 else 'PRINT USING"##.#";1.5;2', "PRINT,", "PRINT"))
            else:
                body.append(f"FOR I=1 TO {r.randrange(2, 30)}:PRINT I{c('', ';', ',')}:NEXT")
        body.append("GOSUB 800")
        body.append("RETURN")
        main.append(f'{100 + i} LPRINT"{100 + i}:";:GOSUB {at}:LPRINT')
        subs += [f"{at + k} {x}" for k, x in enumerate(body)]
    tail = ["800 LPRINT POS(0);CSRLIN:M=PEEK(&HFCAF):W=40+M*-8:B=BASE(M*5):IF M=0 AND PEEK(&HF3B0)>40 THEN W=80", "810 FOR Y=0 TO 23:S=0:A=B+Y*W:FOR X=0 TO W-1:S=S+(VPEEK(A+X)-32)*(X+1):NEXT:LPRINT S;:NEXT:RETURN",
            '9000 LPRINT"E";ERR;:RESUME NEXT']
    head = ["10 CLEAR 1000:ON ERROR GOTO 9000:DEFINT W-Y"]
    return "\r\n".join([*head, *main, f"{100 + n} SCREEN 0:WIDTH 40:KEY OFF:CLS:END", *tail, *subs]) + "\r\n"
