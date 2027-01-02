#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What COPY does on MSX2 and up within video memory and with arrays: the error, or the bytes of VRAM it changes.

CLEAN-ROOM: black box, the way probes/basic/vdpstmt2_probe.py does it (that file has the code; this one has the lines). What is
in front of the bar is not part of what is measured. COPY returns while the VDP is still copying, so a wait stands behind
it; in the three lines that end in an error after the copy has begun, how far it got is the machine's speed and is left out.

usage: copystmt2_probe.py [--only TEXT] [MACHINE ...]
       copystmt2_probe.py --check MACHINE     that machine against the reference answers in copystmt2_probe.out; exit 1 on a difference
"""
import re
import vdpstmt2_probe as V

fill = lambda m, row: f"DIM A%(99),B%(3),C!(40),D#(20):SCREEN {m}:FOR I=0TO 11:FOR J=0TO 7:VPOKE I*{row}+J,I*16+J+1:NEXTJ,I|"
F5, F6, F7, F8 = fill(5, 128), fill(6, 128), fill(7, 256), fill(8, 256)
C = "COPY(0,0)-(9,9)"
T = [F5 + C + "TO(20,20)" + x for x in ("", ",0", ",1", ",2", ",3", ",4", ",-1", ",", ",,", ",,XOR", ",0,", ",0,XOR,1", "X", ",0X", ",0,XORX", ":A=POINT(0,0)")]
T += [F5 + "COPY(0,0)-(5,3)TO(1,1),0," + x for x in ("PSET", "PRESET", "XOR", "OR", "AND", "TPSET", "TPRESET", "TXOR", "TOR", "TAND", "T", "NOT", "5", "TPSETX", "T PSET", "EQV")]
T += [F5 + f"COPY{x}TO(20,20)" for x in ("(9,9)-(0,0)", "(9,0)-(0,9)", "(0,9)-(9,0)", "(1,1)-(8,8)", "(1,1)-(1,1)", "(0,0)-STEP(5,5)", "@(0,0)-(5,5)", "-(5,5)", "(0,0)-@(5,5)", "(0,0)(5,5)", "(0,0)", "(0,0)-", "",
                                          "(0,0)-(5,5),0", "(0,0)-(5,5),1", "(0,0)-(5,5),4", "(0,0)-(5,5),", "(0,0)-(5,5),0,1", "(-3,0)-(5,5)", "(0,-3)-(5,5)", "(0,0)-(256,1)", "(0,0)-(300,1)", "(0,0)-(5,212)", "(0,250)-(3,260)", "(0,0)-(5,1023)", "(0,0)-(5,1024)", "(32767,0)-(5,5)")]
T += [F5 + f"COPY(0,0)-(5,5)TO{x}" for x in ("(250,20)", "(253,20)", "(255,20)", "(256,20)", "(300,20)", "(-1,20)", "(-3,20)", "(20,-2)", "(20,208)", "(20,211)", "(20,212)", "(20,253)", "(20,255)", "(20,256)", "(20,1023)", "(20,1024)", "STEP(3,3)", "@(20,20)", "-", "(2,2)", "(1,0)", "(0,1)", "(21,20)", "", "5", "(20")]
T += [F5 + "SET PAGE " + x for x in ("0,1:COPY(0,0)-(5,5)TO(20,20)", "1,0:COPY(0,0)-(5,5)TO(20,20)", "0,1:COPY(0,0)-(5,5),0TO(20,20),1")]
T += [f + "COPY(0,0)-(9,9)TO(20,20)" + x for f in (F6, F7, F8) for x in ("", ",0,XOR", ",1", ",2", ",0,TPSET")] + [f + f"COPY{x}" for f in (F6, F7, F8) for x in ("(3,1)-(6,5)TO(41,33)", "(0,0)-(5,5)TO(508,3)", "(0,0)-(300,1)TO(0,20)", "(9,9)-(0,0)TO(1,1)")]
T += [f"SCREEN {m}|" + C + "TO(20,20)" for m in (0, 1, 2, 3, 4)] + ["SCREEN 2|COPY", "SCREEN 2|COPY(0", "SCREEN 2|COPY A%TO(0,0)", "SCREEN 2|COPY(0,0)-(5,5)"]
T += [F5 + f"COPY{x}" for x in ("(0,0)-(5,5)TO A%:A=A%(0)+A%(1)*100", "(0,0)-(5,5)TO A%:A=A%(2)", "(0,0)-(5,5)TO A%:A=A%(3)", "(0,0)-(5,5)TO A%:A=A%(10)", "(0,0)-(4,4)TO A%:A=A%(2)", "(0,0)-(4,4)TO A%:A=A%(8)", "(1,0)-(4,4)TO A%:A=A%(2)", "(5,5)-(0,0)TO A%:A=A%(2)",
                                  "(5,5)-(0,0)TO A%:A=A%(0)+A%(1)*100", "(0,0)-(5,5),1TO A%:A=A%(2)", "(0,0)-(5,5)TO B%", "(0,0)-(5,5)TO B%:A=B%(2)", "(0,0)-(1,1)TO B%:A=B%(2)", "(0,0)-(3,1)TO B%:A=B%(3)", "(0,0)-(3,2)TO B%", "(0,0)-(5,5)TO C!", "(0,0)-(5,5)TO D#", "(0,0)-(5,5)TO E%", "(0,0)-(5,5)TO E$", "(0,0)-(5,5)TO E",
                                  "(0,0)-(5,5)TO A%(3)", "(0,0)-(5,5)TO A%,1", "(0,0)-(5,5)TO A%X", "(-3,0)-(5,5)TO A%:A=A%(0)", "(250,0)-(300,5)TO A%:A=A%(0)", "(0,0)-(255,211)TO A%")]
G = F5 + "COPY(0,0)-(5,3)TO A%:"
T += [G + f"COPY A%{x}" for x in ("TO(20,20)", ",0TO(20,20)", ",1TO(20,20)", ",2TO(20,20)", ",3TO(20,20)", ",4TO(20,20)", ",TO(20,20)", ",-1TO(20,20)", "TO(20,20),1", "TO(20,20),0,XOR", "TO(20,20),0,TPSET", "TO(253,20)", "TO(20,210)", "TO(-2,20)", "TO(20,254)", "TO", "", "TO A%", "TO B%", "(0)TO(20,20)", "TO STEP(1,1)", "TO(21,21)", ",1TO(1,20)", ",2TO(20,1)")]
T += [F5 + x + "COPY A%TO(20,20)" for x in ("", "A%(0)=1:", "A%(0)=4:A%(1)=1:A%(2)=&H1234:", "A%(0)=5:A%(1)=1:A%(2)=&H1234:", "A%(0)=300:A%(1)=1:", "A%(0)=10:A%(1)=99:", "A%(0)=-1:A%(1)=1:")] + [F5 + "COPY C!TO(0,0)", F5 + "COPY E%TO(0,0)", F5 + "COPY E$TO(0,0)", F5 + "COPY ETO(0,0)", F5 + "COPY(0,0)-(5,3)TO C!:COPY C!TO(20,20)"]
T += [f + "COPY(1,0)-(5,3)TO A%:" + x for f in (F6, F7, F8) for x in ("A=A%(2)", "A=A%(0)+A%(1)*100", "COPY A%TO(21,20)", "COPY A%,3TO(21,20),0,OR")]
S = lambda m: f"DIM A%(99),B%(3),C!(1):SCREEN {m}|"
T += [S(5) + f"COPY(0,0)-({x})TO B%" for x in ("3,0", "4,0", "5,0", "6,0", "7,0", "8,0", "2,1", "1,2")] + [S(6) + f"COPY(0,0)-({x},0)TO B%" for x in (7, 8, 11, 12, 15, 16)] + [S(m) + f"COPY(0,0)-({x},0)TO B%" for m, x in ((7, 6), (7, 7), (8, 2), (8, 3), (8, 4))] + [S(5) + "COPY(0,0)-(5,0)TO C!", S(5) + "COPY(0,0)-(6,0)TO C!"]
T += [S(5) + f"COPY(0,{y})-(3,{z})TO A%:A=A%(1)" for y, z in ((205, 209), (208, 212), (210, 215), (212, 215), (215, 210), (250, 254), (254, 258), (255, 256), (256, 258), (300, 303), (0, 255), (0, 256), (0, 300), (256, 0), (-5, 3), (-5, -2), (-300, 3), (3, -300))]
T += [S(5) + f"COPY(0,{y})-(3,{z})TO(40,40)" for y, z in ((205, 209), (208, 212), (210, 215), (212, 215), (215, 210), (250, 254), (255, 256), (256, 258), (256, 0), (0, 256))]
T += [S(5) + f"COPY({y},0)-({z},2)TO A%:A=A%(0)" for y, z in ((250, 254), (252, 256), (254, 300), (256, 258), (300, 303), (300, 250), (0, 300), (-5, 3), (-5, -2), (-300, 3), (3, -300))]
T += [S(5) + f"COPY(0,0)-(5,5)TO(20,{y})" for y in (209, 210, 254, 257, 300, 511, 512, -1, -256, -300)] + [S(5) + f"COPY(5,5)-(0,0)TO(20,{y})" for y in (0, 3, 211, 212, 255, 256, -1)] + [S(5) + f"COPY(0,0)-(5,5)TO({x},20)" for x in (511, 512, -256, -300)] + [S(5) + f"COPY(5,5)-(0,0)TO({x},20)" for x in (0, 3, 255, 256, 300, -1)]
T += [S(5) + f"COPY(0,0)-(5,5)TO A%:COPY A%{d}TO(20,{y})" for d, y in (("", 211), ("", 212), ("", 255), ("", 256), ("", 300), (",2", 3), (",2", 0), (",2", 256))] + [S(8) + f"COPY(0,0)-(5,5)TO(20,{y})" for y in (211, 212, 255, 256)] + [S(6) + f"COPY(0,0)-(5,5)TO({x},20)" for x in (511, 512, 600)]
T += [G + f"COPY A% {x}" for x in ("TO(20,20)", ",1 TO(20,20)", "TO (20,20),0,XOR", ", 1 TO(20,20)", " ,1TO(20,20)", "", "TO", "TO(1", "X")]
T += [F5 + f"COPY(0,0)-(5,5)TO A% {x}" for x in (":A=A%(2)", ",1", "X")]
T += [f"SCREEN 0:DIM A%(9):B$=\"x\"|COPY A%{x}" for x in ("TO(1,1)", "TO(B$,1)", "TO(1,B$)", "TO(1", "TO(1,1),B$", "TO(1,1),9", "TO(1,1),,99", "TO(1,1),,B$", "TO(1,1)5", "TO(40000,1)", ",1TO(1,1)", ",B$TO(1,1)")]
V.FILL = (*range(12), *range(205, 218)); V.NAME = "copystmt2_probe"; V.SHOW = 60; V.PRE = "SCREEN 0:"; V.POST = ":FOR I=0TO 200:NEXT"; V.TESTS = T; V.LEFT = {"VRAM": [t for t in T if t.endswith(("XOR,1", "XORX", "TPSETX"))]}; V.WIPE = True; V.SETUP = re.compile(r"(?:([^|]*)\|)?(.*)")

if __name__ == "__main__":
    assert len(set(T)) == len(T), [t for t in T if T.count(t) > 1]
    V.main()
