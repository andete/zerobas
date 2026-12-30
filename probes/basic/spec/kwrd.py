#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of CMD, IPL, SET, ATTR$, CALL, DEF and INKEY$ (docs/keywords; docs/spec-method.md §3a): the words that do nothing by themselves, and the key that waits.
Each case is a machine at its first prompt without a disk. What is kept: what the screen shows after each command.

    python3 probes/basic/spec/kwrd.py [WORD ...]     both machines, into scratch/KWD_run1.out, and where they differ

Clean room: typed BASIC; the text screen out.
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import kgfx
import kprg
import msxrun

RUN = "KWD_run1.out"
MACHINES = [("ref", "Philips_VG_8020"), ("zb", "zerobas_MSX1_EU")]
CASES = {}
for W in ("CMD", "IPL", "SET"):
    CASES[W] = [("refused", x) for x in ([W], [W + " 1"], [W + '"A"'], [W + " ZZZ QQQ"], [W + "=1"], [W + ",1"], [W + ")"], [W + "ON"], [W + "1/0"], [f"PRINT 1:{W}:PRINT 2"], [f"IF 1 THEN {W}"], [W.lower() + " 1"], [f"PRINT 1:{W}X:PRINT 2"],
                                         ["10 ON ERROR GOTO 30", f"20 {W} 1:PRINT 2", "25 END", "30 PRINT ERR;ERL:RESUME NEXT", "RUN"])]
    CASES[W] += [("word", x) for x in ([f"PRINT {W}"], [f"A={W}"], [f"PRINT 1+{W}(1)"], [f"X{W}=1"], [f"A{W}=1:PRINT 2"], [f"10 {W.lower()} zz 1", "LIST"], [f"10 PRINT{W}", "LIST"])]
CASES["ATTR$"] = [("refused", [x]) for x in ("PRINT ATTR$", "A$=ATTR$", "A$=ATTR$(1)", 'A$=ATTR$("A")', "PRINT 1;ATTR$", "PRINT LEN(ATTR$)", "A=ATTR$", "PRINT ATTR$ 5", "PRINT attr$", 'A$="x"+ATTR$', 'IF ATTR$="" THEN PRINT 1', "PRINT 5+ATTR$", "PRINT ATTR$)")]
CASES["ATTR$"] += [("refused", ["10 ON ERROR GOTO 30", "20 PRINT ATTR$", "25 END", "30 PRINT ERR;ERL:RESUME NEXT", "RUN"])] + [("word", x) for x in (["ATTR$"], ["ATTR$=5"], ['ATTR$="A"'], ["PRINT ATTR"], ["ATTR=3:PRINT ATTR"], ["10 print attr$", "LIST"])]
CASES["CALL"] = [("nobody", x) for x in (["CALL ZZQ"], ["CALLZZQ"], ["_ZZQ"], ["_ ZZQ"], ["CALL ZZQ(1)"], ["CALL ZZQ,1"], ["CALL ZZQ:PRINT 1"], ["PRINT 1:CALL ZZQ"], ["CALL ZZQ 1/0"], ['CALL ZZQ("A")'], ["IF 1 THEN _ZZQ"], ["CALL ABCDEFGHIJKLMNO"], ["CALL ABCDEFGHIJKLMNOP"],
                                         ["CALL ABCDEFGHIJKLMNOPQRSTUVWXYZABCDE"], ["CALL Z"], ["CALL Z1"], ["10 ON ERROR GOTO 30", "20 CALL ZZQ:PRINT 2", "25 END", "30 PRINT ERR;ERL:RESUME NEXT", "RUN"], ["10 ON ERROR GOTO 30", "20 _ZZQ", "25 END", "30 PRINT ERR;ERL:RESUME NEXT", "RUN"])]
CASES["CALL"] += [("none", [x]) for x in ("CALL", "_", "CALL 5", 'CALL "A"', "CALL:", "CALL,", "CALL (1)", "CALL:PRINT 1", "CALL=1", "_=1", "_5")]
CASES["CALL"] += [("text", x) for x in (["10 _zzq(1)", "LIST"], ["10 call zzq", "LIST"], ["10 callzzq", "LIST"], ["10 CALL ZZQ PRINT", "LIST"], ["10 call print", "LIST"], ["10 call zzq:print 1", "LIST"], ['10 call zzq("a",b$)', "LIST"], ["10 a_b=1", "LIST"], ["10 _ zz q", "LIST"], ["PRINT CALL"], ["A=_"])]
CASES["DEF"] = [("alone", [x]) for x in ("DEF", "DEF:", "DEF 1", "DEF A", "DEF A=1", "DEF A$", "DEF=1", 'DEF"A"', "DEF,", "DEF(1)", "DEF PRINT", "DEF A(X)=X", "PRINT DEF", "A=DEF", "DEF:PRINT 1")]
CASES["DEF"] += [("words", x) for x in (["10 DEF FNA(X)=X*X+1", "20 PRINT FNA(3)", "RUN"], ["10 DEFFNA(X)=X*X+1:PRINTFNA(3)", "RUN"], ["DEF USR=1:PRINT 2"], ["DEFUSR3=1:PRINT 2"], ["DEF USR 3=1:PRINT 2"], ["DEF INT A:A=1.5:PRINT A"], ["DEFINT A:A=1.5:PRINT A"], ["DEF STR A:A=\"x\":PRINT A"],
                                         ["DEF SNG A:A=1/3:PRINT A"], ["DEF DBL A:A=1/3:PRINT A"], ["10 def fna(x)=1", "LIST"], ["10 def int a", "LIST"], ["10 defint a", "LIST"], ["10 def usr1=2", "LIST"])]
KEYS = {"a letter": "Z", "three keys": "zZ1", "RETURN": "\r", "ESC": "\x1b", "a cursor key": "\x1c", "HOME and BS": "\x0b\x08", "TAB and DEL": "\t\x7f", "a blank": " ", "INS": "\x12", "a graphic key": "\x01A", "a letter above 127": "\x82\xff", "CTRL-B": "\x02",
        "a quote": '"', "six keys": "abcdef"}
READ = ["10 TIME=0:PRINT 1", "20 IF TIME<250 THEN 20", '30 FOR I=1 TO 5:A$=INKEY$:PRINT LEN(A$);:IF A$>"" THEN PRINT ASC(A$);', "40 NEXT"]
CASES["INKEY$"] = [("waiting", [*READ, "RUN", "~" + k]) for k in KEYS.values()]
CASES["INKEY$"] += [("waiting", [*READ[:2], *x, "RUN", "~" + k]) for x, k in ((['30 PRINT INKEY$="":PRINT INKEY$=""'], "Z"), (['30 PRINT INKEY$;INKEY$;"."'], "abc"), (["30 A$=INKEY$+INKEY$:PRINT A$"], "xyz"), (['30 IF INKEY$="Z" THEN PRINT 5'], "Z"), (["30 PRINT ASC(INKEY$)"], "Z"),
                                                                                    (["30 PRINT INPUT$(1);INKEY$"], "pq"), (['30 A$=INKEY$:IF A$="" THEN 30', "40 PRINT A$"], "k"))]
CASES["INKEY$"] += [("wait", x) for x in (["10 TIME=0:A$=INKEY$:PRINT TIME<3;LEN(A$)", "RUN"], ["PRINT LEN(INKEY$)"], ["10 A$=INKEY$:IF A$=\"\" THEN 10", "20 PRINT A$;ASC(A$)", "RUN", "~Q"])]
CASES["INKEY$"] += [("form", [x]) for x in ("INKEY$", "INKEY$=1", 'INKEY$="A"', "PRINT INKEY$(1)", "PRINT INKEY$()", "A=INKEY$", "PRINT 1+INKEY$", "PRINT INKEY", "INKEY=3:PRINT INKEY", "PRINT INKEY$ 5")]
OUTPUTS = ["shown"]


def measure(job):
    who, word, lines = job
    keys = [kprg.FIRST] + [y for x in lines for y in ([x] if x[0].isdigit() or x[0] == "~" else ["CLS", x])]
    s = msxrun.session(dict(MACHINES)[who], keys, silent=2, limit=200)
    if keys[-1][0] == "~":                                  # the keys come while the program runs: what counts is the screen at the end, from the RUN before them
        keys, screens = keys[:-1], s.screens[:-2] + s.screens[-1:]
    else:
        screens = s.screens
    return {"shown": kprg.rows(keys, s._replace(screens=screens))}


def everything(whos):
    jobs = [(w, k, ls) for w in whos for k, cs in CASES.items() for _, ls in cs]
    out = {}
    with ThreadPoolExecutor(8) as ex:
        for (w, k, _), got in zip(jobs, ex.map(measure, jobs)):
            out.setdefault((w, k), []).append(got)
    return out


def live_copy(run_file, td):
    return kgfx.live_copy(run_file, td, everything, __file__)


def load():
    return kprg.load(RUN, CASES)


def shown(x):
    return " | ".join(" / ".join(y) for y in x["shown"])


if __name__ == "__main__":
    raise SystemExit(kprg.main(sys.argv[1:], RUN, CASES, everything, __file__, shown))
