#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What PSET, PRESET, LINE, PAINT, POINT, CIRCLE and DRAW do on MSX2 and up in SCREEN 4 to 8: the error, or the bytes of VRAM they
change, the last point and the function's value.

CLEAN-ROOM: black box, the way probes/basic/vdpstmt2_probe.py does it (that file has the code; this one has the lines). What is
in front of the bar is not part of what is measured. A statement can return while the VDP is still drawing, so a wait stands
behind it. Above eight changed bytes, a sum over all of them stands for the rest.

usage: drawstmt2_probe.py [--only TEXT] [MACHINE ...]
       drawstmt2_probe.py --check MACHINE     that machine against the reference answers in drawstmt2_probe.out; exit 1 on a difference
"""
import re
import vdpstmt2_probe as V

T = []
MARKS = "POKE&HF3F2,9:POKE&HFB02,15"                 # what no line sets ATRBYT and LOGOPR to: shows when a statement sets them
def add(modes, lines, pre=MARKS): T.extend(f"SCREEN {m}:{pre}|{l}" for m in modes for l in lines)

OPS = ("PSET", "PRESET", "XOR", "OR", "AND", "TPSET", "TPRESET", "TXOR", "TOR", "TAND")
add((5,), ["PSET(10,20)" + x for x in ("", ",5", ",0", ",15", ",16", ",255", ",256", ",-1", ',"A"', ",", ",,", ",,XOR", ",5,", ",5,XOR,1", ",5X", ",5,XORX", "X", ",5,3")] + ["PSET" + x for x in ("STEP(5,5)", "@(5,5)", "-(5,5)", "(5", "(5,5", "", "(300,20)", "(-1,20)", "(20,-1)", "(10,211)", "(10,212)", "(10,255)", "(10,256)", "(255,0)", "(256,0)", "(40000,0)", "(1.6,2.5)")]
    + ["PRESET" + x for x in ("(10,20)", "(10,20),5", "(10,20),,XOR", "(300,20)", "STEP(5,5),9")])
add((5,), [f"PSET(3,0),5,{o}" for o in OPS] + [f"PSET(3,0),0,{o}" for o in ("PSET", "TPSET", "TXOR", "XOR")], "PSET(3,0),6")
add((6,), ["PSET(10,20)", "PSET(10,20),2", "PSET(10,20),3", "PSET(10,20),4", "PSET(10,20),15", "PSET(10,20),31", "PSET(10,20),32", "PSET(511,20),3", "PSET(512,20),3", "PRESET(10,20)", "PSET(11,20),1,XOR"], "COLOR 2,1")
add((7,), ["PSET(10,20)", "PSET(10,20),15", "PSET(10,20),16", "PSET(511,20),3", "PSET(512,20),3", "PRESET(10,20)", "PSET(10,20),1,XOR"])
add((8,), ["PSET(10,20)", "PSET(10,20),15", "PSET(10,20),16", "PSET(10,20),255", "PSET(10,20),256", "PSET(255,20),3", "PSET(256,20),3", "PRESET(10,20)", "PSET(10,20),1,XOR"], "COLOR 200,100")
add((5, 7), ["PSET(10,20),5", "LINE(1,2)-(9,2),5", "PAINT(5,5),5,5", "LINE(1,2)-(9,5),5,BF"], "SET PAGE 0,1")
L = "LINE(1,2)-(30,40)"
add((5,), [L + x for x in ("", ",5", ",0", ",16", ",256", ",5,B", ",5,BF", ",,B", ",,BF", ",5,", ",", ",,", ",,,", ",5,,XOR", ",,,XOR", ",5,B,", ",5,B,XOR", ",5,BF,XOR", ",5,BF,TPSET", ",0,BF,TPSET", ",5,XOR", ",5,F", ",5,BX", ",5,BFX", ",5,B F", ",5,BF,XOR,1", "X", ',"A"', ",5,BF,5")])
add((5,), ["LINE" + x for x in ("-(30,40)", "-STEP(5,5)", "STEP(5,5)-STEP(5,5),3", "@(1,2)-(5,5)", "(1,2)-@(5,5)", "(1,2)", "(1,2)-", "", "-", "(30,40)-(1,2)", "(30,2)-(1,40),5", "(30,2)-(1,40),5,B", "(30,40)-(1,2),5,BF", "(5,5)-(5,5)", "(5,5)-(5,5),5,B", "(5,5)-(5,5),5,BF", "(5,5)-(5,9),5,B", "(5,5)-(9,5),5,B", "(5,5)-(6,6),5,B",
                                      "(5,5)-(200,5)", "(5,5)-(5,200)", "(200,5)-(5,5)", "(5,200)-(5,5)", "(0,0)-(255,211)", "(0,211)-(255,0),3", "(0,0)-(255,211),3,BF", "(1,0)-(254,210),3,BF", "(0,0)-(100,3)", "(0,0)-(3,100)", "(100,3)-(0,0)", "(3,100)-(0,0)", "(0,3)-(100,0)", "(10,10)-(17,13)", "(10,10)-(13,17)", "(17,13)-(10,10)",
                                      "(-50,-50)-(300,300)", "(-50,10)-(300,20)", "(10,-50)-(20,300)", "(-10,-10)-(5,5),3,B", "(-10,-10)-(5,5),3,BF", "(250,200)-(300,300),3,B", "(250,200)-(300,300),3,BF", "(300,10)-(300,20)", "(300,300)-(400,400),3,BF", "(0,100)-(400,100)", "(-32768,0)-(32767,5)")])
add((5,), [f"LINE(1,2)-(6,3),5,{b},{o}" for b in ("", "B", "BF") for o in OPS], "LINE(0,2)-(9,2),6")
add((6, 7, 8), ["LINE(1,2)-(30,40),2", "LINE(1,2)-(30,40),1,B", "LINE(1,2)-(30,40),1,BF", "LINE(1,2)-(30,40),1,BF,XOR", "LINE(1,2)-(600,40),1", "LINE(3,3)-(300,3),1,BF", "LINE(2,3)-(9,9),1,BF", "LINE(1,2)-(30,40),40", "LINE-(30,40),1,,XOR"], "COLOR 3,0:CLS")
add((5,), ["PAINT(30,30)" + x for x in ("", ",7", ",5", ",7,5", ",,5", ",", ",7,", ",16", ",7,16", ",7,255", ",7,256", ",0,5", ',"A"', ',7,"A"', ",7,5,1", ",7,5X", ",7,9", ",5,5")] + ["PAINT" + x for x in ("(20,20),7,5", "(10,10),7,5", "(300,30),7,5", "(30,212),7,5", "(-1,30),7,5", "@(30,30),7,5", "STEP(5,5),7,5", "-", "", "(30", "(61,61),7,5", "(0,211),7,5")], "LINE(20,20)-(60,60),5,B")
add((5,), ["PAINT(30,30),7,5", "PAINT(41,41),7,5", "PAINT(0,0),7,5", "PAINT(30,59),7,5", "PAINT(35,30),5,5"], "LINE(20,20)-(60,60),5,B:LINE(40,20)-(40,55),5:LINE(30,35)-(55,40),5,BF")
add((5,), ["PAINT(30,30),7,5", "PAINT(30,30),6,5", "PAINT(24,24),7,5"], "LINE(20,20)-(60,60),5,B:LINE(25,25)-(50,50),7,BF:LINE(30,30)-(40,40),6,B")
add((6, 7, 8), ["PAINT(30,30),2,1", "PAINT(30,30),1", "PAINT(5,5),3,1", "PAINT(30,30),40,1", "PAINT(5,5),2,3"], "COLOR 3,0:CLS:LINE(20,20)-(60,60),1,B")
add((5, 6, 7, 8), ["A=POINT(3,0)", "A=POINT(4,0)", "A=POINT(300,0)", "A=POINT(600,0)", "A=POINT(-1,0)", "A=POINT(0,211)", "A=POINT(0,212)", "A=POINT(3,300)"], "PSET(3,0),3:PSET(4,0),2")
add((5,), ["A=POINT(STEP(1,1))", "A=POINTSTEP(0,0)", "A=POINT(3)", 'A=POINT("A",1)'], "PSET(3,0),3")
add((4,), ["PSET(10,20),5", "PRESET(10,20)", "PSET(10,192),5", "PSET(10,20),16", "PSET(10,20),5,XOR", "LINE(1,2)-(30,40),5", "LINE(1,2)-(30,40),5,B", "LINE(1,2)-(30,40),5,BF", "LINE(1,2)-(30,40),5,BF,XOR", "A=POINT(5,5)", "A=POINT(5,200)", "CIRCLE(50,50),20,5"])
add((4,), ["PAINT(30,30),5,5"], "LINE(20,20)-(60,60),5,B")
add((4,), ['DRAW"C5R10D10"', 'DRAW"C5BM300,300"', 'DRAW"C5BM250,185R50D50"', 'DRAW"C16R5"'], 'DRAW"A0S4BM50,50"')
add((4,), ["CIRCLE(50,50),20,5,-1,-3", "CIRCLE(50,50),20,16", "CIRCLE(50,50)", "CIRCLE(50,50),20,5,-1", "CIRCLE(50,50),20,5,,-3", "CIRCLE(50,50),20,5,-5,-4"])
add((4, 5, 7), ["CIRCLE(50,50),20"], "POKE&HF40E,0:POKE&HF40D,64"); add((4, 5, 7), ["CIRCLE(50,50),20"], "POKE&HF40E,2:POKE&HF40D,0:POKE&HF40C,0:POKE&HF40B,128")
add((5, 7, 8), ["CIRCLE(50,50),20,5,-5,-4", "CIRCLE(50,50),20,5,-1", "CIRCLE(50,50),20,5,-1,-3,.3"], "PSET(1,1),1,XOR")
B = "LINE(20,20)-(60,60),5,B:"
add((5,), ["PAINT(30,30),7,5", "PAINT(30,41),7,5", "PAINT(30,59),7,5"], B + "LINE(21,40)-(59,42),7,BF")                 # a band that has the colour already
add((5,), ["PAINT(30,30),7,5"], B + "LINE(21,40)-(58,40),7")
add((5,), ["PAINT(30,30)X", "PAINT(30,30),7X", "PAINT(30,30),7,,5", "PAINT(30,30),7,5"], B + MARKS)
add((5, 7), ["CIRCLE(50,50),20,5", 'DRAW"BM50,50R9"', "PSET(50,50)", "LINE(1,2)-(5,2),5"], "PSET(1,1),1,XOR")           # which operation the next one uses
add((2,), ["PSET(10,20),5,XOR", "PSET(10,20),5,", "LINE(1,2)-(30,40),5,B,XOR", "LINE(1,2)-(30,40),5,,XOR"])
add((8,), ["CIRCLE(100,100),20,5,-2", "CIRCLE(100,100),20,5,-2,-2", "CIRCLE(100,100),20,5,-1.5,-1.6", "CIRCLE(100,100),20,5,-.8,-.8"], "COLOR 3,7:CLS:PSET(1,1),1,XOR")   # a line instead of the arc's last dot
CIRCLES = ["CIRCLE(50,50),20", "CIRCLE(50,50),20,5", "CIRCLE(50,50),20,16", "CIRCLE(50,50),20,5,0,3", "CIRCLE(50,50),20,5,-1,-3", "CIRCLE(50,50),20,5,,,2", "CIRCLE(50,50),20,5,,,.5", "CIRCLE(250,200),60,5", "CIRCLE STEP(5,5),3", "CIRCLE(50,50),0", "CIRCLE(50,50),400"]
DRAWS = ['DRAW"R10D10"', 'DRAW"BM50,50C5U10R10D10L10"', 'DRAW"BM50,50S8A1C3E5F5G5H5"', 'DRAW"BM300,300"', 'DRAW"C16R5"', 'DRAW"BM250,200R50D50"']
add((5, 6, 7, 8), CIRCLES, "COLOR 3,0:CLS"); add((5, 6, 7, 8), DRAWS, 'COLOR 3,0:CLS:DRAW"A0S4BM100,100"')
V.NAME = "drawstmt2_probe"; V.SHOW = 8; V.SUM = True; V.PRE = "SCREEN 0:"; V.POST = ":FOR I=0TO 300:NEXT"; V.TESTS = T; V.LEFT = {}; V.WIPE = True; V.GAP = 9
V.SETUP = re.compile(r"(?:([^|]*)\|)?(.*)"); V.FILL = ()
V.CELLS = [*V.CELLS, ("GRP", 0xFCB3, 8), ("LOGOP", 0xFB02, 1), ("ASP", 0xF40B, 4)]

if __name__ == "__main__":
    assert len(set(T)) == len(T), [t for t in T if T.count(t) > 1]
    V.main()
