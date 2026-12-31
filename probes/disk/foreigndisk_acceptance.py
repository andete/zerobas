#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: runs BASIC programs of our own and compares what they print with the recorded answers of the originals; nothing of a ROM is read.
"""Our disk ROM in original machines of all four generations: do BASIC programs that use the disk print what they print with the maker's disk ROM?

    python3 probes/disk/foreigndisk_acceptance.py [NAME...]

The machines are made by tools/install-foreign-machines.py: an original's BIOS and BASIC, without its own disk ROM. The programs are those of probes/basic/answers
that open, list, copy or delete files, and the recorded random ones for files (probes/programs/random_basic). Our own BASIC checks some mistakes itself that an original's leaves
to the disk ROM, so only this run sees a check that the disk ROM lacks.
"""
import concurrent.futures
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "basic"), os.path.join(ROOT, "probes", "programs")]
import answers  # noqa: E402
import random_programs  # noqa: E402

MACHINES = {"1": "ZB_FOREIGN_VG_8020", "2": "ZB_FOREIGN_MSX2B", "2+": "ZB_FOREIGN_MSX2P", "r": "ZB_FOREIGN_MSXTR"}
KINDS = ["bdos", "files", "memory", "mistakes3", "mix", "mix2", "mix3", "names", "pages", "ramdisk", "rawfile"]
DISK = re.compile(r"OPEN *\"(?!CRT|LPT|GRP|CAS)|FILES|KILL|NAME|COPY|SAVE|LOAD|DSK|MERGE|F37D", re.I)
# not for these machines: name -> why
SKIP = {n: "D-FCBCHARS: our disk ROM's create and open take a name no file can have; an original's COPY of a picture leaves that check to them" for n in ("picname.msx2", "picpath.tr")}


def recorded(name):
    """one program of probes/basic/answers -> the machines that print something else"""
    which = {".jp": ["1", "2", "2+", "r"], ".msx2": ["2", "2+", "r"], ".msx2p": ["2+", "r"], ".tr": ["r"]}.get(os.path.splitext(name)[1], ["1", "2", "2+", "r"])
    want = open(os.path.join(answers.DIR, name + ".out")).read()
    return name, {m: t for m, t in answers.run(name, [MACHINES[g] for g in which]).items() if t.rstrip() != want.rstrip()}, want


def main(argv):
    names = [n for n in (os.path.basename(p)[:-4] for p in sorted(glob.glob(os.path.join(answers.DIR, "*.bas"))))
             if not n.endswith(".jp") and n not in SKIP and DISK.search(open(os.path.join(answers.DIR, n + ".bas")).read())]
    if argv:
        names = [n for n in names if n in argv]
    red = 0
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        for name, bad, want in pool.map(recorded, names):
            for m, t in bad.items():
                red += 1
                a, b = want.split("\n"), t.split("\n")
                k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                print(f"{name} on {m}, line {k + 1}: original {a[k:k + 1]}, with our disk ROM {b[k:k + 1]}")
    print(f"{len(names)} programs, {red} wrong")
    random_programs.OURS.update(MACHINES)
    kinds = [k for k in KINDS if not argv or k in argv]
    if kinds:
        red += random_programs.check(kinds, 4)
    print("foreigndisk-acceptance:", "RED" if red else "GREEN")
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
