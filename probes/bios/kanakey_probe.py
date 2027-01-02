#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The KANA key of a Japanese keyboard: what it does to KANAST, KANAMD and its lamp, and what each key types while it is locked.

CLEAN-ROOM: black box: keys pressed on the matrix, what INKEY$ gives, the published cells KANAST ($FCAC) and KANAMD ($FCAD), and
bit 7 of the sound chip's register 15, the lamp.

usage: kanakey_probe.py --record              the originals, to kanakey_probe.out
       kanakey_probe.py --check [MACHINE ...] ours against that; exit 1 on a difference

A line is MACHINES|CASE|answers. The first cases press a few keys and show KANAST/KANAMD/lamp behind each. The others lock KANA and
press the 48 keys in order (rows 0 to 5), with KANAMD as the machine starts (`own`), 0 or 255.
"""
import concurrent.futures
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "kanakey_probe.out")
REFS = ["National_CF-3300", "Sony_HB-F1XD", "Panasonic_FS-A1WSX", "Panasonic_FS-A1FX", "Panasonic_FS-A1GT"]
OURS = {"zerobas_MSX1_JP": "National_CF-3300", "zerobas_MSX2_JP": "Sony_HB-F1XD", "zerobas_MSXTR_JP": "Panasonic_FS-A1GT"}
MOD = {"s": 1, "c": 2, "g": 4}                  # SHIFT, CTRL, GRAPH: bits of row 6
NAMED = {"kana": (6, 16), "caps": (6, 8), "ret": (7, 128), "spc": (8, 1), "f1": (6, 32), "home": (8, 2), "bs": (7, 32), **{f"n{i}": (9 + i // 8, 1 << i % 8) for i in range(16)}}
ALL = [str(n) for n in range(48)]


def place(name):
    n = NAMED.get(name)
    return n or (int(name) >> 3, 1 << (int(name) & 7))


CASES = {f"{lock} {w}": [None, *(["caps"] if lock == "caps" else []), "kana", *(w + ":" + k if w != "plain" else k for k in ALL)]
         for lock in ("kana", "caps") for w in ("plain", "s", "c", "g")}
CASES.update({f"Latin {w}": [None, "s:kana", *(w + ":" + k if w != "plain" else k for k in ALL)] for w in ("plain", "s", "c", "g")})
CASES["the key"] = "kana 22 kana 22 c:kana 22 c:kana 22 g:kana 22 g:kana 22".split()
CASES["SHIFT and the key"] = "s:kana 22 s:kana 22 sc:kana 22 sc:kana 22".split()
CASES["others while locked"] = "kana ret spc f1 home s:home caps caps 24 kana 24".split()
PROGRAM = """10 K=0:DEFINT A-Z:%sPOKE &HC000,0:POKE &HC001,77
20 A$=INKEY$:IF A$<>"" THEN FOR I=1 TO LEN(A$):LPRINT RIGHT$("0"+HEX$(ASC(MID$(A$,I))),2);:NEXT:GOTO 20
30 P=PEEK(&HC000):IF P=K THEN 20
40 K=P:LPRINT "/";HEX$(PEEK(&HFCAC));",";HEX$(PEEK(&HFCAD));",";HEX$(PEEK(&HC002));";":IF K<255 THEN 20
RUN"""
# Kana in Latin letters: SHIFT and KANA (MSX2 and up), then words, the keys behind the letters, and what ends it.
WORDS = "kyakkanna nyaxtsufugyoqashichijadhivyuw1k k"
CASES["Latin: words"] = ["s:kana", *(str(22 + ord(c) - 97) if c.isalpha() else "spc" if c == " " else c for c in WORDS)]
CASES["Latin: capitals"] = "s:kana s:22 s:32 s:22 22 s:32 22 32 s:22 s:39 s:46 s:22 caps 22 32 s:22 s:32 22 caps 22".split()
CASES["Latin: other keys"] = "s:kana 32 f1 22 32 ret 22 32 home 22 32 s:home 22 32 c:23 22 32 g:22 22 35 spc 22 32 bs 22".split()
CASES["Latin: how it ends"] = ("s:kana 32 kana 22 s:kana 22 32 kana kana 22 kana 22 s:kana 32 s:kana 22 sc:kana 22 c:kana 22 "
                               "s:kana g:kana 22 kana s:kana 22 s:kana 22").split()
CASES["Latin: the number keys"] = ["s:kana", *(f"n{i}" for i in range(16))]
JOBS = [(c, "own") for c in CASES] + [(c, m) for c in CASES if CASES[c][0] is None for m in ("0", "255")]
LEFT_OUT = {("National_CF-3300", (c, "own")) for c in CASES if c.startswith("Latin: the n")}     # its number keys have an order of their own


def keys(steps):
    t, out = 0.3, []

    def add(wait, what):
        nonlocal t
        out.append(f"after time {t:.2f} {{{what}}}")
        t += wait
    for i, step in enumerate(steps):
        mods, _, name = step.rpartition(":")
        held, (row, bit) = sum(MOD[m] for m in mods), place(name)
        if held:
            add(.05, f"keymatrixdown 6 {held}")
        add(.07, f"keymatrixdown {row} {bit}"), add(.07, f"keymatrixup {row} {bit}")
        if held:
            add(.05, f"keymatrixup 6 {held}")
        add(.02, "debug write memory 0xC002 [expr {[debug read {PSG regs} 15] & 128}]")
        add(.09, f"debug write memory 0xC000 {1 + i if i < len(steps) - 1 else 255}")
    return """set ::gone 0
debug set_watchpoint write_mem 0xC001 {} { if {!$::gone && $::wp_last_value==77 && [machine_info time]>4} { set ::gone 1
""" + "\n".join(out) + "\n} }\n"


def run(job):
    machine, (case, mode) = job
    steps = [s for s in CASES[case] if s]
    if machine == "zerobas_MSX2_JP" and mode == "own":
        mode = 64               # its keyboard is the older kind, KANAMD 0; the original's is not
    program = (PROGRAM % ("" if mode == "own" else f"POKE &HFCAD,{mode}:")).split("\n")
    text = msxrun.session(machine, program, limit=70, silent=30, before=keys(steps)).printer.decode("latin1")
    parts = "".join(text.split()).split(";")[:-1]
    assert len(parts) == len(steps), f"{machine} {case}: {len(parts)} of {len(steps)} answers"
    if CASES[case][0]:
        return " ".join((p.split("/")[0] or "-") + "/" + p.split("/")[1] for p in parts)
    lead = len(steps) - 48
    assert len({p.split("/")[1] for p in parts[lead:]}) == 1, f"{machine} {case}: the cells change on the way"
    return " ".join(p.split("/")[0] or "-" for p in parts[lead:]) + " /" + parts[-1].split("/")[1]


def main(argv):
    record = argv[:1] == ["--record"]
    machines = REFS if record else argv[1:] or list(OURS)
    jobs = [(m, j) for m in machines for j in JOBS if (OURS.get(m, m), j) not in LEFT_OUT]
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        got = dict(zip(jobs, ex.map(run, jobs)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/kanakey_probe.py --record\n")
            for j in JOBS:
                for text in dict.fromkeys(got[m, j] for m in REFS if (m, j) in got):
                    f.write(",".join(m for m in REFS if got.get((m, j)) == text) + f"|{j[0]}, KANAMD {j[1]}|{text}\n")
        return 0
    want = {}
    for x in open(OUT).read().split("\n"):
        if x and x[0] != "#":
            names, case, text = x.split("|", 2)
            want.update({(m, case): text for m in names.split(",")})
    bad = 0
    for m, j in jobs:
        ref = want[OURS.get(m, m), f"{j[0]}, KANAMD {j[1]}"]
        if got[m, j] != ref:
            bad += 1
            print(f"{m} {j[0]}, KANAMD {j[1]}\n  original {ref}\n  here     {got[m, j]}")
    print(f"kanakey: {len(jobs) - bad} of {len(jobs)} as on the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
