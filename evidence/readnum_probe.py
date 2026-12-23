#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""READ, VAL and INPUT of numbers, spelled in many ways, into simple variables and array elements: the VG-8020 against zerobas.

CLEAN-ROOM: typed BASIC programs, compared by what they print.

    python3 -u evidence/readnum_probe.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import omsx_repl  # noqa: E402

V=["0","7","12","999","9999","10000","32767","32768","-5","+5","-9999","- 5"," 42","42 ","4 2","007","0000","00012","1E2","1.5",".5","12X","&H1F","-","", "9 9","-0","5-","1:2"]
prog=["10 FORI=1TO"+str(len(V))+":READA$:A=VAL(A$):PRINTA;:NEXT","20 PRINT:RESTORE 100:FORI=1TO11:READB%:PRINTB%;:NEXT","30 RESTORE 100:FORI=1TO11:READB:PRINTB;:NEXT",
 "40 DATA "+",".join('"'+v+'"' if v not in ("","-") else v for v in V[:15]),"50 DATA "+",".join('"'+v+'"' for v in V[15:]),"100 DATA 0,7,-12,999,+9999,32767,-9999, 42 ,4 2,007,-0","RUN"]
C=[prog,["10 READA%:PRINTA%","20 DATA 99999","RUN"],["10 READA%:PRINTA%","20 DATA 12X","RUN"],["10 READA%:PRINTA%",'20 DATA "5"',"RUN"],["10 READA,B:PRINTA;B","20 DATA 5","RUN"],["10 READA:PRINTA","20 DATA","RUN"],["10 READA,B$,C:PRINTA;B$;C","20 DATA 1,,3","RUN"],["10 INPUTA:PRINTA*2","RUN","1234"],["10 INPUTA:PRINTA*2","RUN","12a","-77"],["10 FORI=0TO2:READA$(I):PRINTA$(I);:NEXT",'20 DATA 4,"5,5",ab c',"RUN"],["10 DEFSTRB:FORI%=0TO1:READB(I%),C(I%),D%(I%):PRINTB(I%);C(I%);D%(I%);:NEXT","20 DATA x,1.5,7,y,22,8.6","RUN"],["10 N$=\"1\":READA(VAL(N$)),B$(LEN(N$)):PRINTA(1);B$(1)","20 DATA 9,z","RUN"],["10 INPUTA$(1),B(1):PRINTA$(1);B(1)","RUN","q,3"],["10 DIMA%(2):FORI=0TO2:READA%(I):PRINTA%(I);:NEXT","20 DATA 4,55,666","RUN"]]
R=[[" ".join((r or "").split())[-420:].replace("ZB","Ok") for r in omsx_repl.run_cases(m,[("direct",c) for c in C],batch=False,run_gap=7.0)] for m in ("Philips_VG_8020","zerobas_MSX1_EU")]
for c,a,b in zip(C,*R): print(("SAME " if a==b else f"DIFF\n VG {a}\n ZB {b}\n ")+c[0][:90])
