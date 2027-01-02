#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""DSKI$ and DSKO$ look at the disk first: the buffer over that look, a disk without a format, and no disk.

    python3 probes/disk/dskibuf_probe.py MACHINE [MACHINE...]
    python3 probes/disk/dskibuf_probe.py --check MACHINE [MACHINE...]    against evidence/dskibuf_probe.out

After seconds without a transfer a statement has to find out whether it is still the same disk. A sector is read with DSKI$, and written
elsewhere with DSKO$ after such a pause: is it the same sector on the disk afterwards? Then the error of the first DSKI$ on a disk of zeros, on
one whose first FAT sector has a wrong checksum (sector 700 is good), and with an empty drive.
CLEAN-ROOM: typed lines, the text on the screen and our own disk's sectors afterwards; no memory is read.
"""
import os, sys, concurrent.futures
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import dskierr_probe  # noqa: E402
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402
PATTERN = bytes((i * 7 + 3) & 255 for i in range(512))
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "dskibuf_probe.out")


def said(s, line):
    rows = [x.strip() for x in s.screens[-1]] if s.screens else []
    return rows[len(rows) - rows[::-1].index(line)] if line in rows else "?"


def one(job):
    machine, what = job
    date = [""] if "3300" in machine or "MSX1" in machine else []       # these ask for the date
    if what == "buffer":
        disk = bytearray(msxrun.disk({"A.TXT": "hello"}))
        disk[700 * 512:701 * 512] = PATTERN
        s = msxrun.session(machine, date + ["A$=DSKI$(0,700)", "PRINT 1", "DSKO$ 0,710", "A$=DSKI$(0,700):DSKO$ 0,711"], disks={"a": bytes(disk)},
                           limit=60, silent=6)
        return " ".join("kept" if s.disks["a"][n * 512:n * 512 + 512] == PATTERN else "LOST" for n in (710, 711))
    if what == "FAT":
        name = probe_tmp.tmp("dskibuf-" + machine) + ".dmk"      # the machines run at the same time
        with open(name, "wb") as f: f.write(dskierr_probe.dmk(msxrun.disk({"A.TXT": "hello"}), {1}))
        s = msxrun.session(machine, date + ["!diska {%s}" % name, "A$=DSKI$(0,700)"], limit=60, silent=6)
        return said(s, "A$=DSKI$(0,700)")
    line = "A$=DSKI$(0,0)"
    s = msxrun.session(machine, date + [line], disks={"a": bytes(737280)} if what == "zeros" else {}, limit=60, silent=6)
    return said(s, line)


def main():
    args = sys.argv[1:]
    check = args[:1] == ["--check"]
    machines = args[check:]
    jobs = [(m, w) for m in machines for w in ("buffer", "zeros", "FAT", "no disk")]
    with concurrent.futures.ThreadPoolExecutor(5) as ex:
        got = dict(zip(jobs, ex.map(one, jobs)))
    rows = {m: f"after a pause, at once: {got[m, 'buffer']}; a disk of zeros: {got[m, 'zeros']}; a bad FAT sector: {got[m, 'FAT']}; no disk: {got[m, 'no disk']}" for m in machines}
    if not check:
        for m in machines: print(f"{m}: {rows[m]}")
        return 0
    want = dict(ln.rstrip("\n").split(": ", 1) for ln in open(OUT) if not ln.startswith("#"))
    # MSX-DOS 2 goes by the boot sector, not by the FAT's first byte
    bad = [m for m in machines if rows[m] != want["Panasonic_FS-A1GT" if "MSXTR" in m else "National_CF-3300"]]
    for m in machines: print(f"{'differs' if m in bad else 'as the originals'}: {m}: {rows[m]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
