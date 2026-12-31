# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""channels -- output that changes between the screen, CRT:, LPT:, GRP: and a disk file: gen(seed, n) -> a BASIC program's text.

A test sets a screen mode, opens two or three channels and prints to them, to the screen and to the printer in turn, with errors between. What
the printer got stands in the log itself. After it come the errors, the cursor, the printer's column, the graphics cursor ($FCB7-$FCBA), in a
text mode the first rows of the screen, and the disk file, read back.

`,` and TAB stay out of PRINT # (docs/known-differences.md), as do the text of GRP: in a text mode and the picture of a letter.
"""
import random
import re

LINES, LIMIT = 32, 400


def gen(seed, n=LINES):
    r = random.Random(seed * 86028157)
    c = lambda *a: r.choice(a)  # noqa: E731

    def item():
        return c(str(r.randrange(-300, 40000)), "A%", "B!", "1/3", f'"{"abcdefghij"[:r.randrange(11)]}"', f"STRING$({r.randrange(1, 30)},{r.randrange(65, 91)})", "A$", f"SPC({r.randrange(0, 20)})",
                 f"CHR$({c(9, 10, 13, 13, 8, 7, 28, 29, 11, 127, r.randrange(160, 220))})", 'CHR$(1)+"A"', 'CHR$(27)+"K"', "LPOS(0)", "POS(0)", "CSRLIN", "LOC(3)", "EOF(1)", "VAL(\"7X\")")

    def items():
        x = item()
        for _ in range(r.randrange(0, 4)):
            x += ";" + item()
        return x + c("", "", ";")

    def using():
        return c('"###.#";B!', '"&";A$', '"!!";A$;"xy"', '"##,###";A%', '"+##";-A%;A%', '"**##";3', '"\\  \\";A$') + c("", ";")

    def statement(text):
        k = r.randrange(1, 4)
        return c(f"PRINT#{k},{items()}", f"PRINT#{k},{items()}", f"PRINT#{k},{items()}", f"PRINT#{k},USING{using()}", f"PRINT#{k},", f"PRINT {items()}", f"PRINT {items()}", f"PRINTUSING{using()}", f"LPRINT {items()}", f"LPRINT {items()}",
                 f"LPRINTUSING{using()}", f"LOCATE{r.randrange(0, 30)},{r.randrange(0, 12)}", f"CLOSE#{k}", f"PRINT#{k},{item()}:ERROR 5", f"PRINT#{k},{item()};A$(99)", f"LPRINT{item()};1/0", f"PRINT{item()};1/0;{item()}",
                 f"A$=INPUT$(1,#{k})", f"INPUT#{k},A%", f"PRINT#{k},{item()};:LPRINT{item()};:PRINT{item()};", f"LPRINT{item()};:PRINT#{k},{item()}", "PRESET(20,30)" if not text else "CLS", f"WIDTH{c(29, 32, 20)}" if text else "PSET(9,9)")

    main = []
    for i in range(n):
        b = 100 + 20 * i
        mode = c(0, 0, 1, 1, 2, 3)
        text = mode < 2
        main.append(f'{b} CLOSE:SCREEN{mode}:P$="":A$="HELLO, YOU":A%=7:B!=-3.14159:LPRINT:LPRINT"{b}:";')
        if not text:
            main.append(f"{b + 1} PRESET({r.randrange(0, 200)},{r.randrange(0, 150)})")
        device = lambda: c('"CRT:"', '"CRT:"', '"LPT:"', '"LPT:"', '"T.TST"', '"T.TST"', *([] if text else ['"GRP:"', '"GRP:"', '"GRP:"']))  # noqa: E731
        used = set()
        for k in r.sample((1, 2, 3), r.randrange(2, 4)):
            d = device()
            while d in used and "TST" in d:         # one channel writes the file
                d = device()
            used.add(d)
            main.append(f"{b + 1 + k} OPEN{d}{c('FOR OUTPUT', 'FOR OUTPUT', 'FOR OUTPUT', 'FOR APPEND' if 'TST' in d else 'FOR OUTPUT')} AS#{k}")
        for k in range(r.randrange(4, 10)):
            main.append(f"{b + 5 + k} {statement(text)}")
        main.append(f"{b + 19} GOSUB 8000")
    head = ["10 CLEAR 3000:MAXFILES=4:ON ERROR GOTO 9000:DEFINT I-O",
            '20 OPEN"T.TST"FOR OUTPUT AS#4:CLOSE']
    tail = [f"{100 + 20 * n} SCREEN 0:END",
            "8000 X=POS(0):Y=CSRLIN:Z=LPOS(0):M=PEEK(&HFCAF):G=PEEK(&HFCB7):H=PEEK(&HFCB9):N=&H1800*-(M=1):W=40+8*(M=1)",
            '8010 LPRINT:LPRINT"E";P$:LPRINT"at";X;Y;Z;M;:IF M>1 THEN LPRINT G;H;:GOTO 8030',
            '8020 LPRINT:FOR J=0 TO 3:FOR I=0 TO W-1:K=VPEEK(N+J*W+I):LPRINT CHR$(K-(K<32 OR K>126)*(46-K));:NEXT:LPRINT"|":NEXT',
            '8030 LPRINT:CLOSE:OPEN"T.TST"FOR INPUT AS#4:LPRINT"file ";',
            '8040 IF EOF(4) THEN CLOSE:LPRINT:KILL"T.TST":OPEN"T.TST"FOR OUTPUT AS#4:CLOSE:RETURN',
            '8050 K=ASC(INPUT$(1,#4)):IF K<32 OR K>126 THEN LPRINT"<";HEX$(K);">";:GOTO 8040 ELSE LPRINT CHR$(K);:GOTO 8040',
            '9000 P$=P$+STR$(ERR):IF ERL>=8000 THEN LPRINT"!";ERR;ERL:END ELSE RESUME NEXT']
    return "\r\n".join([*head, *main, *tail]) + "\r\n"


def cut(printer):
    return {m[1]: m[2].strip("\n") for m in re.finditer(r"(?ms)^(\d{3}):(.*?)(?=^\d{3}:|\Z)", "\n".join(printer))}
