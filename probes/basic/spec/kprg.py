#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of SAVE, LOAD and MERGE (docs/keywords; docs/spec-method.md §3a). Each case is a machine at its first prompt with a disk that holds our own small
files. Program lines are typed, then commands. What is kept: what the screen shows after each command, up to the next Ok, what the printer got, and the files that SAVE made.

    python3 probes/basic/spec/kprg.py [WORD ...]     both machines, into scratch/KPG_run1.out, and where they differ

Clean room: typed BASIC and our own files; the text screen, the printer and our own files out.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as NS

import kfil
import kgfx
import kopn
import msxrun
from kgfx import ROOT, kauto, os

RUN = "KPG_run1.out"
MACHINES = kfil.MACHINES
FIRST = "SCREEN0:WIDTH40:KEYOFF"

WORDS = {"PRINT": 0x91, "END": 0x81, "REM": 0x8F, "BEEP": 0xC0, "CLOSE": 0xB4}


def tokens(lines, start=0x8001):
    """a program of these simple lines as it stands in memory"""
    out = b""
    for x in lines:
        number, _, text = x.partition(" ")
        word, _, rest = text.partition(" ")
        body = bytes([WORDS[word]]) + ((" " + rest).encode() if rest else b"") + b"\0"
        out += (start + len(out) + 4 + len(body)).to_bytes(2, "little") + int(number).to_bytes(2, "little") + body
    return out + b"\0\0"


def program(*lines):
    return b"\xff" + tokens(lines)


P = ('10 PRINT "P"', '30 PRINT "Q"')
FILES = {"P": program(*P), "S": program(*P)[:14], "V": b"\xff", "L": b'10 PRINT "L"\r\n20 PRINT "M"\r\n\x1a', "N": b'10 PRINT "L"\r\n20 PRINT "M"', "C": b'10 PRINT "L"\r20 PRINT "M"\r', "U": b'10 PRINT "L"\n20 PRINT "M"\n',
         "O": b'20 PRINT "M"\r\n10 PRINT "L"\r\n\x1a', "D": b'10 PRINT "L"\r\n20 PRINT "M"\r\n10\r\n\x1a', "T": b'10 PRINT "L"\r\n10 PRINT "N"\r\n\x1a', "E": b'10 PRINT "L"\r\n\x1a20 PRINT "M"\r\n', "Z": b"", "Y": b"\x1a",
         "B": b'\r\n10 PRINT "L"\r\n\r\n20 PRINT "M"\r\n\x1a', "K": b'10 print "l"\r\n 20 PRINT "M"\r\n\x1a', "X": b'10 PRINT "L"\r\nPRINT "X"\r\n20 PRINT "M"\r\n\x1a', "H": b"HELLO\r\n\x1a", "F": b"\xfe\0\xd0\2\xd0\0\xd0ABC",
         "G": b'65529 END\r\n65530 END\r\n\x1a', "J": b'10 PRINT "' + b"J" * 20 + b'"\r\n10 PRINT "J"\r\n\x1a', "R": program('10 PRINT "R"', "20 CLOSE"), "M": b"20 PRINT 2\r\n40 PRINT 4\r\n\x1a", "OLD": b"OLD\r\n\x1a"}
OWN = ['10 PRINT "A"', "20 END"]
OPEN = 'OPEN"W"FOROUTPUTAS1:?#1,"one"'
MORE = 'PRINT#1,"two":CLOSE'


def names(word):
    return [(x, "LIST") for x in (f'{word}""', f'{word}"P*"', f'{word}"Q:P"', f'{word}"XY:P"', f"{word}5", f"{word}A", f"{word}1/0", f'{word}"GRP:"')]


CASES = {
    "SAVE": [("file", OWN + x) for x in (['SAVE"W"'], ['SAVE"A:W"'], ['SAVE"W.BAS"'], ['SAVE"W":PRINT 1'], ['SAVE"OLD"'], ['A$="W":SAVEA$+"X"', "PRINT A$"], ['SAVE"W"', "NEW", 'LOAD"W"', "LIST"], ['SAVE"W"', "15 BEEP", 'SAVE"W"'], ['SAVE"w"', "LIST"])]
    + [("file", x) for x in (['SAVE"W"'], ['10 SAVE"W":PRINT "B"', "20 PRINT 2", "RUN"], ["10 PRINT 1", "20 REM x y", '30 PRINT "a";2', "65529 END", 'SAVE"W"'], ["5 PRINT &HFF", "SAVE\"W\"", "LIST"])]
    + [("text", OWN + x) for x in (['SAVE"W",A'], ['SAVE"W",a'], ['SAVE"W",A:PRINT 1'], ['SAVE"OLD",A'], ['SAVE"W" , A '], ['SAVE"W",A', "NEW", 'LOAD"W"', "LIST"], ['A=5:SAVE"W",A', "PRINT A"])]
    + [("text", x) for x in (['SAVE"W",A'], ['10 PRINT 1:SAVE"W",A:PRINT 2', "20 PRINT 3", "RUN"], ['10 print"a":rem Xy', '20 PRINT 1.50;1E3', 'SAVE"W",A'], ["10 PRINT 1:SAVE\"W\",A", "RUN", "CONT"])]
    + [("device", OWN + x) for x in (['SAVE"CRT:"'], ['SAVE"CRT:",A'], ['SAVE"CRT:":PRINT 1'], ['SAVE"LPT:"'], ['SAVE"LPT:",A'], ['SAVE"GRP:"'], ['SAVE"crt:x"'], ['SAVE"CRT:",B'])]
    + [("channels", OWN + x) for x in ([OPEN + ':SAVE"X":' + MORE], [OPEN, 'SAVE"X",A', MORE], [OPEN + ':SAVE"W"', MORE], ['OPEN"L"FORINPUTAS#1:SAVE"L"', "PRINT LOF(1)"], ['A=5:SAVE"W":PRINT A', "PRINT A"])]
    + [("name", OWN + list(x)) for x in names("SAVE")] + [("name", OWN + [x]) for x in ('SAVE"W.B.C"', 'SAVE"NAMETOOLONG"', 'SAVE("W")', 'SAVE"W"+"X"')]
    + [("form", OWN + [x]) for x in ("SAVE", 'SAVE"W",', 'SAVE"W",B', 'SAVE"W",A,1', 'SAVE"W",A+1', 'SAVE"W" 5', 'SAVE"W";A', 'SAVE"W"X', 'SAVE"W"A', 'SAVE"W",AB', 'SAVE"W",(A)', 'SAVE#1,"W"', 'SAVE"W",A5', 'SAVE"W",,A', 'SAVE"W",A;', 'SAVEW')]
    + [("order", OWN + [x]) for x in ('SAVE"",B', 'SAVE"Q:W",B', 'SAVE"OLD",B', 'SAVE"OLD"X', 'SAVE"OLD",A,1', OPEN + ':SAVE"W",B')],
    "LOAD": [("program", OWN + x) for x in (['LOAD"P"', "LIST"], ['LOAD"A:P"', "LIST"], ['LOAD"p"', "LIST"], ['LOAD"P":PRINT 1', "LIST"], ['A=5:LOAD"P"', "PRINT A"], ['A$="P":LOADA$', "LIST"], ['LOAD"P"', "RUN"], ['LOAD"S"', "RUN"], ['LOAD"V"', "LIST"], ['LOAD"S"', "LIST"], ["NEW", 'LOAD"S"', "LIST"])]
    + [("program", x) for x in (['10 PRINT 1:LOAD"P":PRINT 2', "RUN", "LIST"], ['10 LOAD"L"', "20 PRINT 2", "RUN", "CONT"])]
    + [("text", OWN + [f'LOAD"{x}"', "LIST"]) for x in "LNCUODTEZYBKJGM"]
    + [("direct", OWN + [f'LOAD"{x}"', "LIST"]) for x in "XHF"] + [("direct", ["10 ONERRORGOTO20", '20 LOAD"X"', "RUN", "LIST"])]
    + [("run", OWN + x) for x in (['LOAD"P",R'], ['LOAD"P",r', "LIST"], ['LOAD"L",R'], ['A=5:LOAD"P",R', "PRINT A"], ['LOAD"P" , R '], ['LOAD"P",R:PRINT 1'], ['LOAD"Z",R'], ['LOAD"X",R'])] + [("run", ['10 PRINT 1:LOAD"P",R', "20 PRINT 2", "RUN"])]
    + [("channels", OWN + x) for x in ([OPEN + ':LOAD"P"', MORE], [OPEN + ':LOAD"P",R', MORE], [OPEN + ':LOAD"R",R', MORE], [OPEN + ':LOAD"L",R', MORE], [OPEN + ':LOAD"NO"', MORE], [OPEN + ':LOAD"P",B', MORE], ['OPEN"P"FORINPUTAS#1:LOAD"P"', "LIST"], ['OPEN"P"FORINPUTAS#1:LOAD"P",R'])]
    + [("name", OWN + list(x)) for x in names("LOAD")] + [("name", OWN + x) for x in (['LOAD"NO"', "LIST"], ['A=5:LOAD"NO"', "PRINT A"], ['LOAD"CRT:"', "LIST"], ['LOAD"LPT:"', "LIST"], ['LOAD("P")', "LIST"])]
    + [("form", OWN + [x, "LIST"]) for x in ("LOAD", 'LOAD"P",', 'LOAD"P",S', 'LOAD"P",A', 'LOAD"P",R,1', 'LOAD"P",R+1', 'LOAD"P"R', 'LOAD"P";R', 'LOAD"P" 5', 'LOAD"P"X', 'LOAD"P",RX', 'LOAD"P",(R)', 'LOAD#1,"P"', "LOADP")]
    + [("order", OWN + [x, "LIST"]) for x in ('LOAD"",B', 'LOAD"Q:P",B', 'LOAD"NO",B', 'LOAD"NO"X', 'LOAD"NO",R,1')],
    "MERGE": [("lines", OWN + x) for x in (['MERGE"M"', "LIST"], ['MERGE"L"', "LIST"], ['MERGE"D"', "LIST"], ['MERGE"O"', "LIST"], ['MERGE"T"', "LIST"], ['MERGE"E"', "LIST"], ['MERGE"Z"', "LIST"], ['MERGE"A:M"', "LIST"], ['MERGE"m"', "LIST"], ['A$="M":MERGEA$', "LIST"],
                                               ['MERGE"M"', 'MERGE"L"', "LIST"], ['MERGE"K"', "LIST"], ['MERGE"U"', "LIST"], ['MERGE"M"', "RUN"])] + [("lines", ['MERGE"L"', "LIST"])]
    + [("ends", OWN + x) for x in (['MERGE"M":PRINT 1', "LIST"], ['A=5:MERGE"M"', "PRINT A"], ['A=5:MERGE"Z"', "PRINT A"])]
    + [("ends", x) for x in (['10 PRINT 1:MERGE"M":PRINT 2', "30 PRINT 3", "RUN", "LIST"], ['10 PRINT 1:MERGE"M"', "30 PRINT 3", "RUN", "CONT"], ['20 MERGE"M"', "RUN", "LIST"])]
    + [("kind", OWN + x) for x in (['MERGE"P"', "LIST"], ['A=5:MERGE"P"', "PRINT A"], ['MERGE"X"', "LIST"], ['MERGE"H"', "LIST"], ['MERGE"F"', "LIST"], ['MERGE"V"', "LIST"])]
    + [("channels", OWN + x) for x in ([OPEN + ':MERGE"M"', MORE], [OPEN + ':MERGE"NO"', MORE], [OPEN + ':MERGE"P"', MORE], [OPEN + ':MERGE"Z"', MORE], ['OPEN"M"FORINPUTAS#1:MERGE"M"', "LIST"])]
    + [("name", OWN + list(x)) for x in names("MERGE")] + [("name", OWN + x) for x in (['MERGE"NO"', "LIST"], ['MERGE"CRT:"', "LIST"], ['MERGE("M")', "LIST"])]
    + [("form", OWN + [x, "LIST"]) for x in ("MERGE", 'MERGE"M",', 'MERGE"M",A', 'MERGE"M",R', 'MERGE"M",5', 'MERGE"M" 5', 'MERGE"M"X', 'MERGE"M";', 'MERGE#1,"M"', "MERGEM", 'MERGE"M","L"')]
    + [("order", OWN + [x, "LIST"]) for x in ('MERGE"",A', 'MERGE"Q:M",A', 'MERGE"NO",A', 'MERGE"NO"X', 'MERGE"P"X')],
}
OUTPUTS = ["shown", "paper", "files"]


def commands(lines):
    return [x for x in lines if not x[0].isdigit()]


def typed(lines):
    """the case's lines, with a clear screen before each command"""
    return [FIRST] + [y for x in lines for y in ([x] if x[0].isdigit() else ["CLS", x])]


def rows(keys, s):
    """what the screen shows after each command of the session, without the command and Ok"""
    if len(s.screens) != len(keys):
        raise SystemExit(f"{keys}: {len(s.screens)} of {len(keys)} lines; {s.messages[-600:]}")
    shown = []
    for x, screen in zip(keys, s.screens):
        if x != FIRST and not x[0].isdigit() and x != "CLS":
            got = [r.strip() for r in screen if r.strip()]
            shown.append(got[2 if got[0] == "Ok" else 1:-1 if got[-1] == "Ok" else None])
    return shown


def measure(job):
    who, word, part = job
    keys = [typed(lines) for _, lines in part]
    slow = word == "SAVE" or any(OPEN in x for ls in keys for x in ls)              # an original writes to its disk for seconds
    got = msxrun.sessions(dict(MACHINES)[who], keys, disks={"a": msxrun.disk(FILES)}, silent=12 if slow else 4, limit=200)
    one = len(part) == 1
    return [{"shown": rows(k, s), "paper": s.printer.decode("latin-1") if one else "", "files": new_files(s.disks["a"]) if one else []} for k, s in zip(keys, got)]


def new_files(image):
    return sorted(kopn.line(name, data) for name, data in kopn.directory(image) if FILES.get(name.strip()) != data)


def everything(whos):
    """SAVE's cases each with a start of their own, as only the first session's disk comes back"""
    jobs = [(w, k, cs[i:i + n]) for w in whos for k, cs in CASES.items() for n in [1 if k == "SAVE" else 8] for i in range(0, len(cs), n)]
    out = {}
    with ThreadPoolExecutor(8) as ex:
        for (w, k, _), got in zip(jobs, ex.map(measure, jobs)):
            out.setdefault((w, k), []).extend(got)
    return out


def live_copy(run_file, td):
    return kgfx.live_copy(run_file, td, everything, __file__)


def load(run=RUN, cases=CASES):
    data = kauto.read(os.path.join(ROOT, "evidence", run))
    return {who: [NS(src=k, id=f"{run[:3]} {k} {i}", kw=k, law=law, text=" ⏎ ".join(ls), lines=ls, **data[k][who][i]) for k, cs in cases.items() for i, (law, ls) in enumerate(cs)] for who in ("ref", "zb")}


def shown(x):
    return " | ".join(" / ".join(y) for y in x["shown"]) + (f" paper {x['paper']!r}" if x["paper"] else "") + "".join("  " + f.replace("\t", ",") for f in x["files"])


def main(argv, run=RUN, cases=CASES, everything=everything, source=__file__, shown=shown):
    for k in [k for k in cases if argv and k not in argv]:
        del cases[k]
    got = everything([w for w, _ in MACHINES])
    data = {k: {w: got[w, k] for w, _ in MACHINES} for k in cases}
    kauto.write(os.path.join(ROOT, "scratch", run if not argv else run[:3] + "_part.out"), data, source)
    for k, cs in cases.items():
        for i, (_, ls) in enumerate(cs):
            a, b = data[k]["ref"][i], data[k]["zb"][i]
            print(f"{k} {i:3d} {' ⏎ '.join(ls):60s} {shown(a)}" + ("" if a == b else f"   << zerobas {shown(b)}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
