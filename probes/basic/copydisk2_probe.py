#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What COPY does on MSX2 and up between a disk file and video memory or an array: the error, the bytes of VRAM it changes, or
the words it leaves in an array.

CLEAN-ROOM: black box, the way probes/basic/vdpstmt2_probe.py does it (that file has the code; probes/basic/copystmt2_probe.py is the
part without a disk). Each run has a copy of our own empty disk (make disk/empty720.dsk).

usage: copydisk2_probe.py [--only TEXT] [MACHINE ...]
       copydisk2_probe.py --check MACHINE     that machine against the reference answers in copydisk2_probe.out; exit 1 on a difference
"""
import os
import copystmt2_probe as C
V = C.V

S = lambda m: f"DIM A%(99),B%(3),C!(40),D#(20):SCREEN {m}|"
F = S(5); P = F + 'COPY(0,0)-(5,3)TO"A.PIC":'; A = F + 'COPY(0,0)-(5,3)TO A%:'
T = [P + 'COPY"A.PIC"' + x for x in ("TO(20,20)", ",0TO(20,20)", ",1TO(20,20)", ",2TO(20,20)", ",3TO(20,20)", ",4TO(20,20)", ",TO(20,20)", "TO(20,20),1", "TO(20,20),0,XOR", "TO(20,20),0,TPSET", "TO(20,20),0,XOR,1", "TO(253,20)", "TO(20,210)", "TO(-2,20)", "TO", "", "TO STEP(1,1)", "TO@(1,1)", "TO(21,21)", "X TO(20,20)")]
T += [P + x for x in ('COPY"A.PIC"TO A%:A=A%(0)+A%(1)*100', 'COPY"A.PIC"TO A%:A=A%(2)', 'COPY"A.PIC"TO A%:A=A%(7)', 'COPY"A.PIC"TO A%:A=A%(8)', 'COPY"A.PIC"TO B%', 'COPY"A.PIC"TO C!:A=C!(0)', 'COPY"A.PIC"TO D#:COPY D#TO(20,20)', 'COPY"A.PIC"TO E%', 'COPY"A.PIC"TO E$', 'COPY"A.PIC"TO A%,1', 'COPY"A.PIC",1TO A%', 'COPY"A.PIC"TO A%(0)',
                              'COPY"A.PIC"TO"B.PIC":COPY"B.PIC"TO(20,20)', 'COPY"A.PIC"TO"B.PIC",1', 'COPY"A.PIC",1TO"B.PIC"', 'Z$="A.PIC":COPY Z$TO(20,20)', 'Z$="A":COPY Z$+".PIC"TO(20,20)', 'COPY("A.PIC")TO(20,20)', 'Z$="A.PIC":COPY(Z$)TO(20,20)', 'COPY"NO.PIC"TO(20,20)', 'COPY"NO.PIC"TO A%', 'COPY"A.PIC"TO(20,20),9', 'COPY"*.PIC"TO(20,20)',
                              'COPY"a.pic"TO(20,20)', 'COPY"A:A.PIC"TO(20,20)', 'COPY"Q:A.PIC"TO(20,20)', 'COPY"CAS:A"TO(20,20)', 'COPY""TO(20,20)', 'COPY"A.PIC"TO 5', 'COPY"A.PIC"5', 'COPY 5 TO"A.PIC"', 'COPY LEFT$("A.PICX",5)TO(20,20)', 'OPEN"A.PIC"FOR INPUT AS#1:A=LOF(1)', 'COPY"A.PIC"TO(300,20)', 'COPY"A.PIC"TO("A",20)', 'SCREEN 2:COPY"A.PIC"TO(0,0)', 'SCREEN 8:COPY"A.PIC"TO(0,0)')]
T += [F + "COPY(0,0)-(5,3)" + x for x in (',1TO"A.PIC":COPY"A.PIC"TO(20,20)', ',4TO"A.PIC"', 'TO"A.PIC",1', 'TO"A.PIC"X', 'TO"Q:A.PIC"', 'TO""', 'TO"*.PIC"', 'TO"CAS:A"', 'TO"A"+".PIC":COPY"A.PIC"TO(20,20)', 'TO Z$', 'TO"A.PIC"TO"B.PIC"', 'TO"A.B.C"')]
T += [F + 'COPY(5,3)-(0,0)TO"A.PIC":COPY"A.PIC"TO(20,20)', F + 'COPY(-3,0)-(5,3)TO"A.PIC":COPY"A.PIC"TO(20,20)', F + 'COPY(250,0)-(300,1)TO"A.PIC":OPEN"A.PIC"FOR INPUT AS#1:A=LOF(1)', F + 'COPY(0,0)-(99,40)TO"A.PIC":COPY"A.PIC"TO(20,90)', F + 'COPY(0,0)-(4,4)TO"A.PIC":OPEN"A.PIC"FOR INPUT AS#1:A=LOF(1)', F + 'COPY(0,0)-(4,4)TO"A.PIC":COPY"A.PIC"TO(20,20)', 'SCREEN 2|COPY(0,0)-(5,3)TO"A.PIC"']
T += [A + x for x in ('COPY A%TO"A.PIC":COPY"A.PIC"TO(20,20)', 'COPY A%TO"A.PIC":OPEN"A.PIC"FOR INPUT AS#1:A=LOF(1)', 'COPY A%,1TO"A.PIC"', 'COPY A%,0TO"A.PIC"', 'COPY A%TO"A.PIC",1', 'COPY A%TO"Q:A"', 'COPY A%TO Z$')]
T += [F + x for x in ('COPY A%TO"A.PIC":OPEN"A.PIC"FOR INPUT AS#1:A=LOF(1)', 'COPY E%TO"A.PIC"', 'COPY E$TO"A.PIC"', 'COPY D#TO"A.PIC":OPEN"A.PIC"FOR INPUT AS#1:A=LOF(1)', 'OPEN"B.TXT"FOR OUTPUT AS#1:PRINT#1,"HI":CLOSE:COPY"B.TXT"TO A%:A=A%(0)', 'OPEN"B.TXT"FOR OUTPUT AS#1:PRINT#1,"HI":CLOSE:COPY"B.TXT"TO(20,20)')]
T += [f + 'COPY(1,0)-(5,3)TO"A.PIC":COPY"A.PIC"' + x for f in (S(6), S(7), S(8)) for x in ("TO(21,20)", ",3TO(21,20),0,OR", "TO A%:A=A%(2)")]

if __name__ == "__main__":
    assert len(set(T)) == len(T), [t for t in T if T.count(t) > 1]
    V.NAME = "copydisk2_probe"; V.TESTS = T; V.LEFT = {"VRAM": [t for t in T if t.endswith("XOR,1")]}; V.GAP = 14; V.WIPE = True; V.FILL = range(12)
    V.DISK = os.path.join(V.ROOT, "disk", "empty720.dsk"); V.PRE = 'SCREEN 0:CLOSE:'
    V.main()
