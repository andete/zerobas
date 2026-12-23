#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""TABs and LFs between the words of a program: each listing is written to disk by BASIC itself (PRINT#, `~` a TAB, `^` an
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
def one(a):
    m,k=a
    img=omsx_repl.private_image("disk/test720.dsk",f"tb_{m}_{k}.dsk")
    t=omsx_repl.run_cases(m,[("direct",["SCREEN0","NEW",*C[k],"@WAIT2"])],batch=False,diska=img)[0] or "NONE"
    return " ".join(t.split("color")[0].split("RUN" if k[0]=="u" or k[0]=="h" else "CLOSE")[-1].split())[-110:].replace("Ok","|").replace("ZB","|")
J=[(m,k) for k in C for m in M]
with T(8) as p: R=dict(zip(J,p.map(one,J)))
bad = 0
for k in C:
    a, b = (R[m, k] for m in M)
    bad += a != b
    print(f"{k:7s} {'same' if a == b else 'DIFF'} [{a}]" + ("" if a == b else f"\n{'':13s}[{b}]"))
print(f"tabs: {len(C)} rows, {bad} differ")
raise SystemExit(bad > 0)
