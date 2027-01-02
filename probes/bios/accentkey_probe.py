#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The accent key of an international keyboard: what the next key types, with SHIFT, CODE and CAPS LOCK, and other keys behind it.

CLEAN-ROOM: black box: keys pressed on the matrix, what INKEY$ gives, the published cell KANAST ($FCAC).

usage: accentkey_probe.py --record              the originals, to accentkey_probe.out
       accentkey_probe.py --check [MACHINE ...] ours against that; exit 1 on a difference

A line is MACHINES|CASE|answers: for each key pressed the codes INKEY$ gave (`-`: none), then KANAST behind a slash when it is not 0.
"""
import concurrent.futures
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "accentkey_probe.out")
REFS = ["Philips_VG_8020", "Philips_NMS_8250", "Sony_HB-F700P"]
OURS = {"zerobas_MSX1_EU": "Philips_VG_8020", "zerobas_MSX2_EU": "Philips_NMS_8250"}
MOD = {"s": 1, "c": 2, "g": 4, "k": 16}         # SHIFT, CTRL, GRAPH, CODE: bits of row 6
NAMED = {"acc": (2, 32), "ret": (7, 128), "spc": (8, 1), "caps": (6, 8), "f1": (6, 32), "esc": (7, 4), "bs": (7, 32), "up": (8, 32), "n5": (10, 1)}
LETTERS = "aeiouybcnz"


def place(name):
    if name in NAMED:
        return NAMED[name]
    n = int(name) if name.isdigit() else 22 + ord(name) - 97 if name.isalpha() else 10 + "-=\\[];'`,./".index(name)
    return n >> 3, 1 << (n & 7)


CASES = {f"accent{'+' if a else ''}{a} then {'shift ' if s else ''}letters{' caps' if c else ''}":
         ["caps"] * c + [x for l in LETTERS for x in (a + ":acc", s + ":" + l)]
         for c in (0, 1) for a in ("", "s", "k", "sk") for s in ("", "s")}
CASES["other keys"] = "acc 1 a acc ; a acc spc a acc ret a acc esc a acc bs a acc up a acc n5 a acc f1 a acc caps a caps a".split()
CASES["twice, with others held"] = "acc acc a acc s:acc a acc k:a acc g:a acc c:a a g:acc a c:acc a gk:acc a gs:acc e gsk:acc e".split()
CASES["held together"] = "gk:a gk:1 gk:; gsk:a gsk:1 cg:a cg:1 cg:[ ck:a ck:1 ck:[ cgs:a cks:a cks:[ cs:a cs:1 cs:[ c:acc a cs:acc a".split()
CASES["caps with GRAPH and CODE"] = "caps g:a g:1 gs:a gs:b ks:a ks:1 ks:, ks:h ks:; k:a k:1 k:9 gk:a c:a cs:a caps a".split()
PROGRAM = """10 K=0:DEFINT A-Z:POKE &HC000,0:POKE &HC001,77
20 A$=INKEY$:IF A$<>"" THEN FOR I=1 TO LEN(A$):LPRINT RIGHT$("0"+HEX$(ASC(MID$(A$,I))),2);:NEXT:GOTO 20
30 P=PEEK(&HC000):IF P=K THEN 20
40 K=P:LPRINT "/";HEX$(PEEK(&HFCAC));";":IF K<255 THEN 20
RUN""".split("\n")


def keys(case):
    t, out = 0.3, []

    def add(wait, what):
        nonlocal t
        out.append(f"after time {t:.2f} {{{what}}}")
        t += wait
    for i, step in enumerate(CASES[case]):
        mods, _, name = step.rpartition(":")
        held, (row, bit) = sum(MOD[m] for m in mods), place(name)
        if held:
            add(.05, f"keymatrixdown 6 {held}")
        add(.07, f"keymatrixdown {row} {bit}"), add(.07, f"keymatrixup {row} {bit}")
        if held:
            add(.05, f"keymatrixup 6 {held}")
        add(.07, f"debug write memory 0xC000 {1 + i if i < len(CASES[case]) - 1 else 255}")
    return """set ::gone 0
debug set_watchpoint write_mem 0xC001 {} { if {!$::gone && $::wp_last_value==77 && [machine_info time]>4} { set ::gone 1
""" + "\n".join(out) + "\n} }\n"


def run(job):
    machine, case = job
    text = msxrun.session(machine, PROGRAM, limit=60, silent=25, before=keys(case)).printer.decode("latin1")
    parts = "".join(text.split()).split(";")[:-1]
    assert len(parts) == len(CASES[case]), f"{machine} {case}: {len(parts)} of {len(CASES[case])} answers"
    return " ".join((p.split("/")[0] or "-") + ("" if p.endswith("/0") else "/" + p.split("/")[1]) for p in parts)


def main(argv):
    record = argv[:1] == ["--record"]
    machines = REFS if record else argv[1:] or list(OURS)
    jobs = [(m, c) for m in machines for c in CASES]
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        got = dict(zip(jobs, ex.map(run, jobs)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/accentkey_probe.py --record\n")
            for c in CASES:
                for text in dict.fromkeys(got[m, c] for m in REFS):
                    f.write(",".join(m for m in REFS if got[m, c] == text) + f"|{c}: {' '.join(CASES[c])}|{text}\n")
        return 0
    want = {}
    for x in open(OUT).read().split("\n"):
        if x and x[0] != "#":
            names, case, text = x.split("|", 2)
            want.update({(m, case.split(": ")[0]): text for m in names.split(",")})
    bad = 0
    for m, c in jobs:
        ref = want[OURS.get(m, "Philips_VG_8020"), c]
        if got[m, c] != ref:
            bad += 1
            print(f"{m} {c}\n  original {ref}\n  here     {got[m, c]}")
    print(f"accentkey: {len(jobs) - bad} of {len(jobs)} as on the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
