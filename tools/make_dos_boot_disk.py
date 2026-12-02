#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""make_dos_boot_disk -- build an MSX-DOS 1 boot disk for the disk ROM, from MSX-DOS files YOU supply
(D-DISKFORCBIOS (e); Joost 2026-12-02: "Recipe, not the image").

MSXDOS.SYS and COMMAND.COM are Microsoft's and are not in this repository (nor in C-BIOS's). This builds the boot
disk from a copy you own -- the two files, or a DOS disk image to take them from -- around everything else the
disk ROM's own FORMAT would write:
  - a 720 KB FAT12 image in the disk ROM's geometry (tools/make_test_dsk.py --empty);
  - sector 0 as a format leaves it: zero from $1E on, then the disk ROM's OWN clean-room boot loader at $1E
    (read out of the given disk.rom by the `fmt_boot` / `FMT_BOOTLEN` symbols of its disk.sym), $EB at byte 0;
  - MSXDOS.SYS, then COMMAND.COM.
It is the disk fmtdos-acceptance's `boot` row builds and boots on the National CF-3300 and on zerobas (both reach
COMMAND.COM's date prompt; probes/disk/fmtdos_acceptance.py, row_boot).

    python3 tools/make_dos_boot_disk.py OUT.dsk --msxdos MSXDOS.SYS --command COMMAND.COM
    python3 tools/make_dos_boot_disk.py OUT.dsk --from-disk SOME_DOS_DISK.dsk
        [--disk-rom build/disk.rom] [--disk-sym build/disk.sym]

What to expect when a machine with this disk ROM boots it (measured 2026-12-02 on zerobas and the CF-3300, with the
MSX-DOS 1.03 / COMMAND 1.08 files of a DOS disk):
    MSX-DOS version 1.03
    Copyright 1984 by Microsoft
    COMMAND version 1.08
    Current date is Sun 1984-01-01        (the CF-3300: Sun 84-01-01 -- the date's FORMAT is the main ROM's
    Enter new date:                        country setting, read by COMMAND.COM, not the disk ROM's)
-- the version lines are the files you supplied. After Enter (and the time): `A>`.
"""
import argparse
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
from disk_probe_bdos import fat12_add  # noqa: E402
from disk_probe_filewrite import read_fat_file  # noqa: E402


def loader(rom_path, sym_path):
    sym = {}
    for line in open(sym_path):
        p = line.split()
        if len(p) >= 3 and p[1] == "EQU":
            sym[p[0]] = int(p[2].rstrip("H"), 16)
    for k in ("fmt_boot", "FMT_BOOTLEN"):
        if k not in sym:
            sys.exit(f"make_dos_boot_disk: {sym_path} has no {k} -- not this disk ROM's symbol file")
    rom = open(rom_path, "rb").read()
    return rom[sym["fmt_boot"] - 0x4000:sym["fmt_boot"] - 0x4000 + sym["FMT_BOOTLEN"]]


def main():
    ap = argparse.ArgumentParser(description="Build an MSX-DOS 1 boot disk from MSX-DOS files you supply.")
    ap.add_argument("out")
    ap.add_argument("--msxdos")
    ap.add_argument("--command")
    ap.add_argument("--from-disk", help="take MSXDOS.SYS and COMMAND.COM from this DOS disk image")
    ap.add_argument("--disk-rom", default=os.path.join(REPO, "build", "disk.rom"))
    ap.add_argument("--disk-sym", default=os.path.join(REPO, "build", "disk.sym"))
    a = ap.parse_args()
    if a.from_disk:
        src = open(a.from_disk, "rb").read()
        files = [(n, e, read_fat_file(src, n, e)) for n, e in (("MSXDOS", "SYS"), ("COMMAND", "COM"))]
        missing = [f"{n}.{e}" for n, e, d in files if d is None]
        if missing:
            sys.exit(f"make_dos_boot_disk: {', '.join(missing)} not on {a.from_disk}")
    elif a.msxdos and a.command:
        files = [("MSXDOS", "SYS", open(a.msxdos, "rb").read()), ("COMMAND", "COM", open(a.command, "rb").read())]
    else:
        sys.exit("make_dos_boot_disk: give --msxdos and --command, or --from-disk")
    blob = loader(a.disk_rom, a.disk_sym)
    subprocess.run([sys.executable, os.path.join(REPO, "tools", "make_test_dsk.py"), "--empty", a.out],
                   check=True, capture_output=True)    # the empty image first, at OUT itself (no temp file)
    img = bytearray(open(a.out, "rb").read())
    img[0x1E:0x200] = bytes(0x200 - 0x1E)       # a format leaves the rest of sector 0 zero
    img[0x1E:len(blob)] = blob[0x1E:]           # the disk ROM's own loader (and its FCB name)
    img[0] = 0xEB                               # a boot signature
    for n8, e3, data in files:
        fat12_add(img, n8, e3, data)
    open(a.out, "wb").write(img)
    print(f"wrote {a.out}: our loader ({len(blob) - 0x1E} B at $1E), "
          + ", ".join(f"{n}.{e} {len(d)} B" for n, e, d in files))


if __name__ == "__main__":
    main()
