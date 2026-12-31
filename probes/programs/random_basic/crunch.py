# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: texts of our own, made with random numbers, go to MS-BASIC's tokeniser at its fixed address $42B2; read back are the registers it returns and what it left in KBUF of our text.
"""crunch -- random lines through the tokeniser: gen(seed, n) -> a BASIC program's text. An answer: BC, HL and the line in KBUF up to its end, in hexadecimal, or the error.
Of the control characters only TAB, LF and 1 with a letter (a graphic character) are used: the others cannot be typed, and behind a number the originals take them for a stored number. None of them after CALL (docs/keywords/CALL.md, the differences)."""
import random

LINES, LIMIT = 30, 600
WORDS = """AND ATTR$ AUTO BASE BEEP BIN$ BLOAD BSAVE CALL CDBL CHR$ CINT CIRCLE CLEAR CLOAD CLOSE CLS COLOR CONT COPY COS CSAVE CSNG CSRLIN CVD CVI CVS DATA DEFDBL DEFINT DEFSNG DEFSTR DEFUSR DEF
DELETE DIM DRAW DSKF DSKI$ DSKO$ ELSE END EOF EQV ERASE ERL ERR ERROR EXP FIELD FILES FIX FN FOR FPOS FRE GET GO TO GOTO GOSUB HEX$ IF IMP INKEY$ INP INPUT INSTR INT INTERVAL KEY KILL LEFT$ LEN LET
LFILES LINE LIST LLIST LOAD LOC LOCATE LOF LOG LPOS LPRINT LSET MAX MERGE MID$ MKD$ MKI$ MKS$ MOD MOTOR NAME NEW NEXT NOT OCT$ OFF ON OPEN OR OUT PAD PAINT PDL PEEK PLAY POINT POKE POS PRESET PRINT PSET
PUT READ REM RENUM RESTORE RESUME RETURN RIGHT$ RND RSET RUN SAVE SCREEN SET SGN SIN SOUND SPACE$ SPC SPRITE SQR STEP STICK STOP STRIG STRING$ STR$ SWAP TAB TAN THEN TIME TROFF TRON USING USR VAL VARPTR
VDP VPEEK VPOKE WAIT WIDTH XOR""".split()
SETUP = "ED7390C0 2100C1 CDB242 3188C0 E5D5C5F5 211FF4 1100C2 01 0002 EDB0 ED7B90C0 C9"


def text(r):
    s = ""

    def case(w):
        return r.choice([w, w, w.lower(), "".join(r.choice([c, c.lower()]) for c in w)])

    def number():
        return r.choice([lambda: str(r.randrange(0, 12)), lambda: str(r.randrange(0, 70000)), lambda: str(r.choice([9, 10, 255, 256, 32767, 32768, 65529, 65530, 65535, 65536])),
                         lambda: f"{r.randrange(100)}.{r.randrange(100)}", lambda: f".{r.randrange(100)}", lambda: f"{r.randrange(100)}E{r.choice(['', '+', '-'])}{r.randrange(70)}",
                         lambda: str(r.randrange(10 ** r.randrange(5, 18))), lambda: f"{r.randrange(1000)}{r.choice('%!#')}", lambda: "&H" + "".join(r.choice("0123456789ABCDEFabcdefG") for _ in range(r.randrange(0, 5))),
                         lambda: "&O" + "".join(r.choice("012345678") for _ in range(r.randrange(0, 6))), lambda: "&B" + "".join(r.choice("012") for _ in range(r.randrange(0, 9))),
                         lambda: "&" + r.choice("012AHO "), lambda: f"{r.randrange(100)}D{r.randrange(9)}", lambda: " ".join(str(r.randrange(100000)))])()

    def high():
        return "".join(chr(r.randrange(128, 256)) for _ in range(r.randrange(1, 4)))

    for _ in range(r.randrange(1, 9)):
        s += r.choice([lambda: case(r.choice(WORDS)), lambda: case(r.choice(WORDS)), lambda: case(r.choice(WORDS)), number, number, high, high, lambda: r.choice(["GOTO", "GOSUB", "THEN", "RUN", "LIST", "RESTORE", "ELSE", "ERL="]) + number(),
                       lambda: r.choice(["A", "B$", "xy%", "I", "GO", "TOTAL", "FORT", "A1", "z9#", "FNA", "DEFX"]), lambda: r.choice("+-*/^\\=<>();,:'?\"!#$%&@[]_`{}|~ "), lambda: r.choice(":,;=(") * r.randrange(1, 3),
                       lambda: chr(1) + chr(r.randrange(65, 96)), lambda: r.choice("\t\n"), lambda: '"' + r.choice(["ab", high(), "REM", "1 2"]) + r.choice(['"', '"', ""]),
                       lambda: r.choice(["REM", "'", "DATA", "CALL ", "_"]) + r.choice([high(), case(r.choice(WORDS)), " x:" + case(r.choice(WORDS))])])()
        s += r.choice(["", "", " ", "  "]) if r.random() < .7 else ""
    if "_" in s or "CALL" in s.upper():
        s = s.replace(chr(1), " ")
    return s.encode("latin-1")[:90]


def gen(seed, n=LINES):
    r = random.Random(seed * 611953)
    code = SETUP.replace(" ", "")
    out = [f'10 CLEAR 900,&HBFF0:DEFINT A-Z:ON ERROR GOTO 900:DEFUSR=&HC000:A$="{code}":FOR I=0 TO {len(code) // 2 - 1}:POKE &HC000+I,VAL("&H"+MID$(A$,I*2+1,2)):NEXT']
    for i in range(n):
        out.append(f'{100 + i} LPRINT"{100 + i}:";:A$="{text(r).hex()}":GOSUB 500:LPRINT')
    out += [f"{100 + n} END",
            '500 L=LEN(A$)\\2:FOR I=1 TO L:POKE &HC0FF+I,VAL("&H"+MID$(A$,I*2-1,2)):NEXT:POKE &HC100+L,0:E=0:X=USR(0):IF E THEN LPRINT "error";E;:RETURN',
            '510 L=PEEK(&HC082)+256*PEEK(&HC083):LPRINT L;HEX$(PEEK(&HC086)+256!*PEEK(&HC087));" ";:IF L>400 THEN RETURN ELSE FOR I=0 TO L-3:LPRINT RIGHT$("0"+HEX$(PEEK(&HC200+I)),2);:NEXT:RETURN',
            "900 E=ERR:RESUME NEXT"]
    return "\r\n".join(sorted(out, key=lambda x: int(x.split(" ")[0]))) + "\r\n"
