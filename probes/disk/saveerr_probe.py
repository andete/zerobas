#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""SAVE that fails: is BASIC's own file closed again, so that the next SAVE works?

The disk has no free cluster. A long program and a short one cannot be saved on it;
after each a SAVE to the screen, which needs the same file 0. Then the same without a disk: a SAVE to the graphics screen
from a text mode, which fails at the first character.

    python3 probes/disk/saveerr_probe.py MACHINE...             measure
    python3 probes/disk/saveerr_probe.py --check MACHINE...     compare with the .out: the errors, the modes, PTRFIL

A row is the line, the published hooks on its way (probes/disk/fileflow_probe.py has the form; the characters written are left
out), the error H.ERRO saw, and PTRFIL and the blocks at the end.

CLEAN-ROOM: typed lines in; calls at published entries, their registers and work-area cells out. No ROM byte is read.
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fileflow_probe as flow  # noqa: E402

LONG = "|".join(f"{n} REM " + "X" * 110 for n in range(20, 70, 10))
DISK = LONG + '|SAVE"AC",A|SAVE"CRT:"|NEW|10 A=1|SAVE"AD",A|SAVE"CRT:"'
PLAIN = 'SAVE"GRP:"|SAVE"CRT:"|SAVE"CRT:"'
PAIR = {"zerobas_MSX1_EU": "Philips_VG_8020", "zerobas_MSX1_EU_DISK": "REF_VG_8020_NMS_1200",
        "zerobas_MSX2_EU_DISK": "Philips_NMS_8250"}


def full_disk(path):
    """An empty 720 KB disk whose FAT has every cluster in use (bad, $FF7), so that no file is needed."""
    img = bytearray(1440 * 512)
    img[0:30] = bytes((0xEB, 0xFE, 0x90)) + b"ZEROBAS " + bytes((0, 2, 2, 1, 0, 2, 112, 0, 0xA0, 5, 0xF9, 3, 0, 9, 0, 2, 0, 0, 0))
    img[0x1E:0x20] = b"\xd0\xc9"                                # a boot sector that only returns
    fat = bytearray(b"\xf9\xff\xff" + b"\xf7\x7f\xff" * 357)[:1536].ljust(1536, b"\0")
    img[512:512 + 1536] = img[2048:2048 + 1536] = fat
    with open(path, "wb") as f:
        f.write(img)


def rows(machine):
    disk = "DISK" in machine or "NMS" in machine
    head = flow.HEAD
    if disk:
        full_disk(flow.base(machine, "DSK", DISK) + ".dsk")
        if "8250" not in machine and "MSX2" not in machine:      # no clock chip: the date question
            head += 'after time %s {type "\\r"}\n' % ("6.5" if machine.startswith("z") else "18")
    out = []
    for line in flow.run((machine, ("DSK" if disk else "GRP", DISK if disk else PLAIN)), head):
        if not line.startswith("SAVE"):
            continue
        stmt, log = line.split(" |", 1)
        log, end = log.rsplit(" / ", 1)
        way = [w.split(":")[0] for w in log.split() if re.match(r"(NULO|NTFL|ERRO|STKE|MAIN|GEND:02)", w)]
        err = re.search(r"ERRO:....(..)", log)
        if "MAIN" not in way:
            raise SystemExit(f"saveerr: {machine} did not take the line {stmt}: no reading")
        ptr, blocks = end.split()[0], [b[:2] for b in end.split()[1:3]]
        out.append(f"{stmt:12s} | {' '.join(way):38s} | error {int(err[1], 16) if err else 0:2d} | file in use {ptr}, modes {' '.join(blocks)}")
    return out


def main(argv):
    check = argv[:1] == ["--check"]
    machines = argv[check:]
    with ThreadPoolExecutor(3) as ex:
        got = dict(zip(machines, ex.map(rows, machines)))
    if not check:
        print("# command: python3 probes/disk/saveerr_probe.py " + " ".join(machines))
        for m in machines:
            print("\n".join(f"{m:22s} | {r}" for r in got[m]))
        return 0
    want = [l.rstrip("\n").split(" | ", 1) for l in open(os.path.join(HERE, "..", "..", "evidence", "saveerr_probe.out")) if " | " in l]
    bad = 0
    for m in machines:
        w = [r for n, r in want if n.strip() == PAIR[m]]
        cut = lambda r: (r.split(" | ")[0], *r.split(" | ")[2:])      # the way is for reading
        same = [cut(a) == cut(b) for a, b in zip(got[m], w)]
        for ok, a, b in zip(same, got[m], w):
            if not ok:
                print(f"DIFF {m}: {a}\n     {PAIR[m]}: {b}")
        good = len(got[m]) == len(w) and all(same) and bool(w)
        bad += not good
        print(f"saveerr {m}: {sum(same)} of {len(w)} as the {PAIR[m]}")
    print("saveerr:", "FAIL" if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
