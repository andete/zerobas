#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""allocorder-acceptance (D-COPYSLOW step 3 S5 / Q4, 2026-12-01). WHERE does the CF-3300 put a file's NEXT cluster on a FRAGMENTED disk --
the first free cluster from 2, or the one after the file's own last? On a fresh disk the two rules coincide, so every
row compared so far agrees for either reason.
A copy of disk/test720.dsk gets A.DAT, B.DAT, C.DAT (one cluster each, consecutive). Disk BASIC then runs:
    KILL "B.DAT"                                   -- a one-cluster hole before C
    OPEN "C.DAT" FOR APPEND AS #1, PRINT# ~1.5 KB  -- C needs new clusters
    CLOSE
and the image's FAT is read on the host: C's chain. First-free -> C continues into B's freed cluster; from-last ->
into the cluster after C's. Black box: our disk image, our program.
PIN: the CF-3300's reading (evidence/AE_m5_alloc.out@a5bdd1314): C 11 -> 12 -> 13, B's freed 10 left behind. Exit 0 the chain
is the CF's, 1 it differs, 2 no reading.
    python3 -u probes/disk/allocorder_acceptance.py [MACHINE ...]
"""
import os
import struct
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import msxrun  # noqa: E402

machines = sys.argv[1:] or [os.environ.get("ZEROBAS_BASIC_MACHINE", "zerobas_MSX1_EU_DISK")]
PIN = [11, 12, 13]
rc = 0
LINES = ['10 KILL "B.DAT"', '20 OPEN "C.DAT" FOR APPEND AS #1',
         '30 FOR I=1 TO 12:PRINT #1,STRING$(150,88):NEXT', '40 CLOSE #1', '50 PRINT "[DONE]"', "RUN"]


def geom(img):
    bps = struct.unpack_from("<H", img, 11)[0]
    spc, resv, nfat = img[13], struct.unpack_from("<H", img, 14)[0], img[16]
    rootn, spf = struct.unpack_from("<H", img, 17)[0], struct.unpack_from("<H", img, 22)[0]
    root = (resv + nfat * spf) * bps
    return bps, spc, resv * bps, root, root + rootn * 32


def entry(img, fat, c):
    o = fat + c * 3 // 2
    b = img[o] | img[o + 1] << 8
    return (b >> 4) if c & 1 else (b & 0xFFF)


def first_clus(img, root, name):
    for o in range(root, root + 112 * 32, 32):
        if img[o:o + 11] == name:
            return struct.unpack_from("<H", img, o + 26)[0]
    return None


def chain(img, fat, c):
    out = []
    while c is not None and 2 <= c < 0xFF8 and len(out) < 64:
        out.append(c)
        c = entry(img, fat, c)
    return out


for m in machines:
    img = msxrun.disk({n + ".DAT": n.encode() * 1000 for n in "ABC"}, base=os.path.join(REPO, "disk", "test720.dsk"))    # one cluster of 1,024 bytes each
    bps, spc, fat, root, data = geom(img)
    before = {n: chain(img, fat, first_clus(img, root, n.ljust(8).encode() + b"DAT")) for n in ("A", "B", "C")}
    got = msxrun.session(m, LINES, disks={"a": img}, silent=60)
    img2 = got.disks["a"]
    after = chain(img2, fat, first_clus(img2, root, b"C       DAT"))
    bgone = first_clus(img2, root, b"B       DAT")
    print("   screen: " + " / ".join(r.strip() for r in (got.screens or [[got.messages]])[-1] if r.strip()))
    print(f"== {m}: before A={before['A']} B={before['B']} C={before['C']}  after: B "
          f"{'gone' if bgone is None else 'STILL THERE'}, C={after}")
    ok = after == PIN and bgone is None
    if not after:
        rc = max(rc, 2)
    elif not ok:
        rc = max(rc, 1)
    print(f"allocorder: {'SAME as the CF-3300' if ok else 'DIVERGES'} (C {after}, the CF-3300 {PIN})")
sys.exit(rc)
