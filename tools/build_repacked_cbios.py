#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Build zerobas's C-BIOS main and logo ROMs from its own copy of the C-BIOS source (cbios/).

zerobas holds and edits C-BIOS's source in place (cbios/, BSD-2-Clause; cbios/UPSTREAM names the upstream
commit it is based on and how to follow C-BIOS and give changes back). This builds the MSX1 EU main ROM and
the MSX1 logo ROM from it with C-BIOS's own Makefile, as the variants that carry a merged BASIC
(main_msx1_eu_basic / logo_msx1_basic: MERGED_BASIC in cbios/src/main.asm), checks their sha1 against the pins below (pasmo
determinism: the same source gives the same bytes on every host), and copies them and the main ROM's symbol
table next to OUT.

    python3 tools/build_repacked_cbios.py [-o OUT.rom]
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys

# --- zerobas: the openMSX preflight guard (probes/lib) ---
import os as _zbo, sys as _zbs  # noqa: E402
_zbs.path.insert(0, _zbo.path.join(_zbo.path.dirname(
    _zbo.path.dirname(_zbo.path.abspath(__file__))), "probes", "lib"))
import omsx_preflight  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CBIOS = os.path.join(REPO, "cbios")
# The pins: a change under cbios/ moves them (the build says the new value). cbios/UPSTREAM's base is C-BIOS
# 0.35 (fde59b7); the copy carries zerobas's edits (cbios-repack/README.md lists them).
REPACKED_SHA1 = "437c5b781e3b40fb1c5969fe7f41f340ee87830a"   # cbios_main_msx1_eu_basic.rom, 2026-12-21
LOGO_SHA1 = "10a0143abdf0cd82795cee2116b1689ba7692e38"       # cbios_logo_msx1_basic.rom, 2026-12-21
ROM_REL = os.path.join("derived", "bin", "cbios_main_msx1_eu_basic.rom")
LOGO_REL = os.path.join("derived", "bin", "cbios_logo_msx1_basic.rom")


def logo_path(main_out: str) -> str:
    """The repacked logo ROM, built next to the repacked main ROM."""
    return os.path.join(os.path.dirname(os.path.abspath(main_out)), "cbios_logo_msx1-repacked.rom")


def run(cmd, **kw):
    print("  " + " ".join(str(c) for c in cmd))
    subprocess.run(omsx_preflight.guarded(cmd), check=True, **kw)


def sha1(path: str) -> str:
    return hashlib.sha1(open(path, "rb").read()).hexdigest()


def build(out: str) -> None:
    run(["make", "-s", "-C", CBIOS, ROM_REL, LOGO_REL])
    built = os.path.join(CBIOS, ROM_REL)
    lgot = sha1(os.path.join(CBIOS, LOGO_REL))
    got = sha1(built)
    bad = [f"{what} sha1 {have}, pinned {want}" for what, have, want in
           (("main ROM", got, REPACKED_SHA1), ("logo ROM", lgot, LOGO_SHA1)) if have != want]
    if bad:
        sys.exit("error: cbios/ built other bytes than tools/build_repacked_cbios.py pins:\n  " + "\n  ".join(bad)
                 + "\n  (an edit under cbios/ moves the pins: update them in the same commit)")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    shutil.copyfile(built, out)
    shutil.copyfile(os.path.join(CBIOS, LOGO_REL), logo_path(out))
    # The symbol table (pasmo writes it as derived/lst/*.lst) goes next to the ROM: the merge
    # (tools/build_mainrom.py) and BASIC's C-BIOS addresses (tools/gen_cbios_abi.py) read the labels.
    sym_src = os.path.join(CBIOS, "derived", "lst", os.path.basename(ROM_REL)[:-4] + ".lst")
    shutil.copyfile(sym_src, os.path.splitext(out)[0] + ".sym")
    print(f"OK: C-BIOS (cbios/) -> {out}  (sha1 {got}); logo -> {logo_path(out)}  (sha1 {lgot})")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-o", "--out",
                    default=os.path.join(REPO, "build", "cbios_main_msx1_eu-repacked.rom"),
                    help="output path for the repacked ROM")
    args = ap.parse_args()
    build(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
