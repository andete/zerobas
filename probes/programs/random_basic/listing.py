# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""listing -- random program lines, read from a text file and listed again on the printer: gen(seed, n) -> a BASIC program's text.

The lines are never run: line 10 lists the rest. They hold keywords in odd order, names with keywords in them, numbers in all notations, blanks, line numbers, strings, remarks and DATA, with
`?` and `'`, small letters and characters a program may hold.
"""
import random
import re

LINES, LIMIT = 60, 300
WORDS = """AUTO AND ATTR$ ATN ASC ABS BSAVE BLOAD BEEP BASE BIN$ CALL CLOSE COPY CONT CLEAR CLOAD CSAVE CSRLIN CIRCLE COLOR CLS CMD CDBL CSNG CINT CHR$ CVI CVS CVD COS DELETE DATA DIM DEFSTR DEFINT DEFSNG DEFDBL DEF DSKO$ DSKI$ DSKF
DRAW ELSE END ERASE ERROR ERL ERR EXP EQV EOF FOR FIELD FILES FN FRE FIX FPOS GOTO GOSUB GET HEX$ INPUT IF INSTR INT INP IMP INKEY$ IPL KILL KEY LPRINT LLIST LPOS LET LOCATE LINE LOAD LSET LIST LFILES LOG LOC LEN LEFT$ LOF MOTOR MERGE MOD MKI$
MKS$ MKD$ MID$ MAX NEXT NAME NEW NOT OPEN OUT ON OR OCT$ OFF PRINT PUT POKE POS PEEK PSET PRESET POINT PAINT PDL PAD PLAY RETURN READ RUN RESTORE REM RESUME RSET RIGHT$ RND RENUM SCREEN SPRITE STOP SWAP SET SAVE SPC( STEP SGN SQR SIN STR$ STRING$
SPACE$ SOUND STICK STRIG THEN TRON TROFF TAB( TO TIME TAN USING USR VAL VARPTR VDP VPEEK VPOKE WIDTH WAIT XOR MAXFILES INTERVAL""".split()


def cut(printer):
    return {m[1]: m[2] for m in re.finditer(r"(?ms)^(\d{3,4}) (.*?)(?=^\d{3,4} |\Z)", "\n".join(printer))}


def gen(seed, n=LINES):
    r = random.Random(seed * 67867967)
    c = lambda *a: r.choice(a)  # noqa: E731

    def digits(k):
        return "".join(r.choice("0123456789") for _ in range(k))

    def number():
        k = r.randrange(14)
        if k < 4:
            return str(r.choice([0, 1, 9, 10, 11, 255, 256, 32767, 32768, 65529, 65530, 65535, r.randrange(70000)])) + c("", "", "", "!", "#")
        if k == 4:
            return "&H" + "".join(r.choice("0123456789ABCDEFabcdef") for _ in range(r.randrange(0, 5)))
        if k == 5:
            return c("&O", "&o", "&") + "".join(r.choice("01234567") for _ in range(r.randrange(0, 6)))
        if k == 6:
            return "&B" + "".join(r.choice("01") for _ in range(r.randrange(0, 17)))
        a = digits(r.randrange(0, 10)) + "." + digits(r.randrange(0, 9)) if r.random() < .7 else digits(r.randrange(1, 17))
        if len(a) < 5 and "." not in a and r.random() < .3:
            return a + "%"
        if a == ".":
            a = ".0"
        return a + c("", "", "", "!", "#", "E%d" % r.randrange(0, 40), "E%+d" % r.randrange(-40, 40), "D%+d" % r.randrange(-30, 30), "e5", "E", "E+")

    def piece():
        k = r.randrange(24)
        if k < 7:
            w = r.choice(WORDS)
            return w.lower() if r.random() < .2 else w
        if k < 11:
            return number()
        if k < 14:
            return c("A", "B$", "SCORE", "TOTAL", "FORT", "X1", "A%", "LETTER", "BAND", "IFF", "NOTE", "ERRORS", "GO TO", "GO SUB", "GOTO1", "z9#", "TOP", "STEPS", "E1", "PI", "MAXI", "SPCX", "TABLE", "FNA", "FN A$", "ONE", "ASX")
        if k < 17:
            return c("+", "-", "*", "/", "^", "\\", "=", "<", ">", "<>", "<=", "=>", "(", ")", ",", ";", ":", ":", "#", "$", "%", "&", ".", "?", "@", "!", "_", "[", "]", "{", "~", "|")
        if k < 19:
            return '"' + "".join(r.choice("abc XYZ0123:'?GOTO&") for _ in range(r.randrange(0, 9))) + (c('"', '"', '"', '"', "") if r.random() < .3 else '"')
        if k == 19:
            return c("GOTO", "GOSUB", "THEN", "ELSE", "RESTORE", "RESUME", "RUN", "LIST", "DELETE", "ERL=", "RETURN", "AUTO", "RENUM") + c("", " ", "  ") + c("", "0", "10", "100", "65529", "6552",  "10,20", "10-20", "-30", "10, 20,,30", "&H10", "1.5", "A", "10A", "1 0", "100:")
        if k == 20:
            return c("'", "REM", "REMARK", "rem ") + "".join(r.choice(" abcPRINT?:'\"1") for _ in range(r.randrange(0, 8)))
        if k == 21:
            return "DATA" + "".join(r.choice(' ,a1"PRINT?\':') for _ in range(r.randrange(0, 10)))
        if k == 22:
            return c("_X", "_FORMAT", "CALL X(1)", "ON ERROR GOTO 5", "ELSE", ":ELSE", "::", "'x", "IF A THEN 10 ELSE 20", "KEY(1)ON", "CMD", "SET PAGE", "COPY(1,2)", "PRINT#1,", "OPEN\"A\"AS#1", "?#1", "?USING", "LPRINT?")
        return c(" ", "  ", "")
    main = []
    for i in range(n):
        x = ""
        for _ in range(r.randrange(1, 9)):
            p = piece() + c("", "", " ")
            if re.match(r"\s*\d", p) and re.search(r"[\dA-Fa-f.+-]\s*$", x) or re.search(r"&[HOB]?[\dA-Fa-f]*\s*$", x, re.I) and re.match(r"\s*[\dA-Fa-f]", p):
                x += ","        # not two numbers in one: an Overflow stops the loading
            x += p
        x = re.sub(r"(?i)PEEK *\(", "PEEK[", re.sub(r"^\s*(?=[\d.])", ":", x))      # a digit would go on with the line number; basrun refuses a PEEK
        main.append(f"{100 + i} {c('', '', ' ', '  ')}{x}"[:200].rstrip() if x.strip() else f"{100 + i} REM")
    return "\r\n".join(["10 LLIST 100-", *main]) + "\r\n"
