#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of PLAY (docs/keywords/PLAY.md; docs/spec-method.md §3a): one BASIC program, from a disk's AUTOEXEC.BAS or a tape, with ON ERROR. Each case starts
after BEEP. What is kept: the error, V (9 before), and what PLAY put in the queue of each voice, which the BIOS plays from.

    python3 probes/basic/spec/kply.py     both machines, into scratch/KPL_run1.out, and where they differ

Clean room: our own BASIC, and PEEKs of the published work area: QUETAB (where each queue is written next) and the voices' queues VOICAQ, VOICBQ and VOICCQ; the printer out.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kgfx  # noqa: E402
import basrun  # noqa: E402

RUN = "KPL_run1.out"
MACHINES = kgfx.MACHINES
PART = 20
OUTPUTS = ["err", "value", "queues"]


W = "FORI=0TO99:NEXT"                                  # more than one tick of the timer
N = "TIME=0:FORI=0TO1:I=-(TIME>0):NEXT"                # up to a tick


def p(law, *texts):
    return [(law, f'PLAY"{x}"') for x in texts]


CASES = {"PLAY":
    p("note", *"CDEFGAB", "c", "O4C+", "C#", "C-", "D-", "D#", "E+", "E-", "E#", "F-", "F+", "F#", "G-", "G+", "A-", "A#", "B-", "B+", "B#", "C++", "C+-", "O1C", "O1C-", "O8B", "O8B#", "O2A", "O7F", "O5C", "O6E", "O3G")
    + p("number", "N1", "N2", "N12", "N13", "N36", "N37", "N95", "N96", "N97", "N0", "N", "N40", "N40;8", "N40;8.", "N40;", "N40;C", "N40 8", "N40;65", "N40;0", "N0;8", "N0L8", "O7N1C", "N-1", "N256", "N297", "N4 0", "N40.", "N40;L8")
    + p("length", "C1", "C2", "C3", "C4", "C7", "C8", "C16", "C32", "C64", "C65", "C0", "C5", "C6", "C15", "C4.", "C4..", "C1...", "C.", "C..", "C8.D", "C#8", "C8#", "C-8", "L8C", "L8CD4E", "L8C.", "L1C", "L64C", "L65", "L0", "L", "L8.C", "L.", "L3CC", "C 1 6", "C4;", "C4;D", "C;D", "C256", "C260")
    + p("rest", "R", "R4", "R1", "R8", "R8.", "R64", "R65", "R0", "R.", "R4.", "L8R", "L8RC", "R;C", "CR8C", "R256")
    + p("tempo", "T32C", "T60C", "T120C", "T121C", "T255C", "T31", "T256", "T0", "T", "T255L64C", "T255C16", "T200C16", "T32C1.", "T32C1", "T100L3C", "T150C8.", "T77C5", "T65568", "T-120", "T255C64...", "T240C64R64")
    + p("volume", "V0C", "V15C", "V16", "V8C", "V", "V9", "V10CC", "V5CV6D", "S0C", "S1C", "S15C", "S16", "S", "S8C", "S8CC", "S8V9C", "V9S8C", "S8M100C", "M100S8C", "M100C", "M1C", "M65535C", "M0", "M65536", "M", "M256S1CD", "S1M255C", "S1M5CM5C", "S1M5CS1C", "M255C", "V3R4C", "S3R4C", "M9R4C", "V-1", "V256", "M-1C", "M32768C", "S256", "V9V3C", "S1S2C")
    + p("bare", "T60TC", "O6OC", "L8LC", "V3VC", "S3SC", "M9MC", "V3SC", "S3VC", "L8L;C", "T60T;C", "O6O;C", "V3V;C", "N;", "M9CM9M255C", "M9M255C", "M9V3C", "S3M9CVC")
    + p("octave", "O0", "O1C", "O9", "O", "O5", "O5CO3C", "O256", "O257C", "O-1", "O=4;C")
    + [("keeps", x) for x in ('PLAY"T60":PLAY"C"', 'PLAY"O6":PLAY"C"', 'PLAY"L8":PLAY"C"', 'PLAY"V3":PLAY"C"', 'PLAY"S8":PLAY"C"', 'PLAY"M99":PLAY"C"', 'PLAY"T60":PLAY"C","C"', 'PLAY"T60O6L8V3":BEEP:PLAY"C"', 'PLAY"C":PLAY"D"', 'PLAY"C","E":PLAY"D"', 'PLAY"","T60":PLAY"C","C"', 'PLAY"S8M99C":PLAY"C"', 'PLAY"T60O6L8V3C":SOUND7,184:PLAY"C"', 'PLAY"O6Q"', 'PLAY"O6CQ"')]
    + [("variable", x) for x in ('A=60:PLAY"T=A;C"', 'A%=60:PLAY"T=A%;C"', 'A=5:PLAY"O=A;C"', 'A=5.9:PLAY"O=A;C"', 'A=8:PLAY"L=A;C"', 'A=8:PLAY"R=A;C"', 'A=40:PLAY"N=A;"', 'A=40:PLAY"N=A;4."', 'A=3:PLAY"V=A;C"', 'A=3:PLAY"S=A;C"', 'A=300:PLAY"M=A;C"', 'A=8:PLAY"C=A;"', 'PLAY"T=Q;C"', 'PLAY"V=Q;C"', 'A=32768:PLAY"T=A;"', 'A=-32769:PLAY"T=A;"',
                                 'A$="E":PLAY"T=A$;"', 'PLAY"T=A"', 'PLAY"T=60;"', 'PLAY"T=(A);"', 'B(1)=60:PLAY"T=B(1);C"', 'B(2)=60:J=2:PLAY"T=B(J);C"', 'PLAY"T=B(11);"', 'A=60:PLAY"T = A ;C"', 'A=-5:PLAY"V=-A;C"', 'A=5:PLAY"V=A;;C"', 'PLAY"T="', 'PLAY"T=;"', 'A=-1:PLAY"M=A;C"', 'A=40000:PLAY"M=A;C"')]
    + [("substring", x) for x in ('A$="E":PLAY"CXA$;D"', 'A$="L8O6":PLAY"XA$;C"', 'A$="XB$;D":B$="E":PLAY"XA$;C"', 'PLAY"XZ$;C"', 'PLAY"XA;C"', 'A$="E":PLAY"XA$"', 'A$="E":PLAY"X=A$;"', 'PLAY"X"', 'PLAY"X;"', 'A$="E":PLAY"XA$;XA$;"', 'A$="C":PLAY"XA$;8"', 'A$="N40;":PLAY"XA$;8"', 'D$(2)="E":PLAY"XD$(2);C"', 'A$="Q":PLAY"CXA$;"', 'A$="XA$;":PLAY"XA$;"')]
    + [("voices", x) for x in ('PLAY"C","E","G"', 'PLAY"C","E"', 'PLAY"","E"', 'PLAY"","","G"', 'PLAY""', 'PLAY"",""', 'PLAY"C","E","G","B"', 'PLAY"CD","E"', 'A$="C":PLAYA$', 'A$="CD":PLAYA$,A$,A$', 'PLAY"C"+"D"', 'PLAY("C")', 'PLAY"T60C","C"', 'PLAY"O6C","C","L8C"', "PLAY CHR$(67)", 'PLAY"T60","O6","V3":PLAY"C","C","C"')]
    + p("form", "H", "&", ">", "<", "C&D", ";", "C;;D", ";C", "+C", "4", ".", "C,D", "C!", "Y7,8", "@1", " ", " C D ", "C\t", "CDQE")
    + [("error", x) for x in ("PLAY", "PLAY,", 'PLAY"C",', 'PLAY,"E"', 'PLAY"C",,"E"', 'PLAY"C"X', 'PLAY"C";', "PLAY5", "PLAYA", 'PLAY"C",5', "PLAY1/0", 'PLAY"Q",5', 'PLAY"C","Q"', 'PLAY"CQ","E"', 'PLAY"C","E","G",1/0', 'PLAY"C"=1', 'PLAY#1,"C"', 'PLAY"C",""X')]
    + [("function", x) for x in ("V=PLAY(0)", "V=PLAY(1)", 'PLAY"L1C":V=PLAY(1.9)', 'PLAY"L1C":V=PLAY(3.7)', "V=PLAY(4)", "V=PLAY(-1)", "V=PLAY(-.9)", "V=PLAY(256)",
                                  "V=PLAY(32768)", 'V=PLAY("A")', "V=PLAY", "V=PLAY()", "V=PLAY(1", "V=PLAY(1,2)", "V=PLAY(1/0)", 'PLAY"L1C":BEEP:V=PLAY(0)', 'PLAY"L1C":SOUND8,0:V=PLAY(0)', 'PLAY"R1":V=PLAY(1)', 'PLAY"L1C":V=PLAY(0)+PLAY(1)')]
    + [("function", x) for y in ('"L1C"', '"","L1C"', '"","","L1C"', '"L1C","","L1C"', '""', '"T60"') for n in "0123" for x in (f"PLAY{y}:{W}:V=PLAY({n})",)] + [("function", f'PLAY"L1C":{W}:BEEP:V=PLAY(0)'), ("function", f'PLAY"L64C":{W}:{W}:V=PLAY(0)')]
    + [("function", f'{N}:PLAY"L1C":V=PLAY({n})') for n in "0123"] + [("function", f'{N}:PLAY"":V=PLAY(3)')]}


def program(part):
    out = ["10 CLEAR900:GOTO100", '60 BEEP:ONERRORGOTO90:E=0:V=9:A=0:J=0:Q=0:A$="":B$="":Z$="":A%=0:FORI=0TO10:B(I)=0:D$(I)="":NEXT:FORI=0TO2:P(I)=PEEK(&HF959+6*I):NEXT:RETURN',
           '70 LPRINT"~|";E;V;:FORK=0TO2:LPRINT"|";:R=PEEK(&HF959+6*K):I=P(K)', '72 IFI<>RTHENI=(I+1)AND127:LPRINTRIGHT$("0"+HEX$(PEEK(&HF975+128*K+I)),2);:GOTO72', "74 NEXT:LPRINT:RETURN", "90 E=ERR:RESUMENEXT"]
    for i, (_, s) in enumerate(part):
        out += [f"{100 + 5 * i} GOSUB60", f"{101 + 5 * i} {s}", f"{102 + 5 * i} GOSUB70"]
    return out + [f'{100 + 5 * len(part)} BEEP:LPRINT"END":CLS:END']


def measure(job):
    who, word, part = job
    a = basrun.one(dict(MACHINES)[who], program(part), {}, 110)
    out = []
    for line in a.printer:
        if line.startswith("~|"):
            head, *queues = line[2:].split("|")
            e, v = head.split()
            out.append({"err": int(e), "value": int(v), "queues": queues})
    if a.error or len(out) != len(part):
        raise SystemExit(f"kply: {who} {word}: {len(out)} of {len(part)} cases; {a.error} {a.screen[-6:]} {part[len(out)] if len(out) < len(part) else ''}")
    return out


def everything(whos):
    return kgfx.everything(whos, CASES, PART, measure)


def live_copy(run_file, td):
    """tools/spec_live.py's hook: zerobas measured again, into a copy of the run file; the reference's side stays as committed."""
    return kgfx.live_copy(run_file, td, everything, __file__)


def load():
    return kgfx.load(RUN, CASES)


def shown(x):
    return f"{x['err']:2d} {x['value']} {' '.join(q or '-' for q in x['queues'])}"


if __name__ == "__main__":
    raise SystemExit(kgfx.main(sys.argv[1:], RUN, CASES, PART, __file__, measure, shown))
