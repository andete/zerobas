#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of LOCATE, CSRLIN, POS, LPOS, WIDTH, CLS, COLOR and SCREEN (docs/keywords/; docs/spec-method.md §3a): one BASIC program a word, from a
disk's AUTOEXEC.BAS or a tape, with ON ERROR. Each case starts in SCREEN 0 at width 37 without the function keys, with a K at column 3 of row 2 and the cursor
at column 10 of row 5. What is kept: the error, V (-1 before), the published cells of the screen, and whether the K is still there.

    python3 probes/basic/spec/kscr.py [WORD]     both machines, into scratch/KSC_run1.out, and where they differ

Clean room: our own BASIC in; the printer out.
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

RUN = "KSC_run1.out"
MACHINES = kstop.MACHINES
CELLS = {"CSRY": 0xF3DC, "CSRX": 0xF3DD, "TTYPOS": 0xF661, "LINLEN": 0xF3B0, "LINL40": 0xF3AE, "LINL32": 0xF3AF, "CLMLST": 0xF3B2, "SCRMOD": 0xFCAF, "CSRSW": 0xFCA9, "FORCLR": 0xF3E9,
         "BAKCLR": 0xF3EA, "BDRCLR": 0xF3EB, "ATRBYT": 0xF3F2, "RG1SAV": 0xF3E0, "RG7SAV": 0xF3E6, "CLIKSW": 0xF3DB, "CNSDFG": 0xF3DE, "NTMSXP": 0xF417}
BYTES = ["255", "255.9", "256", "-1", "-.9", "32767", "32768", "-32768", "-32769", '"A"', "A$", "1/0", "A%"]
CASES = {
    "LOCATE": [("place", x) for x in ("LOCATE5,3", "LOCATE7", "LOCATE,4", "LOCATE0", "LOCATE0,0", "LOCATE5.7,3.2", "LOCATE36,21", "LOCATE37,22", "LOCATE,23", "LOCATE,24", "LOCATE255,255", "KEYON:LOCATE,22",
                                      "KEYON:LOCATE,23", "WIDTH40:LOCATE39,0", "WIDTH40:LOCATE40,0", "WIDTH10:LOCATE12,0", "SCREEN1:WIDTH29:LOCATE30,30", "SCREEN2:LOCATE5,3", "SCREEN2:LOCATE99,99", "SCREEN2:LOCATE,,1", "LOCATE5,3:V=POS(0)*100+CSRLIN")]
    + [("switch", x) for x in ("LOCATE,,1", "LOCATE,,0", "LOCATE,,1:LOCATE,,0", "LOCATE,,2", "LOCATE,,255", "LOCATE,,1:LOCATE5,3", "LOCATE1,2,1")]
    + [("number", f"LOCATE{x}") for x in BYTES] + [("number", f"LOCATE,{x}") for x in BYTES] + [("number", f"LOCATE,,{x}") for x in BYTES]
    + [("form", x) for x in ("LOCATE", "LOCATE,", "LOCATE,,", "LOCATE5,", "LOCATE5,3,", "LOCATE1,2,1,1", "LOCATE1,2,1,", "LOCATE(5),(3)", "LOCATE5;3", "LOCATE5,3;", "LOCATE(5,3)", "LOCATE=5")]
    + [("order", x) for x in ("LOCATE300,1/0", "LOCATE1,300,1/0", "LOCATE300,", 'LOCATE1,2,"A"', "LOCATE1,2,300", "LOCATE1/0,300")],
    "CSRLIN": [("row", x) for x in ("V=CSRLIN", "LOCATE0,0:V=CSRLIN", "LOCATE0,23:V=CSRLIN", "CLS:V=CSRLIN", "PRINT:V=CSRLIN", 'PRINT"A";:V=CSRLIN', "LOCATE0,23:PRINT:V=CSRLIN", "KEYON:LOCATE0,22:PRINT:V=CSRLIN",
                                    'LOCATE36,5:PRINT"A";:V=CSRLIN', 'LOCATE36,5:PRINT"AB";:V=CSRLIN', "V=CSRLIN+10", "V=-CSRLIN", "V=CSRLIN*CSRLIN", "V=INT(CSRLIN)", "SCREEN2:LOCATE0,7:V=CSRLIN")]
    + [("form", x) for x in ("V=CSRLIN(0)", "V=CSRLIN 1", "CSRLIN=1", "CSRLIN", "V$=CSRLIN", "LETCSRLIN=1", "READCSRLIN")],
    "POS": [("column", x) for x in ("V=POS(0)", 'PRINT"ABC";:V=POS(0)', "LOCATE9,3:V=POS(0)", "LOCATE0:V=POS(0)", 'LOCATE0:PRINT"ABC":V=POS(0)', "LOCATE0:PRINTTAB(8);:V=POS(0)", 'LOCATE36:PRINT"A";:V=POS(0)',
                                    'LOCATE36:PRINT"AB";:V=POS(0)', "CLS:V=POS(0)", "SCREEN1:V=POS(0)", "WIDTH40:V=POS(0)", "WIDTH37:V=POS(0)", "SCREEN2:V=POS(0)", 'LPRINT"AB";:V=POS(0):LPRINT', "LOCATE99:V=POS(0)")]
    + [("argument", f"V=POS({x})") for x in ("1", "-1", "99", "99999", "1.5", '"A"', "A$", "Q", "1/0", "1+1")]
    + [("form", x) for x in ("V=POS", "V=POS()", "V=POS(1,2)", "V=POS 0", "POS(0)=1", "V$=POS(0)", "V=POS(0")],
    "LPOS": [("column", x) for x in ("V=LPOS(0)", 'LPRINT"ABC";:V=LPOS(0):LPRINT', 'LPRINT"ABC":V=LPOS(0)', "LPRINTTAB(10);:V=LPOS(0):LPRINT", "LPRINTSPC(7);:V=LPOS(0):LPRINT", 'LPRINT"A",:V=LPOS(0):LPRINT',
                                     "LPRINTCHR$(7);:V=LPOS(0):LPRINT", "LPRINTCHR$(9);:V=LPOS(0):LPRINT", "LPRINT5;:V=LPOS(0):LPRINT", 'PRINT"AB";:V=LPOS(0)', 'LPRINTSTRING$(200,"-");:V=LPOS(0):LPRINT',
                                     'LPRINTSTRING$(200,"-");STRING$(60,"-");:V=LPOS(0):LPRINT', "LPRINTCHR$(127);:V=LPOS(0):LPRINT", 'LPRINT"AB";CHR$(13);:V=LPOS(0):LPRINT', 'LPRINT"AB";CHR$(8);:V=LPOS(0):LPRINT')]
    + [("argument", f"V=LPOS({x})") for x in ("1", "-1", "300", "99999", '"A"', "A$", "1/0")]
    + [("form", x) for x in ("V=LPOS", "V=LPOS()", "V=LPOS(1,2)", "V=LPOS 0", "LPOS(0)=1", "V$=LPOS(0)", "V=LPOS(0")],
    "WIDTH": [("size", x) for x in ("WIDTH37", "WIDTH40", "WIDTH1", "WIDTH14", "WIDTH15", "WIDTH28", "WIDTH29", "WIDTH32", "WIDTH39.9", "SCREEN1:WIDTH32", "SCREEN1:WIDTH5", "WIDTH30:SCREEN1", "SCREEN1:WIDTH20:SCREEN0",
                                    "WIDTH30:SCREEN1:SCREEN0", "SCREEN2:WIDTH30", "SCREEN1:SCREEN2:WIDTH30", "SCREEN3:WIDTH40", "KEYON:WIDTH40", "KEYON:WIDTH37", "WIDTH40:WIDTH37")]
    + [("number", f"WIDTH{x}") for x in ("0", "41", "41.9", "40.9", ".9", "-.9", *BYTES)] + [("number", x) for x in ("SCREEN1:WIDTH33", "SCREEN1:WIDTH0", "SCREEN1:SCREEN2:WIDTH33", "SCREEN2:WIDTH41")]
    + [("form", x) for x in ("WIDTH", "WIDTH,", "WIDTH30,", "WIDTH30,30", "WIDTH41,", "WIDTH(30)", "WIDTH=30", "WIDTH;")],
    "CLS": [("clear", x) for x in ("CLS", 'CLS:PRINT"X";', "KEYON:CLS", "SCREEN1:LOCATE3,3:CLS", "SCREEN2:LOCATE3,3:CLS", "SCREEN2:PSET(9,9),8:V=POINT(9,9)", "SCREEN2:PSET(9,9),8:CLS:V=POINT(9,9)",
                                    "SCREEN3:PSET(9,9),8:CLS:V=POINT(9,9)", "SCREEN2:COLOR15,7:CLS:V=POINT(9,9)", "SCREEN3:COLOR15,7:CLS:V=POINT(9,9)", "COLOR3,5,6:CLS", "SCREEN1:VPOKE6200,1:CLS:V=VPEEK(6200)")]
    + [("form", x) for x in ("CLS1", "CLS=1", "CLS,", "CLS(1)", "CLS;", 'CLS"A"')],
    "COLOR": [("set", x) for x in ("COLOR7,5,3", "COLOR7", "COLOR,5", "COLOR,,3", "COLOR7,5", "COLOR7,,3", "COLOR,5,3", "COLOR0,0,0", "COLOR15,4,4", "SCREEN1:COLOR7,5,3", "SCREEN2:COLOR7,5,3", "SCREEN3:COLOR7,5,3",
                                  "SCREEN2:COLOR7,5,3:SCREEN0", "COLOR7.9,5.9,3.9", "COLOR7,5,3:SCREEN1", "SCREEN2:PSET(9,9),8:COLOR7:V=PEEK(&HF3F2)", "SCREEN2:PSET(9,9),8:COLOR,5:V=PEEK(&HF3F2)")]
    + [("number", f"COLOR{x}") for x in ("15", "15.9", "16", "-.9", *BYTES)] + [("number", f"COLOR,{x}") for x in ("15", "15.9", "16", *BYTES)] + [("number", f"COLOR,,{x}") for x in ("15", "15.9", "16", *BYTES)]
    + [("form", x) for x in ("COLOR", "COLOR,", "COLOR,,", "COLOR7,", "COLOR7,5,", "COLOR7,5,3,", "COLOR7,5,3,1", "COLOR=NEW", "COLOR=", "COLOR=(1,2,3,4)", "COLOR=RESTORE", "COLOR(7),(5)", "COLOR;")]
    + [("order", x) for x in ("COLOR7,99", "COLOR99,1/0", "COLOR7,5,99", "COLOR7,99,1/0", "COLOR300,")],
    "SCREEN": [("mode", x) for x in ("SCREEN0", "SCREEN1", "SCREEN2", "SCREEN3", "SCREEN1.6", "SCREEN3.9", "SCREEN2:SCREEN0", "SCREEN3:SCREEN2", "KEYON:SCREEN2", "KEYON:SCREEN1", "KEYON:SCREEN2:SCREEN0", "SCREEN-.9",
                                    "COLOR7,5,3:SCREEN2", "COLOR7,5,3:SCREEN3", "LOCATE,,1:SCREEN1")]
    + [("options", x) for x in ("SCREEN,1", "SCREEN,2", "SCREEN,3", "SCREEN,3:SCREEN,0", "SCREEN,,0", "SCREEN,,2", "SCREEN,,255", "SCREEN,,,1", "SCREEN,,,2", "SCREEN,,,,1", "SCREEN,,,,255", "SCREEN2,2,0,2,5", "SCREEN2,3:SCREEN1",
                                "SCREEN,3:SCREEN2", "SCREEN2.9,1.9,7.9,2.9,3.9")]
    + [("number", f"SCREEN{x}") for x in ("4", *BYTES)] + [("number", f"SCREEN,{x}") for x in ("4", "3.9", *BYTES)] + [("number", f"SCREEN,,{x}") for x in BYTES] + [("number", f"SCREEN,,,{x}") for x in ("0", "3", "2.9", *BYTES)]
    + [("number", f"SCREEN,,,,{x}") for x in BYTES]
    + [("form", x) for x in ("SCREEN", "SCREEN,", "SCREEN2,", "SCREEN2,,", "SCREEN2,1,", "SCREEN,,,", "SCREEN,,,,", "SCREEN1,,,,,1", "SCREEN1,,,,,", "SCREEN(2)", "SCREEN;", "SCREEN=2", "SCREEN2;1")]
    + [("order", x) for x in ('SCREEN2,"A"', "SCREEN2,9", "SCREEN2,2,1/0", "SCREEN2,2,0,9", "SCREEN2+0*(1/0),2", "SCREEN9,1/0", "SCREEN2,2,0,2,999")],
}
OUTPUTS = ["err", "value", "cells", "mark"]


def program(word, part):
    """the BASIC program of one part of a word's cases"""
    out = ["10 CLEAR900:KEYOFF:GOTO100",
           '60 ONERRORGOTO90:E=0:V=-1:A$="A":A%=3:POKE&HF3AF,29:SCREEN0,0,1,1,0:WIDTH40:WIDTH37:KEYOFF:COLOR15,4,4:LOCATE3,2,0:PRINT"K";:LOCATE10,5:RETURN',
           "70 LPRINTE;V;:" + ":".join(f"LPRINTPEEK(&H{a:X});" for a in [*CELLS.values()][:9]), "75 " + ":".join(f"LPRINTPEEK(&H{a:X});" for a in [*CELLS.values()][9:]) + ":LPRINT-(VPEEK(83)=75ORVPEEK(84)=75ORVPEEK(85)=75):RETURN", "90 E=ERR:RESUMENEXT"]
    for i, (_, s) in enumerate(part):
        out += [f"{100 + 5 * i} GOSUB60", f"{101 + 5 * i} {s}", f"{102 + 5 * i} GOSUB70"]
    return out + [f'{100 + 5 * len(part)} SCREEN0,0,1,1,0:COLOR15,4,4:LPRINT"END":CLS:END']


def measure(job):
    who, word, part = job
    a = basrun.one(dict(MACHINES)[who], program(word, part), {}, 110)
    n = len(CELLS) + 3
    rows = [r.split() for r in a.printer if len(r.split()) == n]
    if a.error or len(rows) != len(part):
        raise SystemExit(f"kscr: {who} {word}: {len(rows)} of {len(part)} cases; {a.error} {a.screen[-6:]} {a.printer[-3:]}")
    return [{"err": int(r[0]), "value": int(r[1]), "cells": [int(x) for x in r[2:-1]], "mark": int(r[-1])} for r in rows]


def everything(whos):
    jobs = [(w, k, CASES[k][i:i + 60]) for w in whos for k in CASES for i in range(0, len(CASES[k]), 60)]
    out = {}
    with ThreadPoolExecutor(8) as ex:
        for (w, k, _), got in zip(jobs, ex.map(measure, jobs)):
            out.setdefault((w, k), []).extend(got)
    return out


def live_copy(run_file, td):
    """tools/spec_live.py's hook: zerobas measured again, into a copy of the run file; the reference's side stays as committed."""
    data = kauto.read(run_file)
    for (who, word), got in everything(["zb"]).items():
        if got != data[word][who]:
            print(f"  live {os.path.basename(run_file)} {word}: zerobas CHANGED since the committed run")
        data[word][who] = got
    live = os.path.join(td, os.path.basename(run_file))
    kauto.write(live, data, __file__)
    return live


def load(run=RUN):
    data = kauto.read(os.path.join(ROOT, "evidence", run))
    return {who: [NS(src=k, id=f"KSC {k} {i}", kw=k, law=law, text=s, **data[k][who][i]) for k, ss in CASES.items() for i, (law, s) in enumerate(ss)] for who in ("ref", "zb")}


def diff(a, b):
    """what zerobas has otherwise"""
    return {k: b[k] for k in ("err", "value", "mark") if a[k] != b[k]} | {n: (x, y) for n, x, y in zip(CELLS, a["cells"], b["cells"]) if x != y}


def main(argv):
    got = everything([w for w, _ in MACHINES])
    kauto.write(os.path.join(ROOT, "scratch", RUN), {k: {w: got[w, k] for w, _ in MACHINES} for k in CASES}, __file__)
    for k in argv or CASES:
        for i, (_, s) in enumerate(CASES[k]):
            a, b = got["ref", k][i], got["zb", k][i]
            print(f"{k} {i:3d} {s:40s} {a['err']:3d} {a['value']} {a['cells']} {a['mark']}" + ("" if a == b else f"   << zerobas {diff(a, b)}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
