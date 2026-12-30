#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of CIRCLE, PAINT and DRAW (docs/keywords/; docs/spec-method.md §3a), measured as kgfx.py measures PSET's: each case starts on an empty SCREEN 2
in COLOR 15,4,4 with the last point at (100,50), and here also with DRAW's scale and angle at 0, as at power-on. What is kept: the error, V, the two pairs of the last point,
the drawing colour, the mode, and every byte of the picture that is not as on an empty screen.

    python3 probes/basic/spec/kshp.py [WORD]     both machines, into scratch/KSH_run1.out, and where they differ

Clean room: our own BASIC and kgfx.py's own routine, which calls the published LDIRMV and LPTOUT; the printer out.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kauto  # noqa: E402
import kgfx  # noqa: E402

RUN = "KSH_run1.out"
PART = 24
OUTPUTS = kgfx.OUTPUTS
NUMBERS = ["32768", "-32769", "1.9", '"A"', "A$", "1/0", "A%"]
BOX = "LINE(0,0)-(20,20),8,B:"
D = "POKE&HFCBC,0:POKE&HFCBD,0:"

CASES = {
    "CIRCLE": [("circle", f"CIRCLE(100,100),{r}") for r in (0, 1, 2, 3, 4, 5, 7, 10, 13, 20, 37, 50, 90)]
    + [("circle", x) for x in ("CIRCLE@(50,50),10", "CIRCLE(50,50),10.9,8", "CIRCLE (50,50),6,2")]
    + [("aspect", f"CIRCLE(100,100),30,8,,,{a}") for a in (".5", "2", "1", ".3", "3", ".99", "1.01", ".1", "10", ".004", ".001", "300", "1.4", ".75")]
    + [("arc", f"CIRCLE(100,100),20,8,{a}") for a in ("0,1.57", "1,2", "2,1", "3", ",3", "0,3.14", ".1,6.2", "0,0", "1,1", "6.28319,0", "0,6.28", "5,.5", "1.5708,3.1416,.5", ".5,2.5,2")]
    + [("arc", x) for x in ("CIRCLE(100,100),5,8,1,2", "CIRCLE(100,100),1,8,1,2", "CIRCLE(100,100),47,8,.7,4.1", "CIRCLE(100,100),0,8,1,2")]
    + [("spoke", f"CIRCLE(100,100),20,8,{a}") for a in ("-.1,-1.57", "-1,2", "1,-2", "-2,-1", "-3", ",-3", "-.0001,3", "-1,-1", "-1,-3,.5", "-1,-3,2", "-6.28,-3")]
    + [("last", x) for x in ("CIRCLESTEP(5,6),10", "CIRCLE@STEP(5,6),4", "CIRCLE(30,30),8:LINE-(60,60),8", "PSET(20,20):CIRCLESTEP(10,0),5", "CIRCLE(30,30),8,8,-1,-2:LINE-(60,60),8")]
    + [("off", x) for x in ("CIRCLE(300,300),160", "CIRCLE(-5,-5),20", "CIRCLE(0,0),30", "CIRCLE(128,96),120", "CIRCLE(300,300),5", "CIRCLE(250,185),20,8,-1,-6", "CIRCLE(280,100),40,8,-3.2,-4")]
    + [("negative", x) for x in ("CIRCLE(100,100),-32768", "CIRCLE(100,100),-32758", "CIRCLE(100,100),-32738,8")]
    + [("colour", x) for x in ("CIRCLE(50,50),9,4", "COLOR3,7:CIRCLE(50,50),9", "LINE(40,40)-(60,60),8,BF:CIRCLE(50,50),9,6", "CIRCLE(50,50),9,,,,.5", "CIRCLE(50,50),9,,1", "CIRCLE(50,50),9,,,2")]
    + [("mode", x) for x in ("SCREEN3:CIRCLE(50,50),20,8", "SCREEN3:CIRCLE(50,50),20,8,-1,-3", "SCREEN3:CIRCLE(50,50),3,8", "SCREEN0:CIRCLE(5,6),7", "SCREEN1:CIRCLE(5,6),7", "SCREEN0:CIRCLE(5,6),7,99", 'SCREEN0:CIRCLE(5,6),"A"', "SCREEN0:CIRCLE(5,6),7,1/0")]
    + [("number", f"CIRCLE({x},50),5") for x in NUMBERS] + [("number", f"CIRCLE(50,{x}),5") for x in NUMBERS] + [("number", f"CIRCLE(50,50),{x}") for x in NUMBERS]
    + [("number", f"CIRCLE(50,50),5,{x}") for x in ("15", "15.9", "16", "256", "-1", "-.9", "32768", '"A"', "1/0")]
    + [("number", f"CIRCLE(50,50),5,8,{x}") for x in ("6.28324", "6.283244", "6.283245", "-6.283244", "-6.283245", "7", "1E20", '"A"', "1/0", "1E-20")]
    + [("number", f"CIRCLE(50,50),5,8,1,{x}") for x in ("6.283244", "6.283245", '"A"', "1/0")] + [("number", f"CIRCLE(50,50),5,8,,,{x}") for x in ("0", "-1", "1E-20", "1E20", '"A"', "1/0")]
    + [("form", x) for x in ("CIRCLE", "CIRCLE(9,9)", "CIRCLE(9,9),", "CIRCLE(9,9)5", "CIRCLE9,9,5", "CIRCLE(9,9),,8", "CIRCLESTEP1,1,5", "CIRCLE(9),5", "CIRCLE(9,9),5,", "CIRCLE(9,9),5,8,", "CIRCLE(9,9),5,8,1,", "CIRCLE(9,9),5,8,1,2,", "CIRCLE(9,9),5,,,,",
                             "CIRCLE(9,9),5,8,1,2,1,", "CIRCLE(9,9),5,8,1,2,1,1", "CIRCLE(9,9),5 8", "CIRCLE(9,9),5,8X", "CIRCLE(9,9),5,8,1X", "CIRCLE(9,9),5,8,1,2X", "CIRCLE(9,9),5,8,1,2,1X", "CIRCLE(9,9),5,,,,,", "CIRCLE=1")]
    + [("order", x) for x in ("CIRCLE(99999,1/0),5", "CIRCLE(9,9),99999,16", "CIRCLE(9,9),5,16,7", "CIRCLE(9,9),5,8,7,1/0", "CIRCLE(9,9),5,8,1,7,0", "CIRCLE(9,9),5,8,1,2,0", "CIRCLE(9,9),1/0")],
    "PAINT": [("fill", x) for x in ("LINE(10,10)-(40,30),,B:PAINT(20,20)", "LINE(10,10)-(40,30),8,B:PAINT(20,20),8", "LINE(7,7)-(24,12),8,B:PAINT(10,10),8", "LINE(6,7)-(25,12),8,B:PAINT(10,10),8", "CIRCLE(50,50),12,8:PAINT(50,50),8",
                                    "LINE(20,10)-(30,20):LINE-(20,30):LINE-(10,20):LINE-(20,10):PAINT(20,20)", "LINE(10,10)-(40,40),8,B:LINE(20,20)-(30,30),8,B:PAINT(12,12),8", "LINE(10,10)-(40,40),8,B:LINE(25,10)-(25,30),8:PAINT(12,12),8",
                                    "LINE(10,10)-(40,40),8,B:LINE(25,20)-(25,40),8:PAINT(12,12),8", "LINE(10,10)-(40,40),8,B:LINE(20,10)-(20,35),8:LINE(30,15)-(30,40),8:PAINT(12,12),8", "PAINT@(20,20),8:PSET(1,1)", "LINE(10,10)-(12,12),8,B:PAINT(11,11),8")]
    + [("border", x) for x in ("LINE(5,5)-(45,35),15,B:LINE(10,10)-(40,30),3,B:PAINT(20,20),15,3", "LINE(10,10)-(40,30),8,B:LINE(12,15)-(20,15),3:PAINT(20,20),8", "LINE(10,10)-(40,30),8,B:PAINT(20,20),8,255", "LINE(10,10)-(40,30),15,B:PAINT(20,20),,3",
                                "LINE(10,10)-(40,30),8,B:PAINT(20,20),8,0")]
    + [("nothing", x) for x in ("PAINT(20,20),4", "LINE(10,10)-(40,30),8,B:PAINT(10,10),8", "PSET(20,20),4:PAINT(20,20),4,8")]
    + [("last", x) for x in ("LINE(90,40)-(120,60),,B:PAINTSTEP(2,2)", "LINE(90,40)-(120,60),,B:PSET(100,50):PAINT@STEP(2,2)", "PAINT(300,300)", "PAINTSTEP(200,0)")]
    + [("off", f"PAINT({x})") for x in kgfx.OFF if x != "255,191"] + [("off", "LINE(250,180)-(255,180):LINE(250,180)-(250,191):PAINT(255,191)"), ("off", "LINE(0,10)-(9,10):LINE-(9,0):PAINT(0,0)")]
    + [("mode", x) for x in ("SCREEN3:LINE(20,20)-(60,60),15,B:PAINT(40,40),15", "SCREEN3:LINE(20,20)-(60,60),15,B:PAINT(40,40),11,15", "SCREEN3:LINE(20,20)-(60,60),15,B:PAINT(20,20),11,15", "SCREEN3:LINE(20,20)-(60,60),15,B:PSET(40,40),11:PAINT(40,40),11,15",
                             "SCREEN3:LINE(20,20)-(60,60),15,B:LINE(20,40)-(60,40),11:LINE(20,40)-(20,40),15:LINE(60,40)-(60,40),15:PAINT(30,30),11,15", "SCREEN3:LINE(20,20)-(60,60),15,B:PAINT(40,40),11,16", "SCREEN3:PAINT(300,1)", "SCREEN3:LINE(20,20)-(60,60),,B:PAINT(40,40)",
                             "SCREEN0:PAINT(1,2)", "SCREEN1:PAINT(1,2)", "SCREEN0:PAINT(1,2),99", "SCREEN0:PAINT(1,2),1/0", 'SCREEN0:PAINT("A",2)')]
    + [("number", f"{BOX}PAINT({x},10),8") for x in NUMBERS] + [("number", f"{BOX}PAINT(10,{x}),8") for x in NUMBERS]
    + [("number", f"LINE(0,0)-(20,20),{b},B:PAINT(9,9),{x}") for b, x in ((15, "15"), (15, "15.9"), (8, "16"), (8, "256"), (8, "-1"), (8, "32768"), (8, '"A"'), (8, "1/0"), (3, "A%"))]
    + [("number", f"{BOX}PAINT(9,9),8,{x}") for x in ("255.9", "256", "-1", "-.9", "32768", '"A"', "1/0")]
    + [("form", BOX + x) for x in ("PAINT", "PAINT(1)", "PAINT(1,1", "PAINT1,1", "PAINTSTEP1,1", "PAINT(1,1),", "PAINT(1,1),8,", "PAINT(1,1),,", "PAINT(1,1),8,8,", "PAINT(1,1),8,8,8", "PAINT(1,1),8,8X", "PAINT(1,1),8X", "PAINT(1,1)8", "PAINT(1,1),8,,8", "PAINT=1")]
    + [("order", BOX + x) for x in ("PAINT(1,1),16,1/0", "PAINT(300,1),16", "PAINT(300,1),8,1/0", "PAINT(300,1),8,256", "PAINT(300,1),8X", "PAINT(99999,1/0)", "PAINT(300,1),8,8X")],
    "DRAW": [("letter", f'{D}DRAW"{c}{n}"') for c in "UDLREFGH" for n in ("", "10")] + [("letter", D + x) for x in ('DRAW"U5R5D5L5"', 'DRAW"u5r5"', 'DRAW"U5;R5;"', 'DRAW"U 1 0 R 5"', 'DRAW""', 'DRAW"R0"', 'DRAW"E3F3G3H3"', 'DRAW"U+5"', 'DRAW"U-5"', 'DRAW"R5"+"D5"', "DRAWA$", 'DRAW"R300"')]
    + [("move", D + f'DRAW"{x}"') for x in ("M50,60", "M+10,5", "M-10,-5", "M+10,-5", "M10,-5", "M+0,5", "M300,60", "BM50,60R5", "BM+5,5R5", "BR5R5", "NR5D5", "NM50,60D5", "BNR5D5", "NBR5D5", "NNR5D5", "BBR5D5", "B", "BC8R5", "M 5 0 , 6 0")]
    + [("scale", D + f'DRAW"{x}"') for x in ("S4R10", "S8R10", "S1R10", "S2R5", "S0R10", "S255R3", "S8M+10,5", "S8M50,60", "S3E5", "S8BR3R3", "S8R9999", "S1R3", "S4R32767")] + [("scale", D + 'DRAW"S8":DRAW"R5"'), ("scale", D + 'DRAW"S8R2":CLS:DRAW"R5"')]
    + [("angle", D + f'DRAW"{x}"') for x in ("A0R10", "A1R10", "A2R10", "A3R10", "A1U10", "A1E5", "A1M+10,5", "A1M50,60", "A2M+10,5", "A3M-10,5", "S8A1R5U5", "A1R5A0R5", "A256R5", "A257R5")] + [("angle", D + 'DRAW"A1":DRAW"R5"')]
    + [("colour", D + x) for x in ('DRAW"C8R5"', 'DRAW"C0R5"', 'DRAW"C4R5"', 'DRAW"C257R5"', 'DRAW"C8":DRAW"R5"', 'PSET(9,9),6:DRAW"R5"', 'DRAW"C8R5C9D5"', 'COLOR3,7:DRAW"R5"', 'DRAW"C8":LINE(1,1)-(5,1)', 'DRAW"C-251R5"')]
    + [("variable", D + x) for x in ('X=5:DRAW"R=X;D=X;"', 'A%=7:DRAW"R=A%;"', 'X=5:DRAW"R=-X;"', 'X=5.9:DRAW"R=X;"', 'X=-5:DRAW"R=X;"', 'X=30:DRAW"M=X;,=X;"', 'X=5:DRAW"M+=X;,=X;"', 'A$="R5":DRAW"XA$;D5"', 'A$="R5":DRAW"XA$;XA$;"', 'A$="XB$;R5":B$="U5":DRAW"XA$;"',
                                        'A$="B":DRAW"XA$;R5D5"', 'B(1)=5:DRAW"R=B(1);"', 'A$="":DRAW"XA$;R5"', 'X=8:DRAW"C=X;R5"', 'DRAW"R=Q;D5"', 'A$="R5":DRAW"BXA$;D5"', 'A$="R5":DRAW"NXA$;D5"')]
    + [("off", D + f'DRAW"{x}"') for x in ("BM250,10R20", "BM250,10R20D5", "BM300,300R5", "BM-5,5R9", "M300,300", "BM5,5U20R5")]
    + [("mode", x) for x in (D + 'SCREEN3:DRAW"C8R20"', D + 'SCREEN3:DRAW"C8R3"', 'SCREEN0:DRAW"R5"', 'SCREEN1:DRAW"R5"', "SCREEN0:DRAW5", "SCREEN0:DRAW")]
    + [("number", D + f'DRAW"{x}"') for x in ("R32767", "R32768", "R99999", "R1.5", "C15R3", "C16", "C255", "C256R3", "S255R1", "S256", "S-1", "A3R3", "A4", "A255", "R=A$;", "R=1/0;", "R=5;", "R=(5);", "XA;", 'X=5;', "C-1", "A-1", "M99999,1")]
    + [("number", D + x) for x in ('X=32768:DRAW"R=X;"', 'X=-32769:DRAW"R=X;"', 'A$="XA$;":DRAW"XA$;"', 'DRAW"R=B(11);"')]
    + [("form", D + x) for x in ("DRAW", "DRAW5", "DRAWA%", "DRAW=1", 'DRAW"R5"X', 'DRAW"R5",', 'DRAW"R5","D5"', "DRAW1/0")]
    + [("form", D + f'DRAW"{x}"') for x in ("Q", "R5Q", ";", "R5;;D5", "R5,D5", "M", "M5", "M5,", "M,5", "M+5", "M+,5", "X", "XA$", "R=X", "R=", "R=;", "R5+", "C", "S", "A", "SR5", "5", "+R5", "B;R5", "R5 ;D5")],
}


def everything(whos):
    return kgfx.everything(whos, CASES, PART)


def live_copy(run_file, td):
    """tools/spec_live.py's hook: zerobas measured again, into a copy of the run file; the reference's side stays as committed."""
    data = kauto.read(run_file)
    for (who, word), got in everything(["zb"]).items():
        if got != data[word][who]:
            print(f"  live {os.path.basename(run_file)} {word}: zerobas CHANGED since the committed run")
        data[word][who] = got
    live = os.path.join(td, os.path.basename(run_file))
    kauto.write(live, data, __file__)
    return live


def load(run=RUN):
    return kgfx.load(run, CASES)


if __name__ == "__main__":
    raise SystemExit(kgfx.main(sys.argv[1:], RUN, CASES, PART, __file__))
