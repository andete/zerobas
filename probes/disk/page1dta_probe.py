#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""BDOS calls whose buffer lies in or across page 1, where the disk ROM is: WRZER's zeros, and what a search leaves in the DTA.

probes/disk/page1dta.asm runs under MSX-DOS and prints. First line: FMAKE, WRZER of record 4 from $5000, FCLOSE, FOPEN, then five times a
read's A and the record's first and last byte. Then for the DTA at $2000, $3FF8, $3FF0, $3FE0, $3FDF, $5000 and $7FF0, filled with $55
before: SFIRST's A and the 34 bytes from the DTA on.

    python3 probes/disk/page1dta_probe.py MACHINE ...            print what each machine gives
    python3 probes/disk/page1dta_probe.py --check MACHINE ...    against evidence/page1dta_probe.out (five originals agree in it)

CLEAN-ROOM: an own program and an own disk image; it prints bytes of its own buffers only.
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
    """The MSX-DOS disk with the program and MARKED.DAT, whose entry has bytes of its own where MSX-DOS 1 leaves zeros."""
    com = pathlib.Path(tempfile.mkdtemp()) / "p.com"
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", str(ROOT / "probes/disk/page1dta.asm"), str(com)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    img = bytearray(msxrun.disk({"P.COM": com.read_bytes(), "MARKED.DAT": bytes(1000)}, base=str(ROOT / "build/zerobas-dos-720k.dsk")))
    entry = next(i for i in range(7 * 512, 14 * 512, 32) if img[i:i + 11] == b"MARKED  DAT")
    img[entry + 11:entry + 26] = bytes([0x21]) + bytes(range(0xA0, 0xAE))
    return bytes(img)


def main():
    check = "--check" in sys.argv
    machines = [a for a in sys.argv[1:] if a != "--check"]
    disk = image()

    def run(machine):
        done = msxrun.session(machine, ["", "", "P"], disks={"a": disk}, silent=20, limit=120)
        return [ln.strip() for ln in done.printer.decode("latin1").split("\r\n") if ln.strip()]
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(run, machines))
    want = []
    if check:
        want = [ln for ln in (ROOT / "evidence/page1dta_probe.out").read_text().splitlines() if ln and ln[0] != "#"]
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
