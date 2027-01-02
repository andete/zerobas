#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Interrupts inside an interrupt, in a boot-sector program: the timer hook pages RAM into page 0 and lets interrupts in.

The disk ROM's own $0038 handler then runs again while it is still busy. A game's music player does this; after a long disk read, with an
interrupt waiting, the machine hung when the handler could not be entered twice. probes/bios/intnest.asm is the program. It prints the bytes one
interrupt takes from the program's stack (hexadecimal), BC and DE of the main program (1234 5678), its stack pointer (B000) and DONE.

    python3 probes/bios/intnest_probe.py MACHINE ...            print each machine's line
    python3 probes/bios/intnest_probe.py --check MACHINE ...    1234 5678 B000 DONE, and at most the 18 bytes the originals take

CLEAN-ROOM: an own boot sector and the text screen.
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

SCRIPT = "after time 25 { puts $::out [get_screen]; exit }"


def main():
    check = "--check" in sys.argv
    machines = [a for a in sys.argv[1:] if a != "--check"]
    sector = pathlib.Path(tempfile.mkdtemp()) / "boot.bin"
    subprocess.run([os.environ.get("PASMO", "pasmo"), "--bin", str(ROOT / "probes/bios/intnest.asm"), str(sector)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    disk = sector.read_bytes()[:512] + bytes(msxrun.disk({"A.TXT": b"x"}))[512:]

    def run(machine):
        rows = [r.strip() for r in msxrun.start(machine, SCRIPT, disks={"a": disk}, timeout=60).out.split("\n")]
        return next((r for r in rows if r.endswith("DONE")), "HANGS")

    bad = 0
    with ThreadPoolExecutor(6) as ex:
        for machine, line in zip(machines, ex.map(run, machines)):
            good = line[2:] == " 1234 5678 B000 DONE" and int(line[:2], 16) <= 18
            bad += not good
            print(f"{machine}: {line}")
    if check:
        print("intnest:", "FAIL" if bad else "PASS")
    return 1 if check and bad else 0


if __name__ == "__main__":
    sys.exit(main())
