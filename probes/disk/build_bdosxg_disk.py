#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Build the disk for BDOSXG.COM (D-DISKCONTRACT gap 8): ONE write that runs the disk full -- WRBLK, WRRND or
WRSEQ x n -- on a copy of a DOS disk filled to leave `--free` clusters, then FCLOSE.

    python3 probes/disk/build_bdosxg_disk.py --dos-disk ~/Documents/msx/msx/disks/test.dsk --out /tmp/x.dsk \\
        --op wrblk --free 2 [--count 8] [--recsz 512] [--rrec 40]

Prints the capture command; run it with `--keep-disks DIR`, then compare what each machine wrote with
`python3 probes/disk/img_cmp.py <--out> DIR/<ref>.dsk DIR/<ours>.dsk`. The capture block: records 0 FMAKE,
1 the write, 2 FCLOSE, 3 op twice's second WRBLK (8 B each: fn A B C D E H L), the count of WRSEQs that answered 0, the FCB after FCLOSE.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # sibling probes
from disk_probe_bdos import fat12_add  # noqa: E402  (reuse, don't duplicate)
from build_bdosx4_disk import fat12_geometry  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.join(HERE, "bdosxg.asm")
SYM_NAMES = ("done", "regs", "op", "count", "count2", "recsz", "rrec", "wrr")
OPS = {"wrblk": 1, "wrrnd": 2, "wrseq": 3, "twice": 4, "calls": 5}
CAPLEN = 4 * 8 + 1 + 37


def assemble(tmp_dir: str) -> tuple[bytes, dict]:
    com, sym = os.path.join(tmp_dir, "bdosxg.com"), os.path.join(tmp_dir, "bdosxg.sym")
    subprocess.run(["pasmo", "--bin", ASM, com, sym], check=True)
    addrs: dict = {}
    for line in open(sym):
        name, _, rest = line.strip().partition("\t")
        if name.strip() in SYM_NAMES:
            addrs[name.strip()] = int(rest.strip().split()[-1].rstrip("H"), 16)
    missing = [n for n in SYM_NAMES if n not in addrs]
    if missing:
        sys.exit(f"could not find symbol(s) {missing} in bdosxg.sym")
    return open(com, "rb").read(), addrs


def build(dos_src: str, out: str, tmp_dir: str, op: str, free: int, count: int, recsz: int, rrec: int, count2: int = 8, wrr: int = 0) -> dict:
    com_bytes, addrs = assemble(tmp_dir)
    com = bytearray(com_bytes)
    com[addrs["op"] - 0x100] = OPS[op]
    com[addrs["count"] - 0x100] = count
    com[addrs["count2"] - 0x100] = count2
    com[addrs["recsz"] - 0x100:addrs["recsz"] - 0x100 + 2] = recsz.to_bytes(2, "little")
    com[addrs["rrec"] - 0x100:addrs["rrec"] - 0x100 + 2] = rrec.to_bytes(2, "little")
    com[addrs["wrr"] - 0x100:addrs["wrr"] - 0x100 + 2] = wrr.to_bytes(2, "little")
    shutil.copyfile(dos_src, out)
    img = bytearray(open(out, "rb").read())
    fat12_add(img, "BDOSXG", "COM", bytes(com))
    fat12_add(img, "AUTOEXEC", "BAT", b"BDOSXG\r\n")
    clus_bytes, have, total = fat12_geometry(img)
    if have <= free:
        sys.exit(f"the disk has {have} free clusters after the program; cannot leave {free}")
    fat12_add(img, "FILLER", "DAT", bytes((have - free) * clus_bytes))
    _, left, _ = fat12_geometry(img)
    if left != free:
        sys.exit(f"post-fill free clusters = {left}, wanted {free}")
    open(out, "wb").write(img)
    addrs.update(clus_bytes=clus_bytes, total=total, left=left, sig=com[2])
    return addrs


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dos-disk", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tmp-dir", default="/tmp")
    ap.add_argument("--op", choices=sorted(OPS), required=True)
    ap.add_argument("--free", type=int, default=2, help="clusters left free before the write")
    ap.add_argument("--count", type=int, default=8, help="WRBLK records / WRSEQ calls (1..255)")
    ap.add_argument("--count2", type=int, default=8, help="op twice: the second WRBLK's records")
    ap.add_argument("--recsz", type=int, default=512, help="WRBLK's FCB record size")
    ap.add_argument("--wrr", type=int, default=0, help="WRBLK's random record (0); with --count 0 a size-only grow")
    ap.add_argument("--rrec", type=int, default=40, help="WRRND's random record")
    a = ap.parse_args()
    addrs = build(a.dos_disk, a.out, a.tmp_dir, a.op, a.free, a.count, a.recsz, a.rrec, a.count2, a.wrr)
    print(f"built {a.out}: {addrs['clus_bytes']}-byte clusters, {addrs['left']} free of {addrs['total']}")
    print(f"done = {addrs['done']:#06x}")
    print(f"regs = {addrs['regs']:#06x} ({CAPLEN} B: 4 records, nok, the FCB after FCLOSE)")
    print()
    print("next: python3 probes/disk/disk_probe_diff.py capture "
          f"--at {addrs['done']:#06x} --arm-check-val {addrs['sig']:#04x} --settle 90 "
          f"--machine both --mem {addrs['regs']:#06x}:{CAPLEN:#x} --diska {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
