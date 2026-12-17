#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Build the WRITE-PROTECTED disk for the BDOSXV.COM exerciser (D-DISKVEWINDOW: the slots a
disk-error handler is entered with, and a Retry after the handler called the BIOS console).

Assembles bdosxv.asm, injects BDOSXV.COM and an AUTOEXEC.BAT that runs it into a copy
of a DOS disk, then makes the image file READ-ONLY. disk_probe_diff.py copies the image
with shutil.copy2, which keeps the mode, so openMSX mounts it write-protected on both
machines: MSX-DOS boots (reads only) and BDOSXV's WRABS, FMAKE and RDABS meet errors.

Prints the `done` anchor and the capture block (hrec .. fin, 77 B), read from
the .sym -- never hand-guessed.

Usage:
  python3 probes/disk/build_bdosxv_disk.py --dos-disk ~/Documents/msx/msx/disks/test.dsk \\
      [--out PATH]
"""
from __future__ import annotations

import argparse
import os
import shutil
import stat
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # sibling probes
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
from disk_probe_bdos import fat12_add  # noqa: E402  (reuse, don't duplicate)
import probe_tmp  # noqa: E402  (every scratch file under the project's temp root)

HERE = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.join(HERE, "bdosxv.asm")
SYM_NAMES = ("done", "hrec")


def assemble(tmp_dir: str, via_bdos: str = "") -> tuple[bytes, dict]:
    com = os.path.join(tmp_dir, "bdosxv.com")
    sym = os.path.join(tmp_dir, "bdosxv.sym")
    src = ASM
    if via_bdos:
        text = open(ASM).read()
        line = "VIA_BDOS        equ     0"
        assert text.count(line) == 1, "bdosxv.asm's VIA_BDOS line"
        src = os.path.join(tmp_dir, "bdosxv_via_bdos.asm")
        level = {"0005": 1, "F37D": 2, "SEG": 3}[via_bdos.upper()]
        open(src, "w").write(text.replace(line, f"VIA_BDOS        equ     {level}"))
    subprocess.run(["pasmo", "--bin", src, com, sym], check=True)
    addrs: dict = {}
    for line in open(sym):
        name, _, rest = line.strip().partition("\t")
        name = name.strip()
        if name in SYM_NAMES:
            addrs[name] = int(rest.strip().split()[-1].rstrip("H"), 16)
    missing = [n for n in SYM_NAMES if n not in addrs]
    if missing:
        sys.exit(f"could not find symbol(s) {missing} in bdosxv.sym")
    return open(com, "rb").read(), addrs


def build(dos_src: str, out: str, tmp_dir: str, via_bdos: str = "") -> dict:
    com_bytes, addrs = assemble(tmp_dir, via_bdos)
    com = bytearray(com_bytes)
    com_bytes = bytes(com)
    if os.path.exists(out):                       # a previous run left it read-only
        os.chmod(out, stat.S_IRUSR | stat.S_IWUSR)
    shutil.copyfile(dos_src, out)
    img = bytearray(open(out, "rb").read())
    fat12_add(img, "BDOSXV", "COM", com_bytes)
    fat12_add(img, "AUTOEXEC", "BAT", b"BDOSXV\r\n")
    open(out, "wb").write(img)
    os.chmod(out, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)   # write-protected mount
    addrs["sig"] = com_bytes[2]                   # byte at $0102 (resident-program arm)
    addrs["len"] = 9 * 8 + 5                    # hrec, hcount, ret_a .. ret_a3, fin
    return addrs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dos-disk", required=True, help="source MSX-DOS 1 disk (e.g. test.dsk)")
    # under the temp ROOT, not probe_tmp.tmp(): this process's own directory is removed at
    # exit, and the printed command uses the image from ANOTHER process
    os.makedirs(probe_tmp.BASE, exist_ok=True)
    ap.add_argument("--out", default=os.path.join(probe_tmp.BASE, "zerobas_bdosxv.dsk"))
    ap.add_argument("--tmp-dir", default=probe_tmp.BASE)
    ap.add_argument("--via-bdos", choices=("0005", "F37D", "SEG"), default="",
                    help="the handler prints through the BDOS (CONOUT by $0005, or by the disk ROM's $F37D), "
                         "not CALSLT -> CHPUT; SEG: no print, the $F368 / $F36B page-1 round trip instead")
    args = ap.parse_args()
    addrs = build(args.dos_disk, args.out, args.tmp_dir, args.via_bdos)
    print(f"built {args.out} (read-only)")
    print(f"done = {addrs['done']:#06x}")
    print(f"hrec = {addrs['hrec']:#06x} ({addrs['len']} B: 5 handler slots, the count, the BDOS's A, $A5)")
    print()
    print("next: python3 probes/disk/disk_probe_diff.py capture "
          f"--at {addrs['done']:#06x} --arm-check-val {addrs['sig']:#04x} --settle 90 "
          f"--machine both --mem {addrs['hrec']:#06x}:{addrs['len']:#04x} --diska {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
