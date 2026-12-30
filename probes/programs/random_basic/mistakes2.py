# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own, made with random numbers; nothing of a ROM is read.
"""mistakes2 -- mistakes.py for the statements that MSX2 adds: gen(seed, n) -> a BASIC program's text.

A test sets SCREEN 5 with a block of dots, runs one statement with a mistake in it and prints the variables, the screen mode, the pages, copies of the VDP's registers and a few dots.
Left out: what changes the prompt or the password, and VDP(1)= and VDP(2)=, which can switch the interrupts off.
"""
import re

import layout
import mistakes

MSX2 = True        # not for the MSX1s
LINES, LIMIT = 40, 300

STATEMENTS = """
SET PAGE 0,1|SET PAGE 1,0|SET PAGE ,1|SET PAGE 1|SET ADJUST(0,0)|SET ADJUST(2,-3)|SET BEEP 1,4|SET BEEP 2|SET BEEP ,3|SET TITLE"ab",2|SET TITLE"ab"|SET TITLE ,3|SET VIDEO 0|SET VIDEO 0,0,0|SET SCREEN
SET TIME"12:34:56"|SET TIME"12:34:56",A|GET TIME Z$|GET TIME Z$,A|GET DATE Z$|GET DATE Z$,A|COLOR=(1,2,3,4)|COLOR=(J,7,0,1)|COLOR=(3,J,J,J)|COLOR=NEW|COLOR=RESTORE|COLOR=(0,0,0,0)|COLOR 15,4,7|COLOR J
COLOR SPRITE(0)=3|COLOR SPRITE(J)=J+8|COLOR SPRITE$(1)="abc"|COLOR SPRITE$(J)=X$|PUT SPRITE 0,(10,20),5,1|PUT SPRITE 3,(1,2),,0|PUT SPRITE J,STEP(1,2),8
COPY(0,0)-(9,9)TO(20,20)|COPY(0,0)-(9,9),0 TO(20,20),1|COPY(0,0)-(9,9)TO(20,20),0,XOR|COPY(9,9)-(0,0)TO(30,30),,TPSET|COPY(0,0)-(9,9)TO Q%|COPY Q% TO(20,20)|COPY Q%,1 TO(20,20),0,AND|COPY(0,0)-STEP(9,9)TO(20,20)
LINE(1,1)-(20,20),6,BF,XOR|LINE(1,1)-(20,20),6,,TPRESET|LINE(1,1)-(20,20),6,B|PSET(5,5),6,OR|PRESET(5,5),,AND|PSET(5,5),6|PSET STEP(1,1),3,XOR|LINE-(20,20),J|CIRCLE(20,20),5,7|PAINT(25,25),6,7|DRAW"C6R5"
SCREEN 5|SCREEN 7|SCREEN 8|SCREEN 5,1,1|SCREEN 5,,,,0,2|SCREEN 6|SCREEN 5,0,0,1,0,0|SCREEN 4|SCREEN 5,3|SCREEN 0:WIDTH 80|CLS
VDP(10)=VDP(10)|VDP(24)=J|VDP(8)=5|I=VDP(9)|I=VDP(10)|I=VDP(12)|I=VDP(24)|I=BASE(25)|I=BASE(29)|I=BASE(44)|I=POINT(5,5)|I=POINT(J,30)|I=POINT(STEP(0,0))|VPOKE 40000,J|I=VPEEK(40000)
CALL MEMINI(9000)|CALL MFILES|CALL MKILL("A")|CALL MNAME("A"AS"B")|CALL MEMINI|_MEMINI(9000)|_MFILES|SET SCROLL 8|I=PAD(12)
"""
WORDS = [x for x in STATEMENTS.replace("\n", "|").split("|") if x]


def allowed(s):
    t = s.replace(" ", "")
    if re.search(r"VDP\((?!10\)|24\)|8\))[^=]*\)?=|PROMPT|PASS|VDP\([^)]*-|VPEEK(?!\(40000\))|SCREEN0|SCREEN$|SCREEN[1-3,]|SCREEN[^5-8]", t) and not re.match(r"(SET|SCREEN0:WIDTH80$)", t):
        return False
    if re.search(r"(XOR|AND|OR|PSET|PRESET) *[0-9.&]|TO *\([^)]*\) *,[^,:]*, *(T?(XOR|OR|AND|PSET|PRESET))? *[^ :A-Z]|TO *\([^)]*\) *,[^,:]*, *T?(XOR|OR|AND|PSET|PRESET) *[^ :]", s):       # a surplus number, see mistakes.py; an error stops a COPY that has begun, how far it is differs
        return False
    return mistakes.allowed(s) and not s[0].isdigit() and not mistakes.surplus(s.replace("SET SCREEN", "SET").replace("PAGE", ";").replace("BEEP", ";").replace("VIDEO", ";").replace("SCROLL", ";").replace("SET TIT", ";").replace("SET TIM", ";"))


def test(r, at, after):
    while True:
        s = mistakes.mistake(r, r.choice(WORDS))
        if allowed(s):
            break
    rest = r.choice(["", "", ":K%=K%+4", ":LPRINT\"+\";", " :I=I+10", ":X$=X$+\"r\":K%=9"])
    return [(at, f"CLEAR 300:ON ERROR GOTO 9000:SCREEN 5:COLOR 15,4,7:COLOR=NEW:N=0:W%={after - 100}:I=1:J=2:K%=3:X$=\"x\":DIM Q%(60)"),
            (at + 1, "SET PAGE 0,0:LINE(0,0)-(9,9),3,BF:COPY(0,0)-(5,5)TO Q%"), (at + 3, s + rest),
            (at + 4, "LPRINT\"=\";I;J;K%;\"[\";X$;\"]\";PEEK(&HFCAF);PEEK(&HFAF5);PEEK(&HFAF6);VDP(1);VDP(2);VDP(9);VDP(10);VDP(24);"),
            (at + 5, f"IF PEEK(&HFCAF)<5 THEN {after} ELSE LPRINT POINT(5,5);POINT(20,20);POINT(25,25);POINT(30,30);Q%(0);Q%(1);Q%(2);:GOTO {after}")]


def gen(seed, n=LINES):
    return layout.program(seed, n, test, mistakes.HEAD, mistakes.TAIL + [layout.stop(n)], 23)
