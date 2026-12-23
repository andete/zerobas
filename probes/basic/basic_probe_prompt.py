#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Everyday work at the prompt, the VG-8020 against zerobas; the whole screen counts.
LIST, RENUM, DELETE, AUTO and typed lines with a program in memory; numbers and strings, typed; an error in a typed
line that never runs. A row: line|line|...

    ZEROBAS_RIG=off python3 probes/basic/basic_probe_prompt.py [NAME...]

Exit 0: every row the same; 1: a difference.

CLEAN-ROOM: black box, typed programs and the screen."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "lib"), HERE]
import probe_tmp        # noqa: E402,F401
import omsx_repl        # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402

M = ("Philips_VG_8020", "zerobas_MSX1_EU")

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


def one(job):
    machine, name = job
    text = omsx_repl.run_cases(machine, [("direct", ["SCREEN0", "NEW", "CLS", *TYPED[name], "@WAIT4"])], batch=False)[0]
    return " ".join((text or "NONE").split("color")[0].replace("ZB", "Ok").replace("Ok", "|").split())[-420:]


names = sys.argv[1:] or list(TYPED)
jobs = [(m, n) for n in names for m in M]
with ThreadPoolExecutor(9) as pool:
    got = dict(zip(jobs, pool.map(one, jobs)))
bad = 0
for n in names:
    ref, ours = (got[m, n] for m in M)
    same = ref.replace(" ", "") == ours.replace(" ", "")
    bad += not same
    print(f"{n:13s} {'same' if same else 'DIFF'} {' / '.join(TYPED[n][-3:])[:70]:70s} [{ref}]"
          + ("" if same else f"\n{'':89s}[{ours}]"))
print(f"prompt: {len(names)} rows, {bad} differ")
sys.exit(1 if bad else 0)
