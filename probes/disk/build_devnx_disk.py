#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""Build the throwaway disk for DEVNX.COM (D-FCBDEVNAMES): the FCB functions on the
device names CON / PRN / LST / AUX / NUL -- see probes/disk/devnx.asm. Assembles it with pasmo and injects DEVNX.COM +
an AUTOEXEC.BAT that runs it into a copy of a DOS disk image (disk_probe_bdos.fat12_add).
The keys are the harness's --keys2 burst, staged after the program has loaded.

Prints the assembled `done` label address (the disk_probe_diff.py `capture
--at` anchor) so it never has to be hand-guessed.

Usage:
  python3 probes/disk/build_devnx_disk.py --dos-disk ~/Documents/msx/msx/disks/test.dsk \
      --out /tmp/zerobas_devnx.dsk
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # sibling probes
from disk_probe_bdos import fat12_add  # noqa: E402  (reuse, don't duplicate)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import probe_tmp  # noqa: E402  -- every scratch file under the project's temp root

HERE = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.join(HERE, "devnx.asm")


def assemble(tmp_dir: str, asm: str = ASM) -> tuple[bytes, int]:
    com = os.path.join(tmp_dir, "devnx.com")
    sym = os.path.join(tmp_dir, "devnx.sym")
    subprocess.run(["pasmo", "--bin", asm, com, sym], check=True)
    done = None
    for line in open(sym):
        name, _, rest = line.strip().partition("\t")
        if name.strip() == "done":
            done = int(rest.strip().split()[-1].rstrip("H"), 16)
    if done is None:
        sys.exit("could not find `done` symbol in devnx.sym")
    return open(com, "rb").read(), done


def build(dos_src: str, out: str, tmp_dir: str, asm: str = ASM) -> tuple[int, int]:
    com_bytes, done_addr = assemble(tmp_dir, asm)
    shutil.copyfile(dos_src, out)
    img = bytearray(open(out, "rb").read())
    fat12_add(img, "DEVNX", "COM", com_bytes)
    # AUTOEXEC.BAT runs DEVNX after MODE 32 (the screen read back is the same width on both).
    fat12_add(img, "AUTOEXEC", "BAT", b"MODE 32\r\nDEVNX\r\n")
    open(out, "wb").write(img)
    return done_addr, com_bytes[2]      # sig = byte at $0102 (resident-program arm signature)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dos-disk", required=True, help="source MSX-DOS 1 disk (e.g. test.dsk)")
    # under the temp ROOT, not probe_tmp.tmp(): this process's own directory is removed at
    # exit, and the printed command uses the image from ANOTHER process
    os.makedirs(probe_tmp.BASE, exist_ok=True)
    ap.add_argument("--out", default=os.path.join(probe_tmp.BASE, "zerobas_devnx.dsk"))
    ap.add_argument("--tmp-dir", default=probe_tmp.BASE)
    ap.add_argument("--asm", default="devnx.asm",
                    help="the program, a file in probes/disk/ (devnx.asm; devnx2.asm: the rows "
                         "devnx.asm left open, it queues its own keys; devnx3.asm: SFIRST / SNEXT; "
                         "devnx4.asm: record writes to PRN / LST / AUX, with the printer logged)")
    args = ap.parse_args()

    done_addr, sig = build(args.dos_disk, args.out, args.tmp_dir, os.path.join(HERE, args.asm))
    print(f"built {args.out}")
    print(f"done = {done_addr:#06x}")
    print()
    # --arm-check-val gates the anchor on the resident program (byte at $0102 == sig),
    # so occurrence #1 of `done` is the REAL program run, not a boot-time address collision
    # (the vacuous-anchor bug found 2026-07-04). See tier2-remediation-spec.md.
    settle, mem = PLANS[os.path.basename(args.asm)]
    print("next: python3 probes/disk/disk_probe_diff.py capture "
          f"--at {done_addr:#06x} --arm-check-val {sig:#04x} "
          f"{settle} --machine both --mem {mem} --diska {args.out}")
    return 0


# each program's capture: how long it runs, its keys (devnx.asm reads "AB" + Return typed through the harness;
# devnx2.asm queues its own; devnx3.asm reads none) and the block it records from $0310 (devnx.asm and devnx2.asm
# end with the screen read back, devnx3.asm with the DTAs)
PLANS = {
    "devnx.asm": ("--settle 50 --keys2 'AB\\r' --keys2-at 30", "0x0310:0x4c6"),
    "devnx2.asm": ("--settle 60", "0x0310:0x4b1"),
    "devnx3.asm": ("--settle 30", "0x0310:0x1C9"),
    "devnx4.asm": ("--settle 70 --plug-printer --printer-device logger", "0x0210:0x36"),
    "devnx5.asm": ("--settle 70 --plug-printer --printer-device logger", "0x0210:0xF9"),
    "dirio54.asm": ("--settle 40", "0x0210:0x11"),
    # allocixiy.asm's drive-B calls ask for B's diskette: the references empty the key buffer before they wait, so
    # the answers are typed as the second burst (--keys launches a program; spaces left over do nothing)
    "k5604.asm": ("--settle 40", "0x0210:0x81"),
    "pg0svc.asm": ("--settle 40", "0x0300:0x3"),
    "holdcell.asm": ("--settle 40", "0x02FF:0x301"),
    "k5604b.asm": ("--settle 40", "0x0410:0x601"),
    "k5604c.asm": ("--settle 40", "0x0410:0x601"),
    "rdblkb.asm": ("--settle 60 --keys2 '" + " " * 40 + "' --keys2-at 8", "0x0210:0x5"),
    "dloc.asm": ("--settle 40", "0x0310:0x1F"),
    "c54.asm": ("--settle 40", "0x0210:0x7"),
    "wseqheld.asm": ("--settle 40", "0x0400:0x3EB"),
    "lowstk.asm": ("--settle 40", "0x0210:0xD"),
    "allocixiy.asm": ("--settle 70 --keys2 '" + " " * 60 + "' --keys2-at 20", "0x0210:0x71"),
}


if __name__ == "__main__":
    raise SystemExit(main())
