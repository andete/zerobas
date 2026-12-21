#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Build the merged main ROM, build/zerobas-main-eu.rom — portable, no shell required.

zerobas's C-BIOS (cbios/, built by tools/build_repacked_cbios.py) with the relocated BASIC and its
islands merged in (tools/build_mainrom.py). The ROM itself is the deliverable (make dist ships it).

    python3 tools/build_patches.py --main               # the merged main ROM
    python3 tools/build_patches.py --main --out-dir D   # the same, every output under D
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile

# --- zerobas: the openMSX preflight guard (probes/lib) ---
import os as _zbo, sys as _zbs  # noqa: E402
_zbs.path.insert(0, _zbo.path.join(_zbo.path.dirname(
    _zbo.path.dirname(_zbo.path.abspath(__file__))), "probes", "lib"))
import omsx_preflight  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(REPO, "tools")
PASMO = os.environ.get("PASMO", "pasmo")
PY = sys.executable  # this interpreter -- avoids assuming `python3` on PATH (Windows)


def run(cmd, **kw):
    """Run a command, echoing it; raise on failure."""
    print("  " + " ".join(cmd))
    subprocess.run(omsx_preflight.guarded(cmd), check=True, **kw)


def build_main(out_dir=None):
    """The merged main ROM: zerobas's C-BIOS (cbios/, tools/build_repacked_cbios.py) + relocated BASIC
    ($2765-$7FFF) and its islands in C-BIOS's padding -> build/zerobas-main-eu.rom.

    `out_dir` redirects EVERY output, the intermediate ROMs included, under one directory, so a side build
    never writes build/ (which races a parallel gate battery) and never rewrites a tracked file."""
    build = out_dir if out_dir else os.path.join(REPO, "build")
    os.makedirs(build, exist_ok=True)
    repacked = os.path.join(build, "cbios_main_msx1_eu-repacked.rom")
    reloc = os.path.join(build, "basic-reloc.rom")
    merged = os.path.join(build, "zerobas-main-eu.rom")

    print("building C-BIOS from cbios/...")
    run([PY, os.path.join(TOOLS, "build_repacked_cbios.py"), "-o", repacked])
    # D-CBIOSSYM: the C-BIOS addresses BASIC calls come from THIS build's symbol table, before BASIC is
    # assembled. In the repo build it rewrites basic/cbios-abi.inc (a change shows in `git status`); a side
    # build (out_dir, the freshness gate) only checks, so it never writes a tracked file.
    sym = os.path.join(build, "cbios_main_msx1_eu-repacked.sym")
    run([PY, os.path.join(TOOLS, "gen_cbios_abi.py"), "--sym", sym] + (["--check"] if out_dir else []))
    print("assembling relocated BASIC + its C-BIOS-padding islands...")
    with tempfile.TemporaryDirectory() as work:
        # MAKING ROOM lever B: pasmo emits ONE image from the lowest org, so an
        # island below $2765 shifts it; split_islands cuts it back into the
        # $2765-$7FFF shape every consumer expects plus the islands blob.
        full = os.path.join(work, "basic-full.bin")
        islands = os.path.join(build, "basic-islands.bin")
        run([PASMO, "--bin", os.path.join(REPO, "basic", "main.asm"), full])
        run([PY, os.path.join(TOOLS, "split_islands.py"), full, reloc, islands])
        print("merging the main ROM...")
        run([PY, os.path.join(TOOLS, "build_mainrom.py"),
             repacked, reloc, merged, islands])
    print("done.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--main", action="store_true", required=True,
                    help="build the merged main ROM (build/zerobas-main-eu.rom)")
    ap.add_argument("--out-dir",
                    help="write every output, the intermediate ROMs included, under this directory "
                         "instead of build/")
    args = ap.parse_args()
    build_main(args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
