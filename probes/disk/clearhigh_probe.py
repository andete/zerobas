#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""CLEAR to an address inside the disk ROM's own memory: how much a program gets, and what the disk statements do then.

For each memory top: FRE(0), BLOAD, OPEN and INPUT#, FILES, SAVE, then a CLEAR back to &HD000 and SAVE again. An answer is what
the screen shows: `ok`, `E n` (the error), `restart` (the start-up text or the date question is back) or `hangs`. FRE(0) is given as
a number.

    python3 probes/disk/clearhigh_probe.py [MACHINE ...]            the five originals without MSX-DOS 2, or the machines named
    python3 probes/disk/clearhigh_probe.py --check MACHINE ...      ours: FRE(0) as the originals, the disk refused from &HEC00 on

CLEAN-ROOM: typed BASIC lines and the text screen.
"""
import pathlib
import re
import struct
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "probes/lib")]
import msxrun  # noqa: E402

REFS = ["National_CF-3300", "Philips_VG_8020+Sony_HBD-F1", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX"]
TOPS = ["DE00", "E400", "EC00", "F000", "F37F"]
BIN = bytes([0xFE]) + struct.pack("<HHH", 0xC000, 0xC0FF, 0xC000) + bytes([0xC9]) + bytes(range(1, 256))
FRE = {"DE00": 23311, "E400": 24847, "EC00": 26895, "F000": 27919, "F37F": 28814}
STEPS = [("BLOAD", 'BLOAD"X.BIN":?"=";PEEK(&HC005)', r"= ?5\b"), ("INPUT#", 'OPEN"T"FORINPUTAS#1:INPUT#1,A$:CLOSE:?"=";A$', "=HELLO"),
         ("FILES", 'FILES:?"="', r"X +\.BIN"), ("SAVE", 'SAVE"Q.BAS":?"="', "=")]
BACK = [("lower", 'CLEAR200,&HD000:?"=";FRE(0)', r"= ?\d+"), ("SAVE", 'SAVE"R.BAS":?"="', "="), ("FILES", 'FILES:?"="', r"X +\.BIN")]


def told(rows, line, want):
    """What the screen says to one typed line, on a screen that was empty before it."""
    text = "\n".join(r.strip() for r in rows)
    if re.search(r"Enter date|BASIC version", text):
        return "restart"
    if line[:12] not in text:
        return "hangs"
    text = text[text.rindex(line[:12]) + len(line):] if line in text else text[text.rindex(line[:12]) + 12:]
    errors = {"Disk offline": 70, "Disk I/O error": 69, "Bad FAT": 60, "Input past end": 55, "Out of memory": 7}
    return next((f"E {n}" for t, n in errors.items() if t in text), "ok" if re.search(want, text) else "hangs")


def case(job):
    machine, top = job
    disk = msxrun.disk({"X.BIN": BIN, "T": "HELLO\r\n"})
    lines = ["", f"CLEAR200,&H{top}", '?"=";FRE(0)']
    for _name, line, _want in STEPS + BACK:
        lines += ["CLS", line]
    s = msxrun.session(machine, lines, disks={"a": disk}, silent=12, limit=600)
    screens = s.screens + [[]] * len(lines)
    free = re.search(r"^ *= ?(\d+)", "\n".join(screens[2]), re.M)
    out = [f"{top} FRE(0) {free.group(1) if free else '?'}"]
    for n, (name, line, want) in enumerate(STEPS + BACK):
        out.append(f"{name} {told(screens[4 + 2 * n], line, want)}")
        if out[-1].endswith(("restart", "hangs")):
            break
    return " | ".join(out)


def expected(top):
    low = top < "EC00"
    return " | ".join([f"{top} FRE(0) {FRE[top]}"] + [f"{n} {'ok' if low else 'E 70'}" for n, _l, _w in STEPS] + [f"{n} ok" for n, _l, _w in BACK])


def main():
    check = "--check" in sys.argv
    machines = [a for a in sys.argv[1:] if a != "--check"] or REFS
    jobs, bad = [(m, t) for m in machines for t in TOPS], 0
    with ThreadPoolExecutor(6) as ex:
        for (m, t), got in zip(jobs, ex.map(case, jobs)):
            wrong = check and got != expected(t)
            bad += wrong
            print(f"{m}: {got}" + (f"\n   WRONG, expected {expected(t)}" if wrong else ""))
    if check:
        print("FAIL" if bad else "ALL PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
