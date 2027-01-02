#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""PUTCHR ($0139 in the sub-ROM): how letters become kana on Japanese MSX2 machines and up, as a complete table.

CLEAN-ROOM: black box: the published PUTCHR, called through the published EXTROM ($015F) from our own few bytes in RAM, with the
published cells CHRCNT, ROMA and MODE set first; what stands in the key buffer (INKEY$) and in those three cells afterwards.

usage: romaji_probe.py --record              the originals, to romaji_probe.out
       romaji_probe.py --check [MACHINE ...] ours against that; exit 1 on a difference

A line is MACHINES|what waits|answers, one per character sent: the codes that came out, then "/" and the letters that wait, when
any do, and "'" when bit 7 of MODE is set: the last letter was a capital.
"""
import concurrent.futures
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "romaji_probe.out")
REFS = ["Sony_HB-F1XD", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = {"zerobas_MSX2_JP": "Sony_HB-F1XD", "zerobas_MSX2P_JP": "Panasonic_FS-A1WSX", "zerobas_MSXTR_JP": "Panasonic_FS-A1GT"}
CODE = "3A 01 C1 47 3A 00 C1 04 05 DD 21 39 01 CD 5F 01 FB C9"      # A = ($C100), Z when ($C101) = 0, EXTROM with IX = $0139
CONS = "BCDFGHJKLMNPQRSTVWYZ"
PAIRS = "BY CH CY DH DY FY GY HY JY KY LY MY NY PY RY SH SY TH TS TY VY ZY BC GH QY TN WY YH ZQ".split()
LOW, CAP, REST = (97, 122), (65, 90), [(0, 31), (32, 64), (91, 96), (123, 160), (161, 223), (224, 255)]
# (what waits, first and last character, KANAMD, MODE bit 0, Z clear)
JOBS = [(w, r, 255, 1, 1) for w in ["", *CONS, *PAIRS] for r in (LOW, CAP)]
JOBS += [(w, r, k, 1, 1) for w in ("", "K") for r in REST for k in (255, 0)]
JOBS += [(w, r, 255, m, z) for w in ("", "K") for r in (LOW, CAP, REST[1]) for m, z in ((0, 1), (1, 0), (0, 0))]
CHUNK = 12


def name(job):
    w, (lo, hi), kanamd, mode, z = job
    return f"{w or '-'}, {lo:02X}-{hi:02X}" + ("" if (kanamd, mode, z) == (255, 1, 1) else f", KANAMD {kanamd} MODE {mode} {'NZ' if z else 'Z'}")


def run(job):
    machine, jobs = job
    data = ",".join(f'"{w}",{lo},{hi},{k},{m},{z}' for w, (lo, hi), k, m, z in jobs).split(",")
    lines = [f"{200 + i} DATA " + ",".join(data[i * 24:i * 24 + 24]) for i in range((len(data) + 23) // 24)]
    program = f"""10 CLEAR 500,&HBFFF:FOR I=0 TO 17:READ A$:POKE &HC000+I,VAL("&H"+A$):NEXT:DEFUSR=&HC000:M=PEEK(&HFAFC) AND 126
20 FOR J=1 TO {len(jobs)}:READ W$,L,H,K,O,Z:POKE &HFCAD,K:POKE &HC101,Z:FOR C=L TO H
30 POKE &HFAF9,LEN(W$):IF W$<>"" THEN POKE &HFAFA,ASC(W$):IF LEN(W$)>1 THEN POKE &HFAFB,ASC(MID$(W$,2))
40 POKE &HFAFC,M+O:POKE &HC100,C:X=USR(0):N=PEEK(&HFAF9):P=PEEK(&HFAFC):POKE &HFAFC,M
50 A$=INKEY$:IF A$<>"" THEN LPRINT RIGHT$("0"+HEX$(ASC(A$)),2);:GOTO 50
60 IF N>0 THEN LPRINT "/";CHR$(PEEK(&HFAFA));:IF N>1 THEN LPRINT CHR$(PEEK(&HFAFB));:IF N>2 THEN LPRINT "+";
70 IF P>127 THEN LPRINT "'";
80 LPRINT " ";:NEXT:LPRINT ";":PRINT J:NEXT:END
100 DATA {CODE.replace(' ', ',')}
""" + "\n".join(lines) + "\nRUN"
    text = msxrun.session(machine, program.split("\n"), limit=110, silent=25).printer.decode("latin1")
    rows = [" ".join(r.split()) for r in text.replace("\r", "").replace("\n", "").split(";")[:-1]]
    assert len(rows) == len(jobs), f"{machine}: {len(rows)} of {len(jobs)} rows"
    return dict(zip(jobs, rows))


def main(argv):
    record = argv[:1] == ["--record"]
    machines = REFS if record else argv[1:] or list(OURS)
    work = [(m, JOBS[i:i + CHUNK]) for m in machines for i in range(0, len(JOBS), CHUNK)]
    got = {}
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        for (m, _), rows in zip(work, ex.map(run, work)):
            got.update({(m, j): r for j, r in rows.items()})
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/romaji_probe.py --record\n")
            for j in JOBS:
                for text in dict.fromkeys(got[m, j] for m in REFS):
                    f.write(",".join(m for m in REFS if got[m, j] == text) + f"|{name(j)}|{text}\n")
        return 0
    want = {}
    for x in open(OUT).read().split("\n"):
        if x and x[0] != "#":
            names, case, text = x.split("|", 2)
            want.update({(m, case): text for m in names.split(",")})
    bad = 0
    for (m, j), text in got.items():
        ref = want[OURS.get(m, m), name(j)]
        if text != ref:
            bad += 1
            print(f"{m} {name(j)}\n  original {ref}\n  here     {text}")
    print(f"romaji: {len(got) - bad} of {len(got)} rows as on the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
