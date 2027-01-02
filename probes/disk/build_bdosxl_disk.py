#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Build the disk for the BDOSXL.COM exerciser (D-CONCOL: the BDOS console's logical column
$F237 and CSRX after every kind of output -- the data for disk/docs/spec-bdos-concol.md).

Assembles bdosxl.asm and injects BDOSXL.COM and an AUTOEXEC.BAT that runs it into a copy of
a DOS disk. Prints the `done` anchor and the capture block (the mark, LINLEN, the entry
column, then two bytes per case), read from the .sym -- never hand-guessed.

Usage:
  python3 probes/disk/build_bdosxl_disk.py --dos-disk ~/Documents/msx/msx/disks/test.dsk \\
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
ASM = os.path.join(HERE, "bdosxl.asm")
SYM_NAMES = ("done", "mark", "results")
NCASES = 153


def assemble(tmp_dir: str) -> tuple[bytes, dict]:
    com = os.path.join(tmp_dir, "bdosxl.com")
    sym = os.path.join(tmp_dir, "bdosxl.sym")
    subprocess.run(["pasmo", "--bin", ASM, com, sym], check=True)
    addrs: dict = {}
    for line in open(sym):
        name, _, rest = line.strip().partition("\t")
        name = name.strip()
        if name in SYM_NAMES:
            addrs[name] = int(rest.strip().split()[-1].rstrip("H"), 16)
    missing = [n for n in SYM_NAMES if n not in addrs]
    if missing:
        sys.exit(f"could not find symbol(s) {missing} in bdosxl.sym")
    return open(com, "rb").read(), addrs


def build(dos_src: str, out: str, tmp_dir: str) -> dict:
    com_bytes, addrs = assemble(tmp_dir)
    if os.path.exists(out):
        os.chmod(out, stat.S_IRUSR | stat.S_IWUSR)
    shutil.copyfile(dos_src, out)
    img = bytearray(open(out, "rb").read())
    fat12_add(img, "BDOSXL", "COM", com_bytes)
    # MODE 32 first, as BDOSXC / BDOSXK / BDOSXB (D-DISKROMHOST step 2b): the start-up screen is the host's, and a
    # C-BIOS host starts at another width than the CF-3300 -- the CSRX bytes would differ for that alone
    # (evidence/AE_concol_bdos.out@a5bdd1314, 2026-11-26: every column SAME, LINLEN and the cursor not)
    fat12_add(img, "AUTOEXEC", "BAT", b"MODE 32\r\nBDOSXL\r\n")
    open(out, "wb").write(img)
    addrs["sig"] = com_bytes[2]                   # byte at $0102 (resident-program arm)
    addrs["len"] = addrs["results"] + 2 * NCASES - addrs["mark"]
    return addrs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dos-disk", required=True, help="source MSX-DOS 1 disk (e.g. test.dsk)")
    # under the temp ROOT, not probe_tmp.tmp(): this process's own directory is removed at
    # exit, and the printed command uses the image from ANOTHER process
    os.makedirs(probe_tmp.BASE, exist_ok=True)
    ap.add_argument("--out", default=os.path.join(probe_tmp.BASE, "zerobas_bdosxl.dsk"))
    ap.add_argument("--tmp-dir", default=probe_tmp.BASE)
    args = ap.parse_args()
    addrs = build(args.dos_disk, args.out, args.tmp_dir)
    print(f"built {args.out}")
    print(f"done = {addrs['done']:#06x}")
    print(f"mark = {addrs['mark']:#06x} ({addrs['len']} B: $A5, LINLEN, the entry column, then ($F237), CSRX per case)")
    print()
    print("next: python3 probes/disk/disk_probe_diff.py capture "
          f"--at {addrs['done']:#06x} --arm-check-val {addrs['sig']:#04x} --settle 90 "
          f"--machine both --mem {addrs['mark']:#06x}:{addrs['len']:#05x} --diska {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
