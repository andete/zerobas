#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# Clean-room: written from the openMSX extension format (msxconfig2.dtd) only; no ROM bytes are read.
"""make_disk_extension -- the disk ROM as an openMSX extension cartridge, for any MSX1 BIOS (C-BIOS included).

Writes OUTDIR/zerobas-disk.rom (a copy of the built disk ROM) and OUTDIR/zerobas-disk.xml, an extension with a
National-style WD2793 and one drive in the first free slot, the ROM at $4000. Put both in an openMSX
share/extensions directory and start with `-ext zerobas-disk`.
Usage: make_disk_extension.py DISK_ROM OUTDIR"""
import os
import shutil
import sys

XML = """<?xml version="1.0"?>
<!DOCTYPE msxconfig SYSTEM "msxconfig2.dtd">
<msxconfig>
  <info>
    <name>zerobas disk</name>
    <manufacturer>zerobas</manufacturer>
    <code></code>
    <release_year>2026</release_year>
    <description>The zerobas Disk BASIC ROM on a National-style WD2793 interface, one 720 KB drive.</description>
    <type>external disk drive</type>
  </info>
  <devices>
    <primary slot="any">
      <secondary slot="any">
        <WD2793 id="zerobas-disk FDC">
          <connectionstyle>National</connectionstyle>
          <drives>1</drives>
          <rom>
            <filename>zerobas-disk.rom</filename>
          </rom>
          <mem base="0x4000" size="0x8000"/>
        </WD2793>
      </secondary>
    </primary>
  </devices>
</msxconfig>
"""


def main():
    rom, out = sys.argv[1:3]
    if os.path.getsize(rom) != 0x4000:
        sys.exit(f"make_disk_extension: {rom} is not 16 KB")
    os.makedirs(out, exist_ok=True)
    shutil.copyfile(rom, os.path.join(out, "zerobas-disk.rom"))
    with open(os.path.join(out, "zerobas-disk.xml"), "w") as f:
        f.write(XML)


if __name__ == "__main__":
    main()
