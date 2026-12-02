#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FULLWRITE (3): Disk BASIC's PUT on a disk that cannot hold the record -- what it says, and what it leaves on
the IMAGE, zerobas against the CF-3300.

A copy of disk/test720.dsk gets a FILLER.DAT that leaves `--free` clusters (2 by default); then, typed at the
prompt (disk_probe_filewrite's run / build_tcl, so the same timing and the same black box):

    OPEN"T.DAT"AS#1LEN=128:FIELD#1,128ASA$:LSET A$="X":PUT#1,40     (record 40 needs 6 clusters on a fresh file)
    CLOSE
    PRINT DSKF(0)

The screens are printed; both written images are compared with probes/disk/img_cmp.py (the original, the
CF-3300's, zerobas's). A leak shows as FAT entries only zerobas set, and as a smaller DSKF.

    python3 probes/disk/disk_probe_putfull.py --machine C-BIOS_MSX1_EU_REPACK_DISK [--free 2] [--keep DIR]
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import probe_tmp  # noqa: E402  (every scratch file under the project's temp root)
import disk_probe_filewrite as fw  # noqa: E402  (run / build_tcl: reuse, don't duplicate)
from disk_probe_bdos import fat12_add  # noqa: E402
from build_bdosx4_disk import fat12_geometry  # noqa: E402

LINES = ['OPEN"T.DAT"AS#1LEN=128:FIELD#1,128ASA$:LSET A$="X":PUT#1,40', "CLOSE", "PRINT DSKF(0)"]


def fixture(free: int, out: str) -> None:
    img = bytearray(open(fw.SRC_DSK, "rb").read())
    clus, have, _ = fat12_geometry(img)
    if have <= free:
        sys.exit(f"REFUSED: the source has {have} free clusters, cannot leave {free}")
    fat12_add(img, "FILLER", "DAT", bytes((have - free) * clus))
    if fat12_geometry(img)[1] != free:
        sys.exit("REFUSED: the fill did not leave the wanted free count")
    open(out, "wb").write(img)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--machine", default=os.environ.get("ZEROBAS_BASIC_MACHINE"))
    ap.add_argument("--ref-machine", default="National_CF-3300")
    ap.add_argument("--free", type=int, default=2)
    ap.add_argument("--keep", default="", help="a directory to keep the three images in")
    a = ap.parse_args()
    if not a.machine:
        sys.exit("no zerobas machine: pass --machine or set $ZEROBAS_BASIC_MACHINE")
    tmp = probe_tmp.tmp("putfull")
    os.makedirs(tmp, exist_ok=True)
    src = os.path.join(tmp, "before.dsk")
    fixture(a.free, src)
    fw.SRC_DSK = src                                # run() copies it per machine
    imgs = {}
    for who, mach, cf in (("REF", a.ref_machine, True), ("OURS", a.machine, False)):
        rows, img = fw.run(mach, LINES, os.path.join(tmp, f"{who}.txt"), keep_dsk=True, cf3300=cf)
        imgs[who] = img
        print(f"--- {who} ({mach}) screen ---")
        for r in rows:
            if r.strip():
                print("  |" + r)
        open(os.path.join(tmp, f"{who}.dsk"), "wb").write(img)
    print("--- the images (img_cmp: before, REF, OURS) ---", flush=True)
    rc = subprocess.run([sys.executable, os.path.join(HERE, "img_cmp.py"), src,
                         os.path.join(tmp, "REF.dsk"), os.path.join(tmp, "OURS.dsk")]).returncode
    if a.keep:
        os.makedirs(a.keep, exist_ok=True)
        for f in ("before.dsk", "REF.dsk", "OURS.dsk"):
            shutil.copy2(os.path.join(tmp, f), os.path.join(a.keep, f))
    shutil.rmtree(tmp)
    return rc


if __name__ == "__main__":
    sys.exit(main())
