#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What COLOR SPRITE, COLOR SPRITE$, PUT SPRITE and SPRITE$ do on MSX2 and up: the error, or the bytes of VRAM they change.

CLEAN-ROOM: black box, the way evidence/vdpstmt2_probe.py does it (that file has the code; this one has the lines).

usage: sprstmt2_probe.py [--only TEXT] [MACHINE ...]
       sprstmt2_probe.py --check MACHINE     that machine against the reference answers in sprstmt2_probe.out; exit 1 on a difference
"""
import vdpstmt2_probe as V

S4, S5, S8 = "SCREEN 4:", "SCREEN 5:", "SCREEN 8:"
T = [f"{S5}COLOR SPRITE({n})={c}" for n, c in ((0, 1), (1, 15), (31, 8), (32, 1), (-1, 1), (0, 0), (0, 16), (0, 32), (0, 64), (0, 127), (0, 128), (0, 255), (0, 256), (0, -1), (1.6, 1.6), ('"A"', 1), (0, '"A"'))]
T += [f"{m}COLOR SPRITE(2)=9" for m in ("", "SCREEN 1:", "SCREEN 2:", "SCREEN 3:", S4, "SCREEN 6:", "SCREEN 7:", S8, "SCREEN 5,2:")]
T += [S5 + x for x in ("COLOR SPRITE", "COLOR SPRITE(0)", "COLOR SPRITE(0)=", "COLOR SPRITE=1", "COLOR SPRITE(=1", "COLOR SPRITE()=1", "COLOR SPRITE(0=1", "COLOR SPRITE(0)=1X", "COLOR SPRITE(0)=1,2", "COLOR SPRITE (0) = 1")]
T += [f"{S5}COLOR SPRITE$({n})={c}" for n, c in ((0, 'CHR$(1)+CHR$(2)'), (3, 'STRING$(16,5)'), (31, 'STRING$(20,7)'), (32, '"A"'), (-1, '"A"'), (0, '""'), (0, 'CHR$(255)'), (0, 'STRING$(8,64)'), (0, '1'))]
T += [f'{m}COLOR SPRITE$(2)="AB"' for m in ("", "SCREEN 1:", "SCREEN 2:", "SCREEN 3:", S4, "SCREEN 7:", S8)]
T += [S5 + x for x in ("COLOR SPRITE$", "COLOR SPRITE$(0)", "COLOR SPRITE$(0)=", 'COLOR SPRITE$="A"', 'COLOR SPRITE$(0)="A"X', "SET PAGE 1,1:COLOR SPRITE(0)=3", "COLOR SPRITE(0)=1:PUT SPRITE 0,(10,20),,0")]
P = ["0,(10,20),5,3", "31,(10,20),5,3", "32,(0,0),1,1", "-1,(0,0),1,1", "0,(10,20)", "0,(10,20),5", "0,(10,20),,3", "0,,5", "0,,,3", "0,,5,3", "0", "", "0,", "0,(10,20),", "0,(10,20),5,", "0,(10,20),5,3,1", "0,(10,20),5,3X",
     "0,(-1,20),5,3", "0,(-32,20),5,3", "0,(-33,20),5,3", "0,(-40,20),5,3", "0,(255,20),5,3", "0,(256,20),5,3", "0,(300,20),5,3", "0,(511,20),5,3", "0,(600,20),5,3", "0,(32767,20),5,3", "0,(-32768,20),5,3", "0,(40000,20),5,3",
     "0,(10,-1),5,3", "0,(10,-32),5,3", "0,(10,-33),5,3", "0,(10,-100),5,3", "0,(10,208),5,3", "0,(10,209),5,3", "0,(10,216),5,3", "0,(10,217),5,3", "0,(10,215),5,3", "0,(10,255),5,3", "0,(10,256),5,3", "0,(10,300),5,3",
     "0,(10,20),0,3", "0,(10,20),15,3", "0,(10,20),16,3", "0,(10,20),64,3", "0,(10,20),128,3", "0,(10,20),255,3", "0,(10,20),256,3", "0,(10,20),-1,3", "0,(10,20),5,0", "0,(10,20),5,255", "0,(10,20),5,256", "0,STEP(3,4),5,3", '"A",(1,1),1,1', '0,("A",1),1,1']
T += [f"{S5}PUT SPRITE {x}" for x in P]
T += [f"{m}PUT SPRITE 2,(10,20),5,3" for m in ("", "SCREEN 1:", "SCREEN 2:", "SCREEN 3:", S4, "SCREEN 6:", "SCREEN 7:", S8, "SCREEN 5,1:", "SCREEN 5,2:", "SCREEN 5,3:", "SCREEN 8,2:", "SCREEN 2,2:")]
T += [f"{m}PUT SPRITE 0,(-5,20),5,3" for m in ("SCREEN 2:", S4, S8, "SCREEN 5,2:")] + [f"{m}PUT SPRITE 0,(300,-3),5,3" for m in ("SCREEN 6:", "SCREEN 7:")]
T += [f"{m}PUT SPRITE 0,(10,{y}),5,3" for m in (S4, "SCREEN 2:", S8) for y in (208, 209, 216)]
T += [S5 + x for x in ("PSET(50,60):PUT SPRITE 1,STEP(3,4),5,3", "COLOR SPRITE(0)=79:PUT SPRITE 0,(10,20),5,3", "COLOR SPRITE$(0)=STRING$(16,64):PUT SPRITE 0,(-5,20),5,3", "COLOR SPRITE(0)=79:PUT SPRITE 0,(-5,20),,3", "PUT SPRITE 0,(-5,20),5:PUT SPRITE 0,(5,20)", "SET PAGE 1,1:PUT SPRITE 0,(10,20),5,3")]
T += [f'{m}SPRITE$({n})={c}' for m, n, c in ((S4, 0, '"AB"'), (S5, 0, '"AB"'), (S5, 255, '"ABCDEFGHI"'), (S5, 256, '"A"'), (S5, -1, '"A"'), (S5, 1, '""'), ("SCREEN 5,2:", 1, "STRING$(32,65)"), ("SCREEN 5,2:", 63, '"A"'), ("SCREEN 5,2:", 64, '"A"'), ("SCREEN 6:", 1, '"A"'), ("SCREEN 7:", 1, '"A"'), (S8, 1, '"A"'), ("", 0, '"A"'))]
T += [f'{m}SPRITE$(1)=STRING$({k},65):A=ASC(SPRITE$(1))+LEN(SPRITE$(1))' for m, k in ((S4, 8), (S5, 8), ("SCREEN 5,2:", 32), (S8, 8))] + ["A=LEN(SPRITE$(0))", f"{S5}SET PAGE 1,1:SPRITE$(1)=\"AB\""]
T += ["COLOR SPRITE", "COLOR SPRITE(99", "COLOR SPRITE$", "PUT SPRITE", "PUT SPRITE 99"] + [S5 + x for x in (
    'COLOR SPRITE(32)="A"', "COLOR SPRITE$(32)=1", "COLOR SPRITE$(32)", "A$=COLOR SPRITE$(0)", 'PUT SPRITE 32,("A",1)', 'PUT SPRITE 0,(1,2),200,"A"',
    "SET PAGE 0,1:COLOR SPRITE(0)=3", "SET PAGE 1,0:COLOR SPRITE(0)=3", "SET PAGE 0,1:PUT SPRITE 0,(10,20),5,3", "SET PAGE 1,0:PUT SPRITE 0,(10,20),5,3", 'SET PAGE 0,1:SPRITE$(1)="ABCDEFGH"', 'SET PAGE 1,0:SPRITE$(1)="ABCDEFGH"',
    "PUT SPRITE 0,(-5,20),5:PUT SPRITE 0,,6", "PUT SPRITE 0,(-5,20),5:PUT SPRITE 0,,,6", "PUT SPRITE 0,(-5,20)", "PUT SPRITE 0,@(10,20),5,3", "PSET(-9,8):PUT SPRITE 0,-(10,20),5,3", "PSET(9,8):PUT SPRITE 0,-", "PUT SPRITE 0, (10 , 20) , 5 , 3",
    "PUT SPRITE 0,(10,20):PUT SPRITE 1,STEP(1,1)", "PUT SPRITE 0(10,20),5", "PUT SPRITE 0,(10,20)5", "PUT SPRITE 0,(10,20", "PUT SPRITE 0,(10)", "PUT SPRITE 0,,", "PUT SPRITE 0,,,", "PUT SPRITE 0,,X", "PUT SPRITE 0,,5X")]
T += [S5 + x for x in ("PUT SPRITE 0,(-5,20),5:COLOR SPRITE(0)=7", 'PUT SPRITE 0,(-5,20),5:COLOR SPRITE$(0)="AB"', "COLOR SPRITE$(0)=CHR$(133)+CHR$(5):PUT SPRITE 0,,6", "COLOR SPRITE$(0)=CHR$(133)+CHR$(5):PUT SPRITE 0,(10,20)")]
T += [f"SCREEN 5,2:PUT SPRITE 0,,5,{n}" for n in (63, 64, 255)] + ["SCREEN 2:PUT SPRITE 0,@(10,20),5,3", "SCREEN 2:PSET(-9,8):PUT SPRITE 0,-(10,20),5,3", "SCREEN 2:PUT SPRITE 0,(-5,20),5:PUT SPRITE 0,,6"]
T += ["SPRITE$(256)=1", S5 + "SPRITE$(256)=1", S5 + "SPRITE$(256)", S5 + "SPRITE$(0)=1", S5 + "A=LEN(SPRITE$(256))"]
T += ["SCREEN 2:" + x for x in ("PSET(20,20):" + y for y in ("PSET @(50,50),9", "PSET -(50,50),9", "PSET -", "LINE @(50,50)-(60,50),9", "LINE (50,50)-@(60,50),9", "LINE -@(60,50),9", "LINE @-(60,50),9", "CIRCLE @(50,50),5,9",
                                 "CIRCLE -,5,9", "LINE(46,46)-(54,54),9,B:PAINT @(50,50),9", "PAINT -", "A=POINT @(20,20)", "A=POINT -", "PRESET @(20,20)", "A=POINT(20,20):PSET STEP(1,1),9"))]
T += [m + "PUT SPRITE " + x for m in (S5, S4, S8) for x in ("28,(10,20)", "28,,5", "28,,,3", "0,(10,20),5,3:PUT SPRITE 28,(10,20),5,3")]
T += [S5 + "VPOKE &H7603,7:PUT SPRITE 0,(1,2),3,4"]
# The references read an entry of planes 29-31 from work area cells that the keyboard buffer shares: what the statement
# leaves out becomes bytes 5-7 of what was typed last. Not followed: it stays as it was.
STRAY = [S5 + "PUT SPRITE " + x for x in ("29,(10,20)", "30,(10,20)", "31,(10,20)", "31,,5")]
T += STRAY; STRAY.append(S5 + "PUT SPRITE 31,(10,20),5,3")
V.NAME = "sprstmt2_probe"; V.SHOW = 40; V.LATER = "SCREEN 5:PSET"; V.PRE = "SCREEN 0,0:"; V.TESTS = T; V.LEFT = {"VRAM": STRAY, "R#14": ('SCREEN 5,2:SPRITE$(63)="A"',)}  # R#14: the VDP counts on after the last byte of a 16K

if __name__ == "__main__":
    assert len(set(T)) == len(T), [t for t in T if T.count(t) > 1]
    V.main()
