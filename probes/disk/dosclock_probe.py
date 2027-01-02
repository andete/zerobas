#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""BDOS calls that answer in registers, from an MSX-DOS program on machines with a clock chip: the time, the date, the free space.

probes/disk/dosclock.asm calls each and prints the function and its answers. MSX-DOS hands HL on only when the disk ROM clears $F306, so
an answer that is right from BASIC ($F37D) can be lost here.

    python3 probes/disk/dosclock_probe.py MACHINE ...            print what each machine gives
    python3 probes/disk/dosclock_probe.py --check MACHINE ...    against evidence/dosclock_probe.out (three originals agree in it)

CLEAN-ROOM: an own program on our own MSX-DOS disk; it prints the answers of published calls only.
"""
import os
import pathlib
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "probes/lib")]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402, F401


def image():
    com = pathlib.Path(tempfile.mkdtemp()) / "p.com"
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", str(ROOT / "probes/disk/dosclock.asm"), str(com)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return msxrun.disk({"P.COM": com.read_bytes()}, base=str(ROOT / "build/zerobas-dos-720k.dsk"))


def main():
    check = "--check" in sys.argv
    machines = [a for a in sys.argv[1:] if a != "--check"]
    disk = image()

    def run(machine):
        done = msxrun.session(machine, ["", "", "P"], disks={"a": disk}, silent=10, limit=90)
        return [ln.strip() for ln in done.printer.decode("latin1").split("\r\n") if ln.strip()]
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(run, machines))
    want = []
    if check:
        want = [ln for ln in (ROOT / "evidence/dosclock_probe.out").read_text().splitlines() if ln and ln[0] != "#"]
    bad = 0
    for m, lines in zip(machines, got):
        if not check:
            print(f"# {m}", *lines, sep="\n")
            continue
        wrong = lines != want
        bad += wrong
        print(m + (": as the originals" if not wrong else ": WRONG"))
        for n in range(max(len(lines), len(want))) if wrong else ():
            a, b = (lines[n:n + 1] or ["-"])[0], (want[n:n + 1] or ["-"])[0]
            if a != b:
                print(f"  {a}\n  {b}   the originals")
    if check:
        print("ALL PASS" if not bad else f"FAIL: {bad}")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
