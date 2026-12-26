#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""fmstmt_probe.py -- the FM music statements of BASIC: arguments, errors, the music language, what CALL MUSIC does to the program.

    python3 evidence/fmstmt_probe.py REFERENCE...            the answers, for fmstmt_probe.out
    python3 evidence/fmstmt_probe.py --check MACHINE...      each machine's answers beside the recorded FS-A1WSX's

A machine may be written NAME+EXTENSION, such as Philips_VG_8020+fmpac. CASES has one case a line, `|` between the lines typed.
CLEAN-ROOM: typed lines go in, the text screen comes out. Voices are named by number only; no data of a voice is read.
"""
import concurrent.futures, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
OUT = os.path.join(ROOT, "evidence", "fmstmt_probe.out")
CASES = [x.split("|") for x in r'''
CALL MUSIC|PRINT FRE(0);ERR
CALL MUSIC(0)|PRINT FRE(0);ERR
CALL MUSIC(0,0)|PRINT FRE(0);ERR
CALL MUSIC(1,0)|PRINT FRE(0);ERR
CALL MUSIC(0,0,1)|PRINT FRE(0);ERR
CALL MUSIC(0,0,1,1,1,1,1,1,1,1,1)|PRINT FRE(0);ERR
CALL MUSIC(0,0,1,1,1,1,1,1,1,1)|PRINT FRE(0);ERR
CALL MUSIC(1,0,1,1,1,1,1,1)|PRINT FRE(0);ERR
CALL MUSIC(1,0,1,1,1,1,1,1,1)|PRINT FRE(0);ERR
CALL MUSIC(2,0)|PRINT FRE(0);ERR
CALL MUSIC(0,1)|PRINT FRE(0);ERR
CALL MUSIC(0,0,2)|PRINT FRE(0);ERR
CALL MUSIC(0,0,9)|PRINT FRE(0);ERR
CALL MUSIC(0,0,10)|PRINT FRE(0);ERR
CALL MUSIC(0,0,4,5)|PRINT FRE(0);ERR
CALL MUSIC(0,0,4,6)|PRINT FRE(0);ERR
CALL MUSIC(0,0,0)|PRINT FRE(0);ERR
CALL MUSIC(,)|PRINT FRE(0);ERR
CALL MUSIC(0,,1)|PRINT FRE(0);ERR
CALL MUSIC()|PRINT FRE(0);ERR
CALL MUSIC|CALL VOICE(@0)
CALL MUSIC|CALL VOICE(@63)
CALL MUSIC|CALL VOICE(@64)
CALL MUSIC|CALL VOICE(0)
CALL MUSIC|CALL VOICE(,@5)
CALL MUSIC|CALL VOICE(@1,@2)
CALL MUSIC|CALL VOICE(@1,@2,@3,@4,@5,@6,@7,@8,@9,@10)
CALL MUSIC|CALL VOICE
CALL MUSIC|CALL VOICE()
CALL MUSIC|CALL VOICE COPY(@1,A%)
CALL MUSIC|CALL PITCH(409)
CALL MUSIC|CALL PITCH(410)
CALL MUSIC|CALL PITCH(459)
CALL MUSIC|CALL PITCH(460)
CALL MUSIC|CALL PITCH
CALL MUSIC|CALL PITCH()
CALL MUSIC|CALL TEMPER(0)
CALL MUSIC|CALL TEMPER(21)
CALL MUSIC|CALL TEMPER(22)
CALL MUSIC|CALL TEMPER
CALL MUSIC|CALL TRANSPOSE(-12799)
CALL MUSIC|CALL TRANSPOSE(12799)
CALL MUSIC|CALL TRANSPOSE(12800)
CALL MUSIC|CALL TRANSPOSE(-12800)
CALL MUSIC|CALL TRANSPOSE
CALL MUSIC|CALL BGM(0)
CALL MUSIC|CALL BGM(2)
CALL MUSIC|CALL BGM
CALL MUSIC|CALL PLAY(1,A)
CALL MUSIC|CALL PLAY(9,A)
CALL MUSIC|CALL PLAY(10,A)
CALL MUSIC|CALL PLAY(12,A)
CALL MUSIC|CALL PLAY(13,A)
CALL MUSIC|CALL PLAY(0)
CALL MUSIC|CALL PLAY
CALL MUSIC|CALL STOPM(1)
CALL MUSIC|CALL STOPM
CALL MUSIC|CALL AUDREG(56,0)
CALL MUSIC|CALL AUDREG(57,0)
CALL MUSIC|CALL AUDREG(0,256)
CALL MUSIC|CALL AUDREG(0,0,0)
CALL MUSIC|CALL AUDREG(0,0,1)
CALL MUSIC|CALL AUDREG(0)
CALL MUSIC|CALL AUDREG
CALL MUSIC|CALL MUSIC
CALL MUSIC|PLAY#0,"C"
CALL MUSIC|PLAY#1,"C"
CALL MUSIC|PLAY#2,"C"
CALL MUSIC|PLAY#3,"C"
CALL MUSIC|PLAY#4,"C"
CALL MUSIC|PLAY#2,"C","C","C","C","C","C","C","C","C"
CALL MUSIC|PLAY#2,"C","C","C","C","C","C","C","C","C","C"
CALL MUSIC|PLAY#2
CALL MUSIC|PLAY#2,
CALL MUSIC|PLAY#2,""
CALL MUSIC|PLAY"C"
CALL MUSIC|PLAY#2,"H"
CALL MUSIC|PLAY#2,"Z"
PLAY#2,"C"
PLAY#0,"C"
PLAY#1,"C"
DIM A%(15)|CALL MUSIC|CALL VOICE COPY(@1,A%)|CALL VOICE COPY(A%,@63)|CALL VOICE COPY(A%,@1)
CALL MUSIC|NEW|CALL STOPM|PRINT FRE(0)
CALL MUSIC|CLEAR|CALL STOPM|PRINT FRE(0)
CALL MUSIC|PLAY#2,"A"
CALL MUSIC|PLAY#2,"B"
CALL MUSIC|PLAY#2,"D"
CALL MUSIC|PLAY#2,"E"
CALL MUSIC|PLAY#2,"F"
CALL MUSIC|PLAY#2,"G"
CALL MUSIC|PLAY#2,"A#"
CALL MUSIC|PLAY#2,"A+"
CALL MUSIC|PLAY#2,"A-"
CALL MUSIC|PLAY#2,"B#"
CALL MUSIC|PLAY#2,"C-"
CALL MUSIC|PLAY#2,"E#"
CALL MUSIC|PLAY#2,"F-"
CALL MUSIC|PLAY#2,"C1"
CALL MUSIC|PLAY#2,"C64"
CALL MUSIC|PLAY#2,"C65"
CALL MUSIC|PLAY#2,"C0"
CALL MUSIC|PLAY#2,"C."
CALL MUSIC|PLAY#2,"C.."
CALL MUSIC|PLAY#2,"C..."
CALL MUSIC|PLAY#2,"I"
CALL MUSIC|PLAY#2,"J"
CALL MUSIC|PLAY#2,"K"
CALL MUSIC|PLAY#2,"L"
CALL MUSIC|PLAY#2,"M"
CALL MUSIC|PLAY#2,"N"
CALL MUSIC|PLAY#2,"O"
CALL MUSIC|PLAY#2,"P"
CALL MUSIC|PLAY#2,"Q"
CALL MUSIC|PLAY#2,"R"
CALL MUSIC|PLAY#2,"S"
CALL MUSIC|PLAY#2,"T"
CALL MUSIC|PLAY#2,"U"
CALL MUSIC|PLAY#2,"V"
CALL MUSIC|PLAY#2,"W"
CALL MUSIC|PLAY#2,"X"
CALL MUSIC|PLAY#2,"Y"
CALL MUSIC|PLAY#2,"L1"
CALL MUSIC|PLAY#2,"L64"
CALL MUSIC|PLAY#2,"L65"
CALL MUSIC|PLAY#2,"L0"
CALL MUSIC|PLAY#2,"N0"
CALL MUSIC|PLAY#2,"N96"
CALL MUSIC|PLAY#2,"N97"
CALL MUSIC|PLAY#2,"O1"
CALL MUSIC|PLAY#2,"O8"
CALL MUSIC|PLAY#2,"O9"
CALL MUSIC|PLAY#2,"O0"
CALL MUSIC|PLAY#2,"Q1"
CALL MUSIC|PLAY#2,"Q8"
CALL MUSIC|PLAY#2,"Q9"
CALL MUSIC|PLAY#2,"Q0"
CALL MUSIC|PLAY#2,"R1"
CALL MUSIC|PLAY#2,"R64"
CALL MUSIC|PLAY#2,"R65"
CALL MUSIC|PLAY#2,"R."
CALL MUSIC|PLAY#2,"S1"
CALL MUSIC|PLAY#2,"S0"
CALL MUSIC|PLAY#2,"M1"
CALL MUSIC|PLAY#2,"M65535"
CALL MUSIC|PLAY#2,"T32"
CALL MUSIC|PLAY#2,"T255"
CALL MUSIC|PLAY#2,"T256"
CALL MUSIC|PLAY#2,"T31"
CALL MUSIC|PLAY#2,"V0"
CALL MUSIC|PLAY#2,"V15"
CALL MUSIC|PLAY#2,"V16"
CALL MUSIC|PLAY#2,"@0"
CALL MUSIC|PLAY#2,"@63"
CALL MUSIC|PLAY#2,"@64"
CALL MUSIC|PLAY#2,"@"
CALL MUSIC|PLAY#2,"@V0"
CALL MUSIC|PLAY#2,"@V127"
CALL MUSIC|PLAY#2,"@V128"
CALL MUSIC|PLAY#2,"@V"
CALL MUSIC|PLAY#2,"Y0,0"
CALL MUSIC|PLAY#2,"Y56,0"
CALL MUSIC|PLAY#2,"Y57,0"
CALL MUSIC|PLAY#2,"Y0,256"
CALL MUSIC|PLAY#2,"Y0"
CALL MUSIC|PLAY#2,"<"
CALL MUSIC|PLAY#2,">"
CALL MUSIC|PLAY#2,"O8>"
CALL MUSIC|PLAY#2,"O1<"
CALL MUSIC|PLAY#2,"{CDE}4"
CALL MUSIC|PLAY#2,"{CDE}0"
CALL MUSIC|PLAY#2,"{CDE"
CALL MUSIC|PLAY#2,"{CDE}."
CALL MUSIC|PLAY#2,"{C}65"
CALL MUSIC|PLAY#2,"C&"
CALL MUSIC|PLAY#2,"C&D"
CALL MUSIC|PLAY#2,"&"
CALL MUSIC|PLAY#2,")"
CALL MUSIC|PLAY#2,"("
CALL MUSIC|PLAY#2,")3"
CALL MUSIC|PLAY#2,"(3"
CALL MUSIC|PLAY#2,")0"
CALL MUSIC|PLAY#2,"@W4"
CALL MUSIC|PLAY#2,"@W"
CALL MUSIC|PLAY#2,"@N4"
CALL MUSIC|PLAY#2,"@M"
CALL MUSIC|PLAY#2,"@H"
CALL MUSIC|PLAY#2,"@A"
CALL MUSIC|PLAY#2,"!C"
CALL MUSIC|PLAY#2,"B!"
CALL MUSIC|PLAY#2,"H!"
CALL MUSIC|PLAY#2,"S!"
CALL MUSIC|PLAY#2,"M!"
CALL MUSIC|PLAY#2,"C!"
CALL MUSIC|PLAY#2,"BSMCH!"
CALL MUSIC|PLAY#2,":"
CALL MUSIC|PLAY#2,"["
CALL MUSIC|PLAY#2,"L=A;"
CALL MUSIC|PLAY#2,"XA$;"
CALL MUSIC|PLAY#2,"=A;"
CALL MUSIC|PLAY#2,"C=A;"
CALL MUSIC|PLAY#2,"C,D"
CLS|DIM A%(16)|CALL MUSIC|CALL VOICE COPY(@1,@63)
CLS|DIM A%(16)|CALL MUSIC|CALL VOICE COPY(@63,@1)
CLS|DIM A%(16)|CALL MUSIC|CALL VOICE COPY(@1,A%(0))
CLS|DIM A%(16)|CALL MUSIC|CALL VOICE COPY(@1,A%())
CLS|DIM A%(31)|CALL MUSIC|CALL VOICE COPY(@1,@63)
CLS|DIM A%(31)|CALL MUSIC|CALL VOICE COPY(@63,@1)
CLS|DIM A%(31)|CALL MUSIC|CALL VOICE COPY(@1,A%(0))
CLS|DIM A%(31)|CALL MUSIC|CALL VOICE COPY(@1,A%())
CLS|DIM A%(31)|CALL MUSIC|CALL VOICE COPY(A%,@63)
CLS|DIM A%(31)|CALL MUSIC|CALL VOICE COPY(@63,A%)
CLS|DIM A%(31)|CALL MUSIC|CALL VOICE COPY(@1,A)
CLS|DIM A%(31)|CALL MUSIC|CALL VOICE COPY(@1,B%)
CLS|DIM A(7)|CALL MUSIC|CALL VOICE COPY(A%,@63)
CLS|DIM A(7)|CALL MUSIC|CALL VOICE COPY(@63,A%)
CLS|DIM A(7)|CALL MUSIC|CALL VOICE COPY(@1,A)
CALL MUSIC|CLS|DIM A%(7)|CALL VOICE COPY(@1,A%)
CALL MUSIC|CLS|DIM A%(8)|CALL VOICE COPY(@1,A%)
CALL MUSIC|CLS|DIM A%(14)|CALL VOICE COPY(@1,A%)
CALL MUSIC|CLS|DIM A%(15)|CALL VOICE COPY(@1,A%)
CALL MUSIC|CLS|DIM A%(16)|CALL VOICE COPY(@1,A%)
CALL MUSIC|CLS|DIM A%(30)|CALL VOICE COPY(@1,A%)
CALL MUSIC|CLS|DIM A%(31)|CALL VOICE COPY(@1,A%)
CALL MUSIC|CLS|DIM A%(32)|CALL VOICE COPY(@1,A%)
CALL MUSIC(1,0)|PLAY#2,"H4"
CALL MUSIC(1,0)|PLAY#2,"","H4"
CALL MUSIC(1,0)|PLAY#2,"","","H4"
CALL MUSIC(1,0)|PLAY#2,"","","","H4"
CALL MUSIC(1,0)|PLAY#2,"","","","","H4"
CALL MUSIC(1,0)|PLAY#2,"","","","","","H4"
CALL MUSIC(1,0,1)|PLAY#2,"H4"
CALL MUSIC(1,0,1)|PLAY#2,"","H4"
CALL MUSIC(1,0,1)|PLAY#2,"","","H4"
CALL MUSIC(1,0,1)|PLAY#2,"","","","H4"
CALL MUSIC(1,0,1)|PLAY#2,"","","","","H4"
CALL MUSIC(1,0,1)|PLAY#2,"","","","","","H4"
CALL MUSIC(1,0,1)|PLAY#2,"","","","","","","H4"
CALL MUSIC(1,0,1)|PLAY#2,"","","","","","","","H4"
CALL MUSIC(1,0,1)|PLAY#2,"","","","","","","","","H4"
CALL MUSIC(1,0,1)|PLAY#2,"","","","","","","","","","H4"
CALL MUSIC(1,0,1)|PLAY#2,"","","","","","","","","","","H4"
CALL MUSIC(1,0,1,1)|PLAY#2,"H4"
CALL MUSIC(1,0,1,1)|PLAY#2,"","H4"
CALL MUSIC(1,0,1,1)|PLAY#2,"","","H4"
CALL MUSIC(1,0,1,1)|PLAY#2,"","","","H4"
CALL MUSIC(1,0,1,1)|PLAY#2,"","","","","H4"
CALL MUSIC(1,0,1,1)|PLAY#2,"","","","","","H4"
CALL MUSIC(1,0,1,1)|PLAY#2,"","","","","","","H4"
CALL MUSIC(1,0,1,1)|PLAY#2,"","","","","","","","H4"
CALL MUSIC(1,0,1,1)|PLAY#2,"","","","","","","","","H4"
CALL MUSIC(1,0,1,1)|PLAY#2,"","","","","","","","","","H4"
CALL MUSIC(1,0,1,1)|PLAY#2,"","","","","","","","","","","H4"
CALL MUSIC(1,0,2,1)|PLAY#2,"H4"
CALL MUSIC(1,0,2,1)|PLAY#2,"","H4"
CALL MUSIC(1,0,2,1)|PLAY#2,"","","H4"
CALL MUSIC(1,0,2,1)|PLAY#2,"","","","H4"
CALL MUSIC(1,0,2,1)|PLAY#2,"","","","","H4"
CALL MUSIC(1,0,2,1)|PLAY#2,"","","","","","H4"
CALL MUSIC(1,0,2,1)|PLAY#2,"","","","","","","H4"
CALL MUSIC(1,0,2,1)|PLAY#2,"","","","","","","","H4"
CALL MUSIC(1,0,2,1)|PLAY#2,"","","","","","","","","H4"
CALL MUSIC(1,0,2,1)|PLAY#2,"","","","","","","","","","H4"
CALL MUSIC(1,0,2,1)|PLAY#2,"","","","","","","","","","","H4"
CALL MUSIC(1,0,1,1,1,1,1,1)|PLAY#2,"H4"
CALL MUSIC(1,0,1,1,1,1,1,1)|PLAY#2,"","H4"
CALL MUSIC(1,0,1,1,1,1,1,1)|PLAY#2,"","","H4"
CALL MUSIC(1,0,1,1,1,1,1,1)|PLAY#2,"","","","H4"
CALL MUSIC(1,0,1,1,1,1,1,1)|PLAY#2,"","","","","H4"
CALL MUSIC(1,0,1,1,1,1,1,1)|PLAY#2,"","","","","","H4"
CALL MUSIC(1,0,1,1,1,1,1,1)|PLAY#2,"","","","","","","H4"
CALL MUSIC(1,0,1,1,1,1,1,1)|PLAY#2,"","","","","","","","H4"
CALL MUSIC(1,0,1,1,1,1,1,1)|PLAY#2,"","","","","","","","","H4"
CALL MUSIC(1,0,1,1,1,1,1,1)|PLAY#2,"","","","","","","","","","H4"
CALL MUSIC(1,0,1,1,1,1,1,1)|PLAY#2,"","","","","","","","","","","H4"
CALL MUSIC|PLAY#2,"","","","C"
CALL MUSIC|PLAY#2,"","","","","C"
CALL MUSIC|PLAY#2,"","","","","","C"
CALL MUSIC(0,0,1,1,1)|PLAY#2,"","","","","","C"
CALL MUSIC(0,0,1,1,1)|PLAY#2,"","","","","","","C"
CALL MUSIC(0,0,1,1,1)|PLAY#2,"","","","","","","","C"
CALL MUSIC(0,0,2)|PLAY#2,"","","","C"
CALL MUSIC(0,0,2)|PLAY#2,"","","","","C"
CALL MUSIC(0,0,2)|PLAY#2,"","","","","","C"
CALL MUSIC(0,0,9)|PLAY#2,"","","","C"
CALL MUSIC(0,0,9)|PLAY#2,"","","","","C"
CALL MUSIC(0,0,1,1,1,1,1,1,1,1,1)|PLAY#2,"","","","","","","","","","","C"
CALL MUSIC(0,0,1,1,1,1,1,1,1,1,1)|PLAY#2,"","","","","","","","","","","","C"
CALL MUSIC(0,0,1,1,1,1,1,1,1,1,1)|PLAY#2,"","","","","","","","","","","","","C"
CALL MUSIC(1,0)|PLAY#2,"BSMCH4"
CALL MUSIC(1,0)|PLAY#2,"B!"
CALL MUSIC(1,0)|PLAY#2,"BS!4"
CALL MUSIC(1,0)|PLAY#2,"B!S4"
CALL MUSIC(1,0)|PLAY#2,"V16"
CALL MUSIC(1,0)|PLAY#2,"@A15"
CALL MUSIC(1,0)|PLAY#2,"@A16"
CALL MUSIC(1,0)|PLAY#2,"@A15B4"
CALL MUSIC(1,0)|PLAY#2,"V8B4"
CALL MUSIC(1,0)|PLAY#2,"@V127"
CALL MUSIC(1,0)|PLAY#2,"R4"
CALL MUSIC(1,0)|PLAY#2,"R65"
CALL MUSIC(1,0)|PLAY#2,"T31"
CALL MUSIC(1,0)|PLAY#2,"Y0,0"
CALL MUSIC(1,0)|PLAY#2,"X"
CALL MUSIC(1,0)|PLAY#2,"D"
CALL MUSIC(1,0)|PLAY#2,"A"
CALL MUSIC(1,0)|PLAY#2,"G"
CALL MUSIC(1,0)|PLAY#2,"L4"
CALL MUSIC(1,0)|PLAY#2,"O4"
CALL MUSIC(1,0)|PLAY#2,"N1"
CALL MUSIC(1,0)|PLAY#2,"@1"
CALL MUSIC(1,0)|PLAY#2,"Q4"
CALL MUSIC(1,0)|PLAY#2,"M1"
CALL MUSIC(1,0)|PLAY#2,"."
CALL MUSIC(1,0)|PLAY#2,"B."
CALL MUSIC(1,0)|PLAY#2,"B4."
CALL MUSIC(1,0)|PLAY#2,"B0"
CALL MUSIC(1,0)|PLAY#2,"B33"
CALL MUSIC(1,0)|PLAY#2,"B64"
CALL MUSIC(1,0)|PLAY#2,"B65"
CALL MUSIC(1,0)|PLAY#2,"{B}4"
CALL MUSIC(1,0)|PLAY#2,"<"
CALL MUSIC(1,0)|PLAY#2,"&"
CALL MUSIC(1,0)|PLAY#2,"B!4"
CALL MUSIC(1,0)|PLAY#2,"V8!"
CALL MUSIC(1,0)|PLAY#2,"BB4"
A=5|CALL MUSIC|PRINT A
CLEAR 500|CALL MUSIC|PRINT FRE("")
10 A=5:CALL MUSIC:PRINT A|20 PRINT 7|RUN
10 GOSUB 20:PRINT 1:END|20 CALL MUSIC:RETURN|RUN
10 FOR I=1 TO 2:CALL MUSIC:NEXT:PRINT 9|RUN
CALL MUSIC|A=5|CALL MUSIC|PRINT A;FRE(0)
CLEAR 200,&HD000|CALL MUSIC|PRINT FRE(0)
CLEAR 200,&H8100|CALL MUSIC|PRINT FRE(0)
CLEAR 200,&H8500|CALL MUSIC|PRINT FRE(0)
CALL MUSIC|PRINT HEX$(PEEK(&HFC4A)+256*PEEK(&HFC4B))
PRINT HEX$(PEEK(&HFC4A)+256*PEEK(&HFC4B))
MAXFILES=3|CALL MUSIC|OPEN"CRT:"FOR OUTPUT AS#3|PRINT FRE(0)
CALL MUSIC|CALL PLAY(0,A):PRINT A
CALL MUSIC|PLAY#2,"T32L1CCCCC":CALL PLAY(0,A):CALL PLAY(1,B):CALL PLAY(2,D):PRINT A;B;D
CALL MUSIC|PLAY#2,"","T32L1CCC":CALL PLAY(0,A):CALL PLAY(1,B):CALL PLAY(2,D):PRINT A;B;D
CALL MUSIC|PLAY#2,"T32L1CCC":PRINT PLAY(0);PLAY(1)
CALL MUSIC|PLAY"T32L1CCC":CALL PLAY(0,A):PRINT PLAY(0);A
CALL MUSIC|PLAY#2,"","","","T32L1CCC":CALL PLAY(0,A):PRINT PLAY(0);A
CALL MUSIC|PLAY#2,"T32L1CCC":CALL STOPM:CALL PLAY(0,A):PRINT A
CALL MUSIC|PLAY#2,"T32L1CCC":BEEP:CALL PLAY(0,A):PRINT A
CALL MUSIC|CALL PLAY(0,A$)
CALL MUSIC|CALL PLAY(0,A%):PRINT A%
CALL MUSIC|CALL PLAY(0,1)
CALL MUSIC|CALL BGM(0):TIME=0:PLAY#2,"T255L4CC":PRINT TIME
CALL MUSIC|CALL BGM(1):TIME=0:PLAY#2,"T255L4CC":PRINT TIME
CALL MUSIC|TIME=0:PLAY#2,"T255L4CC":PRINT TIME
CALL MUSIC|CALL BGM(0):TIME=0:PLAY"T255L4CC":PRINT TIME
CALL MUSIC|CALL VOICE(@1.5)
CALL MUSIC|CALL PITCH(440,1)
CALL MUSIC|CALL PITCH(440,440)
CALL MUSIC|CALL VOICE(@A)
CALL MUSIC|CALL VOICE("A")
CALL MUSIC|CALL AUDREG(-1,0)
CALL MUSIC|CALL TRANSPOSE("A")
CALL MUSIC|CALL MUSICX
CALL MUSIC|CALL MUSIC X
CALL MUSIC|CALL STOPM:PRINT 5
CALL MUSIC|SCREEN 0:CALL STOPM
CALL MUSIC|PLAY#2,A$
CALL MUSIC|PLAY#2,1
CALL MUSIC|PLAY#2,"C";
CALL MUSIC|PLAY#2;"C"
CALL MUSIC|PLAY#A+2,"C"
CALL MUSIC|PLAY#2.5,"C"
CALL MUSIC|PLAY#256,"C"
CALL MUSIC|PLAY#"A","C"
CALL MUSIC|PLAY#-1,"C"
CALL MUSIC|A=2:PLAY#A,"C":PRINT 5
CALL MUSIC|A$="CDE":PLAY#2,"XA$;C":PRINT 5
CALL MUSIC|A=70:PLAY#2,"L=A;"
CALL MUSIC|A=8:PLAY#2,"L=A;C"
CALL MUSIC|PLAY#2,STRING$(200,"C"):PRINT 5
'''.strip().splitlines()]
PARTS = 3
TCL = r"""
set throttle off
set ::f [open {%s} w]; set ::i 0
proc empty {} { expr {[debug read memory 0xF3F8] == [debug read memory 0xF3FA] && [debug read memory 0xF3F9] == [debug read memory 0xF3FB]} }
proc go {k} { set c [lindex $::c $::i]
  if {$k >= [llength $c]} { after time 3 cap; return }
  if {![empty]} { after time 0.1 "go $k"; return }
  set s {}; foreach b [lindex $c $k] { append s [format %%c $b] }; __key $s; after time 0.35 "go [expr {$k + 1}]" }
proc cap {} { puts $::f "@@$::i"; puts $::f [get_screen]; incr ::i; if {$::i >= [llength $::c]} { puts $::f "@@END"; close $::f; exit }; loadstate %s; after time 0.2 {go 0} }
after time 13 {__key "\r"}
after time 17 {__key "SCREEN 0:WIDTH 40:KEY OFF:CLS\r"}
after time 19 {savestate %s; go 0}
"""


def part(job):
    machine, cases = job
    td = tempfile.mkdtemp(prefix="fmstmt_")
    st, out, script = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl")
    with open(script, "w") as f:
        f.write(omsx_repl.key_proc() + "\nset ::c {}\n")
        for case in cases:
            keys = [b[i:i + 30] for b in ((x + "\r").encode() for x in case) for i in range(0, len(b), 30)]
            f.write("lappend ::c {" + " ".join("{" + " ".join(map(str, k)) + "}" for k in keys) + "}\n")
        f.write(TCL % (out, st, st))
    name, _, ext = machine.partition("+")
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", name, *(["-ext", ext] if ext else []),
                                           "-command", "set renderer none; set sound_driver null", "-script", script], out, 200)
    got = []
    for block, case in zip(re.split(r"@@\d+\n", text)[1:], cases, strict=True):
        text = "\n".join(x.rstrip() for x in block.split("\n") if x.strip())
        for line in case:                                    # what was typed, folded at 40 as the screen does, is not part of the answer
            folded = "\n".join(line[i:i + 40].rstrip() for i in range(0, len(line), 40))
            text = text.replace(folded, "", 1)
        got.append(" / ".join(x.strip() for x in text.split("\n") if x.strip() not in ("", "Ok", "ZB")) or "-")
    return got


def rows(machine, ex):
    return [g for r in ex.map(part, [(machine, CASES[i::PARTS]) for i in range(PARTS)]) for g in [r]]


def answers(machine, ex):
    parts, out = rows(machine, ex), [""] * len(CASES)
    for i, p in enumerate(parts): out[i::PARTS] = p
    return [f"{' | '.join(c)}  => {a}" for c, a in zip(CASES, out, strict=True)]


if __name__ == "__main__":
    check, machines = "--check" in sys.argv, [a for a in sys.argv[1:] if not a.startswith("-")]
    with concurrent.futures.ThreadPoolExecutor(4) as ex: res = {m: answers(m, ex) for m in machines}
    if not check:
        print("# command: python3 evidence/fmstmt_probe.py " + " ".join(machines))
        print("# the first machine in full; of the others only the answers that differ (the free memory of BASIC does by itself)")
        for m in machines:
            print(f"== {m}\n" + "\n".join(r for r, a in zip(res[m], res[machines[0]], strict=True) if m == machines[0] or r != a))
        sys.exit(0)
    want = open(OUT).read().split("== ")[1].split("\n")[1:len(CASES) + 1]
    bad = 0
    for m in machines:
        diff = [(w, g) for w, g in zip(want, res[m], strict=True) if w != g and "FRE(" not in w]
        bad += len(diff)
        print(f"{m}: {len(want)} cases beside the FS-A1WSX, {len(diff)} different")
        for w, g in diff: print(f"   want {w}\n   got  {g.split('  => ')[-1]}")
    sys.exit(1 if bad else 0)
