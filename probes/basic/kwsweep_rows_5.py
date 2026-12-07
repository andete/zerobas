# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""basic_probe_kwsweep's SWEEP rows, part 5 of 6: literal data, in sweep order. The row format and
the rules for a row are in basic_probe_kwsweep.py, above SWEEP."""
from __future__ import annotations

ROWS: list[tuple[str, str, str | None, str, str]] = [

    ('t7ongotoindexgoto2', 'on 1 goto', 'ON 1 GOTO', "stored",
     "PROVES-T6:2 SUBJECT:ON_GOTO FORM:index-goto"),
    ('t7ongotoindexgoto5', 'on -1 goto 30', 'ON -1 GOTO 30', "stored",
     "PROVES-T6:5 SUBJECT:ON_GOTO FORM:index-goto"),
    ('t7ongotoindexgoto8', 'on 1 goto 99', 'ON 1 GOTO 99', "stored",
     "PROVES-T6:8 SUBJECT:ON_GOTO FORM:index-goto"),
    ('t7ongotoindexgoto13', 'on "a" goto 30', 'ON "A" GOTO 30', "stored",
     "PROVES-T6:13 SUBJECT:ON_GOTO FORM:index-goto"),
    ('t7ongosubindexgosub2', 'on 1 gosub', 'ON 1 GOSUB', "stored",
     "PROVES-T6:2 SUBJECT:ON_GOSUB FORM:index-gosub"),
    ('t7ongosubindexgosub5', 'on -1 gosub 30', 'ON -1 GOSUB 30', "stored",
     "PROVES-T6:5 SUBJECT:ON_GOSUB FORM:index-gosub"),
    ('t7ongosubindexgosub8', 'on 1 gosub 99', 'ON 1 GOSUB 99', "stored",
     "PROVES-T6:8 SUBJECT:ON_GOSUB FORM:index-gosub"),
    ('t7ongosubindexgosub13', 'on "a" gosub 30', 'ON "A" GOSUB 30', "stored",
     "PROVES-T6:13 SUBJECT:ON_GOSUB FORM:index-gosub"),
    ('t7keyassign2', 'key 1', 'KEY 1', "stored",
     "PROVES-T6:2 SUBJECT:KEY FORM:assign"),
    ('t7keyassign5', 'key 11,"a"', 'KEY 11,"A"', "stored",
     "PROVES-T6:5 SUBJECT:KEY FORM:assign"),
    ('t7keyassign13', 'key 1,5', 'KEY 1,5', "stored",
     "PROVES-T6:13 SUBJECT:KEY FORM:assign"),
    ('t7keylist2', 'key list 1', 'KEY LIST 1', "stored",
     "PROVES-T6:2 SUBJECT:KEY FORM:list"),
    ('t7keydisplayon2', 'key on 1', 'KEY ON 1', "stored",
     "PROVES-T6:2 SUBJECT:KEY FORM:display-on"),
    ('t7keydisplayoff2', 'key off 1', 'KEY OFF 1', "stored",
     "PROVES-T6:2 SUBJECT:KEY FORM:display-off"),
    ('t7stickcursorkeys2', 'a=stick', 'A=STICK', "stored",
     "PROVES-T6:2 SUBJECT:STICK FORM:cursor-keys"),
    ('t7stickcursorkeys5', 'a=stick(3)', 'A=STICK(3)', "stored",
     "PROVES-T6:5 SUBJECT:STICK FORM:cursor-keys"),
    ('t7stickcursorkeys13', 'a=stick("a")', 'A=STICK("A")', "stored",
     "PROVES-T6:13 SUBJECT:STICK FORM:cursor-keys"),
    ('t7stickjoystickport2', 'a=stick(1,1)', 'A=STICK(1,1)', "stored",
     "PROVES-T6:2 SUBJECT:STICK FORM:joystick-port"),
    ('t7stickjoystickport5', 'a=stick(2.5)+stick(3)', 'A=STICK(2.5)+STICK(3)', "stored",
     "PROVES-T6:5 SUBJECT:STICK FORM:joystick-port"),
    ('t7strigspacebar2', 'a=strig', 'A=STRIG', "stored",
     "PROVES-T6:2 SUBJECT:STRIG FORM:space-bar"),
    ('t7strigspacebar5', 'a=strig(5)', 'A=STRIG(5)', "stored",
     "PROVES-T6:5 SUBJECT:STRIG FORM:space-bar"),
    ('t7strigspacebar13', 'a=strig("a")', 'A=STRIG("A")', "stored",
     "PROVES-T6:13 SUBJECT:STRIG FORM:space-bar"),
    ('t7strigjoysticktrigger2', 'a=strig(1,1)', 'A=STRIG(1,1)', "stored",
     "PROVES-T6:2 SUBJECT:STRIG FORM:joystick-trigger"),
    ('t7strigjoysticktrigger5', 'a=strig(4)+strig(5)', 'A=STRIG(4)+STRIG(5)', "stored",
     "PROVES-T6:5 SUBJECT:STRIG FORM:joystick-trigger"),
    ('t7pdlread2', 'a=pdl', 'A=PDL', "stored",
     "PROVES-T6:2 SUBJECT:PDL FORM:read"),
    ('t7pdlread5', 'a=pdl(13)', 'A=PDL(13)', "stored",
     "PROVES-T6:5 SUBJECT:PDL FORM:read"),
    ('t7pdlread13', 'a=pdl("a")', 'A=PDL("A")', "stored",
     "PROVES-T6:13 SUBJECT:PDL FORM:read"),
    ('t7padtouchstatus2', 'a=pad', 'A=PAD', "stored",
     "PROVES-T6:2 SUBJECT:PAD FORM:touch-status"),
    ('t7padtouchstatus5', 'a=pad(8)', 'A=PAD(8)', "stored",
     "PROVES-T6:5 SUBJECT:PAD FORM:touch-status"),
    ('t7padtouchstatus13', 'a=pad("a")', 'A=PAD("A")', "stored",
     "PROVES-T6:13 SUBJECT:PAD FORM:touch-status"),
    ('t7padcoordinate2', 'a=pad(1,1)', 'A=PAD(1,1)', "stored",
     "PROVES-T6:2 SUBJECT:PAD FORM:coordinate"),
    ('t7padcoordinate5', 'a=pad(2)+pad(9)', 'A=PAD(2)+PAD(9)', "stored",
     "PROVES-T6:5 SUBJECT:PAD FORM:coordinate"),
    ('t7padswitch2', 'a=pad(3,1)', 'A=PAD(3,1)', "stored",
     "PROVES-T6:2 SUBJECT:PAD FORM:switch"),
    ('t7padswitch5', 'a=pad(7)+pad(20)', 'A=PAD(7)+PAD(20)', "stored",
     "PROVES-T6:5 SUBJECT:PAD FORM:switch"),
    ('t7defusrdefault2', 'def usr', 'DEF USR', "stored",
     "PROVES-T6:2 SUBJECT:DEF_USR FORM:default"),
    ('t7defusrdefault6', 'def usr=70000', 'DEF USR=70000', "stored",
     "PROVES-T6:6 SUBJECT:DEF_USR FORM:default"),
    ('t7defusrdefault13', 'def usr="a"', 'DEF USR="A"', "stored",
     "PROVES-T6:13 SUBJECT:DEF_USR FORM:default"),
    ('t7defusrnumbered2', 'def usr9', 'DEF USR9', "stored",
     "PROVES-T6:2 SUBJECT:DEF_USR FORM:numbered"),
    ('t7defusrnumbered6', 'def usr9=70000', 'DEF USR9=70000', "stored",
     "PROVES-T6:6 SUBJECT:DEF_USR FORM:numbered"),
    ('t7defusrnumbered13', 'def usr9="a"', 'DEF USR9="A"', "stored",
     "PROVES-T6:13 SUBJECT:DEF_USR FORM:numbered"),
    ('t7deffnnumeric2', 'def fna(5)=1', 'DEF FNA(5)=1', "stored",
     "PROVES-T6:2 SUBJECT:DEF_FN FORM:numeric"),
    ('t7deffnstringvalued2', 'def fna$(5)=1', 'DEF FNA$(5)=1', "stored",
     "PROVES-T6:2 SUBJECT:DEF_FN FORM:string-valued"),
    ('t7fnnumeric2', 'def fna(x)=x:a=fna(1,2)', 'DEF FNA(X)=X:A=FNA(1,2)', "stored",
     "PROVES-T6:2 SUBJECT:FN FORM:numeric"),
    ('t7fnnumeric13', 'def fna(x)=x:a=fna("a")', 'DEF FNA(X)=X:A=FNA("A")', "stored",
     "PROVES-T6:13 SUBJECT:FN FORM:numeric"),
    ('t7fnnumeric18', 'a=fnb(1)', 'A=FNB(1)', "stored",
     "PROVES-T6:18 SUBJECT:FN FORM:numeric"),
    ('t7fnstringvalued13', 'def fna$(x)=str$(x):a$=fna$("a")', 'DEF FNA$(X)=STR$(X):A$=FNA$("A")', "stored",
     "PROVES-T6:13 SUBJECT:FN FORM:string-valued"),
    ('t7fnstringvalued18', 'a$=fnb$(1)', 'A$=FNB$(1)', "stored",
     "PROVES-T6:18 SUBJECT:FN FORM:string-valued"),
    ('t7stopbreak2', 'stop 1', 'STOP 1', "stored",
     "PROVES-T6:2 SUBJECT:STOP FORM:break"),
    ('t7playnotes5', 'play"h"', 'PLAY"H"', "stored",
     "PROVES-T6:5 SUBJECT:PLAY FORM:notes"),
    ('t7playnotes13', 'play 5', 'PLAY 5', "stored",
     "PROVES-T6:13 SUBJECT:PLAY FORM:notes"),
    ('t7playnotenumber5', 'play"n97"', 'PLAY"N97"', "stored",
     "PROVES-T6:5 SUBJECT:PLAY FORM:note-number"),
    ('t7playrest5', 'play"r0"', 'PLAY"R0"', "stored",
     "PROVES-T6:5 SUBJECT:PLAY FORM:rest"),
    ('t7playoctave5', 'play"o9"', 'PLAY"O9"', "stored",
     "PROVES-T6:5 SUBJECT:PLAY FORM:octave"),
    ('t7playdefaultlength5', 'play"l0"', 'PLAY"L0"', "stored",
     "PROVES-T6:5 SUBJECT:PLAY FORM:default-length"),
    ('t7playtempo5', 'play"t31"', 'PLAY"T31"', "stored",
     "PROVES-T6:5 SUBJECT:PLAY FORM:tempo"),
    ('t7playvolume5', 'play"v16"', 'PLAY"V16"', "stored",
     "PROVES-T6:5 SUBJECT:PLAY FORM:volume"),
    ('t7playenvelope5', 'play"s16"', 'PLAY"S16"', "stored",
     "PROVES-T6:5 SUBJECT:PLAY FORM:envelope"),
    ('t7playmultivoice2', 'play"c","d","e","f"', 'PLAY"C","D","E","F"', "stored",
     "PROVES-T6:2 SUBJECT:PLAY FORM:multi-voice"),
    ('t7playmultivoice13', 'play"c",5', 'PLAY"C",5', "stored",
     "PROVES-T6:13 SUBJECT:PLAY FORM:multi-voice"),
    ('t7playsubstringexec5', 'play"x"', 'PLAY"X"', "stored",
     "PROVES-T6:5 SUBJECT:PLAY FORM:substring-exec"),
    ('t7playsubstringexec13', 'play"xa;"', 'PLAY"XA;"', "stored",
     "PROVES-T6:13 SUBJECT:PLAY FORM:substring-exec"),
    ('t7setrefuse5', 'set 1', 'SET 1', "stored",
     "PROVES-T6:5 SUBJECT:SET FORM:refuse"),
    ('t7circlecentreradius2', 'screen 2:circle(99,99)', 'SCREEN 2:CIRCLE(99,99)', "stored",
     "NOECHO:Syntax PROVES-T6:2 SUBJECT:CIRCLE FORM:centre-radius"),
    ('t7circlecentreradius5', 'screen 2:circle(99,99),5,16', 'SCREEN 2:CIRCLE(99,99),5,16', "stored",
     "NOECHO:Illegal PROVES-T6:5 SUBJECT:CIRCLE FORM:centre-radius"),
    ('t7circlecentreradius13', 'screen 2:circle(99,99),"a"', 'SCREEN 2:CIRCLE(99,99),"A"', "stored",
     "NOECHO:Type PROVES-T6:13 SUBJECT:CIRCLE FORM:centre-radius"),
    ('t7circlearc5', 'screen 2:circle(99,99),5,1,7', 'SCREEN 2:CIRCLE(99,99),5,1,7', "stored",
     "NOECHO:Illegal PROVES-T6:5 SUBJECT:CIRCLE FORM:arc"),
    ('t7circlearc13', 'screen 2:circle(99,99),5,1,"a"', 'SCREEN 2:CIRCLE(99,99),5,1,"A"', "stored",
     "NOECHO:Type PROVES-T6:13 SUBJECT:CIRCLE FORM:arc"),
    ('t7circlesteprelative2', 'screen 2:circle step 1,1,5', 'SCREEN 2:CIRCLE STEP 1,1,5', "stored",
     "NOECHO:Syntax PROVES-T6:2 SUBJECT:CIRCLE FORM:step-relative"),
    ('t7circlesteprelative13', 'screen 2:circle step("a",1),5', 'SCREEN 2:CIRCLE STEP("A",1),5', "stored",
     "NOECHO:Type PROVES-T6:13 SUBJECT:CIRCLE FORM:step-relative"),
    ('t7circleaspect2', 'screen 2:circle(99,99),5,1,,,1,1', 'SCREEN 2:CIRCLE(99,99),5,1,,,1,1', "stored",
     "NOECHO:Syntax PROVES-T6:2 SUBJECT:CIRCLE FORM:aspect"),
    ('t7circleaspect5', 'screen 2:circle(99,99),5,1,,,-1', 'SCREEN 2:CIRCLE(99,99),5,1,,,-1', "stored",
     "NOECHO:Illegal PROVES-T6:5 SUBJECT:CIRCLE FORM:aspect"),
    ('t7circleaspect13', 'screen 2:circle(99,99),5,1,,,"a"', 'SCREEN 2:CIRCLE(99,99),5,1,,,"A"', "stored",
     "NOECHO:Type PROVES-T6:13 SUBJECT:CIRCLE FORM:aspect"),
    ('t7circlecolourdefault24', 'screen 2:circle(99,99),5,', 'SCREEN 2:CIRCLE(99,99),5,', "stored",
     "NOECHO:Missing PROVES-T6:24 SUBJECT:CIRCLE FORM:colour-default"),
    ('t7paintflood2', 'screen 2:paint(1)', 'SCREEN 2:PAINT(1)', "stored",
     "NOECHO:Syntax PROVES-T6:2 SUBJECT:PAINT FORM:flood"),
    ('t7paintflood5', 'paint(1,1)', 'PAINT(1,1)', "stored",
     "NOECHO:Illegal PROVES-T6:5 SUBJECT:PAINT FORM:flood"),
    ('t7paintflood13', 'screen 2:paint("a",1)', 'SCREEN 2:PAINT("A",1)', "stored",
     "NOECHO:Type PROVES-T6:13 SUBJECT:PAINT FORM:flood"),
    ('t7paintfillcolour5', 'screen 2:paint(1,1),16', 'SCREEN 2:PAINT(1,1),16', "stored",
     "NOECHO:Illegal PROVES-T6:5 SUBJECT:PAINT FORM:fill-colour"),
    ('t7paintfillcolour13', 'screen 2:paint(1,1),"a"', 'SCREEN 2:PAINT(1,1),"A"', "stored",
     "NOECHO:Type PROVES-T6:13 SUBJECT:PAINT FORM:fill-colour"),
    ('t7paintbordercolour2', 'screen 2:paint(1,1),1,1,1', 'SCREEN 2:PAINT(1,1),1,1,1', "stored",
     "NOECHO:Syntax PROVES-T6:2 SUBJECT:PAINT FORM:border-colour"),
    ('t7paintbordercolour13', 'screen 2:paint(1,1),1,"a"', 'SCREEN 2:PAINT(1,1),1,"A"', "stored",
     "NOECHO:Type PROVES-T6:13 SUBJECT:PAINT FORM:border-colour"),
    # 🎚️ D-KWT6 BATCH 8 (2026-09-27): Disk BASIC statements, on the CF-3300 --
    # each the first case per (form, code) in scratchpad/t6enum_b8.out. RUN is
    # left out (its line form's errors are untrappable to the probe).
    # 🔴 ONLY THE (form, code) PAIRS THAT AGREED PER CASE ARE ROWS HERE. Every
    # case was re-run ALONE on both machines (scratchpad/t6enum_b8_zb.out);
    # the first batch run put all 101 in and read 47 fake EXTRAs, a contiguous
    # run POISONED by the rows zerobas gets wrong (a KILL of an open file, a
    # NAME onto an existing one). The diverging pairs are D-DISKERRS; their
    # keywords stay T6- because the denominator (tools/kwerrset.py) still
    # holds them.
    ('t8openinput2', 'open "a" for input', 'OPEN "A" FOR INPUT', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:OPEN FORM:input"),
    ('t8openinput13', 'open 5 for input as #1', 'OPEN 5 FOR INPUT AS #1', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:OPEN FORM:input"),
    ('t8openinput52', 'open "a" for input as #16', 'OPEN "A" FOR INPUT AS #16', "stored",
     "NEEDS-DISK: PROVES-T6:52 SUBJECT:OPEN FORM:input"),
    ('t8openinput56', 'open "a*.txt" for input as #1', 'OPEN "A*.TXT" FOR INPUT AS #1', "stored",
     "NEEDS-DISK: PROVES-T6:56 SUBJECT:OPEN FORM:input"),     # D-OPENWILD (2026-10-07)
    ('t8openinput53', 'open "nosuch.txt" for input as #1', 'OPEN "NOSUCH.TXT" FOR INPUT AS #1', "stored",
     "NEEDS-DISK: PROVES-T6:53 SUBJECT:OPEN FORM:input"),
    ('t8openoutput13', 'open "x.txt" for output as #"a"', 'OPEN "X.TXT" FOR OUTPUT AS #"A"', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:OPEN FORM:output"),
    ('t8openoutput56', 'open "" for output as #1', 'OPEN "" FOR OUTPUT AS #1', "stored",
     "NEEDS-DISK: PROVES-T6:56 SUBJECT:OPEN FORM:output"),
    ('t8openappend2', 'open "x.txt" for append as 1,2', 'OPEN "X.TXT" FOR APPEND AS 1,2', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:OPEN FORM:append"),
    ('t8openappend53', 'open "nosuch.txt" for append as #1', 'OPEN "NOSUCH.TXT" FOR APPEND AS #1', "stored",
     "NEEDS-DISK: PROVES-T6:53 SUBJECT:OPEN FORM:append"),
    ('t8openrandom5', 'open "r.dat" as #1 len=0', 'OPEN "R.DAT" AS #1 LEN=0', "stored",
     "NEEDS-DISK: PROVES-T6:5 SUBJECT:OPEN FORM:random"),
    # D-RECLENERR (2026-10-07): these two diverged (both read 5 here) and were
    # left out; they agree now (scratchpad/t6enum_b8_zb_1006.out re-measured).
    ('t8openrandom13', 'open "r.dat" as #1 len="a"', 'OPEN "R.DAT" AS #1 LEN="A"', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:OPEN FORM:random"),
    ('t8openrandom2', 'open "r.dat" as #1 len', 'OPEN "R.DAT" AS #1 LEN', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:OPEN FORM:random"),
    ('t8closeall13', 'close "a"', 'CLOSE "A"', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:CLOSE FORM:all"),
    ('t8closeall24', 'close 1,', 'CLOSE 1,', "stored",
     "NEEDS-DISK: PROVES-T6:24 SUBJECT:CLOSE FORM:all"),
    ('t8closechannel5', 'close #-1', 'CLOSE #-1', "stored",
     "NEEDS-DISK: PROVES-T6:5 SUBJECT:CLOSE FORM:channel"),
    ('t8closechannel13', 'close #"a"', 'CLOSE #"A"', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:CLOSE FORM:channel"),
    ('t8closechannel52', 'close #16', 'CLOSE #16', "stored",
     "NEEDS-DISK: PROVES-T6:52 SUBJECT:CLOSE FORM:channel"),
    ('t8killdeletefile13', 'kill 5', 'KILL 5', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:KILL FORM:delete-file"),
    ('t8killdeletefile24', 'kill', 'KILL', "stored",
     "NEEDS-DISK: PROVES-T6:24 SUBJECT:KILL FORM:delete-file"),
    ('t8killdeletefile53', 'kill "nosuch.txt"', 'KILL "NOSUCH.TXT"', "stored",
     "NEEDS-DISK: PROVES-T6:53 SUBJECT:KILL FORM:delete-file"),
    ('t8namerename13', 'name 5 as "b"', 'NAME 5 AS "B"', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:NAME FORM:rename"),
    ('t8namerename53', 'name "nosuch.txt" as "b.txt"', 'NAME "NOSUCH.TXT" AS "B.TXT"', "stored",
     "NEEDS-DISK: PROVES-T6:53 SUBJECT:NAME FORM:rename"),
    ('t8filesbare2', 'files,', 'FILES,', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:FILES FORM:bare"),
    ('t8filesbare13', 'files 5', 'FILES 5', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:FILES FORM:bare"),
    ('t8filespattern53', 'files "nosuch.*"', 'FILES "NOSUCH.*"', "stored",
     "NEEDS-DISK: PROVES-T6:53 SUBJECT:FILES FORM:pattern"),
    ('t8fieldbindbuffer2', 'open "r3.dat" as #1:field #1,4', 'OPEN "R3.DAT" AS #1:FIELD #1,4', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:FIELD FORM:bind-buffer"),
    ('t8fieldbindbuffer13', 'open "r2.dat" as #1:field #1,4 as a', 'OPEN "R2.DAT" AS #1:FIELD #1,4 AS A', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:FIELD FORM:bind-buffer"),
    ('t8fieldbindbuffer50', 'open "r1.dat" as #1 len=8:field #1,9 as a$', 'OPEN "R1.DAT" AS #1 LEN=8:FIELD #1,9 AS A$', "stored",
     "NEEDS-DISK: PROVES-T6:50 SUBJECT:FIELD FORM:bind-buffer"),
    ('t8fieldbindbuffer52', 'field #16,4 as a$', 'FIELD #16,4 AS A$', "stored",
     "NEEDS-DISK: PROVES-T6:52 SUBJECT:FIELD FORM:bind-buffer"),
    ('t8fieldbindbuffer59', 'field #1,4 as a$', 'FIELD #1,4 AS A$', "stored",
     "NEEDS-DISK: PROVES-T6:59 SUBJECT:FIELD FORM:bind-buffer"),
    ('t8lsetleftjustify2', 'lset a$', 'LSET A$', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:LSET FORM:left-justify"),
    ('t8lsetleftjustify13', 'lset a=1', 'LSET A=1', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:LSET FORM:left-justify"),
    ('t8rsetrightjustify2', 'rset a$', 'RSET A$', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:RSET FORM:right-justify"),
    ('t8rsetrightjustify13', 'rset a=1', 'RSET A=1', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:RSET FORM:right-justify"),
    ('t8eofatend13', 'a=eof("a")', 'A=EOF("A")', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:EOF FORM:at-end"),
    ('t8eofatend52', 'a=eof(16)', 'A=EOF(16)', "stored",
     "NEEDS-DISK: PROVES-T6:52 SUBJECT:EOF FORM:at-end"),
    ('t8eofatend59', 'a=eof(1)', 'A=EOF(1)', "stored",
     "NEEDS-DISK: PROVES-T6:59 SUBJECT:EOF FORM:at-end"),
    # D-EOFMODE (2026-09-30): EOF on a disk channel not open FOR INPUT is 61 on
    # the CF-3300 -- OUTPUT, APPEND and RANDOM alike (scratchpad/eofmode_run.out);
    # it answered 0 here. The row the batch-8 denominator named.
    ('t8eofatend61', 'open "e1.txt" for output as #1:a=eof(1)', 'OPEN "E1.TXT" FOR OUTPUT AS #1:A=EOF(1)', "stored",
     "NEEDS-DISK: PROVES-T6:61 SUBJECT:EOF FORM:at-end"),
    ('t8locposition13', 'a=loc("a")', 'A=LOC("A")', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:LOC FORM:position"),
    ('t8locposition52', 'a=loc(16)', 'A=LOC(16)', "stored",
     "NEEDS-DISK: PROVES-T6:52 SUBJECT:LOC FORM:position"),
    ('t8locposition59', 'a=loc(1)', 'A=LOC(1)', "stored",
     "NEEDS-DISK: PROVES-T6:59 SUBJECT:LOC FORM:position"),
    ('t8loflength13', 'a=lof("a")', 'A=LOF("A")', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:LOF FORM:length"),
    ('t8loflength52', 'a=lof(16)', 'A=LOF(16)', "stored",
     "NEEDS-DISK: PROVES-T6:52 SUBJECT:LOF FORM:length"),
    ('t8loflength59', 'a=lof(1)', 'A=LOF(1)', "stored",
     "NEEDS-DISK: PROVES-T6:59 SUBJECT:LOF FORM:length"),
    ('t8mergemergefile13', 'merge 5', 'MERGE 5', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:MERGE FORM:merge-file"),
    ('t8mergemergefile24', 'merge', 'MERGE', "stored",
     "NEEDS-DISK: PROVES-T6:24 SUBJECT:MERGE FORM:merge-file"),
    ('t8mergemergefile53', 'merge "nosuch.bas"', 'MERGE "NOSUCH.BAS"', "stored",
     "NEEDS-DISK: PROVES-T6:53 SUBJECT:MERGE FORM:merge-file"),
    ('t8loadplain13', 'load 5', 'LOAD 5', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:LOAD FORM:plain"),
    ('t8loadplain24', 'load', 'LOAD', "stored",
     "NEEDS-DISK: PROVES-T6:24 SUBJECT:LOAD FORM:plain"),
    ('t8loadplain53', 'load "nosuch.bas"', 'LOAD "NOSUCH.BAS"', "stored",
     "NEEDS-DISK: PROVES-T6:53 SUBJECT:LOAD FORM:plain"),
    ('t8loadrun53', 'load "nosuch.bas",r', 'LOAD "NOSUCH.BAS",R', "stored",
     "NEEDS-DISK: PROVES-T6:53 SUBJECT:LOAD FORM:run"),
    ('t8loadrun2', 'load "x.bas",q', 'LOAD "X.BAS",Q', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:LOAD FORM:run"),         # D-LOADTAIL (2026-10-07)
    ('t8savetokenised13', 'save 5', 'SAVE 5', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:SAVE FORM:tokenised"),
    ('t8savetokenised24', 'save', 'SAVE', "stored",
     "NEEDS-DISK: PROVES-T6:24 SUBJECT:SAVE FORM:tokenised"),
    ('t8bloadplain13', 'bload 5', 'BLOAD 5', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:BLOAD FORM:plain"),
    ('t8bloadplain24', 'bload', 'BLOAD', "stored",
     "NEEDS-DISK: PROVES-T6:24 SUBJECT:BLOAD FORM:plain"),
    ('t8bloadplain53', 'bload "nosuch.bin"', 'BLOAD "NOSUCH.BIN"', "stored",
     "NEEDS-DISK: PROVES-T6:53 SUBJECT:BLOAD FORM:plain"),
    ('t8bloadrun53', 'bload "nosuch.bin",r', 'BLOAD "NOSUCH.BIN",R', "stored",
     "NEEDS-DISK: PROVES-T6:53 SUBJECT:BLOAD FORM:run"),
    ('t8bloadvram53', 'bload "nosuch.bin",s', 'BLOAD "NOSUCH.BIN",S', "stored",
     "NEEDS-DISK: PROVES-T6:53 SUBJECT:BLOAD FORM:vram"),
    ('t8bsaverange2', 'bsave "x.bin",&hc000', 'BSAVE "X.BIN",&HC000', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:BSAVE FORM:range"),
    ('t8copyfiletofile13', 'copy 5 to "b"', 'COPY 5 TO "B"', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:COPY FORM:file-to-file"),
    ('t8copyfiletofile53', 'copy "nosuch.txt" to "b.txt"', 'COPY "NOSUCH.TXT" TO "B.TXT"', "stored",
     "NEEDS-DISK: PROVES-T6:53 SUBJECT:COPY FORM:file-to-file"),
    ('t8dskireadsector2', 'a$=dski$(0)', 'A$=DSKI$(0)', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:DSKI$ FORM:read-sector"),
    ('t8dskireadsector13', 'a$=dski$("a",0)', 'A$=DSKI$("A",0)', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:DSKI$ FORM:read-sector"),
    ('t8dskireadsector62', 'a$=dski$(5,0)', 'A$=DSKI$(5,0)', "stored",
     "NEEDS-DISK: PROVES-T6:62 SUBJECT:DSKI$ FORM:read-sector"),
    ('t8dskowritesector2', 'dsko$ 0', 'DSKO$ 0', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:DSKO$ FORM:write-sector"),
    ('t8dskowritesector13', 'dsko$ "a",0', 'DSKO$ "A",0', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:DSKO$ FORM:write-sector"),
    ('t8dskowritesector62', 'dsko$ 5,0', 'DSKO$ 5,0', "stored",
     "NEEDS-DISK: PROVES-T6:62 SUBJECT:DSKO$ FORM:write-sector"),
    ('t8getfieldedrecord5', 'open "r4.dat" as #1:get #1,0', 'OPEN "R4.DAT" AS #1:GET #1,0', "stored",
     "NEEDS-DISK: PROVES-T6:5 SUBJECT:GET_# FORM:fielded-record"),
    ('t8getfieldedrecord52', 'get #16', 'GET #16', "stored",
     "NEEDS-DISK: PROVES-T6:52 SUBJECT:GET_# FORM:fielded-record"),
    ('t8getfieldedrecord59', 'get #1,1', 'GET #1,1', "stored",
     "NEEDS-DISK: PROVES-T6:59 SUBJECT:GET_# FORM:fielded-record"),
    ('t8getfieldedrecord13', 'open "r5.dat" as #1:get #1,"a"', 'OPEN "R5.DAT" AS #1:GET #1,"A"', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:GET_# FORM:fielded-record"),     # D-RECLENERR
    ('t8putfieldedrecord5', 'open "r6.dat" as #1:put #1,0', 'OPEN "R6.DAT" AS #1:PUT #1,0', "stored",
     "NEEDS-DISK: PROVES-T6:5 SUBJECT:PUT_# FORM:fielded-record"),
    ('t8putfieldedrecord52', 'put #16', 'PUT #16', "stored",
     "NEEDS-DISK: PROVES-T6:52 SUBJECT:PUT_# FORM:fielded-record"),
    ('t8putfieldedrecord59', 'put #1,1', 'PUT #1,1', "stored",
     "NEEDS-DISK: PROVES-T6:59 SUBJECT:PUT_# FORM:fielded-record"),
    ('t8putfieldedrecord13', 'open "r7.dat" as #1:put #1,"a"', 'OPEN "R7.DAT" AS #1:PUT #1,"A"', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:PUT_# FORM:fielded-record"),     # D-RECLENERR
    ('t8inputstringread52', 'input #16,a$', 'INPUT #16,A$', "stored",
     "NEEDS-DISK: PROVES-T6:52 SUBJECT:INPUT_# FORM:string-read"),
    ('t8inputstringread59', 'input #1,a$', 'INPUT #1,A$', "stored",
     "NEEDS-DISK: PROVES-T6:59 SUBJECT:INPUT_# FORM:string-read"),
    ('t8printchannelwrite52', 'print #16,"a"', 'PRINT #16,"A"', "stored",
     "NEEDS-DISK: PROVES-T6:52 SUBJECT:PRINT_# FORM:channel-write"),
    ('t8printchannelwrite59', 'print #1,"a"', 'PRINT #1,"A"', "stored",
     "NEEDS-DISK: PROVES-T6:59 SUBJECT:PRINT_# FORM:channel-write"),
    ('t8maxfilesset2', 'maxfiles', 'MAXFILES', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:MAX_FILES FORM:set"),
    ('t8maxfilesset5', 'maxfiles=16', 'MAXFILES=16', "stored",
     "NEEDS-DISK: PROVES-T6:5 SUBJECT:MAX_FILES FORM:set"),
    ('t8maxfilesset13', 'maxfiles="a"', 'MAXFILES="A"', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:MAX_FILES FORM:set"),
    ('t8inputconsole13', 'a$=input$("a")', 'A$=INPUT$("A")', "stored",
     "NEEDS-DISK: PROVES-T6:13 SUBJECT:INPUT$ FORM:console"),
    ('t8inputconsole5', 'a$=input$(0)', 'A$=INPUT$(0)', "stored",
     "NEEDS-DISK: PROVES-T6:5 SUBJECT:INPUT$ FORM:console"),   # D-INPUTDN (2026-10-07)
    ('t8inputchannel52', 'a$=input$(1,#16)', 'A$=INPUT$(1,#16)', "stored",
     "NEEDS-DISK: PROVES-T6:52 SUBJECT:INPUT$ FORM:channel"),
    ('t8inputchannel59', 'a$=input$(1,#1)', 'A$=INPUT$(1,#1)', "stored",
     "NEEDS-DISK: PROVES-T6:59 SUBJECT:INPUT$ FORM:channel"),
    ('t8callrefuse2', 'call foo', 'CALL FOO', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:CALL FORM:refuse"),
    # ➕ D-DRVNAME / D-NAMEEXIST (2026-09-28): five batch-8 pairs that agree now
    # -- a drive past B: raises 62, and NAME onto an existing file 65.
    ('t8filespattern62', 'files "q:*.*"', 'FILES "Q:*.*"', "stored",
     "NEEDS-DISK: PROVES-T6:62 SUBJECT:FILES FORM:pattern"),
    ('t8killdeletefile62', 'kill "q:a.txt"', 'KILL "Q:A.TXT"', "stored",
     "NEEDS-DISK: PROVES-T6:62 SUBJECT:KILL FORM:delete-file"),
    ('t8namerename65', 'open "n1.txt" for output as #1:close:open "n2.txt" for output as #1:close:name "n1.txt" as "n2.txt"', 'OPEN "N1.TXT" FOR OUTPUT AS #1:CLOSE:OPEN "N2.TXT" FOR OUTPUT AS #1:CLOSE:NAME "N1.TXT" AS "N2.TXT"', "stored",
     "NEEDS-DISK: PROVES-T6:65 SUBJECT:NAME FORM:rename"),
    # D-KILLOPEN (2026-09-28): KILL of an OPEN file is 64 `File still open` on the
    # CF-3300 and deleted the file under a live channel here
    # (scratchpad/killopen_probe.py). Its own names: the refused file stays behind
    # on the image, and nothing else may trip over it.
    # D-SAVECOLON (2026-09-28): SAVE / BSAVE / BLOAD ended the LINE, and SAVE
    # read the `:` of a following statement as junk -- `SAVE "X.BAS":PRINT 1`
    # never saved and never printed (scratchpad/colon_probe.py). Real junk is
    # Syntax error on the CF-3300 BEFORE the write, which batch 8 never asked.
    ('t8savetokenised2', 'save "sj.bas" 5', 'SAVE "SJ.BAS" 5', "stored",
     "NEEDS-DISK: PROVES-T6:2 SUBJECT:SAVE FORM:tokenised"),
    ('t8savecolon', 'save "sc.bas":print "sc"', 'SAVE "SC.BAS":PRINT "SC"', "stored",
     "NEEDS-DISK: SUBJECT:SAVE FORM:tokenised"),
    ('t8bsavecolon', 'bsave "sb.bin",&hc000,&hc010:print "bs"', 'BSAVE "SB.BIN",&HC000,&HC010:PRINT "BS"', "stored",
     "NEEDS-DISK: SUBJECT:BSAVE FORM:range"),
    ('t8bloadcolon', 'bsave "sl.bin",&hc000,&hc010:bload "sl.bin":print "bl"', 'BSAVE "SL.BIN",&HC000,&HC010:BLOAD "SL.BIN":PRINT "BL"', "stored",
     "NEEDS-DISK: SUBJECT:BLOAD FORM:plain"),
    # D-COPYNAMEOPEN (2026-09-28): NAME of an OPEN file, and COPY of one, are 64 on
    # the CF-3300 and went through here. One open file each (the capture window:
    # see t8namerenameopen below).
    ('t8namerename64', 'open "no3.txt" for output as #1:name "no3.txt" as "no4.txt"', 'OPEN "NO3.TXT" FOR OUTPUT AS #1:NAME "NO3.TXT" AS "NO4.TXT"', "stored",
     "NEEDS-DISK: PROVES-T6:64 SUBJECT:NAME FORM:rename"),
    ('t8copyfiletofile64', 'open "co.txt" for output as #1:copy "co.txt" to "cp.txt"', 'OPEN "CO.TXT" FOR OUTPUT AS #1:COPY "CO.TXT" TO "CP.TXT"', "stored",
     "NEEDS-DISK: PROVES-T6:64 SUBJECT:COPY FORM:file-to-file"),
    # D-SEQEOF (2026-09-28): a text file's Ctrl-Z was DATA here and no read ever
    # said Input past end; the textbook `IF EOF(1) ... LINE INPUT` loop read one
    # line too many (scratchpad/ipe_probe.py, 16 cases, all agree after).
    ('t8inputstringread55', 'open "sa.txt" for output as #1:close:open "sa.txt" for input as #1:input #1,a$', 'OPEN "SA.TXT" FOR OUTPUT AS #1:CLOSE:OPEN "SA.TXT" FOR INPUT AS #1:INPUT #1,A$', "stored",
     "NEEDS-DISK: PROVES-T6:55 SUBJECT:INPUT # FORM:string-read"),
    ('t8inputdolchannel55', 'open "sb.txt" for output as #1:close:open "sb.txt" for input as #1:a$=input$(1,#1)', 'OPEN "SB.TXT" FOR OUTPUT AS #1:CLOSE:OPEN "SB.TXT" FOR INPUT AS #1:A$=INPUT$(1,#1)', "stored",
     "NEEDS-DISK: PROVES-T6:55 SUBJECT:INPUT$ FORM:channel"),
    ('seqeof_eofcr', 'open "sc.txt" for output as #1:print #1,"l1":print #1,"l2":close:open "sc.txt" for input as #1:line input #1,a$:line input #1,b$:print "[";eof(1);"]"', 'OPEN "SC.TXT" FOR OUTPUT AS #1:PRINT #1,"L1":PRINT #1,"L2":CLOSE:OPEN "SC.TXT" FOR INPUT AS #1:LINE INPUT #1,A$:LINE INPUT #1,B$:PRINT "[";EOF(1);"]"', "stored",
     "NEEDS-DISK: SUBJECT:EOF FORM:at-end -1 right after the LAST line: its CR's LF "
     "is swallowed and a Ctrl-Z is next. Read 0 here before D-SEQEOF, so an "
     "`IF EOF(1)` loop read the Ctrl-Z as a third line"),
    ('seqeof_ctrlz', 'open "sd.txt" for output as #1:print #1,"hi";:close:open "sd.txt" for input as #1:input #1,a$:print "[";len(a$);"]"', 'OPEN "SD.TXT" FOR OUTPUT AS #1:PRINT #1,"HI";:CLOSE:OPEN "SD.TXT" FOR INPUT AS #1:INPUT #1,A$:PRINT "[";LEN(A$);"]"', "stored",
     "NEEDS-DISK: SUBJECT:INPUT # FORM:string-read 2: the field ends BEFORE the "
     "Ctrl-Z CLOSE wrote. Read 3 here before D-SEQEOF -- the Ctrl-Z was data"),
    # T6 batch 9 (2026-09-28): one agreeing row per (form, code), from
    # scratchpad/t6enum_b9.out; the divergent pairs are filed, never rows.
    # 🔴 NO `SCREEN 1:WIDTH` ROWS: the first cut had two, and a stored row that
    # switches to SCREEN 1 leaves the batch there -- the reader lost the next 56
    # rows (UNREADABLE 1 -> 58, scratchpad/b9_kwsweep.out). WIDTH is not in the
    # denominator yet (its same-width form was not asked), so nothing is lost.
    ('t9frefreeram2', 'a=fre()', 'A=FRE()', "stored",
     "PROVES-T6:2 SUBJECT:FRE FORM:free-ram"),
    ('t9frefreestringspace2', 'a=fre("","")', 'A=FRE("","")', "stored",
     "PROVES-T6:2 SUBJECT:FRE FORM:free-string-space"),
    ('t9valinteger13', 'a=val(5)', 'A=VAL(5)', "stored",
     "PROVES-T6:13 SUBJECT:VAL FORM:integer"),
    ('t9valinteger2', 'a=val()', 'A=VAL()', "stored",
     "PROVES-T6:2 SUBJECT:VAL FORM:integer"),
    ('t9valexponent6', 'a=val("1e99")', 'A=VAL("1E99")', "stored",
     "PROVES-T6:6 SUBJECT:VAL FORM:exponent"),
    ('t9valradixprefix6', 'a=val("&hfffff")', 'A=VAL("&HFFFFF")', "stored",
     "PROVES-T6:6 SUBJECT:VAL FORM:radix-prefix"),
    ('t9valfraction2', 'a=val(".5",1)', 'A=VAL(".5",1)', "stored",
     "PROVES-T6:2 SUBJECT:VAL FORM:fraction"),
    ('t9valpartialparse2', 'a=val("12x",1)', 'A=VAL("12X",1)', "stored",
     "PROVES-T6:2 SUBJECT:VAL FORM:partial-parse"),
    ('t9usrdefault2', 'a=usr()', 'A=USR()', "stored",
     "PROVES-T6:2 SUBJECT:USR FORM:default"),
    ('t9usrnumbered2', 'a=usr1(1,2)', 'A=USR1(1,2)', "stored",
     "PROVES-T6:2 SUBJECT:USR FORM:numbered"),
    ('t9varptrvariable2', 'a=varptr(5)', 'A=VARPTR(5)', "stored",
     "PROVES-T6:2 SUBJECT:VARPTR FORM:variable"),
    # D-KWERRSETGAP (2026-10-14): an unset variable is 5, an element past the DIM
    # 9 (scratchpad/errsetgap_probe.out).
    ('t9varptrvariable5', 'a=varptr(z)', 'A=VARPTR(Z)', "stored",
     "PROVES-T6:5 SUBJECT:VARPTR FORM:variable"),
    ('t9varptrvariable9', 'DIM Q(2):a=varptr(q(9))', 'DIM Q(2):A=VARPTR(Q(9))', "stored",
     "PROVES-T6:9 SUBJECT:VARPTR FORM:variable"),
    # D-VARPTRCH (2026-09-30): the file-channel form's four codes, all measured on
    # both references (scratchpad/varptrch_run.out; 13 and 52 also t6enum_b9.out).
    ('t9varptrchan52', 'a=varptr(#16)', 'A=VARPTR(#16)', "stored",
     "PROVES-T6:52 SUBJECT:VARPTR FORM:file-channel"),
    ('t9varptrchan13', 'a=varptr(#"a")', 'A=VARPTR(#"A")', "stored",
     "PROVES-T6:13 SUBJECT:VARPTR FORM:file-channel"),
    ('t9varptrchan5', 'a=varptr(#-1)', 'A=VARPTR(#-1)', "stored",
     "PROVES-T6:5 SUBJECT:VARPTR FORM:file-channel"),
    ('t9varptrchan2', 'a=varptr(#)', 'A=VARPTR(#)', "stored",
     "PROVES-T6:2 SUBJECT:VARPTR FORM:file-channel"),
    # D-WAITMASK (2026-09-28): the code-5 pairs, agreeing once the mask and xor are
    # byte-checked (scratchpad/waitmask_after.out); `WAIT 1,256` never returned before.
    ('t9waitportmask5', 'wait 1,256', 'WAIT 1,256', "stored",
     "PROVES-T6:5 SUBJECT:WAIT FORM:port-mask"),
    ('t9waitportmaskxor5', 'wait 1,1,256', 'WAIT 1,1,256', "stored",
     "PROVES-T6:5 SUBJECT:WAIT FORM:port-mask-xor"),
    ('t9waitportmask24', 'wait', 'WAIT', "stored",
     "PROVES-T6:24 SUBJECT:WAIT FORM:port-mask"),
    ('t9waitportmask2', 'wait 1', 'WAIT 1', "stored",
     "PROVES-T6:2 SUBJECT:WAIT FORM:port-mask"),
    ('t9waitportmask13', 'wait "a",1', 'WAIT "A",1', "stored",
     "PROVES-T6:13 SUBJECT:WAIT FORM:port-mask"),
    ('t9waitportmask6', 'wait 256*256,1', 'WAIT 256*256,1', "stored",
     "PROVES-T6:6 SUBJECT:WAIT FORM:port-mask"),
    ('t9waitportmaskxor13', 'wait 1,1,"a"', 'WAIT 1,1,"A"', "stored",
     "PROVES-T6:13 SUBJECT:WAIT FORM:port-mask-xor"),
    ('t9widthtextwidth5', 'width 41', 'WIDTH 41', "stored",
     "PROVES-T6:5 SUBJECT:WIDTH FORM:text-width"),
    ('t9widthtextwidth13', 'width "a"', 'WIDTH "A"', "stored",
     "PROVES-T6:13 SUBJECT:WIDTH FORM:text-width"),
    ('t9widthtextwidth24', 'width', 'WIDTH', "stored",
     "PROVES-T6:24 SUBJECT:WIDTH FORM:text-width"),
    ('t9printtabitem13', 'print tab("a")', 'PRINT TAB("A")', "stored",
     "PROVES-T6:13 SUBJECT:PRINT FORM:tab-item"),
    ('t9printtabitem5', 'print tab(256)', 'PRINT TAB(256)', "stored",
     "PROVES-T6:5 SUBJECT:PRINT FORM:tab-item"),
    ('t9printtabitem2', 'print tab()', 'PRINT TAB()', "stored",
     "PROVES-T6:2 SUBJECT:PRINT FORM:tab-item"),
    ('t9printspcitem13', 'print spc("a")', 'PRINT SPC("A")', "stored",
     "PROVES-T6:13 SUBJECT:PRINT FORM:spc-item"),
    ('t9printspcitem5', 'print spc(256)', 'PRINT SPC(256)', "stored",
     "PROVES-T6:5 SUBJECT:PRINT FORM:spc-item"),
    ('t9printspcitem2', 'print spc()', 'PRINT SPC()', "stored",
     "PROVES-T6:2 SUBJECT:PRINT FORM:spc-item"),
    ('t9dataunquotedstring2', 'read a:data x', 'READ A:DATA X', "stored",
     "PROVES-T6:2 SUBJECT:DATA FORM:unquoted-string"),
    ('t9dataquotedstring2', 'read a:data "1"', 'READ A:DATA "1"', "stored",
     "PROVES-T6:2 SUBJECT:DATA FORM:quoted-string"),
    ('t9dataemptyitem4', 'read a,b,c:data ,', 'READ A,B,C:DATA ,', "stored",
     "PROVES-T6:4 SUBJECT:DATA FORM:empty-item"),
    # T6 batch 10 (2026-09-28): editor / program / device commands, one agreeing
    # row per (form, code) from scratchpad/t6enum_b10.out -- error cases only, so
    # no row changes the program the next row runs in.
    ('t10motortoggle2', 'motor 2', 'MOTOR 2', "stored",
     "PROVES-T6:2 SUBJECT:MOTOR FORM:toggle"),
    ('t10motoron2', 'motor on 1', 'MOTOR ON 1', "stored",
     "PROVES-T6:2 SUBJECT:MOTOR FORM:on"),
    ('t10motoroff2', 'motor off 1', 'MOTOR OFF 1', "stored",
     "PROVES-T6:2 SUBJECT:MOTOR FORM:off"),
    ('t10cmdrefuse5', 'cmd', 'CMD', "stored",
     "PROVES-T6:5 SUBJECT:CMD FORM:refuse"),
    ('t10iplrefuse5', 'ipl', 'IPL', "stored",
     "PROVES-T6:5 SUBJECT:IPL FORM:refuse"),
    ('t10renumrenumberall2', 'renum "a"', 'RENUM "A"', "stored",
     "PROVES-T6:2 SUBJECT:RENUM FORM:renumber-all"),
    ('t10renumrenumberfrom2', 'renum 100,65536', 'RENUM 100,65536', "stored",
     "PROVES-T6:2 SUBJECT:RENUM FORM:renumber-from"),
    ('t10renumrenumberpartial5', 'renum 1,90,1', 'RENUM 1,90,1', "stored",
     "PROVES-T6:5 SUBJECT:RENUM FORM:renumber-partial"),
    ('t10renumrenumberincrement5', 'renum ,,0', 'RENUM ,,0', "stored",
     "PROVES-T6:5 SUBJECT:RENUM FORM:renumber-increment"),
    ('t10renumrenumberincrement2', 'renum 100,,65536', 'RENUM 100,,65536', "stored",
     "PROVES-T6:2 SUBJECT:RENUM FORM:renumber-increment"),
    ('t10deletedeleteline5', 'delete 25', 'DELETE 25', "stored",
     "PROVES-T6:5 SUBJECT:DELETE FORM:delete-line"),
    ('t10deletedeleteline2', 'delete "a"', 'DELETE "A"', "stored",
     "PROVES-T6:2 SUBJECT:DELETE FORM:delete-line"),
    ('t10deletedeleterange5', 'delete 30-25', 'DELETE 30-25', "stored",
     "PROVES-T6:5 SUBJECT:DELETE FORM:delete-range"),
    ('t10deletedeletetoline5', 'delete -25', 'DELETE -25', "stored",
     "PROVES-T6:5 SUBJECT:DELETE FORM:delete-to-line"),
    ('t10listbarelist2', 'list "a"', 'LIST "A"', "stored",
     "PROVES-T6:2 SUBJECT:LIST FORM:bare-list"),
    ('t10listsingleline2', 'list 65536', 'LIST 65536', "stored",
     "PROVES-T6:2 SUBJECT:LIST FORM:single-line"),
    ('t10listrange2', 'list 65536-', 'LIST 65536-', "stored",
     "PROVES-T6:2 SUBJECT:LIST FORM:range"),
    # D-NEWARG (2026-09-28): `NEW 1` erased the program here; Syntax error and the
    # program intact on both machines now (scratchpad/newarg_after.out).
    ('t10newerasepgm2', 'new 1', 'NEW 1', "stored",
     "PROVES-T6:2 SUBJECT:NEW FORM:erase-program"),
    ('t10csavesavetotape13', 'csave 5', 'CSAVE 5', "stored",
     "PROVES-T6:13 SUBJECT:CSAVE FORM:save-to-tape"),
    ('t10csavesavetotape24', 'csave', 'CSAVE', "stored",
     "PROVES-T6:24 SUBJECT:CSAVE FORM:save-to-tape"),
    ('t8killdeletefile64', 'open "ko.txt" for output as #1:kill "ko.txt"', 'OPEN "KO.TXT" FOR OUTPUT AS #1:KILL "KO.TXT"', "stored",
     "NEEDS-DISK: PROVES-T6:64 SUBJECT:KILL FORM:delete-file"),
    # D-ERRKEEP (2026-09-28): the SAME 65 as t8namerename65, with a file OPEN. It
    # read ERR 0 here -- chan_gate's restore re-staged the live channel and every
    # successful sector read writes DISKOP_ERR = 0, so the code was gone before
    # main decoded it. Not a PROVES row (65 has one); it guards the mechanism.
    # 🔴 SHORTENED 2026-09-28 (D-SAVECOLON's sweep): the first cut created two files
    # before the open one, and once four rows ahead of it were added the CF-3300's
    # reading came back as the bare function-key bar -- its output was not yet on
    # screen when the batch captured (zerobas read 65 correctly). The fixture's own
    # HI.TXT renamed onto itself is 65 with ONE file opened, and changes nothing.
    ('t8namerenameopen', 'open "zo.txt" for output as #1:name "hi.txt" as "hi.txt"', 'OPEN "ZO.TXT" FOR OUTPUT AS #1:NAME "HI.TXT" AS "HI.TXT"', "stored",
     "NEEDS-DISK: SUBJECT:NAME FORM:rename"),
    # D-NOASTO (2026-09-29): with no `AS` / `TO` the CF-3300 looks the SOURCE up
    # first -- missing is 53, present is the verb's own refusal (NAME 2, COPY 5;
    # scratchpad/noasto_run.out). Both read the refusal here for a missing file.
    # Not PROVES rows (53 has one per form); they guard the ORDER.
    ('t8namenoasmiss', 'name "nope.txt"', 'NAME "NOPE.TXT"', "stored",
     "NEEDS-DISK: SUBJECT:NAME FORM:rename"),
    ('t8copynotomiss', 'copy "nope.txt"', 'COPY "NOPE.TXT"', "stored",
     "NEEDS-DISK: SUBJECT:COPY FORM:file-to-file"),
    ('t8openoutput62', 'open "q:x.txt" for output as #1', 'OPEN "Q:X.TXT" FOR OUTPUT AS #1', "stored",
     "NEEDS-DISK: PROVES-T6:62 SUBJECT:OPEN FORM:output"),
    # D-OPENBUSY (2026-09-29): an OPEN onto a channel that is already open is 54
    # on the CF-3300 (scratchpad/t6enum_b8_zb.out) and took the channel over here.
    # The reuse row is the control: after CLOSE the same channel opens again.
    ('t8openoutput54', 'open "x2.txt" for output as #1:open "x3.txt" for output as #1', 'OPEN "X2.TXT" FOR OUTPUT AS #1:OPEN "X3.TXT" FOR OUTPUT AS #1', "stored",
     "NEEDS-DISK: PROVES-T6:54 SUBJECT:OPEN FORM:output"),
    ('t8openreuse', 'open "x4.txt" for output as #1:close:open "x5.txt" for output as #1:print "[ok]"', 'OPEN "X4.TXT" FOR OUTPUT AS #1:CLOSE:OPEN "X5.TXT" FOR OUTPUT AS #1:PRINT"[OK]"', "stored",
     "NEEDS-DISK: SUBJECT:OPEN FORM:output"),
    # 🔴 D-OPENSAME (2026-09-29): the SAME FILE on a second channel is `File already
    # open` (54) on the CF-3300 in every mode; it opened here. Trapped rather than
    # a PROVES-T6 row, because the row must put MAXFILES back to 1 or every later
    # disk row in the batch runs with two channels -- and the restore goes AFTER
    # the PRINT (openkw_b's lesson: MAXFILES is an implicit CLEAR). `PRINT #1`
    # in the handler proves the refused OPEN left the first channel usable.
    # ⚠️ `GOTO 40` IS THE PACKING's line, not the statement count: as_stored packs
    # statements greedily into <=34-char lines (10 MAXFILES..GOTO / 20 OPEN #1 /
    # 30 OPEN #2:END / 40 E=ERR:PRINT#1:CLOSE / 50 PRINT:MAXFILES:END). The first
    # cut said 60 and BOTH machines read `Undefined line number` -- SUPPORTED for
    # the wrong reason.
    ('t8opensame54', 'open "x6.txt" for output as #2',
     'MAXFILES=2:ON ERROR GOTO 40:OPEN"X6.TXT"FOR OUTPUT AS#1:OPEN"X6.TXT"FOR OUTPUT AS#2:END:E=ERR:PRINT#1,"Q":CLOSE:PRINT"[S";E;"]":MAXFILES=1:END',
     "stored", "NEEDS-DISK: SUBJECT:OPEN FORM:output"),
    ('t8savetokenised62', 'save "q:x.bas"', 'SAVE "Q:X.BAS"', "stored",
     "NEEDS-DISK: PROVES-T6:62 SUBJECT:SAVE FORM:tokenised"),
    # 🎚️ D-KWT3 BATCH 1 — the TIER 3 rung: each row is a SECOND row for a keyword
    # that already has a happy-path one, scoring the error a 1985 magazine listing
    # would plausibly hit. The legend's own test picked them, one per error class.
    ("sqr_t3",  'a=sqr(-1)',   'PRINT SQR(-1)',        "direct",
     "PROVES-T3: " "Illegal function call on a bad ARGUMENT — the domain error, "
     "not a syntax one"),
    ("asc_t3",  'a=asc("")',   'PRINT ASC("")',        "direct",
     "PROVES-T3: " "Illegal function call on the EMPTY string, the classic "
     "off-by-one when a listing walks a string to its end"),
    ("left_t3", 'a$=left$(5,1)', 'PRINT LEFT$(5,1)',   "direct",
     "PROVES-T3: " "Type mismatch — a NUMBER where the string argument goes"),
    ("dim_t3",  'dim zz(2)',   'DIM ZZ(2):ZZ(9)=1',    "direct",
     "PROVES-T3: " "Subscript out of range, the commonest array fault of all"),
    ("read_t3", 'read zv',     'READ ZV',              "direct",
     "PROVES-T3: " "Out of DATA — a READ with no DATA statement anywhere"),
    # 🎚️ D-KWT3 BATCH 2 — same filter: the error a 1985 listing would plausibly
    # hit. Batch 1's READ row found a TIER 1 defect, so these are written to
    # DISAGREE if they can, not to confirm.
    ("chr_t3",  'a$=chr$(256)', 'PRINT CHR$(256)',      "direct",
     "PROVES-T3: " "Illegal function call past the byte range — the classic "
     "off-by-one on a character loop"),
    ("mid_t3",  'a$=mid$("ab",0)', 'PRINT MID$("AB",0)', "direct",
     "PROVES-T3: " "Illegal function call on a ZERO start position, where BASIC "
     "counts from 1"),
    ("log_t3",  'a=log(0)',    'PRINT LOG(0)',          "direct",
     "PROVES-T3: " "Illegal function call on the domain edge, not a maths result"),
    ("str_t3",  'a$=string$(300,"a")', 'PRINT STRING$(300,"A")', "direct",
     "PROVES-T3: " "past the 255-character string limit"),
    ("goto_t3", 'goto 9999',   'GOTO 9999',             "direct",
     "PROVES-T3: " "Undefined line number — the commonest fault in a mistyped "
     "listing"),
    # 🔴 D-KWGOTOROW: `GOTO` HAD NO HAPPY-PATH ROW AT ALL -- its only row was the
    # PROVES-T3 error case above. GOTO is the APPARATUS of dozens of rows and the
    # SUBJECT of none, the same hole bare PRINT had: being used is not being
    # measured.
    # ⚠️ THE PADDING IS TWO LONG ASSIGNMENTS, NOT `REM` (which would swallow the
    # rest of its line), and it is there to force the PRINT onto line 40 so the
    # `GOTO 40` has a target. Packing verified with omsx_repl.as_stored first:
    # 10 `A=0:GOTO 40:A=7` / 20,30 padding / 40 the PRINT.
    ("gotokw",   'goto 40',
     'A=0:GOTO 40:A=7:Z$="XXXXXXXXXXXXXXXXXXXXXXXX":Y$="YYYYYYYYYYYYYYYYYYYYYYYY":PRINT"[1e";A;"]"',
     "stored",
     "NOECHO:[1e FORM:jump the JUMP itself: `A=7` sits AFTER the GOTO on line 10 "
     "and must be skipped, so `[1e 0 ]`. A GOTO that parsed and fell through "
     "reads `[1e 7 ]`."),
    ("next_t3", 'next',        'NEXT',                  "direct",
     "PROVES-T3: " "NEXT without FOR"),
    ("ret_t3",  'return',      'RETURN',                "direct",
     "PROVES-T3: " "RETURN without GOSUB"),
    # 🎚️ D-KWT3 BATCH 3. The display verbs (SCREEN/COLOR/WIDTH/LOCATE) are held
    # back deliberately: their happy rows already need NOFURN/NOECHO because they
    # destroy the echo anchor, and an error row on top of that is two apparatus
    # questions at once. CLEAR is held back for the other reason — a row that
    # resets the variable world can eat the cases after it (mode 5).
    ("instr_t3", 'a=instr(0,"ab","a")', 'PRINT INSTR(0,"AB","A")', "direct",
     "PROVES-T3: " "Illegal function call on a ZERO start position"),
    ("poke_t3", 'poke 70000,0', 'POKE 70000,0',        "direct",
     "PROVES-T3: " "past the 16-bit address space"),
    ("peek_t3", 'a=peek(70000)', 'PRINT PEEK(70000)',  "direct",
     "PROVES-T3: " "the same overflow on the reading side"),
    ("sgn_t3",  'a=sgn("a")',  'PRINT SGN("A")',       "direct",
     "PROVES-T3: " "Type mismatch — a STRING where the number goes"),
    ("abs_t3",  'a=abs("a")',  'PRINT ABS("A")',       "direct",
     "PROVES-T3: " "Type mismatch on the commonest numeric function of all"),
    ("rest_t3", 'restore 9999', 'RESTORE 9999',        "direct",
     "PROVES-T3: " "Undefined line number — RESTORE to a line that is not there"),
    ("erase_t3", 'erase zq9',  'ERASE ZQ9',            "direct",
     "PROVES-T3: " "erasing an array that was never DIMmed"),
    ("swap_t3", 'swap zq9,zq8$', 'SWAP ZQ9,ZQ8$',      "direct",
     "PROVES-T3: " "Type mismatch — swapping a number with a string"),
    ("space_t3", 'a$=space$(300)', 'PRINT SPACE$(300)', "direct",
     "PROVES-T3: " "past the 255-character string limit"),
    # 🎚️ D-KWT3 BATCH 4. Non-disk rows only, so the batch stays fast enough to
    # read every value; the disk-rig error rows are a batch of their own.
    ("len_t3",  'a=len(5)',    'PRINT LEN(5)',         "direct",
     "PROVES-T3: " "Type mismatch — a NUMBER where the string goes"),
    ("hex_t3",  'a$=hex$("a")', 'PRINT HEX$("A")',     "direct",
     "PROVES-T3: " "Type mismatch on the conversion functions"),
    ("oct_t3",  'a$=oct$("a")', 'PRINT OCT$("A")',     "direct",
     "PROVES-T3: " "the same, and its sibling is the control"),
    ("int_t3",  'a=int("a")',  'PRINT INT("A")',       "direct",
     "PROVES-T3: " "Type mismatch on the commonest rounding function"),
    ("exp_t3",  'a=exp(1000)', 'PRINT EXP(1000)',      "direct",
     "PROVES-T3: " "Overflow — the domain edge a compound-interest listing hits"),
    ("vpoke_t3", 'vpoke 20000,0', 'VPOKE 20000,0',     "direct",
     "PROVES-T3: " "past the 16 KB VRAM of an MSX1"),
    ("sound_t3", 'sound 20,0', 'SOUND 20,0',           "direct",
     "PROVES-T3: " "past the PSG's 14 registers"),
    ("fn_t3",   'a=fnzz(1)',   'PRINT FNZZ(1)',        "direct",
     "PROVES-T3: " "calling a function no DEF FN ever defined"),
    # 🎚️ D-KWT3 BATCH 5 — the DISK error rows, kept to four because the rig's
    # timings make them the slowest in the sweep. The bad-file-number class is
    # deliberately absent: badfnum-acceptance already owns it, and a row that
    # duplicates a suite adds cost without adding evidence.
    ("kill_t3", 'kill"nosuch.bas"', 'KILL"NOSUCH.BAS"', "direct",
     "NEEDS-DISK: " "PROVES-T3: " "File not found — the error a listing hits when "
     "the data disk is not the one in the drive"),
    ("cvi_t3",  'a=cvi("a")',  'PRINT CVI("A")',       "direct",
     "NEEDS-DISK: " "PROVES-T3: " "CVI wants two bytes and got one"),
    ("mki_t3",  'a$=mki$("a")', 'PRINT MKI$("A")',     "direct",
     "NEEDS-DISK: " "PROVES-T3: " "Type mismatch — MKI$ converts a NUMBER"),
    ("dskf_t3", 'a=dskf(9)',   'PRINT DSKF(9)',        "direct",
     "NEEDS-DISK: " "PROVES-T3: " "a drive letter that does not exist"),
    # 🎚️ D-KWT3 BATCH 6 (2026-09-29, Joost: T6 implies T3, "then real T3 rows for
    # the 24") -- the level-2 keywords whose T6 is not proven, so a T3 row of
    # their own is what lifts them. Same filter as batches 1-5: the error a 1985
    # listing would plausibly hit, written to DISAGREE if it can.
    ("cont_t3", 'cont',        'CONT',                  "direct",
     "PROVES-T3: " "Can't continue -- CONT with nothing stopped"),
    ("data_t3", 'data abc',    'READ ZA:DATA ABC',      "stored",
     "PROVES-T3: " "the classic `Syntax error` IN THE DATA LINE: a numeric "
     "READ hits text"),
    ("resume_t3", 'resume',    'RESUME',                "direct",
     "PROVES-T3: " "RESUME without error"),
    ("run_t3",  'run 999',     'RUN 999',               "direct",
     "PROVES-T3: " "Undefined line number -- RUN to a line that is not there"),
    ("tan_t3",  'a=tan("a")',  'PRINT TAN("A")',        "direct",
     "PROVES-T3: " "Type mismatch on a trig function"),
    ("width_t3", 'width 41',   'WIDTH 41',              "direct",
     "PROVES-T3: " "Illegal function call past SCREEN 0's 40 columns"),
    ("print_t3", 'print "a"+1', 'PRINT "A"+1',          "direct",
     "PROVES-T3: " "Type mismatch -- adding a number to a string in a PRINT"),
    ("error_t3", 'error 0',    'ERROR 0',               "direct",
     "PROVES-T3: " "Illegal function call -- ERROR with code 0"),
    ("circle_t3", 'circle(100,100),20', 'CIRCLE(100,100),20', "direct",
     "PROVES-T3: " "Illegal function call -- a graphics statement in SCREEN 0"),
    ("load_t3", 'load"nosuch.bas"', 'LOAD"NOSUCH.BAS"', "direct",
     "NEEDS-DISK: " "PROVES-T3: " "File not found -- the wrong disk in the drive"),
    ("open_t3", 'open"nosuch.txt" for input as #1',
     'OPEN"NOSUCH.TXT" FOR INPUT AS #1',                "direct",
     "NEEDS-DISK: " "PROVES-T3: " "File not found -- reading a data file "
     "that is not there"),
    ("eof_t3",  'a=eof(1)',    'PRINT EOF(1)',          "direct",
     "NEEDS-DISK: " "PROVES-T3: " "File not open -- EOF on a channel never "
     "OPENed"),
    # 🎚️ D-KWT3 BATCH 7 (2026-09-29) -- the rigged half of the 24.
    ("input_t3", 'input za',   'INPUT ZA:PRINT"[I";ZA;"]"', "stored",
     "PROVES-T3: " "RESPOND:ABC|5 `?Redo from start` -- text typed where a number "
     "is asked, then a number"),
    ("cload_t3", 'cload 5',    'CLOAD 5',               "direct",
     "PROVES-T3: " "Type mismatch -- a number where the tape name goes"),
    ("bsave_t3", 'bsave"x.bin",&hc000', 'BSAVE"X.BIN",&HC000', "direct",
     "NEEDS-DISK: " "PROVES-T3: " "the end address forgotten"),
    ("save_t3", 'save',        'SAVE',                  "direct",
     "NEEDS-DISK: " "PROVES-T3: " "SAVE with no file name"),
    ("lprint_t3", 'lprint "a"+1', 'LPRINT "A"+1',       "direct",
     "NEEDS-PRINTER: " "PROVES-T3: " "Type mismatch in an LPRINT expression"),
    ("auto_t3", 'auto 10,0',   'AUTO 10,0',             "direct",
     "PROVES-T3: " "an increment of 0 -- the typo in `AUTO 10,10`"),
    ("lfiles_t3", 'lfiles"zz*.*"', 'LFILES"ZZ*.*"',     "direct",
     "NEEDS-DISK: " "NEEDS-PRINTER: " "PROVES-T3: " "File not found -- a "
     "pattern nothing matches"),
    # 🎚️ D-KWBREADTH BATCH 1 — the OTHER half of establishing a tier. A keyword
    # with one agreeing row has one agreement point; these cover a verb's FORMS.
    # ⚠️ Every reading here is a VALUE, not an error (silent-failure mode 6, learned
    # from PAD: a row reading an ERROR cannot tell a working feature from a
    # differently-failing one), and no reading is 0 on both sides, which would
    # merely trade mode 6 for mode 2.
    ("sgn_b",   'a=sgn(-5)',   'PRINT"[";SGN(-5);SGN(0);SGN(5);"]"',   "direct",
     "BREADTH: all THREE branches of the sign test in one reading — a row that "
     "took only SGN(5) would pass on an implementation that never returns -1"),
    ("fix_b",   'a=fix(-2.7)', 'PRINT"[";FIX(-2.7);FIX(2.7);"]"',      "direct",
     "BREADTH: truncation toward zero on BOTH signs — the half a single positive "
     "argument cannot see, and where FIX and INT differ"),
    ("cos_b",   'a=cos(0)',    'PRINT"[";COS(0);"]"',                  "direct",
     "BREADTH: the exact point of the cosine, 1 — a value reading, and not 0"),
    ("vpoke_b", 'vpoke 16383,7', 'VPOKE 16383,7:PRINT"[";VPEEK(16383);"]"', "stored",
     "FORM:address-value BREADTH: the LAST byte of an MSX1's 16 KB VRAM, where the "
     "existing row uses address 0 — an off-by-one in the address path shows here "
     "and nowhere else. ⚠️ SAME FORM AS `vpoke`, DELIBERATELY: `VPOKE a,v` has one "
     "behaviour and this is a second SAMPLE of it, not a second form."),
    ("vpoke_b2", 'vpoke 100,255', 'VPOKE 100,255:PRINT"[";VPEEK(100);"]"', "stored",
     "FORM:address-value BREADTH: the maximum byte VALUE, where the existing row "
     "writes 9. ⚠️ STORED "
     "BECAUSE IT PASSED ALONE AND FAILED IN COMPANY: at 37 chars it clears the "
     "38-column guard, yet the reference's capture wraps (`|[ 255 ]`) and zerobas "
     "lost its echo anchor entirely once other rows had run before it. The guard "
     "measures the TYPED line; what wraps is the line plus whatever the screen "
     "already holds."),
    ("close",   "close",
     'OPEN"W.TXT"FOR OUTPUT AS#1:PRINT#1,"ABC":CLOSE#1:OPEN"W.TXT"FOR INPUT AS#1:A=LOF(1):CLOSE#1:PRINT"[";A;"]"', "stored",
     "NEEDS-DISK: " "the FLUSH is the readback: 6 bytes are on the disk only because "
     "the channel was closed. 🔴 THE BLIND SHAPE WAS MEASURED — the same row with "
     "the CLOSE removed reads 0, not an error, because zerobas allows #1 to be "
     "FORM:channel reopened; a `reopen succeeds` row would have passed without the close."),
    # D-KWCLOSEBARE: bare `CLOSE` closes EVERY channel, which the `#n` form cannot
    # exercise. The row opens TWO channels and closes them with one bare CLOSE,
    # then reads a length back through a reopen -- so a CLOSE that shut only the
    # first leaves #2 open and the second OPEN fails.
    ("close_b",  'close',
     'OPEN"W4.TXT"FOR OUTPUT AS#1:PRINT#1,"AB":CLOSE:OPEN"W4.TXT"FOR INPUT AS#1:A=LOF(1):CLOSE#1:PRINT"[";A;"]"',
     "stored",
     "NEEDS-DISK: " "FORM:all bare CLOSE closes a channel it was NOT TOLD ABOUT, "
     "which is the behaviour `CLOSE #n` cannot exercise: the reopen only succeeds "
     "if the write was flushed and the channel freed, and the length proves the "
     "bytes reached the medium.\n"
     "     \U0001f534 TWO EARLIER CUTS OF THIS ROW MEASURED THE APPARATUS INSTEAD. "
     "With two channels it read `Bad file number in 20` -- the default MAXFILES "
     "is ONE. With `MAXFILES=2` prepended it went DIVERGENT: zerobas read `[ 5 ]` "
     "and the reference read a scrolled, empty screen, because MAXFILES performs "
     "an implicit CLEAR and the row was then measuring five things at once. ONE "
     "CHANNEL PROVES THE SAME POINT with none of that."),
    ("bsave",   'bsave"x",0,1',
     'POKE&HC800,99:BSAVE"O.BIN",&HC800,&HC800:POKE&HC800,7:BLOAD"O.BIN":A=PEEK(&HC800):PRINT"[";A;"]"', "stored",
     "NEEDS-DISK: " "a ROUND TRIP through the disk: save 99, overwrite the cell with "
     "FORM:range 7, load it back, read 99. A BSAVE that wrote nothing leaves 7."),
    ("save",    'save"x"',
     'A=1:SAVE"S.BAS":OPEN"S.BAS"FOR INPUT AS#1:A=LOF(1):CLOSE#1:PRINT"[";A;"]"', "stored",
     "NEEDS-DISK: " "FORM:tokenised the saved program's own length, read back through a channel: 68 "
     "on BOTH machines, which also says the tokenised on-disk form agrees byte for "
     "FORM:tokenised byte. A SAVE that wrote nothing leaves no file and the OPEN raises."),
    # 🔭 D-KWSAVEA: `SAVE ...,A` (ASCII) ALSO NEEDS AN ISOLATED PROBE. The row
    # read `[ 49 ]` on zerobas -- the first byte of the listing, exactly as
    # designed -- and NOTHING on the reference, which is a divergence about the
    # APPARATUS as easily as about SAVE: writing then reopening a file inside one
    # sweep row is the shape `openkw_b` needed six sweeps to get right. SAVE stays
    # at 1/2 until that is measured on its own.
    # 🔴 D-KWSAVE: `SAVE"x",A` ENDS THE RUN ON THE REFERENCE AND CONTINUES HERE,
    # AND THIS ROW IS PINNED DIVERGENT TO SAY SO. Both machines print `[2s]`; only
    # zerobas goes on to print `[2u]`.
    # 🔬 MEASURED WITH A CONTROL (scratchpad/saveascii_probe.py, four cases on the
    # CF-3300): the TOKENISED save continues normally (`< 72 >`, the control), and
    # after an ASCII one NEITHER a readback NOR a bare `PRINT` NOR a `FILES` is
    # reached. The mechanism is not a mystery: `ascii_save` drives the LIST walk,
    # and `LIST` inside a program ENDS THE RUN -- measured on BOTH machines, so
    # zerobas already gets LIST right and only ascii_save fails to inherit it
    # (`ex_list` finishes `jp end_line_end`; `ascii_save` finishes
    # `jp disk_write_end`).
    # 💰 NOT FIXED TONIGHT, AND THE NUMBER IS WHY: `basic/save.asm` is in the MAIN
    # image and `make basic-reloc` from a clean tree on 2026-09-15 reads **8 B free
    # in page 1** with the low region at 0. Turning that tail into
    # `call disk_write_end / jp end_line_end` is +3 B -- affordable, and more than
    # a third of what is left, which is exactly the kind of spend that gets
    # REPORTED rather than taken quietly.
    # ⛔ AND THERE IS NO ROW AT ALL, WHICH IS THE THIRD THING THIS COST TO LEARN.
    # The first cut read the file back and scored `ref [value] ''` -- an EMPTY
    # capture, one of the silent-failure modes and not a verdict. The second was a
    # two-PRINT shape that read cleanly on both sides -- and POISONED THE REST OF
    # ITS BATCH: `namekw` and `open_c`, both SUPPORTED minutes earlier, came back
    # with BLANK REFERENCE SCREENS, echo and all, because a run that ends mid-line
    # leaves the reference somewhere the next case cannot be typed into. A row that
    # can only be right by making its neighbours wrong does not belong in a batched
    # sweep; the measurement lives in the probe, which has a control and a machine
    # to itself.
    ("kill",    'kill"x"',
     'A=DSKF(1):KILL"PROG2.BAS":B=DSKF(1):PRINT"[";B-A;"]"', "stored",
     "NEEDS-DISK: " "the FREED SPACE is the behaviour — 1 KB back after the file "
     "goes, so a KILL that merely parsed reads 0. The victim is PROG2.BAS, which no "
     "FORM:delete-file other row in this sweep opens."),
    ("merge",   'merge"x"',
     'OPEN"N.BAS"FOR OUTPUT AS#1:PRINT#1,"100 END":CLOSE:PRINT"[M0]":MERGE"N.BAS":PRINT"[M1]"', "stored",
     "NEEDS-DISK: " "FORM:merge-file MERGE RETURNS TO COMMAND LEVEL, so the row reads `[M0]` and "
     "NOT `[M1]`: the marker before it proves the statement stream got there, the "
     "absent one after it is the behaviour. 🔴 THE `[M0]` IS WHY THIS IS NOT AN "
     "EMPTY-TAIL ROW. Until D-MERGERET it read DIVERGENT with `[M1]` on the zb side; "
     "green at `` on both would have been agreement with nothing named, and a "
     "regression would print `[M0]|[M1]` here [[an-unnamed-outcome-reads-as-no-outcome]]. "
     "What the row still cannot see is that the merge LANDED — that is unobservable "
     "inside one case precisely because the statement after it never runs, and "
     "scratchpad/kwdrain_mergechk.out reads `LIST 100` on both machines instead."),
    ("lset",    'lset a$="x"',
     'OPEN"R.DAT"AS#1:FIELD#1,4 AS A$:LSET A$="B":A=ASC(A$):CLOSE#1:PRINT"[";A;"]"', "stored",
     "NEEDS-DISK: " "LEFT justification inside a FIELDed buffer: 66 = ASC(\"B\") in "
     "byte 1. Its pair `rset` reads 32 in the same byte, so the two rows separate "
     "FORM:left-justify from each other and not merely from a stub."),
    ("rset",    'rset a$="x"',
     'OPEN"R.DAT"AS#1:FIELD#1,4 AS A$:RSET A$="B":A=ASC(A$):CLOSE#1:PRINT"[";A;"]"', "stored",
     "NEEDS-DISK: " "RIGHT justification: byte 1 is a SPACE (32), not the \"B\" that "
     "FORM:right-justify `lset` puts there."),
]
