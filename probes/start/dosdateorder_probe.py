#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: commands typed under our own MSX-DOS and the text screen after them. No ROM byte is read.
"""The order of a date in MSX-DOS: what DATE prints and takes, and DIR. The machine's BIOS names it ($002B) and the disk ROM hands it on in $F30E.

    python3 probes/start/dosdateorder_probe.py --record      the originals' lines to evidence/dosdateorder_probe.out
    python3 probes/start/dosdateorder_probe.py --check       ours against that file

The machines have no clock chip, so the date starts at 1984-1-1. The months-first order has no machine of ours."""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import msxrun  # noqa: E402

OUT = os.path.join(ROOT, "evidence", "dosdateorder_probe.out")
ORIGINALS = {"month first": "Philips_VG_8020+Sony_HBD-F1", "day first": "Sony_HB-75P+Sony_HBD-F1", "year first": "National_CF-3300"}
OURS = {"zerobas_MSX1_EU_DISK": "day first", "zerobas_MSX1_JP_DISK": "year first"}
TYPED = ["", "", "DATE", "3-4-05", "DATE", "", "DATE", "25-12-90", "DATE", "", "DIR *.SYS"]


def run(machine):
    got = msxrun.session(machine, TYPED, disks={"a": msxrun.disk({}, base=os.path.join(ROOT, "build", "zerobas-dos-720k.dsk"))},
                         limit=60, silent=8)
    return [r.strip() for r in (got.screens or [[]])[-1] if r.strip() and "version" not in r and "BSD" not in r]


def main():
    want = {}
    if "--record" in sys.argv:
        with ThreadPoolExecutor(3) as pool, open(OUT, "w") as f:
            f.write("# command: python3 probes/start/dosdateorder_probe.py --record\n")
            for (order, m), rows in zip(ORIGINALS.items(), pool.map(run, ORIGINALS.values())):
                f.write("\n".join([f"== {order}: {m}"] + rows) + "\n")
        return 0
    for ln in open(OUT).read().splitlines():
        if ln.startswith("== "):
            rows = want[ln[3:].split(":")[0]] = []
        elif ln[:1] != "#":
            rows.append(ln)
    bad = 0
    with ThreadPoolExecutor(2) as pool:
        for m, rows in zip(OURS, pool.map(run, OURS)):
            wrong = [(a, b) for a, b in zip(rows + ["-"] * 30, want[OURS[m]]) if a != b]
            bad += bool(wrong)
            print(f"{m}: " + (f"as the original, {OURS[m]}" if not wrong else "WRONG"), *(f"  {a}\n  {b}   the original" for a, b in wrong), sep="\n")
    print("ALL PASS" if not bad else "FAIL")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
