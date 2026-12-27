#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""country_probe.py -- what the country of a machine changes in BASIC, on every generation.

    python3 evidence/country_probe.py MACHINE...              # their answers, side by side (country_probe.out)
    python3 evidence/country_probe.py --check                 # all sixteen machines of zerobas, with and without a drive, beside the answers below

A country has the characters of PRINT USING, the first colours, the text of F6, the 50 or 60 Hz picture and the order of a date; a generation has the
statements. The answers were measured on the VG-8020 (MSX1), NMS 8250 and HB-F700P (MSX2), HB-F1XD (Japanese MSX2), FS-A1WSX (MSX2+) and FS-A1GT (turbo R). The last line, the kanji
font, is beside evidence/putkanji_probe.py's answers; the machines here are too slow to end it in time.
There is no MSX2+ or turbo R from outside Japan: ours follow the FS-A1WSX and the FS-A1GT, and the European MSX2 in what the country decides.
CLEAN-ROOM: typed lines go in, the text on the screen comes out.
"""
import concurrent.futures, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fmstmt_probe import omsx_preflight, part  # noqa: E402

JP, REST = ("JP",), ("", "EU", "BR")
# line: {answer: where}; where = (generations, countries), None = every one
ALL = ("MSX1", "MSX2", "MSX2P", "MSXTR")
COLOURS = 'PRINT PEEK(&HF3E9);PEEK(&HF3EA);PEEK(&HF3EB)'
KEY = 'FORI=0TO15:A$=A$+CHR$(PEEK(&HF8CF+I)):NEXT:PRINT A$'
FONT = "SCREEN 5:PUT KANJI(0,0),&H3021:A=0:FORY=0TO15:FORX=0TO15:A=A-(POINT(X,Y)<>4):NEXTX,Y:SCREEN 0:PRINT A=256"
ROWS = [
    ('PRINT USING "&  &";"ABCDEF"', [("ABCD", ALL, JP), ("ABCDEF", ALL, REST)]),
    ('PRINT USING "@";"ABC"', [("ABC", ALL, JP), ("@ / Illegal function call", ALL, REST)]),
    ('PRINT USING CHR$(92)+"  "+CHR$(92);"ABCDEF"', [("\u00a5  \u00a5 / Illegal function call", ALL, JP), ("ABCD", ALL, REST)]),
    ('PRINT USING "$$##";12', [("$$12", ALL, JP), ("$12", ALL, REST)]),
    ('PRINT USING CHR$(92)+CHR$(92)+"##";12', [("\u00a512", ALL, JP), ("Type mismatch", ALL, REST)]),
    (COLOURS, [("15  4  7", ALL, JP), ("15  4  4", ALL, REST)]),
    (KEY, [("color 15,4,7", ALL, JP), ("color 15,4,4", ALL, REST)]),
    ("PRINT PEEK(&HFFE8)AND 2", [("2", ALL[1:], ("EU",)), ("0", ALL[1:], ("", "JP", "BR"))]),
    ('SET DATE"03/02/25":GET DATE A$:PRINT A$', [("03/02/25", ALL[1:], JP + REST)]),
    ('CALL KLEN(A,"AB"):PRINT A', [("Syntax error", ALL[:2], JP + REST), ("2", ALL[2:], JP + REST)]),
    (FONT, [("-1", ALL[1:2], REST), ("0", ALL[1:2], JP), ("0", ALL[2:], JP + REST)]),
]


# the first screen: LINL40, LINL32, LINLEN and SCRMOD 18 seconds after power-on. Eight Japanese MSX1s, the Japanese MSX2s, FS-A1WSX and FS-A1GT
# start in SCREEN 1; the VG-8020, NMS 8250 and HB-F700P in SCREEN 0. The VG-8230 (Europe) has SCREEN 1.
START = {True: "39 29 29 1", False: "37 29 37 0"}
START_TCL = "after time 18 { set r {}; foreach a {0xF3AE 0xF3AF 0xF3B0 0xFCAF} {lappend r [debug read memory $a]}; puts stderr \"@@ $r\"; exit }"


def start(machine):
    p = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-command",
                                               "set renderer none; set sound_driver null; set throttle off; " + START_TCL]), capture_output=True, text=True, timeout=120)
    return (re.findall("@@ (.*)", p.stderr) or ["no answer"])[0]


def wanted(gen, country):
    return [next((a for a, gens, countries in answers if gen in gens and country in countries), None) for _, answers in ROWS]


def main():
    args = sys.argv[1:]
    cases = [[line] for line, _ in ROWS]
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get("J", "4"))) as ex:
        if args[:1] != ["--check"]:
            for got in zip([line for line, _ in ROWS], *ex.map(part, [(m, cases) for m in args])):
                print(got[0], *(f"   {m:24}{g}" for m, g in zip(args, got[1:])), sep="\n")
            for m, s in zip(args, ex.map(start, args)):
                print(f"first screen: {m:24}{s}")
            return 0
        machines = [(g, c, d) for g in ALL for c in ("", "EU", "JP", "BR") for d in ("", "_DISK")]
        names = [f"zerobas_{g}" + ("_" + c if c else "") + d for g, c, d in machines]
        bad = 0
        for name, (g, c, _), got, first in zip(names, machines, ex.map(part, [(n, cases) for n in names]), ex.map(start, names)):
            wrong = [(line, w, a) for (line, _), w, a in zip(ROWS, wanted(g, c), got) if w is not None and a != w]
            if first != START[c == "JP"]:
                wrong.append(("the first screen", START[c == "JP"], first))
            bad += len(wrong)
            print(f"{name}: {len(ROWS)} lines and the first screen, {len(wrong)} different", *(f"   {line}: {a!r}, should be {w!r}" for line, w, a in wrong), sep="\n")
    print("FAIL" if bad else "PASS")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
