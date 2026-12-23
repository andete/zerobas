#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Everyday drawing, sprites, sound and screen handling, one statement line a row, the VG-8020 against zerobas.
A drawing is read back by BASIC itself: a weighted sum of the pattern and colour bytes (SCREEN 2), the cells
(SCREEN 3) or the sprite attributes (SCREEN 1). Rows that draw text are left out: the fonts differ.

    ZEROBAS_RIG=off python3 probes/basic/basic_probe_drawings.py [NAME...]

Exit 0: every row the same; 1: a difference.

CLEAN-ROOM: black box, typed programs, the screen and VRAM read with VPEEK."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "lib"), HERE]
import probe_tmp        # noqa: E402,F401
import omsx_repl        # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402

M = ("Philips_VG_8020", "zerobas_MSX1_EU")

SCREEN2 = r'''line|LINE(10,10)-(100,60),8
box|LINE(10,10)-(60,40),8,B
boxf|LINE(10,10)-(60,40),8,BF
step|PSET(20,20):LINE-STEP(30,20),5
lstep|LINE STEP(5,5)-STEP(20,3),5
rev|LINE(60,50)-(10,10),3,BF
clip|LINE(-20,-20)-(300,250),7
clipf|LINE(200,40)-(400,60),7,BF
circ|CIRCLE(60,40),20,9
ell|CIRCLE(60,40),20,9,,,.5
arc|CIRCLE(60,40),20,9,0,1.57
pie|CIRCLE(60,40),20,9,-.5,-2
circo|CIRCLE(250,60),30,9
paint|CIRCLE(60,40),20,9:PAINT(60,40),9
paint2|LINE(10,10)-(60,40),8,B:PAINT(20,20),8
pset|PSET(10,10),15:PSET(11,10):PRESET(10,10)
pstep|PSET(10,10):PSET STEP(5,5),3
draw1|DRAW"BM20,20R20D10L20U10"
draw2|DRAW"BM60,40C8S8E5F5G5H5"
draw3|A$="R10D5":DRAW"BM20,20XA$;XA$;"
draw4|N=7:DRAW"BM20,20R=N;D=N;"
draw5|DRAW"BM30,30A1R10A2R10A3R10A0NU5BR3M+5,-5"
colr|COLOR 15,4,7:CLS:PSET(3,3)
point|PSET(5,5),9:A=POINT(5,5):B=POINT(6,6):PSET(A,B+9)
multi|FOR I=0TO5:LINE(I*9,0)-(50,I*9),I+2:NEXT
cls|PSET(9,9):CLS
two|PSET(8,8),5:PSET(12,8),9
psetoff|PSET(300,8),5:PSET(8,-3),5'''
SCREEN3 = r'''m1|PSET(20,20),5
m2|LINE(0,0)-(80,60),9
m3|LINE(8,8)-(40,40),6,BF
m4|CIRCLE(60,40),30,9
m5|LINE(8,8)-(60,50),6,B:PAINT(20,20),4,6
m11|LINE(0,0)-(80,40),9
m12|LINE(0,0)-(60,80),9
m13|LINE(80,60)-(0,0),9
m14|LINE(3,2)-(83,62),9
m15|LINE(0,60)-(80,0),9
m16|LINE(0,0)-(7,5),9
m17|LINE(0,0)-(16,12),9
m18|LINE(5,5)-(150,33),9
m19|DRAW"BM10,10C9M50,37"
m21|LINE(9,7)-(63,50),6,B
m22|LINE(9,7)-(63,50),6,BF
m23|CIRCLE(90,90),17,9,1,4
m24|CIRCLE(90,90),37,9,-1,-4
m25|LINE(-30,-9)-(280,205),9
m26|LINE(20,33)-(90,34),7
m27|LINE(20,35)-(90,36),7
m28|LINE(255,0)-(0,191),5
m29|DRAW"BM60,60C9E9F9G9H9"
m30|DRAW"BM60,60S9C9E9R9D7"
m31|PSET(5,5):LINE-STEP(30,17),3
m32|LINE(8,8)-(8,8),4
m33|LINE(1,30)-(3,90),4'''
SPRITES = r'''s1|SPRITE$(0)=STRING$(8,255):PUT SPRITE 0,(50,60),8,0
s2|SPRITE$(1)="ABCDEFGH":PUT SPRITE 3,(50,60),8,1:PUT SPRITE 3,STEP(5,5)
s3|SPRITE$(2)="AB":PRINT
s4|PUT SPRITE 1,(-10,-5),4,2
s5|PUT SPRITE 1,(300,250),4,2
s6|PUT SPRITE 0,(10,10):PUT SPRITE 1,(20,20),7
s7|PUT SPRITE 0,(0,208),7,1:PUT SPRITE 1,(0,209),7,1
s8|SPRITE$(3)=CHR$(1)+CHR$(2):A$=SPRITE$(3):VPOKE 6912,LEN(A$):VPOKE 6913,ASC(A$)'''
STATEMENTS = r'''t1|LOCATE 5,5:PRINT"A":LOCATE ,7:PRINT"B":LOCATE 9:PRINT"C"
t2|WIDTH 20:PRINT STRING$(50,"X")
t4|FOR I=1TO30:PRINT I:NEXT
t6|PRINT"AB"CHR$(8)"C"CHR$(9)"D"CHR$(13)"E"
t7|PRINT CHR$(12)"NEW"
t8|KEY OFF:LOCATE 0,23:PRINT"BOT";
t9|PRINT CHR$(1)"A"CHR$(1)"Z"
t10|SCREEN 0:WIDTH 40:PRINT SPC(38)"ABCD"
t11|PRINT 1,2,3,4:PRINT"ABCDEFGHIJKLMNOP","Q"
t13|A$=INPUT$(0):PRINT"X"
t14|PRINT PEEK(&HF3B0);PEEK(&HF3AE);PEEK(&HF3AF)
t15|COLOR 1,2,3:PRINT PEEK(&HF3E9);PEEK(&HF3EA);PEEK(&HF3EB)
t17|PLAY"CDE":FORI=0TO99:NEXT:PRINT PLAY(0);PLAY(1);PLAY(2)
t18|SOUND 7,56:SOUND 8,15:PRINT PEEK(&HFCA9)
t19|PRINT STICK(0);STRIG(0);PDL(1);PAD(0)
t20|DEFUSR=&H41:A=USR(0):PRINT A
t21|DEFUSR1=&H156:PRINT USR1("AB");VARPTR(A)<0
t22|PRINT VDP(0);VDP(1);VDP(7);VDP(8)AND 0
t23|VDP(7)=&H1F:PRINT VDP(7)
t24|PRINT INP(&HA8)AND 0;BASE(0);BASE(2);BASE(9);BASE(13)
t25|ON STOP GOSUB 20:STOP ON:PRINT"Q":STOP OFF
t26|KEY 1,"PRINT"+CHR$(13):KEY 10,"":PRINT"K"
t27|PLAY"T120O4L8CDEFG","O5C","V10E":PRINT"P"
t28|PLAY"ZZ"
t29|PLAY"O9"
t30|PLAY"L65"
t31|PLAY"XA$;":PRINT"Q"
t32|A=5:PLAY"V=A;":PRINT"V"
t33|PLAY"S10M500C":PLAY"N36R4.":PRINT"M"
t34|PLAY"T31"
t35|PLAY"C","D","E","F"
t36|DRAW"R5"
t37|SCREEN 2:DRAW"Q5"
t38|SCREEN 2:PAINT(300,5)
t39|SCREEN 2:PRINT"NOTHING":SCREEN 0:PRINT"AFTER"
t41|CIRCLE(5,5),5
t43|SCREEN 2:CIRCLE(50,50),10,20
t44|SCREEN 2:LINE(1,1)-(5,5),16
t45|SCREEN 2:LINE(1,1)-(5,5),5,C
t46|PUT SPRITE 32,(1,1)
t48|SCREEN 0:PUT SPRITE 1,(1,1)
t49|SCREEN 0:SPRITE$(1)="A"
t53|SCREEN 5
t54|BEEP:PRINT CSRLIN
t55|SCREEN 2:PSET(40000,1)
t56|SCREEN 2:PSET(1.5,2.5):SCREEN0:PRINT"R"
t58|SCREEN 2:A=POINT(-5,5):SCREEN 0:PRINT A'''
# What SCREEN 1 shows, read from its name table.
TEXT1 = ['PRINT"HI":PRINT BASE(5);BASE(7)', 'PRINT 1,2,3', 'WIDTH 32:PRINT STRING$(40,"X");1,2',
         'LOCATE 28,1:PRINT"ABCDEFG"', 'LOCATE 40,1:PRINT"A"', 'WIDTH 10:PRINT"ABCDEFGHIJKLM",1',
         'LOCATE 3,3:PRINT TAB(6)"T"SPC(9)"S"TAB(2)"U"']
ERRORS1 = ['PUT SPRITE 32,(1,1)', 'SPRITE$(256)="A"', 'SPRITE$(64)="A"',
           'SCREEN 2:LINE(1,1)-(5,5),16', 'SCREEN 3:PAINT(5,5),16', 'SCREEN 2:PSET(1,1),-1']

SUMS = {2: ("0TO2047", "8192TO10239"), 3: ("0TO1535",), 1: ("6912TO6943",)}
ROWS = {}
for screen, text in ((2, SCREEN2), (3, SCREEN3), (1, SPRITES)):
    for row in text.split("\n"):
        name, line = row.split("|", 1)
        sums = [f"{900 + i} S=0:FOR I={r}:S=S+VPEEK(I)*(1+I MOD 7):NEXT:S{i}=S" for i, r in enumerate(SUMS[screen])]
        ROWS[f"d{screen}_{name}"] = [f"10 SCREEN {screen}:{line}", *sums, '910 SCREEN 0:PRINT"S";S0;S1;ERR:END']
for i, line in enumerate(TEXT1):
    ROWS[f"text{i}"] = ["5 CLEAR 1000", "10 SCREEN 1:" + line,
                        '20 C$="":FOR Y=0TO5:FOR X=0TO31:C$=C$+CHR$(VPEEK(6144+Y*32+X)):NEXT:NEXT', "30 SCREEN 0:PRINT C$"]
for i, line in enumerate(ERRORS1):
    ROWS[f"err{i}"] = ["5 ON ERROR GOTO 50", "10 SCREEN 1,2:" + line, '20 SCREEN 0:PRINT"NO":END',
                       '50 E=ERR:SCREEN 0:PRINT"ERR";E:END']
for row in STATEMENTS.split("\n"):
    name, line = row.split("|", 1)
    ROWS[name] = ["10 " + line, "20 END"]


def one(job):
    machine, name = job
    lines = ["SCREEN0:COLOR15,4,4", "NEW", *ROWS[name], "CLS", "RUN"]
    lines += [f"@WAIT{90 if name[:2] == 'd2' else 45}"] if name[0] == "d" else ["@WAIT6", 'PRINT"/";ERR;ERL']
    text = omsx_repl.run_cases(machine, [("direct", lines)], batch=False)[0] or "NONE"
    return " ".join(text.split("color")[0].replace("Ok", "").replace("ZB", "").split())[-240:]


names = sys.argv[1:] or list(ROWS)
jobs = [(m, n) for n in names for m in M]
with ThreadPoolExecutor(9) as pool:
    got = dict(zip(jobs, pool.map(one, jobs)))
bad = 0
for n in names:
    ref, ours = (got[m, n] for m in M)
    if n[0] == "d" and not ref.startswith("S "):
        sys.exit(f"{n}: no sum from the reference: {ref!r}")
    bad += ref != ours
    print(f"{n:9s} {'same' if ref == ours else 'DIFF'} {' / '.join(ROWS[n][:2 if n[0] != 'd' else 1])[:90]:90s} [{ref}]"
          + ("" if ref == ours else f"\n{'':105s}[{ours}]"))
print(f"drawings: {len(names)} rows, {bad} differ")
sys.exit(1 if bad else 0)
