# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: statements of our own.
"""The statements of screensweep.py: group -> (first generation, the first line, the statements)."""
import random

DRAW = """
PSET(10,10) | PSET(20,10),8 | PSETSTEP(5,5),3 | PRESET(20,10) | PRESET(21,11),6 | PSET(-5,10),9 | PSET(300,10),9 | PSET(10,250),9 | PSET(127,95),15
LINE(10,20)-(100,60) | LINE(100,60)-(10,90),5 | LINE-(200,20),7 | LINESTEP(5,5)-STEP(20,30),9 | LINE(0,0)-(255,191),4 | LINE(-20,30)-(300,170),13
LINE(50,190)-(50,100),2 | LINE(10,100)-(90,100),11 | LINE(60,60)-(90,80),6,B | LINE(100,100)-(130,120),8,BF | LINE(240,170)-(270,200),10,BF | LINE(130,120)-(100,100),,B | LINE(7,7)-(7,7),3,BF
LINE(250,5)-(240,15),12,B | LINE(-10,-10)-(5,5),7,BF
CIRCLE(128,96),40 | CIRCLE(128,96),30,8 | CIRCLE(60,140),25,3,0,3.14 | CIRCLE(60,140),20,5,1,5,2 | CIRCLE(200,60),30,9,-1,-2 | CIRCLE(200,140),30,6,,,.5 | CIRCLE(250,180),40,7
CIRCLE(5,5),20,10,,,1.5 | CIRCLESTEP(10,10),0,4 | CIRCLE(100,30),1,4 | CIRCLE(180,100),25,11,3,1
PAINT(128,96),8 | LINE(20,130)-(50,160),4,B | PAINT(30,140),4 | PAINTSTEP(0,-15),4 | PSET(30,40),2 | LINE(210,80)-(235,110),14,BF | LINE(215,85)-(230,105),4,BF | PAINT(220,90),14,14
DRAW"BM50,50" | DRAW"U10R10D10L10" | DRAW"C8E8F8G8H8" | DRAW"BM+20,+5S8U5R5" | DRAW"A1U10R5A0" | DRAW"S4M80,80" | DRAW"M+10,-5NU10ND10" | DRAW"BM200,150C5R99" | DRAW"BU20C3L20S0U3"
VPOKE100,170 | VPOKE8292,85 | COLOR7,1,5 | CLS | PSET(33,33) | LINE(3,3)-(9,9),,BF | COLOR15,4,7 | CLS | PSET(1,1),300 | LINE(1,1)-(9,9),-1 | CIRCLE(9,9),5,1,9 | DRAW"Z" | COLOR,,,1 | PUTSPRITE32,(1,1)
"""
SPRITES = """
SPRITE$(0)=STRING$(8,255) | SPRITE$(1)="ABCDEFGH" | PUTSPRITE0,(50,60),8,0 | PUTSPRITE1,(-10,20),9,1 | PUTSPRITE2,(100,-5),3 | PUTSPRITE0,STEP(10,10) | PUTSPRITE1,,5 | PUTSPRITE0,(10,209),8,0
PUTSPRITE3,(250,190),15,1 | PUTSPRITE0,(10,208),8,0 | PUTSPRITE31,(1,1),1,255
"""
LOGIC = """
LINE(40,40)-(80,70),5,BF | LINE(50,50)-(90,80),10,BF,XOR | LINE(60,30)-(100,60),3,BF,AND | LINE(20,60)-(60,90),9,BF,OR | LINE(30,45)-(70,65),6,BF,PRESET | PSET(50,50),7,XOR | PSET(51,50),0,TPSET
LINE(0,100)-(90,140),12,B,XOR | LINE(0,140)-(90,100),12,,OR | PRESET(52,50),3,AND | LINE(45,45)-(55,55),0,BF,TPSET | CIRCLE(150,150),30,6 | PAINT(150,150),2,6
"""
COPIES = """
COPY(40,40)-(80,70)TO(150,20) | COPY(80,70)-(40,40)TO(150,60) | COPY(40,40)-(80,70)TO(200,80),,XOR | COPY(45,45)-(60,60)TO(100,150),,TPSET | COPY(40,40)-STEP(20,20)TO(5,5),,OR
DIMA%(600) | COPY(40,40)-(60,60)TOA% | COPYA%TO(10,120) | COPYA%,1TO(40,120) | COPYA%,2TO(70,160) | COPYA%,3TO(100,190),,PSET | COPYA%TO(130,120),,PRESET
"""
PAGES = """
SETPAGE0,1 | CLS | LINE(10,10)-(60,60),9,BF | PSET(100,100),5 | COPY(10,10)-(60,60),1TO(90,90),0 | SETPAGE1,1 | SETPAGE0,0 | COPY(90,90)-(120,120),0TO(200,150),1
"""
PALETTE = """
COLOR=(5,7,0,3) | COLOR=(0,1,1,1) | COLOR=NEW | COLOR=(15,0,7,0) | COLOR=RESTORE | COLOR=(2,0,0,0) | COLOR
"""
SPRITE2 = """
COLORSPRITE(0)=5 | COLORSPRITE$(1)=STRING$(16,9) | COLORSPRITE$(2)=CHR$(1)+CHR$(66) | PUTSPRITE4,(30,30),7,1 | PUTSPRITE4,(30,216),7,1 | COLORSPRITE(1)=70 | PUTSPRITE5,(300,20),2,1
"""


def lines(*parts):
    return [x.strip() for p in parts for x in p.replace("\n", "|").split("|") if x.strip()]


GROUPS = {
    "text0": ("1", "SCREEN0:WIDTH37", lines("""KEYOFF | CLS | PRINT"HELLO" | PRINTTAB(30);"ABCDEFGHIJKL" | LOCATE5,10:PRINT"X"; | KEYON | COLOR10,1 | COLOR15,4,4 | WIDTH40 | PRINT"AB" | WIDTH10 | PRINT"ABCDEFGHIJKLMNO"
        LOCATE0,22:PRINT"Z" | PRINT:PRINT | CLS | WIDTH37 | KEY1,"QWE" | VPOKE5,65 | SCREEN0""")),
    "text1": ("1", "SCREEN1:WIDTH29", lines("""KEYOFF | CLS | PRINT"HELLO" | PRINTTAB(25);"ABCDEFGHIJKL" | LOCATE5,10:PRINT"X"; | KEYON | COLOR10,1,2 | COLOR15,4,7 | WIDTH32 | PRINT"AB" | WIDTH10 | PRINT"ABCDEFGHIJKLMNO"
        LOCATE0,22:PRINT"Z" | PRINT:PRINT | CLS | WIDTH29 | VPOKE6150,65 | SCREEN,1 | SCREEN,2 | SCREEN,3 | SCREEN1""", SPRITES)),
    "gr2": ("1", "SCREEN2", lines(DRAW, "SCREEN2,2", SPRITES)),
    "gr3": ("1", "SCREEN3", lines(DRAW, "SCREEN3,1", SPRITES)),
    "text80": ("2", "SCREEN0:WIDTH80", lines("""KEYOFF | CLS | PRINT"HELLO" | PRINTTAB(75);"ABCDEFGHIJKL" | LOCATE5,10:PRINT"X"; | KEYON | COLOR10,1 | COLOR15,4,4 | WIDTH41 | PRINT"AB" | LOCATE0,22:PRINT"Z" | PRINT:PRINT | CLS | WIDTH40""", PALETTE)),
    "gr4": ("2", "SCREEN4", lines(DRAW, SPRITES, SPRITE2)),
    "gr5": ("2", "SCREEN5", lines(DRAW, SPRITES, SPRITE2, PALETTE)),
    "op5": ("2", "SCREEN5", lines(LOGIC, COPIES, PAGES, "SCREEN,,,,,1 | SCREEN,,,,,0 | SETPAGE1 | SETPAGE0,3 | CLS | PSET(1,1)")),
    "gr6": ("2", "SCREEN6", lines(DRAW, "LINE(300,20)-(500,150),2 | LINE(400,30)-(511,60),1,BF | CIRCLE(380,120),50,3 | PAINT(380,120),1,3", LOGIC, COPIES, PAGES)),
    "gr7": ("2", "SCREEN7", lines(DRAW, "LINE(300,20)-(500,150),12 | LINE(400,30)-(511,60),11,BF | CIRCLE(380,120),50,13 | PAINT(380,120),1,13", LOGIC, COPIES, PAGES)),
    "gr8": ("2", "SCREEN8", lines(DRAW, "PSET(9,9),255 | LINE(100,20)-(200,150),200 | COLOR255,3,28 | CLS", LOGIC, COPIES, PAGES, SPRITES, SPRITE2)),
    "gr10": ("2p", "SCREEN10", lines(DRAW, LOGIC, "CLS | LINE(0,127)-(255,127),7 | PAINT(10,10),7 | PAINT(255,191),6,7 | SETSCROLL10,20 | SETSCROLL0,0,1 | SETSCROLL,,0,1 | SETSCROLL0,0,0,0")),
    "gr11": ("2p", "SCREEN11", lines(DRAW, LOGIC)),
    "gr12": ("2p", "SCREEN12", lines(DRAW, LOGIC, COPIES)),
}


def mixed(mode, count):
    """A fixed series of drawing statements with places, sizes and operations drawn from a hat."""
    r = random.Random(mode)
    wide = 511 if mode in (6, 7) else 255
    top = 3 if mode == 6 else 255 if mode in (8, 12) else 15
    out = []

    def at(edge=60):
        return f"({r.randint(-edge, wide + edge)},{r.randint(-edge, 211 + edge)})"

    def op():
        return "," + r.choice(["XOR", "OR", "AND", "PRESET", "TPSET", "TXOR", "TOR", "TAND", "TPRESET"]) if mode > 4 and r.random() < .4 else ""
    for i in range(count):
        c = r.randint(0, top)
        k = r.random()
        if i % 25 == 24:
            out.append("CLS")
        elif k < .1:
            out.append(f"{r.choice(['PSET', 'PRESET'])}{at()},{c}{op()}")
        elif k < .4:
            out.append(f"LINE{at()}-{at()},{c}{r.choice(['', ',B', ',BF'])}")
            if out[-1][-1] in "BF":
                out[-1] += op()
        elif k < .65:
            arc = r.choice(["", "", f",{r.randint(0, 31) / 5:g},{r.randint(0, 31) / 5:g}", f",-{r.randint(1, 31) / 5:g},-{r.randint(1, 31) / 5:g}"])
            asp = r.choice(["", f",{r.choice(['.1', '.7', '1', '1.4', '3', '9'])}"])
            out.append(f"CIRCLE{at(20)},{r.randint(0, 120)},{c}{arc or (',,' if asp else '')}{asp}")
        elif k < .8:
            out.append(f"PAINT({r.randint(0, wide)},{r.randint(0, 191)}),{c}" + (f",{r.randint(0, top)}" if mode not in (2, 4) and r.random() < .6 else ""))
        elif k < .9 or mode < 5:
            out.append(f'DRAW"C{min(c, 255)}BM{r.randint(0, 255)},{r.randint(0, 191)}S{r.randint(1, 12)}A{r.randint(0, 3)}{r.choice("UDLREFGH")}{r.randint(1, 60)}{r.choice("UDLREFGH")}{r.randint(1, 60)}"')
        else:
            x, y = r.randint(0, wide - 80), r.randint(0, 150)
            out.append(f"COPY({x},{y})-STEP({r.randint(1, 80)},{r.randint(1, 60)})TO({r.randint(0, wide)},{r.randint(0, 211)}){r.choice(['', '', ',,XOR', ',,TPSET', ',,OR'])}")
    return out


for _mode, _first in ((2, "1"), (3, "1"), (4, "2"), (5, "2"), (6, "2"), (7, "2"), (8, "2"), (10, "2p"), (12, "2p")):
    GROUPS[f"mix{_mode}"] = (_first, f"SCREEN{_mode}", mixed(_mode, 150))
