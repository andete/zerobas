#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: programs of our own go in, what they print comes out (probes/lib/basrun.py); nothing of a ROM is read.
"""BASIC programs with the originals' printed answers on record: ours has to print the same.

    python3 probes/basic/answers.py --check [NAME...]      ours against the record
    python3 probes/basic/answers.py --record NAME...       run the originals and write probes/basic/answers/NAME.out
    python3 probes/basic/answers.py --dos2 [--record] [NAME...]    the same with the MSX-DOS 2 kernel: its own answers are in answers/dos2, where it has others

A program is probes/basic/answers/NAME.bas and prints with LPRINT. It is recorded only when all six originals print the same.
NAME ending in .jp: what only the Japanese machines do, with the three Japanese originals and our three; in .eu: the European ones. Ending in .nodisk: an MSX1 without a disk ROM, the program from tape; in .msx1: the two MSX1 originals; in .msx2: MSX2 and up; in .msx2p: MSX2+ and turbo R; in .tr: the turbo R alone."""
import concurrent.futures
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import basrun  # noqa: E402

DIR = os.path.join(HERE, "answers")
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSXTR_JP_DISK"]     # the turbo R in its MSX-DOS 1 mode, as the originals

JAPAN = [["National_CF-3300", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"], ["zerobas_MSX1_JP_DISK", "zerobas_MSX2_JP_DISK", "zerobas_MSXTR_JP_DISK"]]
EUROPE = [["Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P"], ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK"]]
MSX2 = [["Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"], ["zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]]

MSX2P = [["Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"], ["zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]]


DOS2 = ["Philips_NMS_8250+msxdos2", "zerobas_MSX2_EU+zerobas-dos2+zerobas-disk"]
DOS2_TR = ["Panasonic_FS-A1GT", "zerobas_MSXTR_JP_DISK"]                    # for .jp, .msx2p and .tr: the kernel 2.31 built into the turbo R
NOT_DOS2 = ["leaks4.msx2", "width4180.msx2", "calls", "for_single"]        # too long for the original, a question that waits for a key, and no line to print
# ours answers otherwise: each is under "What differs from 2.20" in disk2/docs/disk-basic.md
LEFT_DOS2 = ["farrecord", "file_position", "fileblock", "filebuf", "kanjifcb", "kanjitable"]


def japan(name):
    return bool(re.search(r"\.(jp|tr|msx2p)$", name))


def dos2(record, names):
    names = names or [n for n in sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(DIR, "*.bas"))) if n not in NOT_DOS2 and not n.endswith((".msx1", ".nodisk"))]
    bad, one = 0, len(names) == 1
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        for name, got in zip(names, ex.map(lambda n: run(n, (DOS2_TR if japan(n) else DOS2)[not record:][:1], japan(n)), names)):
            got, usual, own = next(iter(got.values())), os.path.join(DIR, name + ".out"), os.path.join(DIR, "dos2", name + ".out")
            if record:
                if "NO ANSWER" in got or not got.strip():
                    print(f"{name}: no answer, not recorded: {got[:200]!r}")
                    bad += 1
                elif got != open(usual).read():
                    open(own, "w").write(got)
                    print(f"{name}: recorded, not as without the kernel")
                continue
            want = open(own if os.path.exists(own) else usual).read()
            if (got != want) != (name in LEFT_DOS2) or got != want and one:
                bad += 1
                print(f"{name}:" + (" now as the original, take it out of LEFT_DOS2" if got == want else ""))
                for i, (w, g) in enumerate(zip(want.split("\n") + [""] * 999, got.split("\n") + [""] * 999), 1):
                    if w != g and i < 999:
                        print(f"  line {i}: {g!r}, the original {w!r}")
    print(f"{len(names) - bad} of {len(names)} programs {'recorded or as before' if record else 'as with the original kernels'}")
    return 1 if bad else 0


def machines_for(name, record):
    if name.endswith(".jp"):
        return JAPAN[0] if record else JAPAN[1]
    if name.endswith(".eu"):
        return EUROPE[0] if record else EUROPE[1]
    if name.endswith(".nodisk"):
        return ["Philips_VG_8020"] if record else ["zerobas_MSX1_EU"]
    if name.endswith(".msx1"):
        return basrun.REFS[:2] if record else OURS[:1]
    if name.endswith(".msx2"):
        return MSX2[0] if record else MSX2[1]
    if name.endswith(".msx2p"):
        return MSX2P[0] if record else MSX2P[1]
    if name.endswith(".tr"):
        return ["Panasonic_FS-A1GT" if record else "zerobas_MSXTR_JP_DISK"]
    return basrun.REFS if record else OURS


def run(name, machines, volume=False):
    text = open(os.path.join(DIR, name + ".bas")).read().replace("\n", "\r\n")
    longer = re.search(r"limit=(\d+)", text)                  # in a REM: the machine's own seconds
    got = basrun.run(text, machines, limit=int(longer[1]) if longer else 60, volume=volume)
    return {m: f"NO ANSWER: {a.error}\n" if a.error else "\n".join(line.rstrip() for line in a.printer).rstrip() + "\n" for m, a in got.items()}


def main(argv):
    if argv[:1] == ["--dos2"]:
        return dos2("--record" in argv, [a for a in argv[1:] if not a.startswith("--")])
    record = argv[:1] == ["--record"]
    names = argv[1:] or sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(DIR, "*.bas")))
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(2 if record else 4) as ex:
        for name, got in zip(names, ex.map(lambda n: run(n, machines_for(n, record)), names)):
            path = os.path.join(DIR, name + ".out")
            if record:
                if len(set(got.values())) > 1 or "NO ANSWER" in "".join(got.values()) or not next(iter(got.values())).strip():
                    bad += 1
                    print(f"{name}: the originals differ or gave no answer, not recorded")
                    print("\n".join(f"  {m}: {t[:300]!r}" for m, t in got.items()))
                else:
                    open(path, "w").write(next(iter(got.values())))
                    print(f"{name}: recorded")
                continue
            want = open(path).read().split("\n")
            for m, t in got.items():
                t = t.split("\n")
                wrong = [(i, w, g) for i, (w, g) in enumerate(zip(want + [""] * len(t), t + [""] * len(want)), 1) if w != g]
                bad += bool(wrong)
                for i, w, g in wrong[:5]:
                    print(f"{name} on {m}, line {i}: {g!r}, the originals {w!r}")
    if not record:
        runs = sum(len(machines_for(n, False)) for n in names)
        print(f"{runs - bad} of {runs} runs as the originals")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
