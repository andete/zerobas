#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The cases behind the rules of CSAVE and CLOAD (docs/keywords; docs/spec-method.md §3a). Each case is a machine at its first prompt without a disk. For CSAVE it has a blank tape,
and what is kept is what the screen shows after each command, and the bytes on the tape with the speed that its tones say. For CLOAD it has a tape of our own with six files, and what
is kept is the screen.

    python3 probes/basic/spec/ktap.py [WORD ...]     both machines, into scratch/KTP_run1.out, and where they differ

Clean room: typed BASIC; the text screen, the tape that the program of the case was saved to, and tapes that we made.
"""
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import kgfx
import kprg
import kwrd
import cas_decode                                   # from here on in probes/lib, which kgfx puts on the path
import cas_encode
import msxrun
import probe_tmp  # noqa: F401  (temporary files go in the project's own folder)

RUN = "KTP_run1.out"
MACHINES = kwrd.MACHINES
P = "10 PRINT 1"
TAPE = "a new tape"
BAD = ["5", "A", "1/0", "A$+1"]
CASES = {"CSAVE": [("bytes", x) for x in ([P, 'CSAVE"HI"'], ['CSAVE"HI"'], ["10 PRINT 1:REM ab", "65529 END", 'CSAVE"HI"'], [P, 'A$="Q":B=7:CSAVE"HI":PRINT A$;B', "LIST"], [P, 'CSAVE"HI":PRINT 2'], [P, "20 CSAVE\"HI\"", "30 PRINT 2", "RUN"], [P, "20 GOSUB 50:PRINT 3:END", '50 CSAVE"HI":RETURN', "RUN"])]
         + [("name", [P, f"CSAVE{x}"]) for x in ('"ABCDEF"', '"ABCDEFGH"', '"abC"', '"A B"', '" A"', '""', '"A.B"', '"CAS:HI"', '"A:B"', '"HI', '("HI")', '"H"+"I"', "CHR$(65)", "STRING$(9,66)", '"*?"')]
         + [("name", [P, x]) for x in ('A$="ZZ":CSAVEA$', "CSAVE A$")]
         + [("speed", x) for x in ([P, 'CSAVE"HI",1'], [P, 'CSAVE"HI",2'], [P, 'CSAVE"HI",1.9'], [P, 'CSAVE"HI",2.9'], [P, 'N=2:CSAVE"HI",N'], [P, "SCREEN ,,,2", 'CSAVE"HI"'], [P, "SCREEN ,,,2", 'CSAVE"HI",1'], [P, 'CSAVE"HI",2', TAPE, 'CSAVE"HI"'],
                                   [P, "SCREEN ,,,2", 'CSAVE"HI",1', TAPE, 'CSAVE"HI"'], [P, 'CSAVE"HI",2', TAPE, 'CSAVE"HI",5', 'CSAVE"HI"'])]
         + [("speed", [P, f'CSAVE"HI",{x}']) for x in ("0", "0.9", "3", "-1", "255", "256", "32768", '"A"', "1/0")]
         + [("form", [P, x]) for x in ("CSAVE", "CSAVE:", "CSAVE,2", 'CSAVE"HI",', 'CSAVE"HI",1,2', 'CSAVE"HI"X', 'CSAVE"HI";', 'CSAVE"HI",1X', "CSAVE(", "CSAVE?", 'CSAVE?"HI"', 'CSAVE#1,"HI"', 'CSAVE"HI",1:PRINT 2')] + [("form", [P, f"CSAVE{x}"]) for x in BAD]
         + [("form", [P, x]) for x in ("CSAVE5,9", "CSAVE5X", 'CSAVE"HI",9X', 'CSAVE"HI",9,', 'CSAVE"HI",256X')]}
CASES["CLOAD"] = [("find", x) for x in (["CLOAD", "LIST"], ['CLOAD"ONE"', "LIST"], ['CLOAD"TWO"', "LIST"], ['CLOAD"two"', "LIST"], ['CLOAD"SIXSIXTY"', "LIST"], ['CLOAD""', "LIST"], ['CLOAD"', "LIST"], ['A$="TWO":CLOADA$', "LIST"], ['CLOAD"T"+"WO"', "LIST"], ["CLOAD A$", "LIST"], ['CLOAD"TWO  "', "LIST"],
                                        ["CLOAD", "CLOAD", "LIST"], ['CLOAD"TWO"', "CLOAD", "LIST"], ['CLOAD"ONE', "LIST"])]
CASES["CLOAD"] += [("load", x) for x in ([P, "20 REM", "CLOAD", "LIST"], ["A=5:CLOAD", "PRINT A"], ["CLOAD:PRINT 7", "PRINT 8"], ["10 A=5:PRINT 6", "20 CLOAD", "30 PRINT 7", "RUN", "PRINT A", "LIST"], ["CLOAD", "RUN"], ['CLOAD"SIXSIX"', "RUN"], 
                                         ["10 STOP", "RUN", "CLOAD", "CONT"], ["CLOAD:SCREEN,,1", "LIST"])]
CASES["CLOAD"] += [("compare", x) for x in (["CLOAD?"], [P, "CLOAD?"], ["10 PRINT 2", "CLOAD?", "LIST"], ["10 PRINT 1:PRINT 2", "CLOAD?"], [P, "20 PRINT", "CLOAD?"], ["10 PRINT 22", "CLOAD?\"TWO\""], [P, 'CLOAD?"TWO"'], [P, 'CLOAD?"two"'], [P, "A=5:CLOAD?:PRINT 7", "PRINT A"],
                                            [P, "CLOAD ?"], [P, "CLOADPRINT"], ["10 A=5", "20 CLOAD?", "RUN", "PRINT A"], ["CLOAD", TAPE, "CLOAD?"], ['CLOAD"SIXSIX"', TAPE, 'CLOAD?"SIXSIX"'])]
CASES["CLOAD"] += [("form", [x]) for x in ("CLOAD,", "CLOAD=1", "CLOAD?,", "CLOAD#1", "CLOAD(", "PRINT CLOAD")] + [("form", [f"CLOAD{x}"]) for x in BAD] + [("form", [x, "LIST"]) for x in ('CLOAD"ONE",R', 'CLOAD"ONE"X', 'CLOAD"ONE",1/0', 'CLOAD"ONE"5')]
OUTPUTS = ["shown", "tape"]
PROGRAMS = {"ONE": [(10, b"\x91 \x12")], "TWO": [(10, b"\x91 \x0f\x16")], "SIXSIX": [(10, b"A\xef\x17"), (20, b"\x91 A:\x81"), (30, b"\x8f last")], "two": [(10, b"\x91 \x14")]}      # PRINT 1; PRINT 22; A=6, PRINT A:END, REM last; PRINT 3


def image(lines):
    """the program as it stands in memory"""
    out = b""
    for number, body in lines:
        out += (0x8001 + len(out) + 5 + len(body)).to_bytes(2, "little") + number.to_bytes(2, "little") + body + b"\0"
    return out + b"\0\0"


def tape():
    """ONE, a text and a binary file of the names TWO and two, then TWO, SIXSIX and two"""
    out = {n: cas_encode.build_cas_basic_csave(n, image(ls)) for n, ls in PROGRAMS.items()}
    return out["ONE"] + cas_encode.build_cas_ascii("TWO", "10 PRINT 9") + cas_encode.build_cas("two", 0xD000, 0xD000, bytes(20)) + out["TWO"] + out["SIXSIX"] + out["two"]


def measure(job):
    who, word, lines = job
    with tempfile.TemporaryDirectory(prefix="ktap_") as d:
        blank = f"!cassetteplayer new {{{d}/t.wav}}" if word == "CSAVE" else "!cassetteplayer rewind"
        where = [i for i, x in enumerate(lines) if x == TAPE]
        keys = kprg.typed(lines[:where[0]]) + [blank] + kprg.typed(lines[where[0] + 1:])[1:] if where else kprg.typed(lines)
        first = [blank] if word == "CSAVE" else []
        s = msxrun.session(dict(MACHINES)[who], first + keys + (["!cassetteplayer eject"] if word == "CSAVE" else []), tape=tape() if word == "CLOAD" else None, silent=12 if word == "CSAVE" else 60, limit=900)
        kept = [(k, x) for k, x in zip(first + keys, s.screens) if k[0] != "!"]
        if len(kept) != len(keys) - len(where):
            raise SystemExit(f"{who} {lines}: {len(kept)} of {len(keys)}; {s.messages[-500:]}")
        got = [k for k, _ in kept]
        shown = kprg.rows(got, s._replace(screens=[x for _, x in kept]))
        data = ""
        if os.path.exists(d + "/t.wav"):                   # there is none when nothing was saved
            read, info = cas_decode.decode_file(d + "/t.wav")
            data = f"{bytes(read).hex()} at {1200 if info['short_freq_hz'] < 3600 else 2400}" if read else ""
    return {"shown": shown, "tape": data}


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
    return " | ".join(" / ".join(y) for y in x["shown"]) + ("  [" + x["tape"] + "]" if x["tape"] else "")


if __name__ == "__main__":
    raise SystemExit(kprg.main(sys.argv[1:], RUN, CASES, everything, __file__, shown))
