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
    python3 tools/build_main.py --msx2               # the ROMs of the MSX2, MSX2+ and turbo R test machines, in build/msx2/, msx2+/ and msxtr/
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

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
    """The test machines' ROMs from MSX2 to turbo R: main.rom, logo.rom, cbios-sub.rom (C-BIOS's sub-ROM with BASIC's
    statements for it) in build/msx2/, build/msx2+/ and build/msxtr/, and the other countries' main ROMs, the MSX1's in
    build/msx1/ (COUNTRIES). BASIC is the same in all. The turbo R uses the MSX2+'s
    logo, and its main ROM, sub-ROM and kanji driver are blocks of one chip, msxtr.rom, as in cbios/Makefile. The disk ROM is the
    MSX1's: the build stops if its import would differ."""
    run(["make", "-s", "-C", CBIOS, os.path.join("derived", "asm", "version.asm")])
    abi = open(os.path.join(REPO, "disk", "basic-resident-abi.inc")).read()
    chips = []
    for gen, main_rom in (("msx2", "main_msx2_eu_basic"), ("msx2+", "main_msx2+_jp_basic"), ("msxtr", "main_msxtr_jp_basic")):
        out = os.path.join("build", gen)
        os.makedirs(os.path.join(REPO, out), exist_ok=True)
        for src, rom in ((main_rom, "main"), (f"logo_{gen}_basic", "logo"), (f"sub_{gen}_basic", "cbios-sub")):
            if (gen, rom) == ("msxtr", "logo"):
                continue
            assemble(os.path.join("cbios", "src", src + ".asm"), os.path.join(out, rom + ".rom"), os.path.join(out, rom + ".sym"))
        if gen_resident_abi.generate(os.path.join(REPO, out, "main.sym")) != abi:
            sys.exit(f"build_main: the disk ROM's import differs on the {gen.upper()}; it must be one disk ROM for every generation")
    with ThreadPoolExecutor(4) as ex:
        for gen, rom, abi_of_it in ex.map(build_country, COUNTRIES):
            if abi_of_it != abi:
                sys.exit(f"build_main: the disk ROM's import differs on {rom}; it must be one disk ROM for every machine")
            if gen == "msxtr":
                chips.append((rom, "msxtr" + rom.partition("main")[2]))
    sub = open(os.path.join(REPO, out, "cbios-sub.rom"), "rb").read()
    assemble(os.path.join("cbios", "src", "kanji_driver.asm"), os.path.join(out, "kanji-driver.rom"), os.path.join(out, "kanji-driver.sym"))
    driver = open(os.path.join(REPO, out, "kanji-driver.rom"), "rb").read()
    for rom, chip in [("main.rom", "msxtr.rom")] + chips:
        main = open(os.path.join(REPO, out, rom), "rb").read()
        with open(os.path.join(REPO, out, chip), "wb") as f:
            f.write((bytes(40 * 8192) + main + bytes(12 * 8192) + sub + driver).ljust(64 * 8192, b"\0"))


# the other countries' main ROMs: build/<generation>/main_<country>.rom
COUNTRIES = [(g, c) for g, built in (("msx1", "eu"), ("msx2", "eu"), ("msx2+", "jp"), ("msxtr", "jp")) for c in ("int", "eu", "jp", "br") if c != built]


def build_country(which):
    """(generation, ROM file, what the disk ROM imports from it): C-BIOS's main ROM of that country, with BASIC"""
    gen, country = which
    out = os.path.join("build", gen)
    os.makedirs(os.path.join(REPO, out), exist_ok=True)
    base = os.path.join(out, "main_" + country)
    with open(os.path.join(REPO, base + ".asm"), "w") as f:
        f.write('                include "merged_basic.asm"\n' + ("MSX2_BASIC:     equ     1\n" if gen != "msx1" else "")
                + ("TURBOR_BASIC:   equ     1\n" if gen == "msxtr" else "")
                + f'                include "main_{gen}{"" if country == "int" else "_" + country}.asm"\n                include "basic/main.asm"\n')
    assemble(base + ".asm", base + ".rom", base + ".sym", ("-I", ".", "-I", os.path.join("cbios", "src"), "-I", os.path.join("cbios", "derived", "asm")))
    return gen, "main_" + country + ".rom", gen_resident_abi.generate(os.path.join(REPO, base + ".sym"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--main", action="store_true", help="build the merged main ROM (build/zerobas-main-eu.rom)")
    what.add_argument("--msx2", action="store_true", help="build the other ROMs with BASIC: every generation and country (build/msx1/, msx2/, msx2+/, msxtr/)")
    ap.add_argument("--out-dir",
                    help="write every output under this directory instead of build/")
    args = ap.parse_args()
    build_msx2() if args.msx2 else build_main(args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
