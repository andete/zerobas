#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Build the merged main ROM, build/zerobas-main-eu.rom — portable, no shell required.

One assembly: C-BIOS's source in cbios/ with BASIC included (cbios/src/main_msx1_eu_basic.asm defines
MERGED_BASIC; cbios/src/main.asm includes basic/main.asm in place of its page-1 tail). The logo ROM that
goes with it is cbios/src/logo_msx1_basic.asm. The ROM itself is the deliverable (make dist ships it).

For the tools that read BASIC's layout it also writes BASIC's part of the build: build/basic-reloc.rom
(the merged ROM from BASIC_ORG up), build/basic-reloc.sym (the merged symbol table) and build/main.asmlog.

    python3 tools/build_main.py --main               # the merged main ROM
    python3 tools/build_main.py --main --out-dir D   # the same, every output under D
    python3 tools/build_main.py --msx2               # the ROMs of the MSX2 test machine, in build/msx2/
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
import gen_resident_abi  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CBIOS = os.path.join(REPO, "cbios")
PASMO = os.environ.get("PASMO", "pasmo")
PASMOFLAGS = os.environ.get("PASMOFLAGS", "").split()   # e.g. --no-overwrite with zerobas's pasmo fork


def run(cmd, **kw):
    """Run a command, echoing it; raise on failure."""
    print("  " + " ".join(cmd))
    subprocess.run(omsx_preflight.guarded(cmd), check=True, **kw)


def assemble(src: str, out: str, sym: str, flags=("-I", os.path.join("cbios", "src"), "-I", os.path.join("cbios", "derived", "asm")),
             cwd: str = REPO) -> str:
    """pasmo from the repo root (BASIC's includes are repo-relative), by default with C-BIOS's include paths.
    An overrun (a negative pad, an address emitted twice) is the fork's error to raise: the gates
    build with it."""
    cmd = [PASMO, *PASMOFLAGS, *flags, src, out, sym]
    print("  " + " ".join(cmd))
    p = subprocess.run(omsx_preflight.guarded(cmd), cwd=cwd, capture_output=True, text=True)
    text = p.stdout + p.stderr
    if p.returncode != 0:
        sys.exit(f"{text}\nbuild_main: pasmo failed on {src}")
    return text


def basic_org() -> int:
    m = re.search(r"^BASIC_ORG:\s+equ\s+\$([0-9A-Fa-f]+)", open(os.path.join(REPO, "basic", "main.asm")).read(),
                  re.M)
    return int(m.group(1), 16)


def build_main(out_dir=None):
    """The merged main ROM and its logo ROM -> build/zerobas-main-eu.rom (+ .sym),
    build/cbios_logo_msx1_basic.rom; and BASIC's part of it for the layout tools:
    build/basic-reloc.rom (the ROM from BASIC_ORG up), build/basic-reloc.sym (the merged symbol
    table: BASIC's names plus C-BIOS's) and build/main.asmlog (pasmo's warnings).

    `out_dir` redirects EVERY output under one directory, so a side build never writes build/ (which
    races a parallel gate battery) and never rewrites a tracked file."""
    build = out_dir if out_dir else os.path.join(REPO, "build")
    os.makedirs(build, exist_ok=True)
    merged = os.path.join(build, "zerobas-main-eu.rom")
    sym = os.path.join(build, "zerobas-main-eu.sym")
    logo = os.path.join(build, "cbios_logo_msx1_basic.rom")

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
    print("done.")


def build_msx2():
    """The MSX2 test machine's ROMs: build/msx2/main.rom, logo.rom, cbios-sub.rom (C-BIOS's sub-ROM
    with BASIC's statements for it) and overflow.rom. BASIC's overflow ROM calls BASIC by
    address, so each generation has one. The disk ROM does not: the build stops if its import would differ."""
    out = os.path.join("build", "msx2")
    os.makedirs(os.path.join(REPO, out), exist_ok=True)
    sym = os.path.join(out, "main.sym")
    run(["make", "-s", "-C", CBIOS, os.path.join("derived", "asm", "version.asm")])
    assemble(os.path.join("cbios", "src", "main_msx2_eu_basic.asm"), os.path.join(out, "main.rom"), sym)
    assemble(os.path.join("cbios", "src", "logo_msx2_basic.asm"), os.path.join(out, "logo.rom"), os.path.join(out, "logo.sym"))
    assemble(os.path.join("cbios", "src", "sub_msx2_basic.asm"), os.path.join(out, "cbios-sub.rom"), os.path.join(out, "cbios-sub.sym"))
    if gen_resident_abi.generate(os.path.join(REPO, sym), "disk/basic-resident-abi.inc", write=False) != open(
            os.path.join(REPO, "disk", "basic-resident-abi.inc")).read():
        sys.exit("build_main: the disk ROM's import differs on the MSX2; it must be one disk ROM for every generation")
    with tempfile.TemporaryDirectory() as work:     # pasmo looks beside sub.asm first, where the MSX1's import is
        for d in ("overflow", "basic", os.path.join("cbios", "src")):
            shutil.copytree(os.path.join(REPO, d), os.path.join(work, d))
        gen_resident_abi.generate(os.path.join(REPO, sym), os.path.join(work, "overflow", "basic-resident-abi.inc"))
        rom = os.path.join(REPO, out, "overflow.rom")
        assemble("overflow/overflow.asm", rom, rom[:-3] + "sym", ["-E", "MSX2_BASIC=1", "-I", "overflow", "--bin"], work)
    run([sys.executable, "tools/pad_rom.py", rom, "32768"], cwd=REPO)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--main", action="store_true", help="build the merged main ROM (build/zerobas-main-eu.rom)")
    what.add_argument("--msx2", action="store_true", help="build the MSX2 test machine's ROMs (build/msx2/)")
    ap.add_argument("--out-dir",
                    help="write every output under this directory instead of build/")
    args = ap.parse_args()
    build_msx2() if args.msx2 else build_main(args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
