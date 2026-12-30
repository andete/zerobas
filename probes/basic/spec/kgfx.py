#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of PSET, PRESET, POINT and LINE (docs/keywords/; docs/spec-method.md §3a): one BASIC program a word, from a disk's AUTOEXEC.BAS or a tape,
with ON ERROR. Each case starts on an empty SCREEN 2 in COLOR 15,4,4 with the last point at (100,50). What is kept: the error, V (-1 before), the two pairs of the last
point and the drawing colour in the work area, the mode, and every byte of the picture that is not as on an empty screen.

    python3 probes/basic/spec/kgfx.py [WORD]     both machines, into scratch/KGF_run1.out, and where they differ

Clean room: our own BASIC and a routine of our own that calls the published LDIRMV and LPTOUT, in a drawing mode only; the printer out.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [HERE, os.path.join(ROOT, "probes", "lib")]
import basrun  # noqa: E402
import kauto  # noqa: E402  (its run files: a `# command:` line and JSON)
import kstop  # noqa: E402

RUN = "KGF_run1.out"
MACHINES = kstop.MACHINES
CELLS = {"GXPOS": 0xFCB3, "GYPOS": 0xFCB5, "GRPACX": 0xFCB7, "GRPACY": 0xFCB9, "ATRBYT": 0xF3F2, "SCRMOD": 0xFCAF}
NUMBERS = ["32767", "32768", "-32768", "-32769", "1.9", "-1.9", '"A"', "A$", "1/0", "A%"]
COLOURS = ["0", "15", "15.9", "16", "255", "256", "-1", "-.9", "32768", '"A"', "1/0", "A%"]
OFF = ["256,10", "255,191", "10,192", "-1,10", "10,-1", "300,300", "-300,-300"]


def dot(word):
    """what PSET and PRESET have in common"""
    w = word
    return [("place", x) for x in (f"{w}(10,10)", f"{w}(0,0)", f"{w}(255,191)", f"{w}(7,7),8", f"{w}(8,64),8", f"{w}(100,130),2", f"{w}@(10,10),8", f"{w} (10,10)")] \
        + [("off", f"{w}({x}),8") for x in OFF] \
        + [("step", x) for x in (f"{w}STEP(3,4),8", f"{w}STEP(0,0),8", f"{w}STEP(-3,-4),8", f"{w}(20,20),8:{w}STEP(5,5),8", f"{w}(300,20),8:{w}STEP(-100,0),8", f"{w}STEP(32767,0),8", f"{w}@STEP(3,4),8", f"{w}STEP(-200,0),8",
                                 f"{w}(32767,0):{w}STEP(32767,0),8")] \
        + [("colour", x) for x in (f"{w}(0,0),15:{w}(1,0),6", f"{w}(0,0),4", f"{w}(0,0),8:{w}(0,0),4", f"{w}(0,0),8:{w}(1,0),4", f"LINE(40,40)-(47,40),2:{w}(40,40),3", f"LINE(40,40)-(46,40),2:{w}(47,40),3",
                                   f"LINE(40,40)-(47,40),2,BF:{w}(40,40),3", f"LINE(40,40)-(47,40),2,BF:{w}(40,40),2", f"LINE(40,40)-(46,40),2:{w}(47,40),2", f"COLOR3,7:{w}(9,9)", f"COLOR3,7:{w}(9,9),7", f"LINE(40,40)-(47,40),2:{w}(40,40),4",
                                   f"LINE(40,40)-(47,40),2:{w}(41,40)")] \
        + [("mode", x) for x in (f"SCREEN3:{w}(0,0),7", f"SCREEN3:{w}(5,5),7", f"SCREEN3:{w}(255,191),7", f"SCREEN3:{w}(0,0),7:{w}(4,0),8", f"SCREEN3:{w}(9,9)", f"SCREEN3:{w}(300,9),7", f"SCREEN0:{w}(5,6),7", f"SCREEN1:{w}(5,6),7",
                                 f"SCREEN0:{w}(5,6),99", f'SCREEN0:{w}("A",6)', f"SCREEN0:{w}(99999,6)")] \
        + [("number", f"{w}({x},10),8") for x in NUMBERS] + [("number", f"{w}(10,{x}),8") for x in NUMBERS] + [("number", f"{w}(10,10),{x}") for x in COLOURS] \
        + [("form", x) for x in (w, f"{w}10,10", f"{w}(10)", f"{w}(10,10", f"{w}(,10)", f"{w}(10,)", f"{w}()", f"{w}(10,10),", f"{w}(10,10)8", f"{w}(10,10),8,1", f"{w}(10,10),8,", f"{w}STEP", f"{w}STEP1,1", f"{w}=1",
                                 f"{w}(10,10,10)", f"{w}((10),(10)),(8)")] \
        + [("order", x) for x in (f"{w}(99999,1/0)", f"{w}(10,10),16,1/0", f"{w}(20,20),16", f"{w}(20,20)X", f"{w}(20,99999)", f"{w}(20,20),1/0", f"SCREEN0:{w}(5,6),1/0", f"SCREEN0:{w}(5,6)X")]


def ends(form):
    return [form.format(a) for a in ("0,0)-(9,9", "0,0)-(20,7", "20,7)-(0,0", "0,7)-(20,0", "0,0)-(7,20", "3,3)-(3,3", "0,5)-(30,5", "5,0)-(5,30", "30,5)-(0,5", "0,0)-(100,3", "10,100)-(200,140", "0,0)-(255,191", "255,0)-(0,191", "13,50)-(90,170", "200,3)-(180,190", "0,191)-(255,100", "180,190)-(200,3", "77,20)-(30,161", "0,0)-(6,2", "0,0)-(2,6", "0,2)-(6,0",
                                            "2,0)-(0,6", "0,0)-(4,2", "0,0)-(2,4", "4,2)-(0,0", "0,0)-(8,3")]


CASES = {
    "PSET": dot("PSET"),
    "PRESET": dot("PRESET"),
    "POINT": [("dot", x) for x in ("V=POINT(9,9)", "PSET(50,50),9:V=POINT(50,50)", "PSET(50,50),9:V=POINT(51,50)", "PSET(50,50),4:V=POINT(50,50)", "LINE(40,40)-(47,40),2,BF:V=POINT(41,40)", "PSET(0,0),0:V=POINT(0,0)",
                                   "PSET(255,191),9:V=POINT(255,191)", "V=POINT(9.9,9.9)", "V=POINT(9,9)+1", "COLOR3,7:V=POINT(9,9)")]
    + [("off", f"V=POINT({x})") for x in OFF]
    + [("step", x) for x in ("PSET(50,50),9:V=POINTSTEP(0,0)", "PSET(50,50),9:PSET(20,20):V=POINTSTEP(30,30)", "V=POINTSTEP(0,0)", "V=POINTSTEP(200,0)", "V=POINT(5,5)", "V=POINT(300,300)", "PSET(100,51),6:V=POINTSTEP(0,1)")]
    + [("mode", x) for x in ("SCREEN3:PSET(0,0),7:V=POINT(3,3)", "SCREEN3:PSET(0,0),7:V=POINT(4,3)", "SCREEN3:V=POINT(9,9)", "SCREEN3:V=POINT(300,9)", "SCREEN3:PSET(255,191),7:V=POINT(252,188)")]
    + [("number", f"V=POINT({x},10)") for x in NUMBERS] + [("number", f"V=POINT(10,{x})") for x in NUMBERS]
    + [("form", x) for x in ("V=POINT", "V=POINT(1)", "V=POINT(1,2", "V=POINT(1,2,3)", "V=POINT1,2", "V=POINT(,1)", "V=POINT()", "POINT(1,2)", "V$=POINT(1,2)", "V=POINT@(1,2)", "V=POINTSTEP1,1")],
    "LINE": [("line", f"{x}") for x in ends("LINE({}),8")] + [("line", x) for x in ("LINE(0,0)-(9,9)", "LINE@(0,0)-(9,9),8", "LINE(0,0)-(50,50),8", "LINE(0,0)-(50,51),8", "LINE(0,0)-(51,50),8", "LINE(10,0)-(0,3),8", "LINE(10,3)-(0,0),8",
                                                                                      "LINE(0,0)-(3,10),8", "LINE(3,0)-(0,10),8", "LINE(0,0)-(1,9),8", "LINE(0,0)-(9,1),8", "LINE(0,0)-(2,9),8")]
    + [("path", x) for x in ("LINE-(110,60),8", "LINE(10,10)-(20,20),8:LINE-(30,15),6", "PSET(10,10):LINESTEP(2,2)-STEP(3,3),8", "LINE-STEP(5,5),8", "LINESTEP(5,5)-(110,60),8", "LINE(10,10)-STEP(-5,5),8", "LINE(5,5)-(9,9),8,B:LINE-(20,9),6")]
    + [("box", x) for x in ("LINE(0,0)-(9,9),8,B", "LINE(9,9)-(0,0),8,B", "LINE(3,3)-(3,9),8,B", "LINE(3,3)-(9,3),8,B", "LINE(3,3)-(3,3),8,B", "LINE(0,0)-(20,5),,B", "LINE(5,5)-STEP(10,10),8,B")]
    + [("fill", x) for x in ("LINE(0,0)-(9,9),8,BF", "LINE(9,9)-(0,0),8,BF", "LINE(3,3)-(20,5),8,BF", "LINE(0,0)-(7,7),8,BF", "LINE(0,0)-(6,3),8,BF", "LINE(1,0)-(7,3),8,BF", "LINE(3,3)-(3,3),8,BF", "LINE(0,0)-(31,3),4,BF",
                             "LINE(0,0)-(7,1),8,BF:PSET(0,0),6", "LINE(0,0)-(7,1),8:LINE(0,0)-(7,1),6,BF", "PSET(3,0),9:LINE(0,0)-(5,1),6,BF", "LINE(5,5)-(12,8),,BF")]
    + [("off", x) for x in ("LINE(300,300)-(400,400),8", "LINE(-5,5)-(5,5),8", "LINE(250,5)-(260,5),8", "LINE(10,-5)-(12,5),8", "LINE(10,185)-(20,200),8", "LINE(-50,-50)-(9,3),8", "LINE(250,185)-(300,300),8,B", "LINE(250,185)-(300,300),8,BF",
                            "LINE(-9,-9)-(3,3),8,B", "LINE(-9,-9)-(3,3),8,BF", "LINE(300,10)-(300,20),8", "LINE(200,250)-(300,100),8", "LINE(-40,90)-(70,-30),8", "LINE(300,-9)-(200,60),8,BF")]
    + [("colour", x) for x in ("LINE(0,0)-(9,0),8:LINE(4,0)-(6,0),6", "LINE(0,0)-(9,0),4", "LINE(0,0)-(9,0),8:LINE(2,0)-(5,0),4", "LINE(0,0)-(6,0),8:LINE(7,0)-(7,3),6", "COLOR3,7:LINE(0,0)-(9,0)", "PSET(0,0),8:LINE(1,1)-(5,5)")]
    + [("mode", x) for x in ("SCREEN3:LINE(0,0)-(20,20),8", "SCREEN3:LINE(3,3)-(20,9),8", "SCREEN3:LINE(0,0)-(20,20),8,B", "SCREEN3:LINE(3,3)-(20,20),8,BF", "SCREEN3:LINE(20,7)-(0,0),8", "SCREEN3:LINE(0,0)-(30,3),8", "SCREEN0:LINE(1,2)-(3,4),8",
                             "SCREEN1:LINE(1,2)-(3,4),8", "SCREEN0:LINE(1,2)-(3,4),99", "SCREEN0:LINE(1,2)-(99999,4)")]
    + [("number", f"LINE(0,0)-({x},3),8") for x in NUMBERS if x not in ("32767", "-32768")] + [("number", f"LINE({x},0)-(3,3),8") for x in ("32768", "-32769", '"A"', "1/0")] + [("number", f"LINE(0,0)-(3,3),{x}") for x in COLOURS]
    + [("form", x) for x in ("LINE", "LINE(0,0)", "LINE(0,0)-", "LINE-", "LINE-(9)", "LINE(0,0)-(9,9),", "LINE(0,0)-(9,9),,", "LINE(0,0)-(9,9),8,", "LINE(0,0)-(9,9),8,C", "LINE(0,0)-(9,9),8,BX", "LINE(0,0)-(9,9),8,B F", "LINE(0,0)-(9,9),8,F",
                             "LINE(0,0)-(9,9),B", "LINE(0,0)-(9,9),8,B,1", "LINE(0,0)-(9,9)8", "LINE(0,0)(9,9)", "LINE(0,0)-@(9,9)", "LINE(0,0)TO(9,9)", "LINE(0,0)-(9,9),8,BF1", "LINE(0,0)-(9,9),,BF", "LINE=1")]
    + [("order", x) for x in ("LINE(0,0)-(9,9),16,C", "LINE(0,0)-(9,9),16", "LINE(99999,1/0)-(9,9)", "LINE(20,20)-(99999,9)", "LINE(20,20)-(9,9),1/0", "SCREEN0:LINE(1,2)-(3,4),1/0", "SCREEN0:LINE(1,2)-(3,4)X", "LINE(20,20)-(9,9),8,1/0")],
}
OUTPUTS = ["err", "value", "cells", "picture"]
PART = 30


def routine():
    """at $D000 for SCREEN 2, and behind it for SCREEN 3: address and value, in hex, of each byte of the picture that is not as on an empty screen"""
    code, labels, holes = [], {}, []

    def put(*xs):
        for x in xs:
            if isinstance(x, str):
                holes.append((len(code), x))
                code.extend([0, 0])
            else:
                code.append(x)

    entries = []
    for areas in ([(0, 0x18, 0), (0x20, 0x38, 4)], [(0, 6, 0x44)]):
        entries.append(0xD000 + len(code))
        for first, last, clean in areas:
            put(0x21, 0, first, 0x3E, clean, 0x32, "clean", 0x3E, last, 0x32, "last", 0xCD, "area")
        put(0x3E, 13, 0xCD, 0xA5, 0, 0x3E, 10, 0xC3, 0xA5, 0)
    labels["area"] = len(code)
    put(0xE5, 0x11, 0, 0xD2, 0x01, 0, 2, 0xCD, 0x59, 0, 0xE1, 0x11, 0, 0xD2, 0x01, 0, 2)                       # 512 bytes to $D200
    labels["byte"] = len(code)
    put(0x1A, 0xFE)
    labels["clean"] = len(code)
    put(0, 0xCA, "next", 0xF5, 0x7C, 0xCD, "hex", 0x7D, 0xCD, "hex", 0xF1, 0xCD, "hex")
    labels["next"] = len(code)
    put(0x23, 0x13, 0x0B, 0x78, 0xB1, 0xC2, "byte", 0x7C, 0xFE)
    labels["last"] = len(code)
    put(0, 0xC2, "area", 0xC9)
    labels["hex"] = len(code)
    put(0xF5, 0x0F, 0x0F, 0x0F, 0x0F, 0xCD, "digit", 0xF1)
    labels["digit"] = len(code)
    put(0xE6, 15, 0xFE, 10, 0xDE, 0x69, 0x27, 0xC3, 0xA5, 0)
    for at, name in holes:
        a = 0xD000 + labels[name]
        code[at:at + 2] = [a % 256, a // 256]
    return code, entries


def program(part):
    """the BASIC program of one part of a word's cases"""
    code, entries = routine()
    out = [f"10 CLEAR900,&HCFFF:DEFUSR=&H{entries[0]:X}:DEFUSR1=&H{entries[1]:X}:FORI=0TO{len(code) - 1}:READA:POKE&HD000+I,A:NEXT:GOTO100",
           '60 ONERRORGOTO90:COLOR15,4,4:SCREEN2:FORI=&HFCB3TO&HFCB7STEP4:POKEI,100:POKEI+1,0:POKEI+2,50:POKEI+3,0:NEXT:E=0:V=-1:A$="AB":A%=3:RETURN',
           "70 M=PEEK(&HFCAF):LPRINT\"~|\";E;V;:FORI=0TO6STEP2:LPRINTPEEK(&HFCB3+I)+256*PEEK(&HFCB4+I);:NEXT:LPRINTPEEK(&HF3F2);M", "72 IFM=2THENM=USR(0)ELSEIFM=3THENM=USR1(0)ELSELPRINT", "74 RETURN", "90 E=ERR:RESUMENEXT"]
    for i, (_, s) in enumerate(part):
        out += [f"{100 + 5 * i} GOSUB60", f"{101 + 5 * i} {s}", f"{102 + 5 * i} GOSUB70"]
    out.append(f'{100 + 5 * len(part)} SCREEN0:LPRINT"END":CLS:END')
    return out + [f"{9000 + i} DATA " + ",".join(map(str, code[i:i + 20])) for i in range(0, len(code), 20)]


def measure(job):
    who, word, part = job
    a = basrun.one(dict(MACHINES)[who], program(part), {}, 110)
    out = []
    for i, line in enumerate(a.printer[:-1]):
        if line.startswith("~|"):
            e, v, *cells = [int(x) for x in line[2:].split()]
            out.append({"err": e, "value": v, "cells": cells, "picture": a.printer[i + 1]})
    if a.error or len(out) != len(part):
        raise SystemExit(f"kgfx: {who} {word}: {len(out)} of {len(part)} cases; {a.error} {a.screen[-6:]} {part[len(out)] if len(out) < len(part) else ''}")
    return out


def everything(whos, cases=CASES, part=PART, measure=measure):
    jobs = [(w, k, cases[k][i:i + part]) for w in whos for k in cases for i in range(0, len(cases[k]), part)]
    out = {}
    with ThreadPoolExecutor(8) as ex:
        for (w, k, _), got in zip(jobs, ex.map(measure, jobs)):
            out.setdefault((w, k), []).extend(got)
    return out


def live_copy(run_file, td, everything=everything, source=__file__):
    """tools/spec_live.py's hook: zerobas measured again, into a copy of the run file; the reference's side stays as committed."""
    data = kauto.read(run_file)
    for (who, word), got in everything(["zb"]).items():
        if got != data[word][who]:
            print(f"  live {os.path.basename(run_file)} {word}: zerobas CHANGED since the committed run")
        data[word][who] = got
    live = os.path.join(td, os.path.basename(run_file))
    kauto.write(live, data, source)
    return live


def load(run=RUN, cases=CASES):
    data = kauto.read(os.path.join(ROOT, "evidence", run))
    return {who: [NS(src=k, id=f"{run[:3]} {k} {i}", kw=k, law=law, text=s, **data[k][who][i]) for k, ss in cases.items() for i, (law, s) in enumerate(ss)] for who in ("ref", "zb")}


def shown(x):
    p = x["picture"]
    return f"{x['err']:2d} {x['value']} {x['cells']} {len(p) // 6} bytes {' '.join(p[i:i + 4] + ':' + p[i + 4:i + 6] for i in range(0, min(len(p), 48), 6))}"


def main(argv, run=RUN, cases=CASES, part=PART, source=__file__, measure=measure, shown=shown):
    got = everything([w for w, _ in MACHINES], cases, part, measure)
    kauto.write(os.path.join(ROOT, "scratch", run), {k: {w: got[w, k] for w, _ in MACHINES} for k in cases}, source)
    for k in argv or cases:
        for i, (_, s) in enumerate(cases[k]):
            a, b = got["ref", k][i], got["zb", k][i]
            print(f"{k} {i:3d} {s:40s} {shown(a)}" + ("" if a == b else f"   << zerobas {shown(b)}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
