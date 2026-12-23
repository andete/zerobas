#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Listings as a text editor writes them. TABs and LFs between the words of a program: each listing is written to disk by BASIC itself (PRINT#, `~` a TAB, `^` an
LF, `'` a quote), loaded as text and run. The CF-3300 against zerobas.
The u rows: USING after other items of a PRINT list. The h rows: what follows PRINT#1. The b rows: a line of a
listing with a number and only blanks.

    ZEROBAS_RIG=off python3 probes/basic/basic_probe_tabs.py

Exit 0: every row the same; 1: a difference.

CLEAN-ROOM: black box, typed programs and the screen."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "lib"), HERE]
import probe_tmp        # noqa: E402,F401
import omsx_repl        # noqa: E402
from concurrent.futures import ThreadPoolExecutor as T
M=("National_CF-3300","zerobas_MSX1_EU_DISK")
Q='"'
def w(*lines):
    # each line: ~ = TAB, ^ = LF, ' = quote
    out=["10 OPEN"+Q+"T.BAS"+Q+"FOR OUTPUT AS#1:T$=CHR$(9):L$=CHR$(10):Q$=CHR$(34)"]
    n=20
    for l in lines:
        e=[]; cur=""
        for c in l:
            if c in "~^'":
                if cur: e.append(Q+cur+Q)
                cur=""; e.append({"~":"T$","^":"L$","'":"Q$"}[c])
            else: cur+=c
        if cur: e.append(Q+cur+Q)
        out.append(f"{n} PRINT#1,"+";".join(e)); n+=10
    out+=[f"{n} CLOSE","RUN","NEW","LOAD"+Q+"T.BAS"+Q,"@WAIT3"]
    return out
C={
"indent":w("10~PRINT 'A'","20~~PRINT 'B'")+["CLS","RUN"],
"inner":w("10 A~=~5:~PRINT~A~;~'X'","20 IF~A=5~THEN~PRINT 'Y'")+["CLS","RUN"],
"goto":w("10 GOTO~30","20 END","30 PRINT 'G'~:~PRINT~'H'")+["CLS","RUN"],
"num":w("10 PRINT 1~2;&H1~2;3~+~4")+["CLS","RUN"],
"fn":w("10 PRINT CHR$~(65);ABS~(~-3~)","20 DIM~B~(3):B~(1)=7:PRINT B(~1~)")+["CLS","RUN"],
"for":w("10 FOR~I=1~TO~3~STEP~2:PRINT~I;:NEXT~I")+["CLS","RUN"],
"data":w("10 READ~A~,B$:PRINT A;B$","20 DATA~5~,~abc")+["CLS","RUN"],
"lead":w("~10 PRINT 'L'","20 PRINT 'M'")+["CLS","RUN"],
"end":w("10 PRINT 'E'~","20 A=1~","30 PRINT A")+["CLS","RUN"],
"list":w("10~PRINT~'A'")+["CLS","LIST","PRINT FRE(0)"],
"lead2":w("~ ~10 PRINT 'L'")+["CLS","RUN"],
"gosub":w("10 GOSUB~100:ON~1~GOTO~30,~40","20 END","30 PRINT~'T':END","40 END","100~RETURN~")+["CLS","RUN"],
"name":w("10 A~B=7:PRINT AB;B1~1;A~$;'x'")+["CLS","RUN"],
"gfx":w("10 SCREEN~2:LINE~(~0,0~)~-~(9,9),~15,~BF:CIRCLE~(~50~,50~),~9~:C=POINT~(5,5):SCREEN~0:PRINT~C")+["CLS","RUN","@WAIT4"],
"def":w("10 DEFINT~A~-~C,~E:A=1.5:PRINT~A","20 DEF~FN~A~(~X~)=X~*~2:PRINT~FN~A(3)")+["CLS","RUN"],
"mix":w("10 DIM~A$(3):A$(~1~)='q':PRINT~LEFT$~(~A$(1)~,~1~)~+~'z'~;~USING~'##';~5","20 ON~ERROR~GOTO~30:ERROR~7","30 PRINT~ERR~:~RESUME~40","40 PRINT~NOT~0~AND~5,~-~3")+["CLS","RUN"],
"input":w("10 RESTORE~20:READ~A$:PRINT~A$:SWAP~A,~B:POKE~&HE000,~9:PRINT~PEEK~(&HE000)","20 DATA~'a'~")+["CLS","RUN"],
"rem":w("10 REM~x~y","20 '~z","30~","40 PRINT 1:~~","50~~PRINT 2")+["CLS","RUN","LIST"],
"lines":w("10 LIST~40-","40~END")+["CLS","RUN","DELETE 40","LIST"],
"lf2":w("10^PRINT^1^+^2")+["CLS","RUN"],
"lf":w("10 PRINT^'A'")+["CLS","RUN"],
}
U={"u1":"PRINT 'A';USING'##';5","u2":"PRINT 'A',USING'##';5;6","u3":"PRINT USING'##';5;USING'#.#';2","u4":"PRINT 'A' USING'##';5",
"u5":"PRINT 1;2;USING'##';3;4:PRINT 7","u7":"PRINT TAB(5);USING'##';5","u8":"PRINT ;USING'##';5","u9":"PRINT USING'##'","u10":"PRINT 'A';USING",
"u11":"PRINT#1,'A';USING'##';5:PRINT#1,USING'##';6:PRINT#1 USING'##';7"}
C.update({k:["SCREEN0","10 "+("OPEN'CRT:'FOR OUTPUT AS#1:" if "#1" in v else "")+v,"RUN"] for k,v in U.items()})
C.update({k:[x.replace("'",Q) for x in C[k]] for k in U})
O="OPEN'CRT:'FOR OUTPUT AS#1:"
H={"h1":["SCREEN0","10 "+O+"PRINT#1 5","RUN"],"h2":["SCREEN0","10 "+O+"PRINT#1;5","RUN"],"h3":["SCREEN0","10 "+O+"PRINT#1 'A'","RUN"],"h4":["SCREEN0","10 "+O+"PRINT#1 USING'##';5","RUN"],"h5":["SCREEN0","10 "+O+"PRINT#1;USING'##';5","RUN"],"h6":["SCREEN0","10 "+O+"PRINT#1:PRINT#1","RUN"],"h7":["SCREEN0","10 "+O+"PRINT#1,;5","RUN"],"h8":["SCREEN0","10 "+O+"PRINT#1,,5","RUN"],
"b0":w("10 PRINT 1","20 ","30 PRINT 3")+["LIST"],"b1":w("10 PRINT 1","20  ","30 PRINT 3")+["LIST"],"b2":w("10 PRINT 1","20~","30 PRINT 3")+["LIST"],"b3":w("10 PRINT 1","20 REM","20 ~","30 PRINT 3")+["LIST"],"b4":w("10 PRINT 1","20 REM","20    ","30 PRINT 3")+["LIST"]}
C.update({k:[x.replace("'",Q) for x in v] for k,v in H.items()})
# Files as editors write them: line ends, blank lines, order, long lines, numbers past 65529.
def raw(bs,after=("LOAD\"T.BAS\"","@WAIT3","CLS","LIST","RUN")):
    # write the exact bytes through a RANDOM-free route: PRINT#1,CHR$(n); in DATA rows; the file's own ^Z is what CLOSE adds
    out=["10 OPEN\"T.BAS\"FOR OUTPUT AS#1","20 READ A:IF A>=0 THEN PRINT#1,CHR$(A);:GOTO 20","30 CLOSE"]
    n=40
    bs=list(bs)+[-1]
    for i in range(0,len(bs),24):
        out.append(f"{n} DATA "+",".join(map(str,bs[i:i+24]))); n+=10
    return out+["RUN",f"@WAIT{4+len(bs)//40}","NEW",*after]
L=lambda s:s.encode("latin1")
F={
"lf":raw(L("10 PRINT 1\n20 PRINT 2\n")),
"crlf":raw(L("10 PRINT 1\r\n20 PRINT 2\r\n")),
"cr":raw(L("10 PRINT 1\r20 PRINT 2\r")),
"noeol":raw(L("10 PRINT 1\r\n20 PRINT 2")),
"noeollf":raw(L("10 PRINT 1\n20 PRINT 2")),
"blank":raw(L("10 PRINT 1\r\n\r\n20 PRINT 2\r\n")),
"blank0":raw(L("\r\n10 PRINT 1\r\n20 PRINT 2\r\n")),
"blanksp":raw(L("10 PRINT 1\r\n   \r\n20 PRINT 2\r\n")),
"order":raw(L("20 PRINT 2\r\n10 PRINT 1\r\n20 PRINT 3\r\n")),
"lower":raw(L("10 for i=1 to 2:print i;:next\r\n20 print \"Low\"\r\n")),
"nonum":raw(L("10 PRINT 1\r\nPRINT 5\r\n20 PRINT 2\r\n")),
"rem":raw(L("10 PRINT 1\r\n' comment\r\n20 PRINT 2\r\n")),
"eof":raw(L("10 PRINT 1\r\n20 PRINT 2\r\n\x1a30 PRINT 3\r\n")),
"eofmid":raw(L("10 PRINT 1\r\n20 PRINT 2\x1a")),
"bom":raw(b"\xef\xbb\xbf10 PRINT 1\r\n20 PRINT 2\r\n"),
"high":raw(L("10 PRINT \"\xe9\xff\"\r\n20 PRINT 2\r\n")),
"ctl":raw(L("10 PRINT \"A\x01B\x7f\"\r\n20 PRINT 2\r\n")),
"nul":raw(L("10 PRINT 1\x00\r\n20 PRINT 2\r\n")),
"ff":raw(L("10 PRINT 1\r\n\x0c20 PRINT 2\r\n")),
"lead":raw(L("  10 PRINT 1\r\n 20 PRINT 2\r\n")),
"tight":raw(L("10PRINT1\r\n20PRINT2\r\n")),
"dig":raw(L("10 PRINT 1\r\n20\r\n30 PRINT 3\r\n")),
"long":raw(L("10 PRINT \""+"A"*245+"\"\r\n20 PRINT 2\r\n")),
"long2":raw(L("10 REM "+"B"*260+"\r\n20 PRINT 2\r\n")),
"merge":raw(L("15 PRINT 15\n5 PRINT 5\n"),("10 PRINT 10","MERGE\"T.BAS\"","@WAIT3","CLS","LIST","RUN")),
"run":raw(L("10 PRINT 1\n20 PRINT 2\n"),("CLS","RUN\"T.BAS\"","@WAIT3")),
"lfcr":raw(L("10 PRINT 1\n\r20 PRINT 2\n\r")),
"crcrlf":raw(L("10 PRINT 1\r\r\n20 PRINT 2\r\r\n")),
"big":raw(L("65529 PRINT 1\r\n65530 PRINT 2\r\n")),
"zero":raw(L("0 PRINT 0\r\n1 PRINT 1\r\n")),
"empty":raw(L("\r\n")),
"input":raw(L("AB\nCD\r\nEF"),("10 OPEN\"T.BAS\"FOR INPUT AS#1","20 IF EOF(1)THEN END","30 LINE INPUT#1,A$:PRINT\"[\";:FOR I=1 TO LEN(A$):PRINT ASC(MID$(A$,I));:NEXT:PRINT\"]\":GOTO 20","CLS","RUN","@WAIT2")),
}
A=lambda n:"10 REM "+"A"*(n-7)
for n in (253,254,255,256,257,300): F[f"L{n}"]=raw(L(A(n)+"\r\n20 PRINT 2\r\n"),("LOAD\"T.BAS\"","@WAIT3","A=PEEK(&H8001)+256*PEEK(&H8002)-65536:PRINT \"<\";A+32767;PEEK(A+2)"))
F["L256q"]=raw(L(A(255)+":\r\n20 PRINT 2\r\n"),("LOAD\"T.BAS\"","@WAIT3","LIST20"))
F["L256n"]=raw(L(A(255)+"20 PRINT 7\r\n30 PRINT 2\r\n"),("LOAD\"T.BAS\"","@WAIT3","LIST20-"))
for t in ("6553 0 PRINT 2","6552 9 PRINT 2","6553 PRINT 2","6553:0","655 30 PRINT 2","065530 PRINT 2","0065529 PRINT 2"): F["t"+t.replace(" ","_")]=["NEW",t,"CLS","LIST"]
for t in ("6553 0 PRINT 2","6552 9 PRINT 2","655 30 PRINT 2","065530 PRINT 2","99999","65530","65530 X"): F["f"+t.replace(" ","_")]=raw(L("10 PRINT 1\r\n"+t+"\r\n20 PRINT 3\r\n"),("LOAD\"T.BAS\"","@WAIT3","CLS","LIST"))
C.update(F)
def one(a):
    m,k=a
    img=omsx_repl.private_image("disk/test720.dsk",f"tb_{m}_{k}.dsk")
    t=omsx_repl.run_cases(m,[("direct",["SCREEN0","NEW",*C[k],"@WAIT2"])],batch=False,diska=img)[0] or "NONE"
    t = " ".join(t.split("color")[0].split("RUN" if k[0]=="u" or k[0]=="h" else "NEW" if k in F else "CLOSE")[-1].split())
    if k[0] == "L" or k.startswith("long"):
        t = t.replace(" ", "")                 # the two screens wrap a long line at different columns
    return t[-110:].replace("Ok","|").replace("ZB","|")
J=[(m,k) for k in C for m in M]
with T(8) as p: R=dict(zip(J,p.map(one,J)))
bad = 0
for k in C:
    a, b = (R[m, k] for m in M)
    bad += a != b
    print(f"{k:17s} {'same' if a == b else 'DIFF'} [{a}]" + ("" if a == b else f"\n{'':23s}[{b}]"))
print(f"tabs: {len(C)} rows, {bad} differ")
raise SystemExit(bad > 0)
