#!/usr/bin/env python3
# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: own program and own disk images, published BDOS calls, the text screen. No ROM byte is read.
"""Which characters SFIRST, FOPEN, FCLOSE, FSIZE, FDEL and FREN refuse in an FCB's name, and whether they do so before they read the disk.

    python3 probes/disk/fcbodd_probe.py MACHINE ...            print the answers
    python3 probes/disk/fcbodd_probe.py --record MACHINE ...   write them to evidence/fcbodd_probe.out
    python3 probes/disk/fcbodd_probe.py --check [MACHINE ...]  each machine has to answer as the recorded original of its generation

The disk already has a file for each of the names (msxrun.disk's image, with its root directory filled in here), so a call that fails refuses the
name. The rows `no FAT` ask one name with code 1 on a disk whose first FAT sector cannot be read: a question about a disk error means that the call
read the disk. Place 2 stands behind code $83, the first half of a kanji on a machine that knows kanji names. FMAKE: evidence/fcbchars_probe.py@3934b4f4d.
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "lib")]
import dskierr_probe  # noqa: E402
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402

DOS = os.path.join(HERE, "..", "..", "build", "zerobas-dos-720k.dsk")
OUT = os.path.join(HERE, "..", "..", "evidence", "fcbodd_probe.out")
CODES = [c for c in range(1, 32)] + list(b' !"*+,./:;=?[]\x7f')
CALLS = "SOCZNRD"
PAIRS = {"zerobas_MSX1_EU_DISK": "Philips_VG_8020+Sony_HBD-F1", "zerobas_MSX1_JP_DISK": "National_CF-3300", "zerobas_MSX2_EU_DISK": "Philips_NMS_8250",
         "zerobas_MSX2P_JP_DISK": "Panasonic_FS-A1WSX", "zerobas_MSXTR_JP_DISK": "Panasonic_FS-A1GT"}


def disk(com, place):
    """A disk with the program, a file for each name with a code at this place, and a file Wnn.CCC for each."""
    image = bytearray(msxrun.disk({"CO.COM": com}, base=DOS))
    at = next(a for a in range(7 * 512, 14 * 512, 32) if image[a] == 0)
    for c in CODES:
        odd = bytearray(b"AAAAAAAABBB")
        odd[place] = c
        if place == 2:
            odd[1] = 0x83
        for name in (bytes(odd), b"W%02X     CCC" % c):
            image[at:at + 32] = name + bytes(21)
            at += 32
    return bytes(image)


def codes(screen, command):
    text = screen if isinstance(screen, str) else "\n".join(screen)
    text = re.sub(r"\s", "", text[text.rfind(command) + len(command):])
    if "z" not in text:
        return "no answer: " + text[-80:]
    text = text[:text.index("z")]
    got = [int(x, 16) for x in re.findall("[0-9A-F]{2}", text)]
    low = [c for c in CODES if c < 32]
    return " ".join((["01-1F"] if set(low) <= set(got) else [f"{c:02X}" for c in got if c < 32]) + [f"{c:02X}" for c in got if c > 31]) or "-"


def run(job):
    machine, place, call, com = job
    image = disk(com, place)
    command = f"CO {place}{call}"
    s = msxrun.session(machine, ["", "MODE 37", command], limit=300, silent=150, disks={"a": image})
    first = codes(s.screens[-1], command) if s.screens else "no answer"
    if place != 1:
        return [f"{call} place {place}: {first}"]
    bad = probe_tmp.tmp("fcbodd" + call + machine.replace("+", "-")) + ".dmk"
    with open(bad, "wb") as f:
        f.write(dskierr_probe.dmk(image, {1}))
    command += "X"
    s = msxrun.session(machine, ["", "MODE 37", command, "!diska {%s}" % bad, "~K"], limit=300, silent=30, disks={"a": image})
    text = "".join(s.screens[-1]) if s.screens else ""
    how = "reads the disk" if "error" in text else "refused without the disk" if "01 z" in text else "no answer"
    return [f"{call} place {place}: {first}", f"{call} code 01, a bad FAT: {how}"]


def answers(machine, com):
    with ThreadPoolExecutor(7) as pool:
        rows = list(pool.map(run, [(machine, p, c, com) for c in CALLS for p in (0, 1, 2)]))
    return [x for r in rows for x in r]


def known(machine, row):
    """Code $83 is a small letter on a European original, whose capital then stands in the name; ours keeps it (todo item D-NAMECAPS)."""
    return "_EU" in machine and "place 2" in row and row[0] in "SOZRD"


def main():
    mode = sys.argv[1] if sys.argv[1].startswith("--") else ""
    machines = (sys.argv[2:] if mode else sys.argv[1:]) or list(PAIRS)
    out = os.path.join(tempfile.mkdtemp(), "co.com")
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", os.path.join(HERE, "fcbodd.asm"), out], check=True)
    com = open(out, "rb").read()
    got = {}
    for m in machines:
        got[m] = answers(m, com)
        if mode != "--check":
            print(f"== {m}")
            print("\n".join(got[m]), flush=True)
    if mode == "--record":
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/disk/fcbodd_probe.py --record " + " ".join(machines) + "\n# The codes for which a call fails (S SFIRST, O FOPEN, C FCLOSE of an open file, Z FSIZE, "
                    "N FREN to the name, R FREN from it, D FDEL).\n")
            for m in machines:
                f.write(f"== {m}\n" + "\n".join(got[m]) + "\n")
    if mode != "--check":
        return 0
    recorded = dict(part.split("\n", 1) for part in open(OUT).read().split("== ")[1:])
    bad = 0
    for m in machines:
        wanted = recorded[PAIRS[m]].split("\n")[:-1]
        wrong = [(p, q) for p, q in zip(wanted, got[m]) if p != q and not known(m, p)]
        for p, q in wrong:
            print(f"WRONG {m}\n  original {p}\n  ours     {q}")
        bad += len(wrong)
        print(f"fcbodd {m}: {len(wanted) - len(wrong)} of {len(wanted)} rows as the {PAIRS[m]}")
    return bad > 0


if __name__ == "__main__":
    sys.exit(main())
