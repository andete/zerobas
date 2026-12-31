#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of VDP, SOUND, BEEP, STICK, STRIG, PAD, PDL and MOTOR (docs/keywords/; docs/spec-method.md §3a): one BASIC program a word, from a disk's
AUTOEXEC.BAS or a tape, with ON ERROR. Each case starts in SCREEN 0 with the VDP's registers, the sound chip and the motor as after a start, no key down, nothing in the
joystick ports and 0 as the pad's position; a case that begins with [NAMES] has those keys down or those devices plugged in. What is kept: the error, V (-1 before) and what LOOK prints for the word.

    python3 probes/basic/spec/kdev.py [WORD]     both machines, into scratch/KDE_run1.out, and where they differ

Clean room: our own BASIC and routines of our own that call the published GICINI, WRTPSG and RDPSG; the printer out.
"""
import re
import sys

import kgfx
from kgfx import MACHINES, NS, ROOT, basrun, kauto, os  # noqa: F401

RUN = "KDE_run1.out"
PART = 45
HELD = {"RIGHT": "keymatrixdown 8 128", "DOWN": "keymatrixdown 8 64", "UP": "keymatrixdown 8 32", "LEFT": "keymatrixdown 8 16", "SPACE": "keymatrixdown 8 1",
        **{f"{d}{p}": f"plug joyport{'ab'[p - 1]} {n}" for p in (1, 2) for d, n in (("PADDLE", "paddle"), ("TABLET", "touchpad"), ("ARKANOID", "arkanoidpad"))}}
LOOK = {"VDP": "FORI=&HF3DFTO&HF3EB:LPRINTPEEK(I);:NEXT", "SOUND": "U=USR1(0):FORI=0TO13:LPRINTPEEK(&HD100+I);:NEXT", "STRIG": "FORI=0TO12STEP3:LPRINTPEEK(&HFC70+I);:NEXT",
        "MOTOR": "LPRINTINP(&HAA)AND16;"}
LOOK["BEEP"] = LOOK["SOUND"]
WORDS = ["32767", "32768", "-32768", "-32769", "-1", "-.9", "255", "256", '"A"', "A$", "1/0", "A%"]
PLUGGED = [f"{d}{p}" for d in ("PADDLE", "TABLET", "ARKANOID") for p in (1, 2)]


def function(word, last):
    return [("number", f"V={word}({x})") for x in (f"{last}.9", str(last + 1), *WORDS)] \
        + [("form", x) for x in (f"V={word}", f"V={word}()", f"V={word}(1,1)", f"V={word}(1", f"V={word} 1", f"V={word} (1)", f"{word}(1)", f"{word}(1)=1", f"V$={word}(1)", f"V=-{word}(1)+5", f"V={word}((1))")]


CASES = {
    "VDP": [("read", f"V=VDP({n})") for n in range(8)] + [("read", f"SCREEN{m}:V=VDP({n})") for m in (1, 2, 3) for n in (0, 1, 2)] + [("read", x) for x in ("VDP(7)=18:V=VDP(7)", "COLOR3,5,6:V=VDP(7)", "V=VDP(3.9)")]
    + [("status", x) for x in ("V=VDP(8)AND128", "V=VDP(8)AND32", "[SPRITES] V=VDP(8)AND32", "[SPRITES] V=VDP(8)AND32:V=V+(VDP(8)AND32)", "V=VDP(8)-PEEK(&HF3E7)", "VDP(8)=0", "VDP(8)=1/0", 'VDP(8)="A"', "VDP(8)=")]
    + [("write", x) for x in ("VDP(0)=0", "VDP(1)=240", "VDP(2)=1", "VDP(3)=2", "VDP(4)=3", "VDP(5)=4", "VDP(6)=5", "VDP(7)=6", "VDP(7)=255", "VDP(7)=255.9", "VDP(7)=VDP(7)OR1", "VDP(6.9)=9")]
    + [("chip", x) for x in ("T=TIME:FORI=0TO300:NEXT:V=TIME>T+3", "VDP(1)=VDP(1)AND223:T=TIME:FORI=0TO300:NEXT:V=TIME>T+3")]
    + [("number", f"V=VDP({x})") for x in ("9", "20", *WORDS)] + [("number", f"VDP({x})=0") for x in ("9", *WORDS)] + [("number", f"VDP(7)={x}") for x in WORDS]
    + [("form", x) for x in ("V=VDP", "V=VDP()", "V=VDP(1,1)", "V=VDP(1", "V=VDP 1", "V=VDP (1)", "VDP(7)", "VDP(7)=", "VDP(7)=1,", "VDP(7)=1X", "VDP7=1", "VDP=1", "VDP (7)=1", "LETVDP(7)=2", "SWAPVDP(7),V", "FORVDP(7)=1TO2",
                             "READVDP(7)", "VDP(7)=1=1", "VDP(7)VDP(7)")]
    + [("order", x) for x in ("VDP(9)=1/0", "VDP(1/0)=99999", "VDP(8)X", "VDP(9)X", "VDP(7)X")],
    "SOUND": [("write", f"SOUND{r},{v}") for r in range(14) if r != 7 for v in (255, 1)] + [("write", x) for x in ("SOUND1.9,3.9", "SOUND0,1:SOUND0,2", "SOUND8,15:SOUND13,9", "SOUND(2),(3)", "SOUND 2 , 3")]
    + [("mixer", f"SOUND7,{v}") for v in (0, 1, 56, 63, 64, 128, 191, 192, 255)]
    + [("music", x) for x in ('PLAY"L1C":GOSUB50:SOUND7,63:V=PLAY(0)', 'PLAY"L1C":GOSUB50:SOUND8,0:V=PLAY(0)', 'SOUND8,15:PLAY"L1C":GOSUB50:V=PLAY(0)', "SOUND7,63:V=PLAY(0)")]
    + [("number", f"SOUND{x},1") for x in ("14", "15", "16", "13.9", *WORDS)] + [("number", f"SOUND2,{x}") for x in ("255.9", *WORDS)]
    + [("form", x) for x in ("SOUND", "SOUND,", "SOUND,1", "SOUND1", "SOUND1,", "SOUND1,1,", "SOUND1,1,1", "SOUND1 1", "SOUND1;1", "SOUND(1,1)", "SOUND=1", "SOUND1,1X")]
    + [("order", x) for x in ("SOUND14,1/0", "SOUND99999,1/0", "SOUND1/0,256", "SOUND14", "SOUND14,", "SOUND14X", "SOUND1,256X")],
    "BEEP": [("tone", x) for x in ("BEEP", "BEEP:BEEP", "SOUND0,255:SOUND1,15:BEEP", "SOUND2,9:SOUND3,9:SOUND4,9:SOUND5,9:BEEP", "SOUND6,9:SOUND11,9:SOUND12,9:SOUND13,9:BEEP", "SOUND7,1:BEEP", "SOUND7,63:BEEP",
                                   "SOUND8,15:SOUND9,15:SOUND10,15:BEEP", "SCREEN2:BEEP", "PRINTCHR$(7)", "SOUND7,63:SOUND8,9:PRINTCHR$(7)", "T=TIME:BEEP:V=TIME>T", "T=TIME:BEEP:V=TIME>T+4")]
    + [("music", x) for x in ('PLAY"L1C":GOSUB50:V=PLAY(0)', 'PLAY"L1C":GOSUB50:BEEP:V=PLAY(0)', 'PLAY"L1C","L1E","L1G":GOSUB50:BEEP:V=PLAY(0)', 'PLAY"L1C":GOSUB50:PRINTCHR$(7);:V=PLAY(0)', 'PLAY"O2V3A":GOSUB50', 'PLAY"O2V3L1":BEEP:PLAY"A":GOSUB50', 'PLAY"O2V3L1":PLAY"A":GOSUB50')]
    + [("form", x) for x in ("BEEP1", "BEEP,", "BEEP=1", "BEEP(1)", 'BEEP"A"', "BEEP;", "BEEPBEEP", "V=BEEP")],
    "STICK": [("keys", f"[{k}] V=STICK(0)") for k in ("UP", "UP RIGHT", "RIGHT", "RIGHT DOWN", "DOWN", "DOWN LEFT", "LEFT", "LEFT UP", "UP DOWN", "LEFT RIGHT", "UP DOWN LEFT", "UP DOWN RIGHT", "LEFT RIGHT UP", "LEFT RIGHT DOWN",
                                                       "UP DOWN LEFT RIGHT", "SPACE")] + [("keys", x) for x in ("V=STICK(0)", "[RIGHT] V=STICK(1)", "[RIGHT] V=STICK(2)")]
    + [("port", x) for x in ("V=STICK(1)", "V=STICK(2)", *(f"[{d}] V=STICK({n})" for d in PLUGGED for n in (0, 1, 2)))] + function("STICK", 2),
    "STRIG": [("space", x) for x in ("[SPACE] V=STRIG(0)", "[RIGHT] V=STRIG(0)", "[SPACE RIGHT] V=STRIG(0)", "V=STRIG(0)", *(f"[SPACE] V=STRIG({n})" for n in (1, 2, 3, 4)))]
    + [("port", x) for x in (*(f"V=STRIG({n})" for n in (1, 2, 3, 4)), *(f"[{d}] V=STRIG({n})" for d in PLUGGED for n in range(5)))]
    + [("trap", x) for x in (*(f"STRIG({n})ON" for n in range(5)), *(f"STRIG({n})STOP" for n in range(5)), "STRIG(0)ON:STRIG(0)OFF", "STRIG(0)ON:STRIG(0)STOP", "STRIG(0)STOP:STRIG(0)ON", "STRIG(0)STOP:STRIG(0)OFF", "STRIG(2)ON:STRIG(3)ON",
                             "STRIG(1.9)ON", "STRIG(1) ON", "STRIG( 1 )ON")]
    + [("trapform", x) for x in ("STRIG(5)ON", "STRIG(-1)ON", "STRIG(99999)ON", 'STRIG("A")ON', "STRIG(1/0)ON", "STRIG(1)", "STRIG(5)", "STRIG(1)X", "STRIG(5)X", "STRIG(1)ON1", "STRIG(1)ON,", "STRIGON", "STRIG1ON", "STRIG()ON", "STRIG (1)ON",
                                 "STRIG(1,1)ON", "STRIG(1", "STRIG(1)=1", "STRIG", "STRIG(1)=ON")]
    + [x for x in function("STRIG", 4) if x[1][0] == "V"],
    "PAD": [("rest", f"V=PAD({n})") for n in range(8)] + [("plugged", f"[{d}] V=PAD({n})") for d in PLUGGED for n in range(8)] + [("order", x) for x in ("[ARKANOID1] V=PAD(0):V=PAD(1)", "[ARKANOID1] V=PAD(0):V=PAD(2)", "[ARKANOID1] V=PAD(4):V=PAD(1)", "[ARKANOID1] V=PAD(0):V=PAD(6)", "[ARKANOID1] V=PAD(0):V=PAD(3):V=PAD(1)", "[ARKANOID2] V=PAD(4):V=PAD(5)", "[PADDLE1] V=PAD(0):V=PAD(1)",
                                                                                                                                                            "[TABLET1] V=PAD(0):V=PAD(1)", "V=PAD(0):V=PAD(1)")] + function("PAD", 7),
    "PDL": [("rest", f"V=PDL({n})") for n in range(1, 13)] + [("plugged", f"[{d}] V=PDL({n})") for d in PLUGGED for n in range(1, 7)] + [("plugged", "[PADDLE1] V=PDL(1)-PDL(1)")]
    + [("number", "V=PDL(0)"), ("number", "V=PDL(.9)")] + function("PDL", 12),
    "MOTOR": [("switch", x) for x in ("MOTORON", "MOTOROFF", "MOTOR", "MOTOR:MOTOR", "MOTOR:MOTOR:MOTOR", "MOTORON:MOTOR", "MOTORON:MOTORON", "MOTORON:MOTOROFF", "MOTORON:MOTOR:MOTOR", "V=5", "MOTOR ON", "MOTORON:V=INP(&HAA)AND16")]
    + [("form", x) for x in ("MOTOR1", "MOTOR0", 'MOTOR"ON"', "MOTORA", "MOTORON,OFF", "MOTORON1", "MOTOROFF,", "MOTORSTOP", "MOTOR,", "MOTOR=1", "MOTOR(1)", "MOTORONOFF", "V=MOTOR")],
}
OUTPUTS = ["err", "value", "cells"]
# $D000: 0 in the registers 0-13 without 7, and GICINI; $D020: RDPSG 0-13 to $D100, without interrupts, as those select register 14
CODE = [0x0E, 13, 0x79, 0xFE, 7, 0x28, 5, 0x1E, 0, 0xCD, 0x93, 0, 0x0D, 0xF2, 2, 0xD0, 0xCD, 0x90, 0, 0xC9] + [0] * 12 \
    + [0xF3, 0x21, 0, 0xD1, 0x0E, 0, 0x79, 0xCD, 0x96, 0, 0x77, 0x23, 0x0C, 0x79, 0xFE, 14, 0x20, 0xF5, 0xFB, 0xC9]


def setups():
    """what stands in the brackets at the front of a case -> its number for the watched cell"""
    names = dict.fromkeys(m[1] for cs in CASES.values() for _, s in cs if (m := re.match(r"\[(.*?)\]", s)) and m[1] != "SPRITES")
    return {n: i + 2 for i, n in enumerate(names)}


def tcl():
    """1 in $D0FF: no key down and nothing plugged in; another number: its keys or devices"""
    acts = " ".join(f"{i} {{{'; '.join(HELD[x] for x in n.split())}}}" for n, i in setups().items())
    return "proc kd_do {} {\n if {[machine_info time] < 4} return\n set v $::wp_last_value\n" \
           " if {$v == 1} {keymatrixup 8 255; catch {unplug joyporta}; catch {unplug joyportb}; return}\n" \
           f" catch {{eval [dict get {{{acts}}} $v]}}\n}}\ndebug set_watchpoint write_mem 0xD0FF {{}} kd_do\n"


def program(word, part):
    out = [f"10 CLEAR900,&HCFFF:DEFUSR=&HD000:DEFUSR1=&HD020:FORI=0TO{len(CODE) - 1}:READA:POKE&HD000+I,A:NEXT:DIMR(7):SCREEN0:WIDTH37:KEYOFF:COLOR15,4,4:FORI=0TO7:R(I)=VDP(I):NEXT:GOTO100",
           "50 T=TIME", "51 IFTIME<T+9THEN51ELSERETURN", "55 SPRITE$(0)=CHR$(255):PUTSPRITE0,(9,9),8,0:PUTSPRITE1,(9,9),9,0:GOTO50",
           '60 ONERRORGOTO90:POKE&HD0FF,1:FORI=0TO7:VDP(I)=R(I):NEXT:SCREEN0:COLOR15,4,4:U=USR(0):MOTOROFF:POKE&HFC9C,0:POKE&HFC9D,0:FORI=0TO4:STRIG(I)OFF:NEXT:E=0:V=-1:A$="AB":A%=3:RETURN',
           f'70 LPRINT"~|";E;V;:{LOOK.get(word, "REM")}', "71 LPRINT:RETURN", "90 E=ERR:RESUMENEXT"]
    for i, (_, s) in enumerate(part):
        n = 100 + 5 * i
        m = re.match(r"\[(.*?)\] ", s)
        out.append(f"{n} GOSUB60" + ("" if not m else ":SCREEN1:GOSUB55" if m[1] == "SPRITES" else f":POKE&HD0FF,{setups()[m[1]]}:GOSUB50"))
        out += [f"{n + 1} {s[m.end():] if m else s}", f"{n + 2} GOSUB70"]
    out.append(f'{100 + 5 * len(part)} GOSUB60:LPRINT"END":CLS')
    out += [f"{101 + 5 * len(part)} IFINKEY$<>\"\"THEN{101 + 5 * len(part)}ELSEEND"]
    return out + [f"{9000 + i} DATA " + ",".join(map(str, CODE[i:i + 20])) for i in range(0, len(CODE), 20)]


def measure(job):
    who, word, part = job
    a = basrun.one(dict(MACHINES)[who], program(word, part), {}, 110, tcl())
    out = []
    for line in a.printer:
        if line.startswith("~|"):
            e, v, *cells = [float(x) if "." in x else int(x) for x in line[2:].split()]
            out.append({"err": e, "value": v, "cells": cells})
    if a.error or len(out) != len(part):
        raise SystemExit(f"kdev: {who} {word}: {len(out)} of {len(part)} cases; {a.error} {a.screen[-6:]} {part[len(out)] if len(out) < len(part) else ''}")
    return out


def everything(whos, cases=CASES, part=PART, measure=measure):
    return kgfx.everything(whos, cases, part, measure)


def live_copy(run_file, td):
    return kgfx.live_copy(run_file, td, everything, __file__)


def load():
    return kgfx.load(RUN, CASES)


def shown(x):
    return " ".join(str(x[k]) for k in ("err", "value", "cells"))


if __name__ == "__main__":
    raise SystemExit(kgfx.main(sys.argv[1:], RUN, CASES, PART, __file__, measure, shown))
