#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""zerobas for openMSX: the download (`make dist`) and the install (`make install-openmsx`).

The download ships the ready-made ROMs, so it works whatever C-BIOS an openMSX release bundles. The machines are the ones every test runs
(tools/install_machines.py): the four generations, international, European, Japanese and Brazilian, each without and with a disk drive. Their
ROMs come along under C-BIOS's own names, by relative path, so nothing points back into this checkout:

    share/machines/zerobas_<GEN>[_<REGION>][_DISK].xml
    share/extensions/zerobas-disk.xml, zerobas-disk-2drives.xml, zerobas-dos2.xml, zerobas-music.xml
    share/machines/zerobas/*.rom, LICENSE*, README.txt
    share/extensions/zerobas/*.rom

    python3 tools/make_dist.py                 # -> build/dist/ + build/zerobas-openmsx.zip
    python3 tools/make_dist.py --install       # ...and copy into openMSX's user share
    python3 tools/make_dist.py --install --user <folder>
    python3 tools/make_dist.py --selftest
"""
import argparse
import os
import re
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import openmsx_paths  # noqa: E402
import install_machines  # noqa: E402

BUILD = os.path.join(ROOT, "build")
DIST = os.path.join(BUILD, "dist")
ZIP = os.path.join(BUILD, "zerobas-openmsx.zip")
LICENSES = {"LICENSE": "LICENSE", "LICENSE.C-BIOS": "LICENSE.C-BIOS", "LICENSE.kanji-font": "cbios/src/kanji16-license.txt",
            "LICENSE.kanji-words": "cbios/src/kanji_words-license.txt"}

README = """C-BIOS BASIC for openMSX
========================

zerobas is a clean-room MSX BASIC on C-BIOS: https://github.com/andete/zerobas

Install: copy the `share` folder of this archive into openMSX's user folder
(~/.openMSX on Linux and macOS, Documents/openMSX on Windows), merging it with
the `share` folder already there. Then choose a machine in openMSX:

  zerobas_MSX1_EU         an MSX1          (BASIC version 1.0)
  zerobas_MSX2_EU         an MSX2          (2.0)
  zerobas_MSX2P_JP        an MSX2+         (3.0)
  zerobas_MSXTR_JP        an MSX turbo R   (4.0)

The end of the name is the country: _EU Europe (50 Hz), _JP Japan, _BR Brazil, none
international (60 Hz). Every generation has all four. MSX1 and MSX2 also have _AR,
an Arabic machine. With _DISK behind it the machine has a disk drive, an MSX2 has two: insert a disk image as drive A; test720.dsk in this
archive has a few files on it. From a terminal:

  openmsx -machine zerobas_MSX2_EU_DISK -diska test720.dsk

An MSX1 with a disk drive asks for the date first, as a real one without a
clock does: press Enter.

Four extensions work in other machines too: zerobas-disk (a disk drive),
zerobas-disk-2drives (two of them),
zerobas-dos2 (MSX-DOS 2, for an MSX2 or later with a disk drive and 128 KB of
memory) and zerobas-music (FM music).

Licences: zerobas is BSD-2-Clause (LICENSE). The ROMs contain C-BIOS, BSD-2-Clause
too (LICENSE.C-BIOS). The kanji font: LICENSE.kanji-font. Built from {rev}.
"""


def machines() -> dict[str, str]:
    """name -> machine file"""
    return install_machines.every_machine()


def extensions() -> dict[str, str]:
    return {"zerobas-disk": install_machines.disk_extension(), "zerobas-disk-2drives": install_machines.disk_extension(2),
            "zerobas-dos2": install_machines.dos2_extension(), "zerobas-music": install_machines.music_extension()}


def relative(xml: str) -> tuple[str, dict[str, str]]:
    """(the file with its ROMs in the folder zerobas/ beside it, ROM name -> where that ROM is now)"""
    roms: dict[str, str] = {}

    def one(m):
        name = install_machines.shipped_name(m.group(1))
        roms[name] = m.group(1)
        return f"<filename>zerobas/{name}</filename>"
    return re.sub(r"<filename>([^<]+)</filename>", one, xml), roms


def build() -> str:
    shutil.rmtree(DIST, ignore_errors=True)
    for kind, files in (("machines", machines()), ("extensions", extensions())):
        folder = os.path.join(DIST, "share", kind)
        os.makedirs(os.path.join(folder, "zerobas"))
        for name, xml in files.items():
            xml, roms = relative(xml)
            with open(os.path.join(folder, name + ".xml"), "w") as f:
                f.write(xml)
            for rom, src in roms.items():
                if not os.path.isfile(src):
                    sys.exit(f"missing {os.path.relpath(src, ROOT)} -- run `make dist`")
                shutil.copyfile(src, os.path.join(folder, "zerobas", rom))
    rom_dir = os.path.join(DIST, "share", "machines", "zerobas")
    for name, src in LICENSES.items():
        shutil.copyfile(os.path.join(ROOT, src), os.path.join(rom_dir, name))
    rev = os.popen(f"git -C {ROOT} describe --always --dirty 2>/dev/null").read().strip()
    # at the archive's root too, beside a disk image to try a disk machine with
    for folder in (rom_dir, DIST):
        with open(os.path.join(folder, "README.txt"), "w") as f:
            f.write(README.format(rev=rev or "?"))
    dsk = os.path.join(ROOT, "disk", "test720.dsk")
    if os.path.isfile(dsk):
        shutil.copyfile(dsk, os.path.join(DIST, "test720.dsk"))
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
    print(f"installed into {dest}: {len(machines())} machines, {len(extensions())} extensions")


def selftest() -> int:
    ok = True

    def arm(name, cond):
        nonlocal ok
        print(f"{'PASS' if cond else 'FAIL'}  {name}")
        ok = ok and bool(cond)
    ms = machines()
    arm("D1 four generations with four countries, and Arabic for MSX1 and MSX2, without and with a disk drive", len(ms) == 36)
    done = {n: relative(x) for n, x in {**ms, **extensions()}.items()}
    arm("D2 no file names a path outside its own folder",
        all(re.findall(r"<filename>(?!zerobas/[^/<]+\.rom<)", x) == [] and ROOT not in x for x, _ in done.values()))
    roms = [r for _, r in done.values()]
    arm("D3 a ROM's name stands for one ROM", len({(k, v) for r in roms for k, v in r.items()}) == len({k for r in roms for k in r}))
    arm("D4 the disk ROM is in the machines with a drive, and only there",
        all(("cbios_disk.rom" in done[n][1]) == n.endswith("_DISK") for n in ms))
    arm("D5 the MSX-DOS 2 ROM is its cartridge, and the turbo R's own one is in the turbo R machines with a drive",
        {n for n in done if "cbios_dos2.rom" in done[n][1]} == {"zerobas-dos2"}
        and {n for n in done if "cbios_dos2_msxtr.rom" in done[n][1]} == {n for n in ms if "MSXTR" in n and n.endswith("_DISK")})
    print("selftest:", "GREEN" if ok else "🔴 RED")
    return 0 if ok else 2


def main(argv) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--install", action="store_true", help="also copy into openMSX")
    ap.add_argument("--user", default=None, help="openMSX user folder")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    build()
    if a.install:
        install(a.user)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
