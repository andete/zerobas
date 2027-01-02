#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: addresses in the BASIC ROM that cartridges call are called from our own program in RAM; the registers after the return, the
# number or text handed back in the work area and a checksum of the picture are read. No ROM byte is read and no code is followed.
"""cartentry2_probe.py -- more addresses in the BASIC ROM that cartridges with a compiled program call: screen, numbers, ON, drawing.

    python3 probes/cartridge/cartentry2_probe.py --record          the originals into cartentry2_probe.out
    python3 probes/cartridge/cartentry2_probe.py --check [OURS]    ours against them
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cartentry_probe  # noqa: E402

OUT = os.path.join(cartentry_probe.ROOT, "evidence", "cartentry2_probe.out")
AFTER = "22E6C8 ED53E4C8 ED43E2C8 F5 E1 22E0C8"               # the registers to C8E0..
BACK = "3E02 3263F6 FB C9"                                   # VALTYP = 2 for USR, EI, RET


def h(text):
    return bytes.fromhex(text.replace(" ", ""))


def data(b, line):
    return "\n".join([f"{line} DATA {len(b)}"] + [f"{line + 1 + i // 40} DATA " + ",".join(map(str, b[i:i + 40])) for i in range(0, len(b), 40)])


def call(address):
    return f"CD{address & 255:02X}{address >> 8:02X}"


HEAD = """2 CLEAR 600,&HC700:DEFINT A-Z:ON ERROR GOTO 900
3 READ N:FOR I=0 TO N-1:READ J:POKE &HC800+I,J:NEXT:DEFUSR=&HC800
"""
TAIL = """
900 LPRINT "error";ERR;"in";ERL:END
"""


def cell(address):
    """HL = column and row in every screen mode, and with the tables moved"""
    return HEAD + """10 FOR S=0 TO 3:SCREEN S:GOSUB 100:NEXT:SCREEN 1:WIDTH 20:GOSUB 100:SCREEN 0:WIDTH 32:GOSUB 100
20 SCREEN 2:POKE &HF923,&H28:GOSUB 100:SCREEN 2:POKE &HF3C8,&H34:GOSUB 100:SCREEN 1:POKE &HF923,&H28:GOSUB 100:SCREEN 1:POKE &HF3B0,40:GOSUB 100
30 SCREEN 0:POKE &HF923,&H28:GOSUB 100:SCREEN 0:END
100 LPRINT "SCREEN";PEEK(&HFCAF);:FOR T=0 TO 4:H$=MID$("0101020110050E1801FF",T*4+1,4):POKE &HC8F1,VAL("&H"+LEFT$(H$,2)):POKE &HC8F0,VAL("&H"+RIGHT$(H$,2)):X=USR(0)
110 LPRINT " ";HEX$(PEEK(&HC8E7)*256!+PEEK(&HC8E6));:NEXT:LPRINT " BC ";HEX$(PEEK(&HC8E3)*256!+PEEK(&HC8E2)):RETURN
""" + data(h("2AF0C8 013412 117856 3E9A" + call(address) + AFTER + BACK), 200) + TAIL


GO_ON = HEAD + """10 POKE &HC8A0,0:X=USR(0):FOR I=0 TO 6:LPRINT HEX$(PEEK(&HC8C0+I));" ";:NEXT:LPRINT "after:";:FOR I=1 TO 7:LPRINT " ";HEX$(PEEK(&HC8E0+I));:NEXT:LPRINT:END
""" + data(h("2140C8 013412 117856 3E9A" + call(0x4D86) + AFTER + BACK).ljust(0x40, b"\0")
           + h("22C0C8 ED43C2C8 ED53C4C8 F5 E1 7C 32C6C8 210201 110403 010605 3E07 C9"), 200) + TAIL

# `=5+2`
EQUALS = HEAD + """10 FOR I=0 TO 4:READ J:POKE &HC900+I,J:NEXT:X=USR(0):LPRINT "=5+2: HL +";PEEK(&HC8E6);"type";PEEK(&HC8D0);"value";PEEK(&HC8D1):END
95 DATA 239,22,241,19,0
""" + data(h("2100C9" + call(0x4C5F) + AFTER + "3A63F6 32D0C8 3AF8F7 32D1C8" + BACK), 90) + TAIL

# C880 and C890 on H.CHPU and H.OUTD note the character and which of the two it was
NOTE = "E5 F5 2AFCC8 77 23 36{:02X} 23 22FCC8 F1 E1 C9"
POSIT = HEAD + """10 FOR S=0 TO 2:RESTORE 300:FOR T=1 TO 4:READ H,L:SCREEN S:POKE &HC8F6,L:POKE &HC8F7,H:POKE &HC8FC,0:POKE &HC8FD,&HC9
20 POKE &HF3DC,3:POKE &HF3DD,4:POKE &HFEE5,&H90:POKE &HFEE6,&HC8:POKE &HFDA5,&H80:POKE &HFDA6,&HC8:POKE &HFEE4,&HC3:POKE &HFDA4,&HC3
30 X=USR(0):POKE &HFDA4,&HC9:POKE &HFEE4,&HC9:Y=PEEK(&HF3DC):Z=PEEK(&HF3DD):N=PEEK(&HC8FC):P=PEEK(&HF661)
40 LPRINT "SCREEN";S;"H";H;"L";L;":";:IF N THEN FOR I=0 TO N-1 STEP 2:LPRINT MID$("CHPUT OUTD ",PEEK(&HC901+I)*6-5,6);HEX$(PEEK(&HC900+I));" ";:NEXT
50 LPRINT "row";Y;"column";Z;:IF S<2 THEN LPRINT "TTYPOS";P;
60 LPRINT "A ";HEX$(PEEK(&HC8E1)):NEXT:NEXT:SCREEN 0:END
300 DATA 5,7,1,1,60,30,0,0
""" + data(h("2AF6C8 3E9A 013412 117856 CDC600" + AFTER + BACK).ljust(0x80, b"\0") + h(NOTE.format(1)).ljust(0x10, b"\0") + h(NOTE.format(2)), 90) + TAIL
# text in SCREEN 2: a routine on H.CHPU that comes back five bytes further on, behind CHPUT's test of the screen mode
IN_SCREEN_2 = HEAD + """10 SCREEN 1:SCREEN 2:POKE &HF922,0:POKE &HF923,&H18:POKE &HFDA5,&H80:POKE &HFDA6,&HC8:POKE &HFDA4,&HC3:X=USR(0):POKE &HFDA4,&HC9
20 FOR I=0 TO 767:IF VPEEK(6144+I)<>(I AND 255) THEN LPRINT "row";I\\32+1;"cell";I AND 31;":";VPEEK(6144+I)
30 NEXT:SCREEN 0:END
""" + data(h("210203 CDC600 3E41 CDA200 3E42 CDA200" + BACK).ljust(0x80, b"\0") + h("E1 110500 19 E9"), 90) + TAIL

NUMBERS = ["4E 00 00 00 00 00 12 34", "4E 00 00 00 00 00 00 00", "4E 00 00 00 00 00 00 07", "42 00 12 34 56 78 00 00", "44 01 23 45 67 89 00 00",
           "CE 00 00 00 00 00 12 34", "44 12 34 56 78 90 12 34", "00 12 34 00 00 00 00 00", "41 00 00 00 00 00 00 00"]
NORMAL = HEAD + """10 READ D$:IF D$="*" THEN END
20 FOR G=0 TO 1:FOR I=0 TO 7:POKE &HC900+I,VAL("&H"+MID$(D$,I*3+1,2)):POKE &HC908+I,G*&H55:NEXT:X=USR(0)
30 LPRINT D$;", then ";HEX$(G*&H55);" ->";:FOR I=0 TO 7:LPRINT " ";RIGHT$("0"+HEX$(PEEK(&HC910+I)),2);:NEXT:LPRINT:NEXT G:GOTO 10
""" + data(h("2100C9 11F6F7 011000 EDB0 3E08 3263F6" + call(0x26FA) + "21F6F7 1110C9 010800 EDB0" + BACK), 90) + "\n" + "\n".join(
    f'{200 + k} DATA "{n}"' for k, n in enumerate(NUMBERS + ["*"])) + TAIL

FORMATS = [(0x80, 5, 0), (0x80, 14, 0), (0x82, 5, 0), (0x80, 5, 3), (0x82, 8, 2), (0x80, 2, 0), (0xC0, 9, 0), (0xA8, 8, 0), (0, 0, 0)]


def text(address, formats):
    """a number as PRINT USING writes it: A = the format, B and C = the digits before and behind the point"""
    return HEAD + f"""10 READ D$:IF D$="*" THEN END
20 FOR I=0 TO 7:POKE &HC900+I,VAL("&H"+MID$(D$,I*3+1,2)):NEXT:RESTORE 300:FOR F=1 TO {len(formats)}:READ A,B,C:POKE &HC8F1,A:POKE &HC8F2,C:POKE &HC8F3,B:X=USR(0)
40 R$="":FOR I=0 TO 23:J=PEEK(&HC910+I):IF J=0 THEN 60
50 R$=R$+CHR$(J):NEXT
60 LPRINT D$;" format ";HEX$(A);B;C;"[";R$;"]":NEXT F:RESTORE 200:Z=Z+1:FOR I=1 TO Z:READ D$:NEXT:GOTO 10
""" + data(h("2100C9 11F6F7 010800 EDB0 3E08 3263F6 3AF1C8 ED4BF2C8" + call(address) + "1110C9 011800 EDB0" + BACK), 90) + "\n" + "\n".join(
        f'{200 + k} DATA "{n}"' for k, n in enumerate(NUMBERS[:4] + ["44 01 20 00 00 00 00 00", NUMBERS[5], "*"])) + "\n" + "\n".join(
        f"{300 + k} DATA {a},{b},{c}" for k, (a, b, c) in enumerate(formats)) + TAIL


WORDS = [("KEY", "CC 8D 0"), ("KEY and a space", "CC 20 8D 0"), ("STRIG", "FF A3 8D 0"), ("SPRITE", "C7 8D 0"), ("STOP", "90 8D 0"),
         ("INTERVAL=1", "FF 85 45 52 FF 94 EF 12 20 8D 0"), ("INTERVAL=300", "FF 85 45 52 FF 94 EF 1C 2C 1 8D 0"), ("KEY(1)", "CC 28 12 29 8D 0"),
         ("A", "41 8D 0"), ("ERROR", "A6 89 0"), ("KEY GOTO", "CC 89 0"), ("1", "12 8D 0"), ("INT(1)", "FF 85 28 12 29 8D 0"), ("STICK", "FF A2 8D 0"),
         ("PLAY", "C1 8D 0"), ("nothing", "0")]
ON = HEAD + """10 READ T$:IF T$="*" THEN END
20 I=0
30 READ V$:IF V$<>"" THEN POKE &HC900+I,VAL("&H"+V$):I=I+1:GOTO 30
40 X=USR(0):LPRINT T$;TAB(16);:F=PEEK(&HC8E0) AND 1:IF F THEN LPRINT "no event, HL +";PEEK(&HC8E6):GOTO 10
50 LPRINT "place";PEEK(&HC8E3);"number";PEEK(&HC8E2);"HL +";PEEK(&HC8E6):GOTO 10
""" + data(h("2100C9 B7 7E" + call(0x7810) + AFTER + BACK), 90) + "\n" + "\n".join(
    f'{200 + k} DATA "{n}",{",".join(t.split())},' for k, (n, t) in enumerate(WORDS)) + "\n290 DATA *" + TAIL

# C800: the address in C8F8 with AF, BC, DE, HL from C8F0..; C850: a sum over the video memory in C8D8, 16 KB or 64 KB of it
AT = h("3AF1C8 ED4BF2C8 ED5BF4C8 2AF6C8 DD2AF8C8 CD5901" + AFTER + BACK).ljust(0x50, b"\0") + h(
    "210000 3AAFFC FE05 3805 CD6E01 1803 CD5300 210000 D9 010040 3AAFFC FE05 3803 010000 D9"
    "545D 29 29 19 DB98 5F 1600 19 D9 0B 78 B1 D9 20EF 22D8C8" + BACK)
START = "X2={}:Y2={}:GOSUB 130:A=0:B={}:D={}:E={}"               # a line's end in GXPOS/GYPOS and HL, its start in BC, DE
ROUND = "FOR I=1 TO LEN(T$):POKE &HC8CF+I,ASC(MID$(T$,I,1)+CHR$(0)):NEXT:POKE &HC8D0+LEN(T$),0:X2=100:Y2=90:V=X2:W=&HFCB7-&HC8F0:GOSUB 140:V=Y2:W=W+2:GOSUB 140:H=&HC8D0:A=0:B=0:D=40:E=&H5B19"
PICTURES = [
    ("$57F5: a dot", "PSET(100,50),9", "A=9:B=100:D=50:H=&H1234:E=&H57F5", True),
    ("$57F5: a dot past the edge", "PSET(300,50),9", "A=9:B=300:D=50:H=&H1234:E=&H57F5", False),
    ("$58FC: a line", "LINE(10,20)-(200,120),9", START.format(200, 120, 10, 20, "&H58FC"), True),
    ("$58FC: a line past the edges", "LINE(-10,20)-(300,120),9", START.format(300, 120, -10, 20, "&H58FC"), False),
    ("$593C: a line", "LINE(10,20)-(200,120),9", START.format(200, 120, 10, 20, "&H593C"), False),
    ("$593C: a level line", "LINE(31,63)-(80,63),9", START.format(80, 63, 31, 63, "&H593C"), False),
    ("$593C: a line upwards", "LINE(200,120)-(10,20),9", START.format(10, 20, 200, 120, "&H593C"), False),
    ("$593C: a line past the edge", "LINE(20,20)-(300,120),9", START.format(300, 120, 20, 20, "&H593C"), False),
    ("$5912: a box", "LINE(10,20)-(200,120),9,B", START.format(200, 120, 10, 20, "&H5912"), True),
    ("$58C1: a filled box", "LINE(200,120)-(10,20),9,BF", START.format(10, 20, 200, 120, "&H58C1"), False),
    ("$58C1: one past the edges", "LINE(-20,-5)-(300,20),9,BF", START.format(300, 20, -20, -5, "&H58C1"), False),
    ("$59E3: paint", "CIRCLE(100,90),40,9:PAINT(100,90),9,9", "CIRCLE(100,90),40,9:POKE &HF3F2,9:POKE &HFCB2,9:A=0:B=100:D=90:H=&H1234:E=&H59E3", False),
    ("$5B19: a circle", "CIRCLE(100,90),40", 'T$="":' + ROUND, False),
    ("$5B19: one with a shape", "CIRCLE(100,90),40,,,,2", 'T$=",,,,2":' + ROUND, False)]


def draw(mode):
    """the statement's picture and the address's"""
    lines = []
    for k, (name, statement, setup, regs) in enumerate(PICTURES):
        if mode == 5 and "$58C1" in name:                      # on an MSX2 original this address does not draw the box in SCREEN 5
            continue
        n = 1000 + 10 * k
        clear = f"SCREEN {mode}:COLOR 15,4,7:CLS"
        lines += [f"{n} {clear}:{statement}:GOSUB 120:A$=C$:{clear}:POKE &HF3F2,9", f"{n + 1} {setup}", f'{n + 2} GOSUB 100:GOSUB 120:R$="{name}: the statement\'s picture":IF A$<>C$ THEN R$="{name}: another picture"',
                  f"{n + 3} " + ('R$=R$+", AF "+FNR$(0)+" BC "+FNR$(2)+" DE "+FNR$(4)+" HL "+FNR$(6):' if regs else "") + "LPRINT R$"]
    return HEAD.replace("DEFUSR=", "DEFUSR1=&HC850:DEFUSR=") + """5 DEF FNR$(A)=RIGHT$("000"+HEX$(PEEK(&HC8E0+A)+256!*PEEK(&HC8E1+A)),4)
9 GOTO 1000
100 POKE &HC8F1,A:V=B:W=2:GOSUB 140:V=D:W=4:GOSUB 140:V=H:W=6:GOSUB 140:V=E:W=8:GOSUB 140:X=USR(0):RETURN
120 FOR I=1 TO 300:NEXT:X=USR1(0):C$=RIGHT$("000"+HEX$(PEEK(&HC8D8)+256!*PEEK(&HC8D9)),4):RETURN
130 V=X2:W=&HFCB3-&HC8F0:GOSUB 140:V=Y2:W=W+2:GOSUB 140:H=Y2:RETURN
140 POKE &HC8F0+W,V AND 255:POKE &HC8F1+W,(V AND &HFF00)\\256 AND 255:RETURN
""" + data(AT, 200) + "\n" + "\n".join(lines) + "\n1990 SCREEN 0:END" + TAIL


CASES = {
    "MSX1: $0BF2, a character's place in video memory. In: H = the column, L = the row": cell(0x0BF2),
    "MSX2: $0B98, a character's place in video memory. In: H = the column, L = the row": cell(0x0B98),
    "$4C5F: = and an expression, for a disk ROM's LSET and RSET": EQUALS,
    "$4D86: goes on at HL": GO_ON,
    "$26FA: the number in DAC, with the digits behind it, made normal and rounded": NORMAL,
    "$3425: a number's text, whatever format A names": text(0x3425, [(0x80, 5, 0)]),
    "$3426: a number's text in a format": text(0x3426, FORMATS),
    "$7810: the event ON names": ON,
    "POSIT, seen from H.CHPU and H.OUTD": POSIT,
    "SCREEN 2: AB at column 3, row 2 with H.CHPU behind the test of the screen mode": IN_SCREEN_2,
    "drawing in SCREEN 2": draw(2),
    "MSX2: drawing in SCREEN 5": draw(5),
}

if __name__ == "__main__":
    sys.exit(cartentry_probe.main(CASES, OUT, "cartentry2_probe.py"))
