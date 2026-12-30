#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of SPRITE and PUT SPRITE (docs/keywords/SPRITE.md; docs/spec-method.md §3a): one BASIC program, from a disk's AUTOEXEC.BAS or a tape, with
ON ERROR. Each case starts in SCREEN 2 with sprites of 8 by 8, or with the SCREEN that it begins with, and
with 0 as the x of the planes 0, 1, 3 and 31. What is kept: the error, V (-1 before), V$ as hex, the last point, the
drawing colour, the state of the trap, and every byte of the two sprite tables that the case changes.

    python3 probes/basic/spec/kspr.py [set|get|put|...]     both machines, into scratch/KSS_run1.out, and where they differ

Clean room: our own BASIC and routines of our own that call the published LDIRMV and LPTOUT, for the sprite tables only; the printer out.
"""
import re
import sys

import kdev
import kgfx
from kgfx import MACHINES, NS, ROOT, basrun, kauto, os  # noqa: F401

RUN = "KSS_run1.out"
PART = 40
WORDS = kdev.WORDS
S8, P = '"ABCDEFGH"', "PUTSPRITE"
CASES = {"SPRITE": [("set", x) for x in (f"SPRITE$(0)={S8}", f"SPRITE$(1)={S8}", f"SPRITE$(255)={S8}", f"SPRITE$(1.9)={S8}", 'SPRITE$(0)="AB"', 'SPRITE$(0)="ABCDEFGHIJ"', f'SPRITE$(0)={S8}:SPRITE$(0)="AB"', f'SPRITE$(0)={S8}:SPRITE$(0)=""',
                                          "SPRITE$(0)=A$", 'SPRITE$(0)=A$+"XYZ"', "SPRITE$(0)=STRING$(8,255)", f"SCREEN2,1:SPRITE$(1)={S8}", f"SCREEN2,2:SPRITE$(0)={S8}", f"SCREEN2,2:SPRITE$(1)={S8}+{S8}+{S8}+{S8}+{S8}", f"SCREEN2,3:SPRITE$(63)={S8}",
                                          f"SCREEN1:SPRITE$(1)={S8}", f"SCREEN3:SPRITE$(1)={S8}", f"SCREEN1,2:SPRITE$(1)={S8}", f"SPRITE$(0)={S8}:SPRITE$(3)=SPRITE$(0)")]
         + [("get", x) for x in (f"SPRITE$(1)={S8}:V$=SPRITE$(1)", "V$=SPRITE$(9)", 'SPRITE$(1)="AB":V$=SPRITE$(1)', "SCREEN2,2:V$=SPRITE$(9)", 'SCREEN2,2:SPRITE$(1)="AB":V$=SPRITE$(1)', 'SCREEN2,2:SPRITE$(65)="AB":V$=SPRITE$(1)',
                                 'SPRITE$(1)="AB":V=LEN(SPRITE$(1))', 'SPRITE$(1)="AB":V$=MID$(SPRITE$(1),2,3)', 'SPRITE$(1)="AB":V$=SPRITE$(1)+"X"', "SCREEN0:V=LEN(SPRITE$(1))", "SCREEN0,2:V=LEN(SPRITE$(1))", 'SPRITE$(1)="AB":V$=SPRITE$ (1)',
                                 'SPRITE$(1)="AB":V=2+(SPRITE$(1)>"AB")', 'SPRITE$(1)="AB":V=VAL(SPRITE$(1))')]
         + [("beyond", x) for x in (f"SCREEN2,2:SPRITE$(63)={S8}:V=VPEEK(&H3FE1)", f"SCREEN2,2:SPRITE$(64)={S8}", f"SCREEN2,2:SPRITE$(64)={S8}:V=VPEEK(1)", f"SCREEN2,2:SPRITE$(255)={S8}:V=VPEEK(&H17E2)",
                                    f"SCREEN2,2:SPRITE$(65)={S8}:V$=SPRITE$(65)", f"SCREEN2,3:SPRITE$(66)={S8}:V=VPEEK(&H43)")]
         + [("size", x) for x in ("SCREEN2,2:SCREEN2:V=LEN(SPRITE$(1))", 'SCREEN2,2:SPRITE$(1)="AB":SCREEN2:V$=SPRITE$(1)', "SCREEN2,1:V=LEN(SPRITE$(1))", "SCREEN2,3:V=LEN(SPRITE$(1))", "SCREEN1,2:SCREEN3:V=LEN(SPRITE$(1))",
                                  "SCREEN2,2:SCREEN0:SCREEN2:V=LEN(SPRITE$(1))",
                                  f"{P}0,(10,20),5,3:SCREEN2", f"{P}0,(-10,20),5,3:SCREEN2,0", "COLOR3:SCREEN2:COLOR15", f"SPRITE$(0)={S8}:SCREEN2", f"SPRITE$(0)={S8}:SCREEN2,0", "SCREEN2,2")]
         + [("place", f"{P}0,(10,20),5,3")] + [("place", x) for x in (f"{P}31,(10,20),5,3", f"{P}0,(10,20)", f"{P}0,(0,0),5,3", f"{P}0,(0,1),5,3", f"{P}0,(255,191),5,3", f"{P}0,(256,20),5,3", f"{P}0,(300,300),5,3", f"{P}0,(-1,20),5,3",
                                                                       f"{P}0,(-32,20),5,3", f"{P}0,(-33,20),5,3", f"{P}0,(-300,20),5,3", f"{P}0,(10,-5),5,3", f"{P}0,(10,-300),5,3", f"{P}0,(10,208),5,3", f"{P}0,(10,209),5,3", f"{P}0,(32767,-32768),5,3",
                                                                       f"{P}0,(-5,20),5,3:{P}0,(5,20),5,3", f"{P}0,(-5,20),5,3:{P}0,,6", f"{P}0,(-5,20),5,3:{P}0,(5,20)", f"{P}0,(5,20),5,3:{P}0,(-5,20)", f"{P}0,(-5,20),16", f"{P}0,(-5,20),", f"{P}0,(-5,20),5,3:{P}0,(5,20),16", f"{P}0,@(10,20),5,3", f"{P}0,STEP(3,4),5,3",
                                                                       f"{P}0,(10,20):{P}1,STEP(3,4)", f"{P}0,(10,20),5:LINE-(12,20)", f"{P} 0 , ( 10 , 20 ) , 5 , 3", f"{P}0,(10.9,20.9),5.9,3.9", f"{P}(0),(10,20),(5),(3)")]
         + [("left", x) for x in (f"{P}0,(10,20),5,3:{P}0,(30,40)", f"{P}0,(10,20),5,3:{P}0,,6", f"{P}0,(10,20),5,3:{P}0,,,9", f"{P}0,(10,20),5,3:{P}0,,6,9", f"{P}0,(10,20),5,3:{P}0,(30,40),,9", f"{P}0,,,", f"{P}0,(10,20),", f"{P}0,(10,20),,",
                                   f"{P}0,(10,20),5,", f"{P}0,", f"{P}0", f"{P}0,,")]
         + [("pattern", x) for x in (f"{P}0,(10,20),5,255", f"{P}0,(10,20),5,256", f"SCREEN2,2:{P}0,(10,20),5,3", f"SCREEN2,2:{P}0,(10,20),5,63", f"SCREEN2,2:{P}0,(10,20),5,64", f"SCREEN2,3:{P}0,(10,20),5,1", f"SCREEN2,1:{P}0,(10,20),5,64")]
         + [("mode", x) for x in (f"SCREEN1:{P}0,(10,20),5,3", f"SCREEN3:{P}0,(10,20),5,3", f"SCREEN0:{P}0,(10,20),5,3", f"SCREEN0:{P}99,(10,20),5,3", f"SCREEN0:{P}", f"SCREEN0:SPRITE$(0)={S8}", f"SCREEN0:SPRITE$(300)={S8}", "SCREEN0:SPRITE$(0)=5", "SCREEN0:SPRITEON",
                                  "SCREEN0:SPRITE$")]
         + [("state", x) for x in ("SPRITEON", "SPRITEOFF", "SPRITESTOP", "SPRITEON:SPRITEOFF", "SPRITEON:SPRITESTOP", "SPRITESTOP:SPRITEON", "SPRITESTOP:SPRITEOFF", "SPRITEON:SPRITEON", "SPRITE ON", "GOSUB55:SPRITEON:GOSUB50", "GOSUB55:SPRITESTOP:GOSUB50",
                                   "GOSUB55:GOSUB50", "GOSUB55:SPRITEON:SPRITESTOP:GOSUB50", "SPRITEON:GOSUB50")]
         + [("event", x) for x in ("ONSPRITEGOSUB40:SPRITEON:GOSUB55:GOSUB50:V=2+(H>4)", "ONSPRITEGOSUB40:GOSUB55:GOSUB50:V=H", "ONSPRITEGOSUB40:SPRITEON:GOSUB50:V=H", "SPRITEON:GOSUB55:GOSUB50:V=H", "ONSPRITEGOSUB40:SPRITESTOP:GOSUB55:GOSUB50:V=H",
                                   "ONSPRITEGOSUB40:SPRITEON:SPRITESTOP:GOSUB55:GOSUB50:V=H", "ONSPRITEGOSUB40:SPRITEON:SPRITESTOP:GOSUB55:GOSUB50:SPRITEON:SPRITEOFF:V=H", "ONSPRITEGOSUB40:SPRITESTOP:GOSUB55:GOSUB50:SPRITEON:SPRITEOFF:V=H",
                                   "ONSPRITEGOSUB40:SPRITEON:GOSUB55:SPRITEOFF:H=0:GOSUB50:V=H", "ONSPRITEGOSUB40:ONSPRITEGOSUB:SPRITEON:GOSUB55:GOSUB50:V=H",
                                   "ONSPRITEGOSUB40:SPRITEON:SPRITESTOP:GOSUB55:GOSUB50:PUTSPRITE1,(99,99):GOSUB50:SPRITEON:GOSUB50:V=H", "ONSPRITEGOSUB40:SPRITEON:SPRITESTOP:GOSUB55:GOSUB50:PUTSPRITE1,(99,99):GOSUB50:SPRITEON:V=H",
                                   "ONSPRITEGOSUB40:SPRITESTOP:GOSUB55:GOSUB50:PUTSPRITE1,(99,99):GOSUB50:SPRITEON:GOSUB50:V=H", "SPRITEON:GOSUB55:GOSUB50:PUTSPRITE1,(99,99):GOSUB50:ONSPRITEGOSUB40:GOSUB50:V=H",
                                   "SPRITEON:GOSUB55:GOSUB50:PUTSPRITE1,(99,99):GOSUB50:ONSPRITEGOSUB40:SPRITEON:GOSUB50:V=H")]
         + [("number", f"SPRITE$({x})={S8}") for x in ("255.9", *WORDS)] + [("number", f"V$=SPRITE$({x})") for x in WORDS] + [("number", f"{P}{x},(9,9),5,3") for x in ("31.9", "32", *WORDS)]
         + [("number", f"{P}0,({x},9),5,3") for x in WORDS if x not in ("255", "256")] + [("number", f"{P}0,(9,{x}),5,3") for x in WORDS if x not in ("255", "256")] + [("number", f"{P}0,(9,9),{x},3") for x in ("0", "15", "15.9", "16", *WORDS)]
         + [("number", f"{P}0,(9,9),5,{x}") for x in WORDS] + [("number", x) for x in ("SPRITE$(0)=5", "SPRITE$(0)=A%", "V=SPRITE$(0)", "SPRITE$(0)=1/0")]
         + [("form", x) for x in ("SPRITE", "SPRITE$", "SPRITE$=A$", "SPRITE$(0)", "SPRITE$(0)=", "SPRITE$0=A$", "SPRITE$()=A$", "SPRITE$(0,0)=A$", "SPRITE$(0=A$", "SPRITE$(0)=A$,", "SPRITE$(0)=A$X", "SPRITE$(0)A$", "SPRITE(0)=A$", "SPRITEX", "SPRITE1",
                                  "SPRITEON1", "SPRITEOFF,", "SPRITEONOFF", "V$=SPRITE$", "V$=SPRITE$()", "V$=SPRITE$(0", "V$=SPRITE", "V$=SPRITE$ 0", "LETSPRITE$(0)=A$", "PUTSPRITE", f"{P},(9,9)", f"{P}(9,9)", f"{P}0(9,9)", f"{P}0,9,9", f"{P}0,(9)", f"{P}0,(9,9",
                                  f"{P}0,(9,9)5", f"{P}0,(9,9),5 3", f"{P}0,(9,9),5,3,", f"{P}0,(9,9),5,3,1", f"{P}0,(9,9),5,3X", f"{P}0,(9,9)X", f"{P}$0,(9,9)", f"{P}0,STEP9,9", f"{P}0,(,9)", f"{P}0,(9,)", "ONSPRITEGOSUB777", "ONSPRITEGOSUB40,50", "ONSPRITEGOTO40",
                                  "ONSPRITE")]
         + [("order", x) for x in (f"{P}32,1/0", f"{P}32", f"{P}0,(99999,1/0)", f"{P}0,(9,9),16,1/0", f"{P}0,(9,9),1/0,256", f"{P}0,(9,9),5,1/0", f"{P}0,(9,9),16", f"{P}0,(9,9),16,3", "SPRITE$(256)=1/0", "SPRITE$(256)", "SPRITE$(1/0)=5")]}
OUTPUTS = ["err", "value", "string", "cells", "tables"]
CELLS = "FORI=&HFCB3TO&HFCB9STEP2:LPRINTPEEK(I)+256*PEEK(I+1);:NEXT:LPRINTPEEK(&HF3F2);PEEK(&HFC6D)"


def routine():
    """at $D000: the sprite tables to $D200; at $D020: the place in the tables (the patterns from $0080 on) and the new value, in hex, of each byte that is not as there"""
    code, labels, holes = [], {}, []

    def put(*xs):
        for x in xs:
            if isinstance(x, str):
                holes.append((len(code), x))
                code.extend([0, 0])
            else:
                code.append(x)

    put(0x11, 0, 0xD2)
    labels["copy"] = len(code)
    put(0xD5, 0x21, 0, 0x1B, 0x01, 128, 0, 0xCD, 0x59, 0, 0xE1, 0x11, 128, 0, 0x19, 0xEB, 0x21, 0, 0x38, 0x01, 0, 8, 0xC3, 0x59, 0)
    code += [0] * (0x20 - len(code))
    put(0x11, 0, 0xDB, 0xCD, "copy", 0x21, 0, 0, 0x01, 128, 8)
    labels["byte"] = len(code)
    put(0xE5, 0x11, 0, 0xD2, 0x19, 0x7E, 0x11, 0, 9, 0x19, 0x56, 0xE1, 0xBA, 0xCA, "next", 0xD5, 0x7C, 0xCD, "hex", 0x7D, 0xCD, "hex", 0xF1, 0xCD, "hex")
    labels["next"] = len(code)
    put(0x23, 0x0B, 0x78, 0xB1, 0xC2, "byte", 0x3E, 13, 0xCD, 0xA5, 0, 0x3E, 10, 0xC3, 0xA5, 0)
    labels["hex"] = len(code)
    put(0xF5, 0x0F, 0x0F, 0x0F, 0x0F, 0xCD, "digit", 0xF1)
    labels["digit"] = len(code)
    put(0xE6, 15, 0xFE, 10, 0xDE, 0x69, 0x27, 0xC3, 0xA5, 0)
    for at, name in holes:
        a = 0xD000 + labels[name]
        code[at:at + 2] = [a % 256, a // 256]
    return code


def program(part):
    code = routine()
    out = [f"10 CLEAR900,&HCFFF:DEFUSR=&HD000:DEFUSR1=&HD020:FORI=0TO{len(code) - 1}:READA:POKE&HD000+I,A:NEXT:GOTO100",
           "40 H=H+1:RETURN", "50 T=TIME", "51 IFTIME<T+9THEN51ELSERETURN", "55 SPRITE$(0)=STRING$(8,255):PUTSPRITE0,(9,9),8,0:PUTSPRITE1,(9,9),9,0:RETURN",
           '60 ONERRORGOTO90:COLOR15,4,4:SPRITEOFF:ONSPRITEGOSUB:E=0:V=-1:V$="":H=0:A$="AB":A%=3:RETURN',
           "61 FORI=&HFCB3TO&HFCB7STEP4:POKEI,100:POKEI+1,0:POKEI+2,50:POKEI+3,0:NEXT:VPOKE6913,0:VPOKE6917,0:VPOKE6925,0:VPOKE7037,0:T=TIME", "62 IFT=TIMETHEN62ELSET=USR(0):T=0:RETURN",
           f'70 LPRINT"~|";E;V;:{CELLS}', '71 LPRINT"=";:IFV$>""THENFORI=1TOLEN(V$):LPRINTRIGHT$("0"+HEX$(ASC(MID$(V$,I))),2);:NEXT', "72 LPRINT:U=USR1(0):SPRITEOFF:RETURN", "90 E=ERR:RESUMENEXT"]
    for i, (_, s) in enumerate(part):
        n = 100 + 5 * i
        m = re.match(r"(SCREEN\d(,\d)?):", s)
        out += [f"{n} GOSUB60:{m[1] if m and m[2] else m[1] + ',0' if m else 'SCREEN2,0'}:GOSUB61", f"{n + 1} {s[m.end():] if m else s}", f"{n + 2} GOSUB70"]
    out.append(f'{100 + 5 * len(part)} SCREEN0,0:LPRINT"END":CLS:END')
    return out + [f"{9000 + i} DATA " + ",".join(map(str, code[i:i + 20])) for i in range(0, len(code), 20)]


def measure(job):
    who, word, part = job
    a = basrun.one(dict(MACHINES)[who], program(part), {}, 110)
    out = []
    for i, line in enumerate(a.printer[:-2]):
        if line.startswith("~|"):
            e, v, *cells = [int(x) for x in line[2:].split()]
            out.append({"err": e, "value": v, "string": a.printer[i + 1][1:], "cells": cells, "tables": a.printer[i + 2]})
    if a.error or len(out) != len(part):
        raise SystemExit(f"kspr: {who} {word}: {len(out)} of {len(part)} cases; {a.error} {a.screen[-6:]} {part[len(out)] if len(out) < len(part) else ''}")
    return out


def everything(whos):
    return kgfx.everything(whos, CASES, PART, measure)


def live_copy(run_file, td):
    return kgfx.live_copy(run_file, td, everything, __file__)


def load():
    return kgfx.load(RUN, CASES)


def shown(x):
    p = x["tables"]
    return f"{x['err']:2d} {x['value']} '{x['string']}' {x['cells']} {' '.join(p[i:i + 4] + ':' + p[i + 4:i + 6] for i in range(0, min(len(p), 66), 6))}"


if __name__ == "__main__":
    raise SystemExit(kgfx.main(sys.argv[1:], RUN, CASES, PART, __file__, measure, shown))
