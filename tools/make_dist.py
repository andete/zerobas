#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""zerobas for openMSX: the download (`make dist`) and the install (`make install-openmsx`).

🏗️ Joost, 2026-10-13: the primary use is openMSX, and the download ships the
READY-MADE main ROM ("I think using the ready made Rom makes more sense"), so it
works whatever C-BIOS a given openMSX release bundles. C-BIOS's BSD-2 notice
travels with it (cbios-repack/LICENSE.C-BIOS).

The layout is openMSX's own for its C-BIOS machines -- flat machine files next
to a folder of ROMs, referenced by RELATIVE filename, so it works from any
openMSX user folder and nothing points back into this checkout:

    share/machines/zerobas_MSX1.xml          no disk (the VG-8020's shape)
    share/machines/zerobas_MSX1_disk.xml     + zerobas-disk behind a WD2793 in 3-1
    share/machines/zerobas/*.rom             main, logo, sub, disk
    share/machines/zerobas/LICENSE*, README.txt

The machine definition is the GATED one (tools/install-repack-machine.py
`config()`, the machines every acceptance suite runs on) -- not
install-openmsx-machine.py's. (sub2.rom shipped here, in 3-3, from D-SUB2 until
D-SUB2RETIRE step 2f, 2026-11-04 retired it.)

THE MAIN ROM: build/zerobas-main-eu.rom (make repack-main: zerobas's C-BIOS, cbios/, +
the relocated BASIC), with the logo ROM built beside it.

    python3 tools/make_dist.py                 # -> build/dist/ + build/zerobas-openmsx.zip
    python3 tools/make_dist.py --install       # ...and copy into openMSX's user share
    python3 tools/make_dist.py --install --user <folder>
    python3 tools/make_dist.py --logo <rom>    # another logo ROM than the repacked one
    python3 tools/make_dist.py --selftest
"""
import argparse
import importlib.util
import os
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import openmsx_paths  # noqa: E402

BUILD = os.path.join(ROOT, "build")
DIST = os.path.join(BUILD, "dist")
ZIP = os.path.join(BUILD, "zerobas-openmsx.zip")
MACHINES = (("zerobas_MSX1", False, "zerobas MSX1 BASIC"),
            ("zerobas_MSX1_disk", True, "zerobas MSX1 BASIC with a disk drive"))


def _irm():
    spec = importlib.util.spec_from_file_location(
        "install_repack_machine", os.path.join(HERE, "install-repack-machine.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


README = """zerobas for openMSX
===================

zerobas is a clean-room MSX1 BASIC: https://github.com/andete/zerobas

Install: copy the `share` folder of this archive into openMSX's user folder
(~/.openMSX on Linux and macOS, Documents/openMSX on Windows), merging it with
the `share` folder already there. Then choose a machine in openMSX:

  zerobas_MSX1        BASIC only
  zerobas_MSX1_disk   with a disk drive (insert a disk image as drive A;
                      test720.dsk in this archive has a few files on it)

or from a terminal:  openmsx -machine zerobas_MSX1

The prompt is `ZB` where a real MSX says `Ok`.

Licences: zerobas is BSD-2-Clause (LICENSE). The main ROM contains C-BIOS, BSD-2-Clause too
(LICENSE.C-BIOS). Built from {rev}.
"""


def build(logo: str | None = None) -> str:
    irm = _irm()
    rom_dir = os.path.join(DIST, "share", "machines", "zerobas")
    shutil.rmtree(DIST, ignore_errors=True)
    os.makedirs(rom_dir)
    merged = os.path.join(BUILD, "zerobas-main-eu.rom")
    if not os.path.isfile(merged):
        sys.exit("missing build/zerobas-main-eu.rom -- run `make repack-main` first")
    shutil.copyfile(merged, os.path.join(rom_dir, "zerobas-main-eu.rom"))
    for n in ("sub.rom", "disk.rom"):
        src = os.path.join(BUILD, n)
        if not os.path.isfile(src):
            sys.exit(f"missing build/{n} -- run `make` first")
        shutil.copyfile(src, os.path.join(rom_dir, n))
    shutil.copyfile(logo or irm.find_logo(), os.path.join(rom_dir, "cbios_logo_msx1.rom"))
    shutil.copyfile(os.path.join(ROOT, "LICENSE"), os.path.join(rom_dir, "LICENSE"))
    shutil.copyfile(os.path.join(ROOT, "cbios-repack", "LICENSE.C-BIOS"),
                    os.path.join(rom_dir, "LICENSE.C-BIOS"))
    rev = os.popen(f"git -C {ROOT} describe --always --dirty 2>/dev/null").read().strip()
    open(os.path.join(rom_dir, "README.txt"), "w").write(README.format(rev=rev or "?"))
    # at the archive's root too, beside a disk image to try the disk machine with
    shutil.copyfile(os.path.join(rom_dir, "README.txt"), os.path.join(DIST, "README.txt"))
    dsk = os.path.join(ROOT, "disk", "test720.dsk")
    if os.path.isfile(dsk):
        shutil.copyfile(dsk, os.path.join(DIST, "test720.dsk"))
    rel = lambda n: "zerobas/" + n
    for name, disk, desc in MACHINES:
        cfg = irm.config(rel("zerobas-main-eu.rom"), rel("cbios_logo_msx1.rom"),
                         rel("disk.rom") if disk else "", rel("sub.rom"))
        old = "<code>repack disk (acceptance)</code>"
        if cfg.count(old) != 1:
            sys.exit("install-repack-machine.config() changed shape: <code> not found")
        cfg = cfg.replace(old, f"<code>{name}</code>\n    <description>{desc}</description>")
        open(os.path.join(DIST, "share", "machines", name + ".xml"), "w").write(cfg)
    if os.path.exists(ZIP):
        os.unlink(ZIP)
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for d, _, fs in os.walk(DIST):
            for f in sorted(fs):
                p = os.path.join(d, f)
                z.write(p, os.path.relpath(p, DIST))
    print(f"wrote {os.path.relpath(DIST, ROOT)}/ and {os.path.relpath(ZIP, ROOT)}")
    return DIST


def install(user: str | None):
    dest = os.path.join(openmsx_paths.find_user(user), "share")
    src = os.path.join(DIST, "share")
    for d, _, fs in os.walk(src):
        for f in fs:
            p = os.path.join(d, f)
            q = os.path.join(dest, os.path.relpath(p, src))
            os.makedirs(os.path.dirname(q), exist_ok=True)
            shutil.copyfile(p, q)
    print(f"installed into {dest}: machines "
          + ", ".join(n for n, _, _ in MACHINES))


def selftest() -> int:
    ok = True

    def arm(name, cond):
        nonlocal ok
        print(f"{'PASS' if cond else 'FAIL'}  {name}")
        ok = ok and bool(cond)
    cfg = _irm().config("zerobas/m.rom", "zerobas/l.rom", "zerobas/d.rom", "zerobas/s.rom")
    arm("D1 the gated machine definition still has the <code> line build() renames",
        cfg.count("<code>repack disk (acceptance)</code>") == 1)
    arm("D1 ...and names the ROMs by the relative paths it was given",
        all(f"zerobas/{n}.rom" in cfg for n in "mlds"))
    print("selftest:", "GREEN" if ok else "🔴 RED")
    return 0 if ok else 2


def _raises(fn) -> bool:
    try:
        fn()
    except Exception:
        return True
    return False


def main(argv) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--install", action="store_true", help="also copy into openMSX")
    ap.add_argument("--user", default=None, help="openMSX user folder")
    ap.add_argument("--logo", default=None, help="the C-BIOS logo ROM (default: the repacked one, which holds the boot banner)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    build(a.logo)
    if a.install:
        install(a.user)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
