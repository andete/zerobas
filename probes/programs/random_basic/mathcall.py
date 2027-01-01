# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own. A published routine gets our own numbers; its answer comes back as the value of USR, or in the register it is documented in.
"""mathcall -- the published routines of the math pack, called from machine code with random numbers: gen(seed, n) -> a BASIC program's text.

USR(x) puts x in DAC; the routine at $C000 fills ARG and the registers from cells of its own and calls the entry. These are called: DECSUB, DECADD, DECDIV
(DAC and ARG), XDCOMP (the answer in A), FRCINT, FRCSNG (a number of any type), IMULT, IDIV, IMOD (DE and HL, the answer also in HL when it is an integer), FMULT (a single in BC
and DE). A test prints USR's value, its type, the register, or the error."""
import random

LINES = 60
LIMIT = 400
TWO = {"DECSUB": 0x268C, "DECADD": 0x269A, "DECDIV": 0x289F, "XDCOMP": 0x2F5C}
ONE = {"FRCINT": 0x2F8A, "FRCSNG": 0x2FB2}
WHOLE = {"IMULT": 0x3193, "IDIV": 0x31E6, "IMOD": 0x323A}
# LD HL,C100 / LD DE,F847 / LD BC,8 / LDIR / LD HL,(C108) / LD DE,(C10A) / LD BC,(C10C) / CALL nn / LD (C10E),A / LD (C110),HL / LD A,(F663) / LD (C112),A / RET
CODE = "2100C11147F8010800EDB02A08C1ED5B0AC1ED4B0CC1CD0000320EC12210C13A63F63212C1C9"
AT = CODE.index("CD0000") // 2 + 1


def number(r):
    k = r.random()
    if k < .12:
        return r.choice(("0", "1", "-1", "10", ".1", "1D62", "-1D62", "1D-63", "99999999999999", "9.9999999999999D62", "32767", "-32768", "32768", "65535", "-32769", ".5", "-.5"))
    if k < .45:
        return f"{r.choice(('', '-'))}{r.randrange(1, 40000)}{r.choice(('', '', '.5', f'.{r.randrange(1, 9999)}'))}"
    digits = "".join(r.choice("0123456789") for _ in range(r.choice((3, 6, 7, 14, 14))))
    return f"{r.choice(('', '-'))}{r.randrange(1, 10)}.{digits}".rstrip("0").rstrip(".")[:16] + f"D{r.choice((0, 0, 1, -1, 3, -4, 13, -14, r.randrange(-60, 60)))}"


def whole(r):
    return r.choice((r.randrange(-32768, 32768), r.randrange(-300, 300), r.choice((0, 1, -1, 2, 10, 32767, -32768, 256))))


def gen(seed, n=LINES):
    r = random.Random(seed * 9973 + 11)
    out = []
    for i in range(n):
        k = r.random()
        x, keep = number(r), "PEEK(&HC112)"
        if k < .55:
            name = r.choice(list(TWO))
            y = r.choice((number(r), number(r), x, x))
            entry, before, use = TWO[name], f"Y#={y}:GOSUB 700", f"CDBL({x})"
            keep = "PEEK(&HC10E)" if name == "XDCOMP" else keep
        elif k < .7:
            name = r.choice(list(ONE))
            entry, before, use = ONE[name], "", r.choice((f"CDBL({x})", f"{x}", f"{whole(r)}%") if "D" not in x else (f"CDBL({x})",))
        elif k < .9:
            name = r.choice(list(WHOLE))
            entry, before, use = WHOLE[name], f"HL={whole(r)}:DE={whole(r)}:GOSUB 750", "0%"
            keep += ";:IF PEEK(&HC112)=2 THEN LPRINT PEEK(&HC110);PEEK(&HC111) ELSE LPRINT"      # past the integers HL is left over
        else:
            name, entry = "FMULT", 0x325C
            one = lambda: f"{r.choice(('', '-'))}{r.randrange(1, 1000000)}E{r.randrange(-20, 20)}"
            before, use = f"S!={one()}:GOSUB 770", f"CSNG({one()})"
        line = f"{1000 + 2 * i} POKE &HC000+{AT},{entry & 255}:POKE &HC000+{AT + 1},{entry >> 8}:{before}"
        out += [line.rstrip(":"), f'{1001 + 2 * i} LPRINT"{100 + i}:{name}";:Z=0:Z=USR({use}):LPRINT Z;{keep}']
    return "\r\n".join([
        "10 CLEAR 400,&HBFFF:ON ERROR GOTO 9000:DEFDBL Z:DEFINT H,I:DEFUSR=&HC000",
        f'20 C$="{CODE}"', "30 FOR I=0 TO LEN(C$)/2-1:POKE &HC000+I,VAL(\"&H\"+MID$(C$,I*2+1,2)):NEXT", "40 FOR I=0 TO 31:POKE &HC100+I,0:NEXT:GOTO 1000",
        "700 M$=MKD$(Y#):FOR I=1 TO 8:POKE &HC0FF+I,ASC(MID$(M$,I)):NEXT:RETURN",
        "750 DEFINT D:M$=MKI$(HL)+MKI$(DE):FOR I=1 TO 4:POKE &HC107+I,ASC(MID$(M$,I)):NEXT:RETURN",
        "770 M$=MKS$(S!):POKE &HC10C,ASC(MID$(M$,2)):POKE &HC10D,ASC(M$):POKE &HC10A,ASC(MID$(M$,4)):POKE &HC10B,ASC(MID$(M$,3)):RETURN",
        *out, "8999 END", '9000 LPRINT"E";ERR:RESUME NEXT']) + "\r\n"
