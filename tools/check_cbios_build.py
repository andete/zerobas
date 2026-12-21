#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Build every ROM C-BIOS's Makefile lists (`ROMS`, and `ROMS_MERGED`) from a fresh copy of cbios/ and check each one.

zerobas builds only some of these ROMs itself, but cbios/ is the copy C-BIOS takes fixes from, so
every variant must still build. pasmo exits 0 when a `ds $X - $` pad goes negative: it warns
"64KB limit passed" and writes an empty ROM. So a build counts as good only if no such warning
appeared and each ROM has its full size (32 KB for a main ROM, 16 KB for the others).

The copy is fresh (a new temporary directory, without cbios/derived) so every ROM is assembled
and every warning is seen. The disk ROM is not in `ROMS`; zerobas's own is disk/.

Usage: check_cbios_build.py      exit 0 if every ROM is good, 1 otherwise.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CBIOS = os.path.join(ROOT, "cbios")
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import probe_tmp                       # noqa: E402,F401 -- one temp root


def rom_list(makefile: str) -> list:
    """C-BIOS's ROMS, then ROMS_MERGED (the variants zerobas builds with a merged BASIC)."""
    text = open(makefile).read().replace("\\\n", " ")
    roms = []
    for var in ("ROMS", "ROMS_MERGED"):
        m = re.search(rf"^{var}:=(.*)$", text, re.M)
        if not m:
            sys.exit(f"check_cbios_build: no {var}:= line in {makefile}")
        roms += m.group(1).split()
    return roms


def main() -> int:
    roms = rom_list(os.path.join(CBIOS, "Makefile"))
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "cbios")
        shutil.copytree(CBIOS, work, ignore=shutil.ignore_patterns("derived"))
        targets = [f"derived/bin/cbios_{r}.rom" for r in roms]
        p = subprocess.run(["make", "-C", work, *targets], capture_output=True, text=True)
        out = p.stdout + p.stderr
        if p.returncode != 0:
            bad.append(f"make exited {p.returncode}")
        for line in out.splitlines():
            if "64KB limit passed" in line:
                bad.append(line.replace(work, "cbios").strip())
        for r, t in zip(roms, targets):
            path = os.path.join(work, t)
            want = 32768 if r.startswith("main_") else 16384
            have = os.path.getsize(path) if os.path.exists(path) else -1
            if have != want:
                bad.append(f"cbios_{r}.rom: {have} bytes, want {want}")
    if bad:
        print("check_cbios_build: FAIL")
        for b in sorted(set(bad)):
            print("  " + b)
        return 1
    print(f"check_cbios_build: OK, {len(roms)} ROMs built at full size, no address overrun")
    return 0


if __name__ == "__main__":
    sys.exit(main())
