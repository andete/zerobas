#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Everyday BASIC, one small program a row: common idioms, common mistakes and `&H` / `&O` numbers against the
VG-8020, and work at the prompt, numbers and strings; file statements, file names and FILES patterns against the CF-3300. After each run ERR and ERL are printed.
A row: name|line|line... , numbered 10, 20, ... ; in FILES_ROWS ' is a quote, %O opens A for output, %I reopens it
for input.

    ZEROBAS_RIG=off python3 probes/basic/basic_probe_idioms.py [NAME...]

Exit 0: every row the same; 1: a difference.

CLEAN-ROOM: black box, typed programs and the screen."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "lib"), HERE]
import probe_tmp        # noqa: E402,F401
import omsx_repl        # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402

DISK = ("National_CF-3300", "zerobas_MSX1_EU_DISK")
MAIN = ("Philips_VG_8020", "zerobas_MSX1_EU")

IDIOMS = r'''if1|IF A=0 THEN PRINT"Z"ELSE PRINT"N"
if2|IF A THEN 20 ELSE PRINT"E"|PRINT"X"
if3|IF A=0 GOTO 30|PRINT"X"|PRINT"Y"
if4|IF A=0 THEN IF B=1 THEN PRINT"P" ELSE PRINT"Q" ELSE PRINT"R"
if5|IF"A"<"B"THENPRINT"LT"
if6|IF A=0THENB=5:PRINTB
if7|IF NOT A THEN PRINT"NOT"
if8|IF A=0 THEN:PRINT"C"
if9|IF A=0 THEN PRINT"T":ELSE PRINT"F"
if10|IF A=1 THEN PRINT"T":ELSE PRINT"F"
for1|FOR I=1TO3:PRINTI;:NEXTI
for2|FORI=3TO1STEP-1:PRINTI;:NEXT
for3|FOR I=1 TO 2:FOR J=1 TO 2:PRINT I;J;:NEXT J,I
for4|FOR I=.1 TO .5 STEP .1:PRINT I;:NEXT
for5|FOR I!=1 TO 2:PRINT I!;:NEXT I!
on1|A=2:ON A GOTO 20,30,40|PRINT"1":END|PRINT"2":END|PRINT"3"
on2|A=5:ON A GOTO 20,30:PRINT"N"|PRINT"1"|PRINT"2"
on3|ON 0 GOSUB 30:PRINT"Z":END|END|PRINT"S":RETURN
p1|PRINT"A""B"
p2|PRINT"A"TAB(10)"B"SPC(3)"C"
p3|?"Q":?1;2;3
p4|PRINT 1,2,3
p5|PRINT A$;"-";:PRINT"X"
p6|PRINT"NO END QUOTE
p7|PRINT 5"A"6
p8|PRINT-5;+5;-A;1E10;1.50;.5;100000;1E-3
p9|PRINT 1/3;2^10;10/4;7\2;7MOD3
p10|PRINTCHR$(65)CHR$(66)
s1|A$="HELLO":PRINT LEFT$(A$,2)+RIGHT$(A$,2)+MID$(A$,2,3)
s2|A$="HELLO":MID$(A$,2,2)="XX":PRINT A$
s3|A$="12AB":PRINT VAL(A$);STR$(5);LEN(STR$(-5));ASC("A")
s4|PRINT STRING$(3,"*");STRING$(2,65);SPACE$(2);"|"
s5|PRINT INSTR("HELLO","L");INSTR(4,"HELLO","L");INSTR("A","B")
s6|PRINT HEX$(255);OCT$(8);BIN$(5);&HFF;&B101;&O17
s7|A$="A":A$=A$+A$+A$:PRINT A$:PRINT A$="AAA"
d1|READ A,B$,C:PRINT A;B$;C|DATA 1,TWO,3
d2|READ A$:PRINT A$|DATA "A,B"
d3|READ A$,B$:PRINT"[";A$;"][";B$;"]"|DATA ,X
d4|RESTORE 30:READ A:PRINT A|DATA 1|DATA 2
d5|READ A$:PRINT A$|DATA A:PRINT"AFTER"
def1|DEFFNA(X)=X*2:PRINTFNA(4)
def2|DEF FNA$(X$)=X$+"!":PRINT FNA$("HI")
def3|DEFINT A-Z:A=1.7:PRINT A:DEFSTR S:S="K":PRINT S
dim1|DIM A(2,2),B$(3):A(1,2)=5:B$(3)="Z":PRINT A(1,2);B$(3)
dim2|A(10)=3:PRINT A(10)
let1|LET A=5:LET B$="S":PRINT A;B$
rem1|'COMMENT|PRINT"OK"'TRAIL
rem2|REM X:PRINT"NO"|PRINT 1:REM Z
t1|TIME=0:PRINT TIME<5
t2|A=RND(-TIME):PRINT A<1
k1|KEY 1,"ABC":KEY OFF:PRINT"K"
k2|A$=INKEY$:IF A$=""THEN PRINT"NONE"
vp|VPOKE 6000,77:PRINT VPEEK(6000)
pk|POKE&HE000,12:PRINTPEEK(&HE000)
sc|SCREEN 1:WIDTH 28:PRINT"W":SCREEN 0:PRINT"S"
loc|LOCATE 3,2:PRINT"L";CSRLIN;POS(0)
sw|A=1:B=2:SWAP A,B:PRINT A;B
er1|ON ERROR GOTO 20:ERROR 5|PRINT ERR;ERL:RESUME 30|PRINT"DONE"
int|PRINT INT(-1.5);FIX(-1.5);SGN(-3);ABS(-2);SQR(9);CINT(2.5)
log|PRINT 5 AND 3;5 OR 3;5 XOR 1;NOT 5;5 EQV 3;5 IMP 3
cmp|PRINT 1=1;1<>1;1><2;1=<2;2=>1;"A"="A"
prec|PRINT 2+3*4^2;-2^2;(1+2)*3;10-5-2;2^3^2
goto1|GO TO 30|PRINT"A"|PRINT"B"
num|A=1E3:B=1D3:C=&H10:D%=5:E!=1.5:F#=2.5:PRINT A;B;C;D%;E!;F#
long|ABCD=5:ABXX=6:PRINT ABCD
kw|SCORE=5:TOTAL=6:PRINT SCORE;TOTAL
kw2|XPOS=1:PRINT XPOS
lp|FOR I=0 TO 1:READ X$:PRINT X$;:NEXT:PRINT|DATA "Q" , "R"
col|::PRINT"X"::
usr|DEFUSR=&H41:DEFUSR1=&H44:PRINT"U"
base|PRINT BASE(0);BASE(2);BASE(5)
fre|PRINT FRE(0)>1000;FRE("")
stk|STICK=1
stk2|PRINT STICK(0);STRIG(0);PDL(1)
varp|A=1:PRINT VARPTR(A)<0
snd|SOUND 7,56:PLAY"T120O4L8CDE":PRINT"M"
dr|SCREEN2:DRAW"BM10,10R5D5":PSET(1,1),15:C=POINT(1,1):SCREEN0:PRINT C
ln|SCREEN2:LINE(0,0)-STEP(5,5),8,B:LINE-(9,9):C=POINT(9,9):SCREEN0:PRINT C
spr|SCREEN2,2:SPRITE$(0)=STRING$(32,255):PUTSPRITE0,(10,10),15,0:SCREEN0:PRINT"SP"
cls|PRINT"GONE":CLS:PRINT"LEFT"
clr|CLEAR 500:A$=STRING$(255,"A"):PRINT LEN(A$)
gs|GOSUB 30:PRINT"B":END|END|PRINT"S";:RETURN 20
gs2|GOSUB 40|PRINT"A"|END|RETURN30
ers|DIM A(5):ERASE A:DIM A(9):PRINT"E"
lpu|PRINT USING"##.##";3.14159:PRINT USING"\\  \\";"ABCDEFG":PRINT USING"!";"XYZ":PRINT USING"&";"FULL"
lpu2|PRINT USING"+##,###.##";12345.678;-5:PRINT USING"**##";5:PRINT USING"$$##";5
low|print "low":a=5:Print A
sp|P R I N T"X"
sp2|A B=5:PRINT AB
eq|A=B=C:PRINT A
neg|A=-1:IF A THEN PRINT"T"
end1|PRINT"1":END:PRINT"2"
stop1|PRINT"1":STOP'''
MISTAKES = r'''e1|PRIN 5
e2|PRINT(5
e3|A=5+
e4|FOR I=1 TO
e5|NEXT
e6|RETURN
e7|GOTO
e8|GOTO 99
e9|A="X"
e10|A$=5
e11|PRINT 1/0
e12|A%=40000
e13|PRINT ASC("")
e14|PRINT MID$("A",0)
e15|PRINT CHR$(256)
e16|DIM A(3):DIM A(3)
e17|A(11)=1
e18|READ A
e19|READ A|DATA X
e20|PRINT SQR(-1)
e21|PRINT LOG(0)
e22|POKE 70000,1
e23|POKE 1,256
e24|SCREEN 9
e25|COLOR 16
e26|LOCATE 50,50
e27|SOUND 20,1
e28|PLAY"Z"
e29|DRAW"Z"
e30|PSET(1,1)
e31|SCREEN2:CIRCLE(1,1)
e32|A$=STRING$(255,65)+"B"
e33|RESUME
e34|ERROR 77
e35|ERROR 0
e36|WIDTH 99
e37|KEY 11,"A"
e38|PRINT FNA(1)
e39|DEF FNA(X)=X:PRINT FNA("A")
e40|LINE INPUT A
e41|IF 1 PRINT 5
e42|ELSE PRINT 5
e43|PRINT USING 5
e44|A=B$
e45|PRINT"A"+5
e46|PRINT -"A"
e47|PRINT LEFT$(5,1)
e48|PRINT VAL(5)
e49|ON 300 GOTO 10
e50|ON -1 GOTO 10
e51|PRINT 5 MOD 0
e52|PRINT 5\0
e53|PRINT 40000\2
e54|PRINT 0^-1
e55|PRINT (-8)^(1/3)
e56|PRINT EXP(200)
e57|PRINT TAB(300)
e58|PRINT SPC(-1)
e59|VPOKE 20000,1
e60|WAIT 1
e61|SPRITE$(300)="A"
e62|CLEAR 50000
e63|ERASE Q
e64|DIM A(-1)
e65|DIM A(1,1):PRINT A(1)
e66|SWAP A,B$
e67|LET 5=A
e68|RENUM 5,10
e69|A$="X":A$(1)="Y":PRINT A$;A$(1)
e70|PRINT 1E99
e71|PRINT &HFFFFF
e72|PRINT &HG
e73|A=1:A=A(1)
e74|PRINT "A";;"B"
e75|PRINT,"A"
e76|PSET 1,1
e77|PRINT INSTR(0,"A","A")
e78|PRINT INSTR("","")
e79|MID$("A",1)="B"
e80|PRINT STRING$(300,65)
e81|FOR I=1 TO 2:NEXT J
e82|FOR A$=1 TO 2
e83|GOSUB
e84|OUT 300,1
e85|KEY(11)ON
e86|STRIG(9)ON
e87|INTERVAL ON
e88|ON INTERVAL=0 GOSUB 10
e89|TIME=-1:PRINT"T"
e90|MOTOR ON:MOTOR OFF:PRINT"M"'''
FILES_ROWS = r'''w1|%OPRINT#1,1;2;"X":%ILINEINPUT#1,A$:PRINT"[";A$;"]"
w2|%OPRINT#1,"A","B":%ILINEINPUT#1,A$:PRINT"[";A$;"]"
w3|%OPRINT#1,"A,B":PRINT#1,5:%IINPUT#1,A$,B$,C:PRINT A$;B$;C
w4|%OPRINT#1,CHR$(34)"A,B"CHR$(34):%IINPUT#1,A$:PRINT A$
w5|%OPRINT#1,"ABCDE":%IPRINT INPUT$(3,1);INPUT$(1,#1)
w6|%OPRINT#1,1:%IINPUT#1,A:INPUT#1,A
w7|%OPRINT#1,1:%IINPUT#1,A:PRINT EOF(1):PRINT LOF(1)
w8|%OPRINT#1,1:CLOSE:OPEN"A"FOR APPEND AS#1:PRINT#1,2:%IINPUT#1,A,B:PRINT A;B
w9|OPEN"A"AS#1 LEN=16:FIELD#1,4 AS A$,8 AS B$:LSET A$="AB":RSET B$="CD":PUT#1,2:GET#1,2:PRINT"[";A$;B$;"]";LOC(1);LOF(1)
w10|OPEN"A"AS#1:FIELD#1,2AS A$,4AS B$,8AS C$:LSET A$=MKI$(5):LSET B$=MKS$(1.5):LSET C$=MKD$(2.5):PUT#1:GET#1,1:PRINT CVI(A$);CVS(B$);CVD(C$)
w11|OPEN"NOPE"FOR INPUT AS#1
w12|OPEN"A"FOR OUTPUT AS#2
w13|MAXFILES=3:OPEN"A"FOR OUTPUT AS#3:PRINT#3,"Q":CLOSE#3:PRINT"OK3"
w14|%OPRINT#1,USING"##.#";3.14:%ILINEINPUT#1,A$:PRINT A$
w15|%OOPEN"B"FOR OUTPUT AS#1
w16|%OCLOSE:NAME"A"AS"B":KILL"B":OPEN"B"FOR INPUT AS#1
w17|KILL"NOPE"
w18|NAME"X"AS"Y"
w19|SAVE"P":FILES"P"
w20|SAVE"P",A:OPEN"P"FOR INPUT AS#1:LINEINPUT#1,A$:PRINT A$
w21|BSAVE"M",&HD000,&HD010:BLOAD"M":PRINT"B"
w22|%OFOR I=1TO300:PRINT#1,I:NEXT:%IS=0:FOR I=1TO300:INPUT#1,A:S=S+A:NEXT:PRINT S;EOF(1)
w23|OPEN"GRP:"AS#1:SCREEN2:PRESET(10,10):PRINT#1,"HI":SCREEN0:PRINT"G"
w24|PRINT DSKF(0)>100
w25|COPY"A"TO"B"
w26|OPEN"BAD NAME.TOOLONG"FOR OUTPUT AS#1:CLOSE:FILES
w27|OPEN"A.B.C"FOR OUTPUT AS#1
w28|OPEN"a.txt"FOR OUTPUT AS#1:CLOSE:FILES"A.TXT"
w30|OPEN"Z:A"FOR INPUT AS#1
w31|%OPRINT#1,-5;1E10;.5;"end":%ILINEINPUT#1,A$:PRINT A$;LEN(A$)
w32|%OPRINT#1,"L1"CHR$(13)"L2":%ILINEINPUT#1,A$:LINEINPUT#1,B$:PRINT A$;B$
w33|%OWRITE#1,5
w34|%IINPUT#1,A$
w35|%OCLOSE:%IPRINT EOF(1);LOF(1)
w36|CLOSE#5
w37|PRINT EOF(1)
w38|PRINT#1,5
w39|MERGE"NOPE"
w40|RUN"NOPE"
w41|LFILES
w42|OPEN"A"FOR OUTPUT AS 1:PRINT#1,"Z":CLOSE 1:OPEN"A"FOR INPUT AS 1:INPUT#1,A$:PRINT A$
w43|A$="A":OPEN A$+".DAT"FOR OUTPUT AS#1:CLOSE:FILES A$+".*"'''
# Work at the prompt, with PROGRAM in memory; the first line holds LIST forms, one row each.
PROGRAM = ["10 A=1", "20 GOTO 40", "30 GOSUB 100:IF A THEN 10 ELSE 20", "40 ON A GOTO 10,20,100", "50 RESTORE 30:RETURN",
           "100 PRINT ERL=40:RUN 50"]
PROMPT = r'''LIST 20|LIST 20-|LIST -20|LIST 20-40|LIST 25-45|LIST 35|LIST .|LIST 40-20|LIST ,|LIST 20,30|LIST -|LIST 20-40:PRINT"X"|LLIST 5000|LIST 70000
RENUM|LIST
RENUM 100|LIST
RENUM 100,30|LIST
RENUM 100,30,5|LIST
RENUM ,,5|LIST
RENUM 5,30|LIST
RENUM 65000,10,1000|LIST
RENUM 10,10,0|LIST
RENUM 1,99|LIST
45 GOTO 999|RENUM|LIST
DELETE 20|LIST
DELETE 20-40|LIST
DELETE -30|LIST
DELETE 40-|LIST
DELETE 25|LIST
DELETE|LIST
DELETE 20-45|LIST
DELETE .|LIST
DELETE 40-20|LIST
20|LIST
20 PRINT "NEW":'C|LIST
RUN 40
RUN 45
GOTO 50
GOSUB 50
5 REM a:b "c|6 'd|7 DATA a:PRINT|8 print"q":rem x|LIST -8
5 ?1:?"a";|6 if a=1then?2else?3|7 goto10|8 a=b:c=d mod e|LIST -8
5 FORI=1TO10STEP2:NEXTI|6 A=&Hff+&o17|7 A=1.50+1e5+.5+1d3+2#+3!+4%|LIST -8
5 A=123456789|6 A=1234567|7 A=100000|8 A=1.0E-5|9 A=.00001|LIST -9
5 A=0.5:B=00012:C=12345678901234567|6 A=1E+20|7 A=1E-20|LIST -7
5 PRINTA$:LPRINTB|6 X=XORY|7 ONSTOPGOSUB5|8 CALLFORMAT|9 _TEST(1,2)|LIST -9
5 LINEINPUTA$|6 GO TO 10|7 GOSUB  10|8 GO SUB 10|LIST -8
5 A=INKEY$|6 TIME=TIME+1|7 NAME"A"AS"B"|8 POINT(1,1)|9 SCORE=TORE|LIST -9
5 A$="tab"+"x|6 REM|7 '|8 :|9 ::A=1::|LIST -9
AUTO 200,5
LIST 100:LIST 10
PRINT FRE(0)>1000:PRINT FRE("")
A=5:PRINT A:B=A*2|PRINT B|NEW|PRINT A;B
A=7|RUN 100|PRINT A
A=7|GOTO 100|PRINT A
A=7|5 REM|PRINT A
A=7|LIST 5|PRINT A
CLEAR 100|PRINT FRE("")|CLEAR|PRINT FRE("")
TRON|RUN 50
CONT
?1;2:?3
PRINT 5 PRINT 6
PRINT "A';B
FOR I=1 TO 3:PRINT I:NEXT
FOR I=1 TO 3|NEXT|PRINT I
IF 1 THEN 10
INPUT A
DEF FNA(X)=X
READ A
A$=INPUT$(1)
KEY LIST
WIDTH 10:LIST 30
WIDTH 41'''
# Numbers and strings, typed. SQR, EXP and the like are left out: their last digit differs, by decision.
NUMBERS_TYPED = r'''PRINT 1/3;2/3;1/7;-1/3|PRINT .1+.2;1-.9;100*1.1
PRINT 1E13;1E14;1E15;123456789012345|PRINT 99999999999999;.00000000000001;1E-14
PRINT 1234567890;12345678901234567890|PRINT 0.1;.01;.001;.0001;1.23E-3
PRINT 7\2;-7\2;7 MOD -3;-7 MOD 3;7.6\2.5;7.6 MOD 2.6
PRINT INT(-1.5);FIX(-1.5);INT(1.5);CINT(1.5);CINT(2.5);CINT(-1.5)
PRINT CSNG(1/3);CDBL(1/3);CSNG(1234567.8);CINT(32767.4)
PRINT 1=1;1=2;1<2;1>=2;1<>1;"A">"B";"AB">"A"
PRINT NOT 0;NOT 5;5 AND 3;5 OR 3;5 XOR 3;5 EQV 3;5 IMP 3
PRINT 1+2*3-4/2;(1+2)*3;10-5-2;100/10/2
PRINT 32767+1;-32768;32768;-32769;40000-1
A%=5/2:B!=1/3:C#=1/3:PRINT A%;B!;C#|A%=3.5:PRINT A%
A!=123456789:PRINT A!|A!=.123456789:PRINT A!|A!=999999.9:PRINT A!
PRINT 1.5D2;1.5E2;15E-1;1E0;1D-2
PRINT VAL("1.5E2X");VAL("  12 34");VAL("&HFF");VAL("-");VAL("1E");VAL("+5")
PRINT STR$(1/3);STR$(-5);STR$(1E20);STR$(.5)
PRINT HEX$(-1);HEX$(65535);OCT$(-1);BIN$(255);HEX$(1.7)
PRINT RND(1);RND(1);RND(0);RND(-1);RND(1)
PRINT SGN(-5);SGN(0);ABS(-5.5);ABS(5)
PRINT USING"###.##";1.005;-1.5;1000;99.999|PRINT USING"#";9.9
PRINT USING"+##.#";5;-5|PRINT USING"##.#-";5;-5|PRINT USING"##,###";1234567
PRINT USING"##.##^^^^";1234.5;.00012;-5|PRINT USING"\\##";5|PRINT USING"&-&";"A";"B"
PRINT USING"!";"HELLO"|PRINT USING"\  \";"HELLO"|PRINT USING"A#B";5|PRINT USING"_##";5
PRINT USING"##";1,2;3|PRINT USING"## ##";1;2;3|PRINT USING"";5
PRINT 5;-5;"A";5;"B"|PRINT 5,-5,"A"|PRINT;5|PRINT 1;:PRINT 2
PRINT 100000;1000000;10000000;.1234567890123456
PRINT 9.9999999999999;9.99999999999999;99999.5;999999.5
A=1:FOR I=1TO20:A=A*3:NEXT:PRINT A|A=1:FOR I=1TO50:A=A/3:NEXT:PRINT A
S=0:FOR I=1TO100:S=S+I/10:NEXT:PRINT S|S!=0:FOR I=1TO100:S!=S!+.1:NEXT:PRINT S!
PRINT 1E62*10;1E-64/10;1E40*1E40
PRINT -.5;-1E-5;-123456.789;+5;--5;-+5
PRINT 5-3;5 -3;5 - 3;5--3
PRINT &HFF+1;&H7FFF+1;&H8000;&HFFFF;-&H8000
PRINT LEN("");LEN("ABC");ASC("ABC");CHR$(65);CHR$(48)+CHR$(49)
PRINT LEFT$("ABC",0);LEFT$("ABC",5);RIGHT$("ABC",2);MID$("ABC",2);MID$("ABC",5);MID$("ABC",2,1)
PRINT LEFT$("ABC",-1)|PRINT LEFT$("ABC",256)|PRINT MID$("ABC",256)|PRINT RIGHT$("ABC",0)
PRINT INSTR("ABCABC","C");INSTR(4,"ABCABC","C");INSTR("","A");INSTR("A","");INSTR(5,"ABC","A")
PRINT STRING$(3,"AB");STRING$(3,65);STRING$(0,"A");SPACE$(3);"|";STRING$(2,65.7)
A$="ABCDE":MID$(A$,2)="XYZWVU":PRINT A$|MID$(A$,5,3)="12":PRINT A$|MID$(A$,6)="1"
A$="A":B$=A$:A$="B":PRINT A$;B$|SWAP A$,B$:PRINT A$;B$
DIM A$(3):A$(1)="X":PRINT A$(1);A$(0);"-"|PRINT A$(4)
A$="5":PRINT VAL(A$)*2;A$+A$;A$*2
PRINT "A"="A";"A"<"a";""<"A";"ABC"<"ABD";"B">"ABC"
PRINT CVI("AB");CVS("ABCD");CVD("ABCDEFGH")|PRINT LEN(MKI$(5));LEN(MKS$(5));LEN(MKD$(5))
PRINT LEN(STR$(1/3));LEN(HEX$(10));VARPTR(A)=0
AB=1:ABC=2:PRINT AB;ABC|A1=5:A2=6:PRINT A1;A2|FOR1=5
A=1:A!=2:A#=3:A%=4:A$="5":PRINT A;A!;A#;A%;A$'''
NAMES = [
    "BAD NAME.TXT", "A.TOOLONG", "TOOLONGNAME.TXT", "A B", "A.T T", "A .TXT", " A.TXT", "A. TX", "A,B", "A/B",
    "A+B", "A;B", "A=B", "A[B", "A<B", "A|B", "*.TXT", "A?B", "", "A.", ".TXT", "A..B", "ABCDEFGHI", "A:B",
    "CON", "A.TXTX", "A.TXT ", "ABCDEFGH.TXT ", "A~B", "A_B", "A(B)", "A'B", "A&B", "A.B C", "A...B", "A. .B",
    "ABCDEFGH I", "ABCDEFG H", "ABCDEFGHIJ K", "ABCDEFGH .TXT", "A.TXT X", "A. ", "A .", "A.  ", "A.B .C",
    "A.B..C", "A.B C.D", "A .  B", "ABCDEFGH..T", "ABCDEFGHI.T", "ABCDEFGH I J", "A.B  ", "A..", "..A",
    "A . B", "A.TXT.C", "A.TX C",
]
PATTERNS = [
    "A *", "A B", "A..B", "* B", "A ?", "A. *", "* .T", "A*B C", "A.* C", "ABCDEFGH*", "ABCDEFG *",
    "ABCDEFGH*.C", "ABCDEFGH?", "ABCDEFG*", "A.TXT*", "A.TX *", "A.*.C", "A*..B", "*.*", "A.B*C.D",
    "ABCDEFGHI*", "ABCDEFGH *", "A*+", "A.*+", "A.TXT+", "ABCDEFGH+", "ABCDEFGHTXT*",
]
NUMBERS = [
    "&H10000", "&HFFFFF", "&H00FFFF", "&H0FFFF", "&O200000", "&O177777", "&O777777", "&O0177777",
    "&B11111111111111111", "&HFFFFG", "&H1 2 3 4", "&HFFFF F", "&O8", "&H100000000",
]
OUT = 'OPEN"A"FOR OUTPUT AS#1:'
IN = 'CLOSE:OPEN"A"FOR INPUT AS#1:'

ROWS = {}
for text in (IDIOMS, MISTAKES):
    for row in text.split("\n"):
        name, *lines = row.split("|") if not row.startswith("s4|") else ("s4", row[3:])
        ROWS[name] = (MAIN, [f"{10 * i + 10} {x}" for i, x in enumerate(lines)])
for row in FILES_ROWS.split("\n"):
    name, line = row.split("|", 1)
    ROWS[name] = (DISK, ["10 " + line.replace("%O", OUT).replace("%I", IN).replace("'", '"')])
for i, x in enumerate(NAMES):
    ROWS[f"name{i}"] = (DISK, [f'10 OPEN "{x}" FOR OUTPUT AS#1:CLOSE:FILES'])
for i, x in enumerate(PATTERNS):
    ROWS[f"pat{i}"] = (DISK, ['10 OPEN"ABCDEFGH.TXT"FOR OUTPUT AS#1:CLOSE:OPEN"A.B"FOR OUTPUT AS#1:CLOSE:FILES"' + x + '"'])
for i, x in enumerate(NUMBERS):
    ROWS[f"num{i}"] = (MAIN, ["10 PRINT " + x])
# A refused line is not stored, nor does it replace the one it names; in a listing it stops the load or not.
ROWS["numline"] = (MAIN, ["10 PRINT 1", "10 PRINT &H10000", "20 PRINT 2", "LIST"])
ROWS["numdirect"] = (MAIN, ["10 A=&H10000:PRINT 3", "PRINT &HFFFFF:PRINT 5"])
ROWS["numdata"] = (MAIN, ["10 REM &H10000", "20 DATA &H10000", '30 PRINT "&H10000"',
                          "40 READ A$:PRINT A$:RESTORE:READ B"])
ROWS["numval"] = (MAIN, ['10 PRINT VAL("&H10000")'])
ROWS["numload"] = (DISK, ['10 OPEN"T.BAS"FOR OUTPUT AS#1:PRINT#1,"10 PRINT 1":PRINT#1,"20 PRINT &H10000"',
                          '20 PRINT#1,"30 PRINT 3":CLOSE:LOAD"T.BAS",R'])

# An error in a typed line, before it runs: CONT, ON ERROR and the screen mode afterwards. The whole screen counts.
STOPPED = ["10 PRINT 1:STOP:PRINT 2", "RUN"]
TRAPPED = ["10 ON ERROR GOTO 100:END", '100 PRINT "TRAP";ERR;ERL:RESUME NEXT', "RUN"]
TYPED = {
    "typed_cont": [*STOPPED, "PRINT &H10000", "CONT"],
    "typed_contf": [*STOPPED, "PRINT 1E99", "CONT"],
    "typed_contl": [*STOPPED, "20 PRINT &H10000", "CONT"],
    "typed_trap": [*TRAPPED, "PRINT &H10000", "30 PRINT 1E99", "65530 PRINT", "PRINT ERR;ERL", "LIST"],
    "typed_end": ["10 ON ERROR GOTO 100:ERROR 5", '100 PRINT "TRAP";ERR;ERL:END', "RUN", "PRINT &H10000", "PRINT 6"],
    "typed_lno": ["10 ON ERROR GOTO 100:END", '100 PRINT "TRAP";ERR;ERL:END', "RUN", "65530 PRINT", "PRINT ERR;ERL"],
    "typed_nocont": [*TRAPPED, "CONT", "PRINT ERR;ERL"],
    "typed_nocont0": ["10 PRINT 1", "CONT", "PRINT ERR;ERL"],
    "typed_nocont1": [*TRAPPED, "5 REM", "CONT", "PRINT ERR;ERL"],
    "typed_scr2": ["SCREEN 2:PRINT &H10000", "SCREEN 1:PRINT 1E99", "PRINT 5"],
    "typed_long": ["10 A=1:PRINT 7", "20 " + "0#" * 90, "PRINT ERR;ERL", "RUN"],
    "typed_resume": ["10 ON ERROR GOTO 100:END", '100 PRINT "T":RESUME 200', '200 PRINT "R"', "RUN", "PRINT 1E99", "PRINT 3"],
    "typed_resume0": ["10 ON ERROR GOTO 100:END", '100 N=N+1:PRINT "T";N:IF N<3 THEN RESUME ELSE END', "RUN", "PRINT 1E99",
                      "PRINT 3"],
}
for i, form in enumerate(PROMPT.split("\n")[0].split("|")):
    TYPED[f"list{i}"] = [*PROGRAM, "CLS", form]
for i, row in enumerate(PROMPT.split("\n")[1:]):
    TYPED[f"prompt{i}"] = [*PROGRAM, "CLS", *row.split("|")]
for i, row in enumerate(NUMBERS_TYPED.split("\n")):
    TYPED[f"calc{i}"] = [row] if '"|"' in row else row.split("|")
for name, lines in TYPED.items():
    ROWS[name] = (MAIN, lines)


def one(job):
    machine, name = job
    kw = {}
    if ROWS[name][0] is DISK:
        kw["diska"] = omsx_repl.private_image("disk/empty720.dsk", f"id_{machine}_{name}.dsk")
    wait = 9 if name == "w22" else 4
    lines = ["SCREEN0", "NEW", *ROWS[name][1], "CLS", "RUN", f"@WAIT{wait}", 'PRINT"/";ERR;ERL']
    if name in TYPED:
        lines = ["NEW", "CLS", *ROWS[name][1]]
    text = omsx_repl.run_cases(machine, [("direct", lines)], batch=False, **kw)[0] or "NONE"
    text = text.split("color")[0].replace("ZB", "Ok")
    text = text.replace("Ok", "|" if name in TYPED else "")
    return " ".join(text.split())[-420 if name in TYPED else -170:]


names = sys.argv[1:] or list(ROWS)
jobs = [(m, n) for n in names for m in ROWS[n][0]]
with ThreadPoolExecutor(9) as pool:
    got = dict(zip(jobs, pool.map(one, jobs)))
bad = 0
for n in names:
    ref, ours = (got[m, n] for m in ROWS[n][0])
    same = ref.replace(" ", "") == ours.replace(" ", "")      # a long line wraps at another column
    bad += not same
    print(f"{n:9s} {'same' if same else 'DIFF'} {' / '.join(ROWS[n][1])[:90]:90s} [{ref}]"
          + ("" if same else f"\n{'':105s}[{ours}]"))
print(f"idioms: {len(names)} rows, {bad} differ")
sys.exit(1 if bad else 0)
