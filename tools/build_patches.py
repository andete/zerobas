#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Build the merged main ROM, build/zerobas-main-eu.rom — portable, no shell required.

One assembly: C-BIOS's source in cbios/ with BASIC included (cbios/src/main_msx1_eu_basic.asm defines
MERGED_BASIC; cbios/src/main.asm includes basic/main.asm in place of its page-1 tail). The logo ROM that
goes with it is cbios/src/logo_msx1_basic.asm. The ROM itself is the deliverable (make dist ships it).

The tools that read BASIC's layout still take build/basic-reloc.rom and its symbol table from BASIC
assembled on its own; this build checks that those bytes are exactly the merged ROM's from BASIC_ORG up.

    python3 tools/build_patches.py --main               # the merged main ROM
    python3 tools/build_patches.py --main --out-dir D   # the same, every output under D
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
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
CBIOS = os.path.join(REPO, "cbios")
PASMO = os.environ.get("PASMO", "pasmo")
PASMOFLAGS = os.environ.get("PASMOFLAGS", "").split()   # e.g. --no-overwrite with zerobas's pasmo fork
PY = sys.executable  # this interpreter -- avoids assuming `python3` on PATH (Windows)


def run(cmd, **kw):
    """Run a command, echoing it; raise on failure."""
    print("  " + " ".join(cmd))
    subprocess.run(omsx_preflight.guarded(cmd), check=True, **kw)


def assemble(src: str, out: str, sym: str) -> str:
    """pasmo from the repo root (BASIC's includes are repo-relative), with C-BIOS's include paths.
    An overrun (a negative pad, an address emitted twice) is the fork's error to raise: the gates
    build with it."""
    cmd = [PASMO, *PASMOFLAGS, "-I", os.path.join("cbios", "src"), "-I", os.path.join("cbios", "derived", "asm"),
           src, out, sym]
    print("  " + " ".join(cmd))
    p = subprocess.run(omsx_preflight.guarded(cmd), cwd=REPO, capture_output=True, text=True)
    text = p.stdout + p.stderr
    if p.returncode != 0:
        sys.exit(f"{text}\nbuild_patches: pasmo failed on {src}")
    return text


def basic_org() -> int:
    m = re.search(r"^BASIC_ORG:\s+equ\s+\$([0-9A-Fa-f]+)", open(os.path.join(REPO, "basic", "main.asm")).read(),
                  re.M)
    return int(m.group(1), 16)


def build_main(out_dir=None):
    """The merged main ROM and its logo ROM -> build/zerobas-main-eu.rom (+ .sym),
    build/cbios_logo_msx1-repacked.rom; and BASIC's part of it for the layout tools:
    build/basic-reloc.rom (the ROM from BASIC_ORG up), build/basic-reloc.sym (the merged symbol
    table: BASIC's names plus C-BIOS's) and build/main.asmlog (pasmo's warnings).

    `out_dir` redirects EVERY output under one directory, so a side build never writes build/ (which
    races a parallel gate battery) and never rewrites a tracked file."""
    build = out_dir if out_dir else os.path.join(REPO, "build")
    os.makedirs(build, exist_ok=True)
    merged = os.path.join(build, "zerobas-main-eu.rom")
    sym = os.path.join(build, "zerobas-main-eu.sym")
    logo = os.path.join(build, "cbios_logo_msx1-repacked.rom")

    # C-BIOS's generated version line (derived/asm/version.asm, from cbios/version.txt).
    run(["make", "-s", "-C", CBIOS, os.path.join("derived", "asm", "version.asm")])
    print("assembling C-BIOS with BASIC merged in...")
    log = assemble(os.path.join("cbios", "src", "main_msx1_eu_basic.asm"), merged, sym)
    org = basic_org()
    with open(os.path.join(build, "basic-reloc.rom"), "wb") as fh:
        fh.write(open(merged, "rb").read()[org:])
    shutil.copyfile(sym, os.path.join(build, "basic-reloc.sym"))
    with open(os.path.join(build, "main.asmlog"), "w") as fh:
        fh.write(log)
    with tempfile.TemporaryDirectory() as work:
        assemble(os.path.join("cbios", "src", "logo_msx1_basic.asm"), logo,
                 os.path.join(work, "logo.sym"))
    # The C-BIOS addresses BASIC calls when assembled on its own come from this build's symbol table.
    # In the repo build it rewrites basic/cbios-abi.inc (a change shows in `git status`); a side build
    # (out_dir) only checks, so it never writes a tracked file.
    run([PY, os.path.join(TOOLS, "gen_cbios_abi.py"), "--sym", sym] + (["--check"] if out_dir else []))

    # BASIC assembled on its own is what the emulator-free unit tests (tests/) run; it must stay the
    # merged ROM's BASIC.
    print("checking BASIC assembled on its own against the merged ROM...")
    with tempfile.TemporaryDirectory() as work:
        full = os.path.join(work, "basic-full.bin")
        run([PASMO, *PASMOFLAGS, "--bin", os.path.join(REPO, "basic", "main.asm"), full])
        alone = open(full, "rb").read()
        reloc = alone[len(alone) - (0x8000 - org):]
        if reloc != open(merged, "rb").read()[org:]:
            sys.exit(f"build_patches: BASIC assembled on its own differs from the merged ROM's "
                     f"${org:04X}-$7FFF")
    print("done.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--main", action="store_true", required=True,
                    help="build the merged main ROM (build/zerobas-main-eu.rom)")
    ap.add_argument("--out-dir",
                    help="write every output under this directory instead of build/")
    args = ap.parse_args()
    build_main(args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
