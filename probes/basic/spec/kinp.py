#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of INPUT, LINE INPUT and INPUT$ (docs/keywords/INPUT.md; docs/spec-method.md §3a). Each case is a machine at its first prompt without a disk, where a
short program is typed and started. `>` in front marks an answer, typed with Return behind it, and `~` keys without one. What is kept: the screen at the end, from RUN on.

    python3 probes/basic/spec/kinp.py [WORD]     both machines, into scratch/KIN_run1.out, and where they differ

Clean room: typed BASIC and the text screen.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kgfx  # noqa: E402
import kprg  # noqa: E402
import kwrd  # noqa: E402
import msxrun  # noqa: E402

RUN = "KIN_run1.out"
MACHINES = kwrd.MACHINES
A, S, L = ["10 INPUT A", "20 PRINT A"], ["10 INPUT A$", '20 PRINT "<";A$;">"'], ["10 LINE INPUT A$", '20 PRINT "<";A$;">"']
ERR = ["1 ON ERROR GOTO 90", "80 END", "90 PRINT ERR;ERL:RESUME NEXT"]
G = "RUN"


def one(law, before, *answers):
    return [(law, [*before, G, a]) for a in answers]


def alone(law, *statements, more=()):
    return [(law, [f"10 {x}", *more, G]) for x in statements]


CASES = {"INPUT":
    one("prompt", A, ">5") + [("prompt", ["10 " + x, "20 PRINT A", G, ">5"]) for x in ('INPUT "N";A', 'INPUT "";A', 'INPUT "N?";A', 'INPUT "N" ; A', 'INPUT"N";A', 'PRINT "x";:INPUT A', 'PRINT "x":INPUT "N";A', 'PRINT "x";:INPUT "N";A', "IF 1 THEN INPUT A", "INPUT A:PRINT 1")]
    + [("prompt", ['10 INPUT "a prompt that is longer than one row of the screen";A', "20 PRINT A", G, ">5"]), ("prompt", ["10 INPUT A:PRINT POS(0)", G, ">5"])]
    + [("list", x) for x in (["10 INPUT A,B", "20 PRINT A;B", G, ">3,4"], ["10 INPUT A,B", "20 PRINT A;B", G, ">3", ">4"], ["10 INPUT A,B,C", "20 PRINT A;B;C", G, ">1", ">2", ">3"], ["10 INPUT A,B,C", "20 PRINT A;B;C", G, ">1", ">2,3"], ["10 INPUT A,B", "20 PRINT A;B", G, ">3,4,5"], ["10 INPUT A,B", "20 PRINT A;B", G, ">3,4,"],
                            ["10 INPUT A", "20 PRINT A", G, ">3,4"], ["10 INPUT A$,B", "20 PRINT A$;B", G, ">x,4"], ["10 INPUT A$,B$", "20 PRINT A$;B$", G, ">x", ">y,z"], ['10 INPUT "N";A,B', "20 PRINT A;B", G, ">3", ">4"], ["10 INPUT A,B", "20 PRINT A;B", G, ">3,", ], ["10 INPUT A,B", "20 PRINT A;B", G, ">,4"], ["10 INPUT A,B,C", "20 PRINT A;B;C", G, ">1,,3"],
                            ["10 INPUT A$,B$", '20 PRINT "<";A$;B$;">"', G, ">,"], ["10 INPUT I,A(I)", "20 PRINT A(2)", G, ">2,7"], ["10 INPUT A,A", "20 PRINT A", G, ">2,7"], ["10 INPUT A(3)", "20 PRINT A(3)", G, ">7"])]
    + [("empty", x) for x in (["5 A=7", *A, G, ">"], ['5 A$="x"', *S, G, ">"], ["5 A=7:B=8", "10 INPUT A,B", "20 PRINT A;B", G, ">1", ">"], ["5 A=7:B=8", "10 INPUT A,B", "20 PRINT A;B", G, ">"], ["5 A=7", *A, G, "> "], ['5 A$="x"', *S, G, ">   "], ["5 A=7:B=8", "10 INPUT A,B", "20 PRINT A;B", G, ">,"])]
    + one("number", A, *(">" + x for x in ("-5", "+5", "1.5", ".5", "5.", "1E3", "1e3", "1D2", "1E", "1E+", "1E-2", "&H10", "&hff", "&HFFFF", "&O17", "&B101", "&H", "1 2", " 5 ", "- 5", "--5", "0", "40000", "123456789012345", "1E62", "1E-64", "5%", "5!", "5#", "&H1.5")))
    + [("number", ["10 INPUT " + v, "20 PRINT " + v, G, ">" + x]) for v, x in (("A%", "5"), ("A%", "1.9"), ("A%", "-1.9"), ("A%", "32767"), ("A%", "&HFFFF"), ("A!", "1.2345678"), ("A#", "1.2345678901234567"))]
    + [("overflow", [*ERR, "10 INPUT " + v, "20 PRINT " + v, G, ">" + x]) for v, x in (("A%", "32768"), ("A%", "-32769"), ("A", "1E63"), ("A", "1E99"), ("A", "&H10000"), ("A%", "1E63"))]
    + [("redo", [*A, G, ">" + x, ">5"]) for x in ("ABC", "5X", "5-", "1-2", "1/3", "5 X", '"5"', "&HG", "5.5.5", "5;6", "=5", "(5)", "$", "--")]
    + [("redo", x) for x in (['10 INPUT "N";A', "20 PRINT A", G, ">x", ">5"], ["10 INPUT A,B", "20 PRINT A;B", G, ">1,x", ">3,4"], ["10 INPUT A,B", "20 PRINT A;B", G, ">1", ">x", ">3", ">4"], [*A, G, ">x", ">y", ">5"], ["10 INPUT A,B", "20 PRINT A;B", G, ">x,1", ">3", ">4"], ["5 A=7:B=8", "10 INPUT A,B", "20 PRINT A;B", G, ">1,x", ">"], ["10 INPUT A", "20 PRINT A", G, ">5x,6", ">7"],
                            ["10 INPUT A$,B", "20 PRINT A$;B", G, '>"a"b,5', ">c,6"])]
    + one("string", S, *(">" + x for x in ("AB", "ab", " AB", "AB ", "A B", '"A,B"', '" A "', ' "A"', '"A" ', 'A"B', '"AB', '""', "A,B", "A:B", "A;B", "5", "'x", "REM", 'A"B,C"', '"A,B', "?")))
    + [("string", x) for x in ([*S, G, '>"A"B', ">C"], ["10 INPUT A$,B$", '20 PRINT "<";A$;">";B$', G, ">AB , C"], ["10 INPUT A$,B$", '20 PRINT "<";A$;">";B$', G, '>"AB " ,C'])]
    + [("edit", [*A, G, "~12\x083\r"]), ("edit", [*S, G, "~AB\x1dC\r"]), ("edit", [*S, G, "~AB\x1d\x12C\r"]), ("edit", [*S, G, "~AB\x7f\x1d\x1d\x7f\r"]), ("edit", [*S, G, "~AB\x15CD\r"]), ("edit", [*S, G, ">" + "abcdefghij" * 5]), ("edit", ['10 INPUT "N";A$', *S[1:], G, "~AB\x1d\x1d\x1d\x1dX\r"])]
    + alone("form", "INPUT", "INPUT,A", "INPUT;A", "INPUT 5", 'INPUT "N"', 'INPUT "N",A', 'INPUT "N"A', 'INPUT ("N");A', "INPUT(A)", "INPUT A$;B", "INPUT=1", "INPUT ?", "INPUT PRINT", "INPUT -A", "INPUT A(11)", 'INPUT A("x")', "INPUT A(1/0)")
    + [("late", x) for x in ([*ERR, '10 INPUT "N";', G], [*ERR, "10 INPUT A,", "20 PRINT A", G, ">5"], [*ERR, "10 INPUT A B", "20 PRINT A", G, ">5"], [*ERR, "10 INPUT A;B", "20 PRINT A", G, ">5"], [*ERR, "10 INPUT A,5", "20 PRINT A", G, ">5,6"], [*ERR, "10 INPUT A,A(11)", "20 PRINT A", G, ">5,6"], [*ERR, "10 INPUT A,", "20 PRINT A", G, ">5,6"], [*ERR, "10 INPUT A X", "20 PRINT A", G, ">x", ">5"],
                            [*ERR, "10 INPUT 5", "20 PRINT 1", G, ">"], [*ERR, "10 INPUT", "20 PRINT 1", G, ">"], [*ERR, "10 INPUT 5", "20 PRINT 1", G, ">3"], [*ERR, "10 INPUT A;B", "20 PRINT 1", G, ">"])]
    + [("direct", [x]) for x in ("INPUT A", "INPUT", 'INPUT "N";A', "LINE INPUT A$", "LINE INPUT", "PRINT 1:INPUT A", "INPUT 5")] + [("direct", ["INPUT A:PRINT A", ">5"]), ("direct", ['LINE INPUT "N";A$:PRINT A$', ">x"])]
    + one("line", L, *(">" + x for x in ("AB", " A,B C ", '"A"', "", " ", "a:b", "5")))
    + [("line", x) for x in (['10 LINE INPUT "N";A$', *L[1:], G, ">x"], ["10 LINEINPUT A$", *L[1:], G, ">x"], ['5 A$="x"', *L, G, ">"], ['10 PRINT "x";:LINE INPUT "N";A$', *L[1:], G, ">y"], ["10 LINE INPUT A$(2)", "20 PRINT A$(2)", G, ">y"], ["10 LINE INPUT A$:PRINT POS(0)", G, ">y"], [*L, G, "~AB\x08C\r"], [*L, G, ">" + "abcdefghij" * 5], ['10 LINE INPUT "";A$', *L[1:], G, ">x"])]
    + alone("lineform", "LINE INPUT", "LINE INPUT A", 'LINE INPUT "N"', 'LINE INPUT "N",A$', "LINE INPUT 5", "LINE INPUT;A$", "LINE INPUT(A$)", 'LINE INPUT "N";A', "LINE INPUT A$(11)")
    + [("lineform", x) for x in ([*ERR, "10 LINE INPUT A$,B$", *L[1:], G, ">x"], [*ERR, "10 LINE INPUT A$ X", *L[1:], G, ">x"], [*ERR, '10 LINE INPUT "N";', G])]
    + [("keys", x) for x in (["10 A$=INPUT$(1)", "20 PRINT A$", G, "~x"], ["10 A$=INPUT$(3)", "20 PRINT A$", G, "~xyz"], ["10 A$=INPUT$(3)", "20 PRINT ASC(A$);ASC(MID$(A$,2));ASC(MID$(A$,3))", G, "~\r\x1b\x08"], ["10 PRINT INPUT$(1);INPUT$(2)", G, "~abc"], ["10 PRINT LEN(INPUT$(2.9))", G, "~abc"], ["10 PRINT INPUT$(2)", G, "~abc"], ['10 PRINT "x";INPUT$(1)', G, "~a"],
                            ["10 PRINT ASC(INPUT$(1))", G, "~,"], ["10 PRINT ASC(INPUT$(1))", G, "~\x82"], ["10 PRINT INPUT $(1)", G, "~a"])]
    + alone("keysform", *(f"PRINT INPUT$({x})" for x in ("0", "256", "-1", ".9", "32768", '"A"', "1/0", "", "1,1", "1,#1", "1,", "1,2,3")), "PRINT INPUT$", "INPUT$(1)", "PRINT INPUT$(1", "PRINT INPUT", "PRINT 1+INPUT$(0)")}
OUTPUTS = ["shown"]


def measure(job):
    who, word, lines = job
    start = next(i for i, x in enumerate(lines) if not x[0].isdigit())
    keys = [kprg.FIRST, *lines[:start], "CLS", lines[start], *(x[1:] if x[0] == ">" else x for x in lines[start + 1:])]
    s = msxrun.session(dict(MACHINES)[who], keys, silent=2, limit=200)
    if len(s.screens) != len(keys):
        raise SystemExit(f"{who} {lines}: {len(s.screens)} of {len(keys)}; {s.messages[-500:]}")
    got = [r.strip() for r in s.screens[-1] if r.strip()]
    return {"shown": got[2 if got[0] == "Ok" else 1:-1 if got[-1] == "Ok" else None]}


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
    return " / ".join(x["shown"])


if __name__ == "__main__":
    raise SystemExit(kprg.main(sys.argv[1:], RUN, CASES, everything, __file__, shown))
