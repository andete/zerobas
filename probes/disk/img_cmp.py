#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Compare what two machines WROTE to their copies of one FAT12 disk image (D-DISKCONTRACT gap 8).

    python3 probes/disk/img_cmp.py BEFORE.dsk REF.dsk OURS.dsk

Reads the boot sector's geometry from BEFORE, then reports, per region (boot / FAT copy 1 / FAT copy 2 /
directory / data), which sectors each machine changed and which differ between the two machines; decodes
every directory entry and every FAT entry that differs. Data sectors are only listed, never printed.
Exit 0 = the two images are byte-identical, 1 = they differ, 2 = an input is unusable (REFUSES rather
than comparing a truncated or non-FAT image).
"""
import sys


def geom(b: bytes) -> dict:
    bps = b[11] | b[12] << 8
    spc, res, nfat = b[13], b[14] | b[15] << 8, b[16]
    ndir = b[17] | b[18] << 8
    spf = b[22] | b[23] << 8
    if bps != 512 or not spc or not nfat or not spf or not ndir:
        raise ValueError(f"not a FAT12 boot sector (bps {bps}, spc {spc}, nfat {nfat}, spf {spf}, ndir {ndir})")
    dir0 = res + nfat * spf
    return {"spc": spc, "res": res, "nfat": nfat, "spf": spf, "dir0": dir0,
            "data0": dir0 + ndir * 32 // 512, "ndir": ndir}


def region(g: dict, s: int) -> str:
    if s < g["res"]:
        return "boot"
    if s < g["dir0"]:
        return f"FAT{(s - g['res']) // g['spf'] + 1}"
    if s < g["data0"]:
        return "dir"
    return "data"


def fat12(fat: bytes, n: int) -> int:
    o = n * 3 // 2
    v = fat[o] | fat[o + 1] << 8
    return v >> 4 if n & 1 else v & 0xFFF


def dirent(e: bytes) -> str:
    name = e[0:8].decode("latin-1") + "." + e[8:11].decode("latin-1")
    size = int.from_bytes(e[28:32], "little")
    return (f"{name!r} attr {e[11]:02X} time {e[22] | e[23] << 8:04X} date {e[24] | e[25] << 8:04X} "
            f"clus {e[26] | e[27] << 8} size {size}")


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    imgs = [open(p, "rb").read() for p in sys.argv[1:]]
    if len({len(i) for i in imgs}) != 1 or len(imgs[0]) % 512:
        print(f"REFUSED: the images' sizes differ or are not whole sectors: {[len(i) for i in imgs]}")
        return 2
    try:
        g = geom(imgs[0])
    except ValueError as e:
        print(f"REFUSED: {e}")
        return 2
    before, ref, ours = imgs
    sec = lambda b, s: b[s * 512:(s + 1) * 512]
    nsec = len(before) // 512
    wrote = {"REF": [], "OURS": []}
    differ = []
    for s in range(nsec):
        a, r, o = sec(before, s), sec(ref, s), sec(ours, s)
        if r != a:
            wrote["REF"].append(s)
        if o != a:
            wrote["OURS"].append(s)
        if r != o:
            differ.append(s)
    for who, ss in wrote.items():
        print(f"{who:4} changed {len(ss)} sector(s): " + ", ".join(f"{s}({region(g, s)})" for s in ss))
    if not differ:
        print("SAME: the two images are byte-identical")
        return 0
    print(f"DIFFER in {len(differ)} sector(s): " + ", ".join(f"{s}({region(g, s)})" for s in differ))
    for fi in range(g["nfat"]):
        lo = (g["res"] + fi * g["spf"]) * 512
        fr, fo = ref[lo:lo + g["spf"] * 512], ours[lo:lo + g["spf"] * 512]
        if fr != fo:
            n = g["spf"] * 512 * 2 // 3
            d = [(c, fat12(fr, c), fat12(fo, c)) for c in range(n) if fat12(fr, c) != fat12(fo, c)]
            print(f"  FAT{fi + 1}: {len(d)} entr(ies) differ: "
                  + ", ".join(f"#{c} REF {a:03X} OURS {b:03X}" for c, a, b in d[:24]) + (" ..." if len(d) > 24 else ""))
    lo, hi = g["dir0"] * 512, g["data0"] * 512
    for i in range(0, hi - lo, 32):
        er, eo = ref[lo + i:lo + i + 32], ours[lo + i:lo + i + 32]
        if er != eo:
            print(f"  dir entry {i // 32}:\n    REF  {dirent(er)}\n    OURS {dirent(eo)}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
