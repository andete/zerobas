#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""BASIC started anew through a disk ROM's $4022 while a program holds H.STKE: how often the hook is called, and with which HIMEM.

Resident software installs itself this way: it claims H.STKE, starts BASIC anew, and takes its memory at the call.

CLEAN-ROOM: our own small program in RAM on the originals and on ours; it counts the calls and copies the published HIMEM ($FC4A).

  python3 probes/cartridge/stkerestart_probe.py --record     the originals -> evidence/stkerestart_probe.out
  python3 probes/cartridge/stkerestart_probe.py --check [OURS ...]
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "evidence", "stkerestart_probe.out")
REFS = ["Philips_VG_8020+Sony_HBD-F1", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSXTR_JP_DISK"]
# $C000, the hook: count at $C060, the first call's HIMEM at $C061
HOOK = [0xF5, 0xE5, 0x21, 0x60, 0xC0, 0x34, 0x35, 0x34, 0x7E, 0x3D, 0x20, 0x06, 0x2A, 0x4A, 0xFC, 0x22, 0x61, 0xC0, 0xE1, 0xF1, 0xC9]
# $C040: the main disk ROM's slot (MASTER, $F348) in IY, $4022 in IX, CALSLT
START = [0x3A, 0x48, 0xF3, 0xF5, 0xFD, 0xE1, 0xDD, 0x21, 0x22, 0x40, 0xC3, 0x1C, 0x00]


def program():
    data = [(0xC000 + i, b) for i, b in enumerate(HOOK)] + [(0xC040 + i, b) for i, b in enumerate(START)]
    data += [(0xC060, 0), (0xFEDB, 0), (0xFEDC, 0xC0), (0xFEDA, 0xC3)]
    lines = ["10 FOR I=1 TO %d:READ A$,B$:POKE VAL(\"&H\"+A$),VAL(\"&H\"+B$):NEXT" % len(data), "20 DEFUSR=&HC040:A=USR(0)"]
    for k in range(0, len(data), 8):
        lines.append(f"{100 + k} DATA " + ",".join(f"{a:X},{b:X}" for a, b in data[k:k + 8]))
    return "\r\n".join(lines) + "\r\n"


def answer(machine):
    disk = msxrun.disk({"P.BAS": program()})
    s = msxrun.session(machine, ["", 'RUN"P.BAS"', "PRINT", '?"#";PEEK(&HC060);PEEK(&HC062)'], disks={"a": disk}, limit=90)
    rows = [r.strip() for scr in s.screens for r in scr if r.strip().startswith("#") or r.strip().startswith("No")]
    return rows[-1] if rows else f"nothing: {s.messages}"


def main():
    record = sys.argv[1:2] == ["--record"]
    machines = REFS if record else sys.argv[2:] or OURS
    with ThreadPoolExecutor(2) as ex:
        got = dict(zip(machines, ex.map(answer, machines)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/cartridge/stkerestart_probe.py --record\n# calls of H.STKE up to the first Ok, high byte of HIMEM at the first call\n"
                    + "".join(f"{m}: {a}\n" for m, a in got.items()))
        print(open(OUT).read())
        return 0
    want = [x.split(": ", 1)[1].strip() for x in open(OUT) if not x.startswith("#")]
    bad = [f"{m}: {a}, the originals {sorted(set(want))}" for m, a in got.items() if a not in want]
    print(*bad, f"stkerestart: {len(got) - len(bad)} of {len(got)} as an original", sep="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
