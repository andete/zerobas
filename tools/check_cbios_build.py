#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Build every ROM C-BIOS's Makefile lists (`ROMS`) from a fresh copy of cbios/ and check each one.

zerobas builds its own ROMs with tools/build_main.py, but cbios/ is the copy C-BIOS takes over, with BASIC (basic/) in
src/basic/, so every variant must build with C-BIOS's Makefile too. It builds with the pasmo and flags zerobas's own ROMs use ($PASMO,
$PASMOFLAGS from the Makefile): with zerobas's pasmo fork a negative `ds` or an address emitted twice
fails the build. Stock pasmo exits 0 on a negative `ds` and writes an empty ROM, so each ROM must
also have its full size (32 KB for a main ROM and the kanji driver, 16 KB for the others).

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
    text = open(makefile).read().replace("\\\n", " ")
    m = re.search(r"^ROMS:=(.*)$", text, re.M)
    if not m:
        sys.exit(f"check_cbios_build: no ROMS:= line in {makefile}")
    return m.group(1).split()


def main() -> int:
    roms = rom_list(os.path.join(CBIOS, "Makefile"))
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "cbios")
        shutil.copytree(CBIOS, work, ignore=shutil.ignore_patterns("derived"))
        shutil.copytree(os.path.join(ROOT, "basic"), os.path.join(work, "src", "basic"))
        targets = [f"derived/bin/cbios_{r}.rom" for r in roms]
        pasmo = " ".join([os.environ.get("PASMO", "pasmo"), *os.environ.get("PASMOFLAGS", "").split()])
        p = subprocess.run(["make", "-C", work, "PASMO=" + pasmo, *targets], capture_output=True, text=True)
        out = p.stdout + p.stderr
        if p.returncode != 0:
            bad.append(f"make exited {p.returncode}")
            bad += [line.replace(work, "cbios").strip() for line in out.splitlines() if "ERROR" in line][:5]
        for r, t in zip(roms, targets):
            path = os.path.join(work, t)
            want = 32768 if r.startswith("main_") or r == "kanji_driver" else 16384
            have = os.path.getsize(path) if os.path.exists(path) else -1
            if have != want:
                bad.append(f"cbios_{r}.rom: {have} bytes, want {want}")
    if bad:
        print("check_cbios_build: FAIL")
        for b in sorted(set(bad)):
            print("  " + b)
        return 1
    print(f"check_cbios_build: OK, {len(roms)} ROMs built at full size")
    return 0


if __name__ == "__main__":
    sys.exit(main())
