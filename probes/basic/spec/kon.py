#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of ON (docs/keywords/ON.md; docs/spec-method.md §3a): the word itself, and ON INTERVAL, which has no page of its own. Each case is a program on a machine
without a disk. The programs count and wait with TIME, which runs in step with the timer; what is kept is what the screen shows after RUN.
A wait after a stay at the prompt is a whole number of periods, as no one knows where in a period it starts.

    python3 probes/basic/spec/kon.py     both machines, into scratch/KOI_run1.out, and where they differ

Clean room: typed BASIC; the text screen out.
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import kgfx
import kprg
import kwrd
import msxrun

RUN = "KOI_run1.out"
MACHINES = kwrd.MACHINES
C = "100 C=C+1:RETURN"


def wait(n, line=30):
    return f"{line} IF TIME<{n} THEN {line}"


def count(on, n, *rest):
    return [f"10 {on}:INTERVAL ON:TIME=0", wait(n), "40 PRINT C:END", C, *rest, "RUN"]


ERR = ["1 ON ERROR GOTO 900", "900 PRINT ERR;ERL:RESUME NEXT"]
CASES = {"ON": [("forms", [x]) for x in ("ON", "ON 1", "ON:PRINT 1", "ON=1", "PRINT ON", "ON A", "ON 1 PRINT 2", "ON 1 GO TO 5", "ON 1 THEN 5", 'ON "A" GOTO 5', "ON GOTO 5", "ON GOSUB 5", "ON KEY", "ON STOP", "ON SPRITE", "ON STRIG", "ON ERROR", "ON INTERVAL", "ON KEY GOTO 5", "ON STOP GOTO 5",
                                         "ON INTERVAL=5", "ON INTERVAL=5 GOTO 5", "ON INTERVAL GOSUB 5", "ON INTERVAL=GOSUB 5", "ON INTERVAL 5 GOSUB 5", "ON TIME=5 GOSUB 5", "INTERVAL", "INTERVAL=1", "INTERVAL FOO", "INTERVAL ON:PRINT 1", "INTERVALON:PRINT 1", "INT ERVAL ON:PRINT 1",
                                         "ON INTERVAL=5 GOSUB 5X", "ON INTERVAL=5 GOSUB 5,6")]
         + [("forms", x) for x in (["10 on interval=5 gosub 5", "LIST"], ["10 oninterval=5gosub5", "LIST"], ["10 ON INTERVAL=5 GOSUB:INTERVAL ON:PRINT 1", "RUN"])]
         + [("number", [*ERR, f"10 ON INTERVAL={x} GOSUB 100:PRINT 1", "20 END", "100 RETURN", "RUN"]) for x in ("0", "1", "-1", "0.9", "-0.9", "1.5", "32767", "32768", "65535", "65536", "-32768", "-32769", "-32768.5", "65535.5", "1E9", '"A"', "A$", "1/0", "N", "2*3", "&HFFFF")]
         + [("period", count(f"ON INTERVAL={x} GOSUB 100", n)) for x, n in ((5, 48), (10, 95), (10, 105), (1, 20), (2, 21), (30, 45), (30, 25), (2.7, 21), (50, 120), (-1, 60), (-65516, 60), (65535, 60))]
         + [("line", x) for x in ([*ERR, "10 ON INTERVAL=5 GOSUB 777:PRINT 1", "20 END", "RUN"], count("ON INTERVAL=5 GOSUB 100:ON INTERVAL=5 GOSUB", 48), count("ON INTERVAL=5 GOSUB 200", 48, "200 C=C+10:RETURN"), count("ON INTERVAL=5 GOSUB 200:ON INTERVAL=5 GOSUB 100", 48, "200 C=C+10:RETURN"),
                                  ["10 ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0", wait(23), "40 ON INTERVAL=5 GOSUB:TIME=0", wait(23, 50), "60 PRINT C:ON INTERVAL=5 GOSUB 100:TIME=0", wait(23, 70), "80 PRINT C:END", C, "RUN"])]
         + [("switch", x) for x in (["10 ON INTERVAL=5 GOSUB 100:TIME=0", wait(48), "40 PRINT C:END", C, "RUN"], ["10 INTERVAL ON:TIME=0", wait(20), "40 PRINT C:END", C, "RUN"], ["10 INTERVAL ON:ON INTERVAL=5 GOSUB 100:TIME=0", wait(23), "40 PRINT C:END", C, "RUN"],
                                    ["10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0", wait(25), "40 INTERVAL OFF", wait(75, 50), "60 PRINT C:INTERVAL ON", wait(95, 70), "80 PRINT C:END", C, "RUN"],
                                    ["10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0", wait(25), "40 INTERVAL STOP", wait(75, 50), "60 PRINT C:INTERVAL ON:A=1:PRINT C", wait(95, 70), "80 PRINT C:END", C, "RUN"],
                                    ["10 ON INTERVAL=10 GOSUB 100:INTERVAL STOP:TIME=0", wait(35), "40 INTERVAL ON:A=1:PRINT C:END", C, "RUN"], ["10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:INTERVAL STOP:TIME=0", wait(35), "40 INTERVAL ON:A=1:PRINT C:END", C, "RUN"],
                                    ["10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:INTERVAL STOP:TIME=0", wait(35), "40 INTERVAL OFF:INTERVAL ON:A=1:PRINT C:END", C, "RUN"], ["10 ON INTERVAL=10 GOSUB 100:TIME=0", wait(35), "40 INTERVAL ON:A=1:PRINT C:END", C, "RUN"],
                                    ["10 ON INTERVAL=40 GOSUB 100:INTERVAL ON:TIME=0", wait(25), "40 INTERVAL OFF:INTERVAL ON", wait(48, 50), "60 PRINT C:END", C, "RUN"], ["10 ON INTERVAL=40 GOSUB 100:INTERVAL ON:TIME=0", wait(25), "40 ON INTERVAL=40 GOSUB 100", wait(48, 50), "60 PRINT C", wait(75, 70), "80 PRINT C:END", C, "RUN"])]
         + [("runs", x) for x in (["10 ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0", "20 IF TIME<8 THEN 20", "25 PRINT 1:PRINT C", "40 END", C, "RUN"], ["10 ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0", "20 FOR I=1 TO 500:NEXT:PRINT C>0:END", C, "RUN"],
                                  ["10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0", wait(100), "40 PRINT C:END", "100 C=C+1:T=TIME", "110 IF TIME<T+6 THEN 110", "120 RETURN", "RUN"],
                                  ["10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0", wait(100), "40 PRINT 4:END", "100 C=C+1:N=N+1:T=TIME:IF N>M THEN M=N", "105 IF C=5 THEN PRINT C;M:END", "110 IF TIME<T+15 THEN 110", "120 N=N-1:RETURN", "RUN"],
                                  ["10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0", wait(48), "40 PRINT C:END", "100 C=C+1:RETURN 200", "200 D=D+1:IF TIME<48 THEN 200", "210 PRINT C;D>0:END", "RUN"],
                                  ["10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0", wait(95), "40 PRINT C:END", "100 C=C+1:INTERVAL ON:T=TIME", "110 IF TIME<T+13 AND C<4 THEN 110", "120 RETURN", "RUN"],
                                  ["10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0", wait(95), "40 PRINT C:END", "100 C=C+1:INTERVAL OFF:RETURN", "RUN"], ["10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0", wait(95), "40 PRINT C:END", "100 C=C+1:INTERVAL STOP:RETURN", "RUN"],
                                  ["10 ON ERROR GOTO 200:ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0:ERROR 50", wait(95), "40 PRINT C:END", C, "200 T=TIME", "210 IF TIME<T+35 THEN 210", "220 PRINT C:RESUME NEXT", "RUN"])]
         + [("ends", x) for x in (["10 ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0", wait(23), "40 PRINT C:END", C, "RUN", "TIME=0", "PRINT C"], ["10 IF A=0 THEN A=1:ON INTERVAL=5 GOSUB 100:INTERVAL ON:CLEAR:A=1:TIME=0", wait(23), "40 PRINT C:END", C, "RUN"],
                                  ["10 ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0", wait(23), "40 PRINT C:STOP", "50 TIME=0", wait(25, 60), "70 PRINT C:END", C, "RUN", "CONT"], ["10 PRINT C:ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0:END", "20 TIME=0", wait(25), "40 PRINT C:END", C, "RUN", "GOTO 20", "RUN 20"])]}
OUTPUTS = ["shown"]


def measure(job):
    who, word, lines = job
    keys = kprg.typed(lines)
    return {"shown": kprg.rows(keys, msxrun.session(dict(MACHINES)[who], keys, silent=6 if len(lines) > 3 else 2, limit=200))}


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
