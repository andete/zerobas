#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""KMEM -- the measured cases behind docs/keywords/PEEK.md, POKE.md, INP.md, OUT.md, WAIT.md, VPEEK.md and VPOKE.md (docs/keywords/spec-plan.md, region 8;
docs/spec-method.md §3a). One BASIC program holds all cases of a word: each starts with the same bytes in memory, in the sound chip and in video memory, runs
its statement under ON ERROR, and prints the error, the answer and those bytes again.

Clean room: a BASIC program in, the printer's text out. Every PEEK is of $D000-$D002, or of an address that is refused: no ROM byte is read.

    python3 probes/basic/spec/kmem.py [WORD ...]"""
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

RUN = "KME_run1.out"
MACHINES = kstop.MACHINES
# what every case starts with, and what is printed after it: $D000-$D002, video memory at 16000-16001, registers 0 and 2 of the sound chip
START = [("POKE&HD000,", 9), ("POKE&HD001,", 8), ("POKE&HD002,", 207), ("VPOKE16000,", 5), ("VPOKE16001,", 206), ("GOSUB50:OUT&HA0,0:OUT&HA1,", 205),
         ("OUT&HA0,2:OUT&HA1,", 66)]
ADDRESS = ["&HD000", "53248", "-12288", "53249", "53248.9", "53249.9", "-12288.9", "-12287.9", "118784", "-77824", "99999", '"A"', "1/0", "A$", "A%", "A#", "(&HD000)"]
BYTES = ["0", "255", "255.9", "256", "-1", "-.9", "65", "&HFF", "&HFFFF", "32767", "32768", "-32769", "99999", '"A"', "1/0", "B%", "B#", "B!"]


def two(word, address, more=()):
    """a statement of an address and a byte, each case with the law it is about"""
    a = address[0]
    return ([("address", f"{word} {x},65") for x in address] + [("value", f"{word} {a},{b}") for b in BYTES + ["C%"]]
            + [("form", x) for x in (word, f"{word} {a}", f"{word} {a},", f"{word} ,1", f"{word} {a};1", f"{word}({a}),65", f"{word}({a},65)", f"{word} {a},1,1")]
            + [("order", f"{word} {x}") for x in ("99999,256", "99999,1/0", '"A",1/0', "1/0,256")] + list(more))


def one(word, args, more=()):
    """a function of one address"""
    a = args[0]
    return ([("address", f"V={word}({x})") for x in args]
            + [("form", x) for x in (f"V={word}()", f"V={word}({a},1)", f"V={word} {a}", f"V={word}", f"{word}({a})", f"V${word}={a}")]
            + [("read", x) for x in (f"V=-{word}({a})", f"V={word}({a})+1", f"V={word}({word}({a})*0+{a})")] + list(more))


PORT = ["&HA1", "161", "417", "-95", "161.9", "-95.9", "65185", "99999", "65536", "-32769", '"A"', "1/0", "C%"]
VRAM = ["16000", "&H3E80", "16000.9", "16001.9", "16384", "-1", "-.9", "32767", "32768", "-32768", "-32769", "70000", '"A"', "1/0", "D%", "D#"]
CASES = {
    "PEEK": one("PEEK", ADDRESS, [("read", "V=PEEK(&HD002)")]),
    "POKE": two("POKE", ADDRESS),
    "INP": one("INP", ["&HA2", "162", "418", "-94", "162.9", "-94.9", "65186", "99999", "65536", "-32769", '"A"', "1/0", "E%"],
               [("address", f"V=INP({x})*0") for x in ("65535.9", "-32768.9", "-32768")]),
    "OUT": two("OUT", PORT),
    "WAIT": [("test", f"WAIT &HA2,{x}") for x in ("77", "1", "255", "2,2", "255,0", "2,255", "77,0", "178,255", "1,64", "66,66")]
    + [("value", f"WAIT &HA2,{x}") for x in ("64.9", "256", "-1", "99999", '"A"', "1/0", "1,64.9", "1,256", "1,-1", "1,99999", '1,"A"', "1,1/0")]
    + [("address", f"WAIT {p},77") for p in ("162", "418", "-94", "162.9", "65186", "99999", "-32769", '"A"', "1/0", "E%")]
    + [("form", x) for x in ("WAIT", "WAIT &HA2", "WAIT &HA2,", "WAIT &HA2,2,", "WAIT ,1", "WAIT &HA2,77,0,1", "WAIT &HA2;77", "WAIT(&HA2),77")]
    + [("order", f"WAIT {x}") for x in ("&HA2,256,1/0", "99999,256", "0,0,256", "0,0,1/0")],
    "VPEEK": one("VPEEK", VRAM, [("read", "V=VPEEK(16001)")]),
    "VPOKE": two("VPOKE", VRAM),
}
OUTPUTS = ["err", "value", "bytes"]


def program(word):
    """the BASIC program of a word's cases"""
    out = ["10 CLEAR 300,&HCFFF:SCREEN0:WIDTH37:KEYOFF:ON ERROR GOTO 90", '20 A$="A":A%=-12288:A#=53248:B%=66:B#=67.9#:B!=68.9:C%=161:D%=16000:D#=16001.5#:E%=162:GOTO 100',
           "50 T=TIME:FORJ=0TO1:J=-(TIME<>T):NEXT:RETURN", "60 E=0:V=-1:SOUND7,191:" + ":".join(f"{s}{v}" for s, v in START) + ":GOSUB50:OUT&HA0,0:RETURN",
           # an interrupt of the VG-8020 selects a register of the sound chip: a tick of the clock goes before its use.  What the case left: the memory, the two registers, the video memory
           "70 GOSUB50:OUT&HA0,0:R0=INP(&HA2):OUT&HA0,2:R2=INP(&HA2):LPRINTI;E;V;PEEK(&HD000);PEEK(&HD001);PEEK(&HD002);VPEEK(16000);VPEEK(16001);R0;R2:I=I+1:RETURN",
           "90 E=ERR:RESUME NEXT"]
    for i, (_, s) in enumerate(CASES[word]):
        out += [f"{100 + 10 * i} GOSUB60", f"{101 + 10 * i} {s}", f"{102 + 10 * i} GOSUB70"]
    return out + [f'{100 + 10 * len(CASES[word])} LPRINT"END":CLS:END']


def measure(job):
    who, word = job
    a = basrun.one(dict(MACHINES)[who], program(word), {}, 110)
    rows = [[int(float(x)) if float(x) == int(float(x)) else float(x) for x in r.split()] for r in a.printer if r.strip() and r.strip() != "END"]
    if a.error or len(rows) != len(CASES[word]) or [r[0] for r in rows] != list(range(len(rows))):
        raise SystemExit(f"kmem: {who} {word}: {len(rows)} of {len(CASES[word])} cases; {a.error} {a.screen[-6:]} {a.printer[-3:]}")
    return [{"err": r[1], "value": r[2], "bytes": r[3:]} for r in rows]


def everything(whos):
    jobs = [(w, k) for w in whos for k in CASES]
    with ThreadPoolExecutor(7) as ex:
        return dict(zip(jobs, ex.map(measure, jobs)))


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
    return {who: [NS(src=k, id=f"KME {k} {i}", kw=k, law=law, text=s, **data[k][who][i]) for k, ss in CASES.items() for i, (law, s) in enumerate(ss)] for who in ("ref", "zb")}


def main(argv):
    got = everything([w for w, _ in MACHINES])
    kauto.write(os.path.join(ROOT, "scratch", RUN), {k: {w: got[w, k] for w, _ in MACHINES} for k in CASES}, __file__)
    for k in argv or CASES:
        for i, (_, s) in enumerate(CASES[k]):
            a, b = got["ref", k][i], got["zb", k][i]
            print(f"{k} {i:2d} {s:28s} {a['err']:3d} {a['value']} {a['bytes']}" + ("" if a == b else f"   << zerobas {b}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
