#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""DSKI$ and DSKO$ when the drive cannot do it: a protected disk, a wrong checksum, no such sector, no disk.

    python3 probes/disk/dskierr_probe.py MACHINE...             measure
    python3 probes/disk/dskierr_probe.py --check MACHINE...     compare with dskierr_probe.out

A row: the case, then the error number after each of its statements, 0 for none. The disk with a wrong checksum is a DMK image made here,
from the format's public description. Its sector 700 is bad.

CLEAN-ROOM: typed lines in, the text screen out. No ROM byte is read.
"""
import gzip
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402

EMPTY = os.path.join(HERE, "..", "..", "disk", "empty720.dsk")
RECORD = os.path.join(HERE, "..", "..", "evidence", "dskierr_probe.out")
TRACK = 6250
READ, WRITE, PAST, PASTW = "A$=DSKI$(0,700)", "DSKO$0,701", "A$=DSKI$(0,1440)", "DSKO$0,1440"
CASES = [("protected disk", "protected", ['SAVE"X"', WRITE, PASTW, READ, PAST]),
         ("sector 700 bad", "bad", [READ, WRITE, PAST, PASTW]),
         ("no disk", None, [READ, WRITE, PAST, PASTW])]


def crc(data):
    c = 0xFFFF
    for x in data:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c.to_bytes(2, "big")


def dmk(image, bad):
    """A 720 KB disk as a DMK image; the sectors in `bad` have a wrong checksum."""
    out = bytearray([0, 80]) + (TRACK + 128).to_bytes(2, "little") + bytes(12)
    for side in range(160):
        track, marks = bytearray(b"\x4e" * 80 + bytes(12) + b"\xc2\xc2\xc2\xfc" + b"\x4e" * 50), b""
        for r in range(9):
            n = side * 9 + r
            head = b"\xa1\xa1\xa1\xfe" + bytes([side // 2, side % 2, r + 1, 2])
            data = b"\xa1\xa1\xa1\xfb" + image[n * 512:n * 512 + 512]
            track += bytes(12)
            marks += (len(track) + 3 + 128 | 0x8000).to_bytes(2, "little")
            track += head + crc(head) + b"\x4e" * 22 + bytes(12) + data + crc(data + b"x" if n in bad else data) + b"\x4e" * 80
        out += marks.ljust(128, b"\0") + track.ljust(TRACK, b"\x4e")
    return bytes(out)


def disks():
    """The images' names. openMSX takes a packed image as write-protected."""
    with open(EMPTY, "rb") as f:
        image = f.read()
    names = {"protected": probe_tmp.tmp("dskierr") + ".dsk.gz", "bad": probe_tmp.tmp("dskierr") + ".dmk"}
    with gzip.open(names["protected"], "wb") as f:
        f.write(image)
    with open(names["bad"], "wb") as f:
        f.write(dmk(image, {700}))
    return names


def run(machine, names):
    groups = []
    for _, disk, lines in CASES:
        groups.append(["!diska " + ("{%s}" % names[disk] if disk else "eject")])
        for line in lines:
            groups[-1] += ["ERROR 200", line, "?\"E\";ERR"]
    rows = []
    for (name, _, lines), got in zip(CASES, msxrun.sessions(machine, groups, disks={"a": EMPTY}, limit=100)):
        said = [[r.strip() for r in s if r.strip().startswith("E ")] for s in got.screens[3::3]]
        codes = [int(s[-1][1:]) if s else -1 for s in said]
        rows.append("%-15s %s" % (name, "  ".join("%s: %d" % (x, 0 if e == 200 else e) for x, e in zip(lines, codes))))
    return rows


def main(args):
    check = args[:1] == ["--check"]
    names, machines = disks(), args[check:]
    with ThreadPoolExecutor(6) as pool:
        got = dict(zip(machines, pool.map(lambda m: run(m, names), machines)))
    if not check:
        for m, rows in got.items():
            print("\n".join(["== " + m, *rows]))
        return 0
    with open(RECORD, encoding="utf-8") as f:
        want = [x.splitlines()[1:] for x in f.read().split("== ")[1:]]
    if any(w != want[0] for w in want):
        sys.exit("dskierr: the recorded machines do not agree")
    wrong = 0
    for m, rows in got.items():
        for i, w in enumerate(want[0]):
            g = rows[i] if i < len(rows) else "nothing"
            if g != w:
                wrong += 1
                print(f"{m}: {g}\n    originals: {w}")
    print(f"dskierr: {len(want[0]) * len(got) - wrong} of {len(want[0]) * len(got)} as the originals")
    return wrong != 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
