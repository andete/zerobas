#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""allocorder-acceptance (D-COPYSLOW step 3 S5 / Q4, 2026-12-01). WHERE does the CF-3300 put a file's NEXT cluster on a FRAGMENTED disk --
the first free cluster from 2, or the one after the file's own last? On a fresh disk the two rules coincide, so every
row compared so far agrees for either reason ([[two-rules-that-coincide-on-every-row-you-have]]).
A copy of disk/test720.dsk gets A.DAT, B.DAT, C.DAT (one cluster each, consecutive). Disk BASIC then runs:
    KILL "B.DAT"                                   -- a one-cluster hole before C
    OPEN "C.DAT" FOR APPEND AS #1, PRINT# ~1.5 KB  -- C needs new clusters
    CLOSE
and the image's FAT is read on the host: C's chain. First-free -> C continues into B's freed cluster; from-last ->
into the cluster after C's. Black box: our disk image, our program.
PIN: the CF-3300's reading (scratchpad/AE_m5_alloc.out): C 11 -> 12 -> 13, B's freed 10 left behind. Exit 0 the chain
is the CF's, 1 it differs, 2 no reading.
    python3 -u probes/disk/allocorder_acceptance.py [MACHINE ...]
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "probes", "disk")]
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

machines = sys.argv[1:] or [os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK")]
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


def esc(s):
    return s.replace('"', '\\"').replace("$", "\\$").replace("[", "\\[").replace("]", "\\]")


for m in machines:
    td = tempfile.mkdtemp(prefix="m5alloc_", dir=probe_tmp.tmp(""))
    dsk = os.path.join(td, "d.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    img = bytearray(open(dsk, "rb").read())
    for n in (b"A", b"B", b"C"):
        fat12_add(img, n.decode(), "DAT", n * 1000)       # one cluster each (1024 B clusters)
    open(dsk, "wb").write(img)
    bps, spc, fat, root, data = geom(img)
    before = {n: chain(img, fat, first_clus(img, root, n.ljust(8).encode() + b"DAT")) for n in ("A", "B", "C")}
    typed = "".join(esc(ln) + "\\r" for ln in LINES)
    fl = os.path.join(td, "out.txt")
    tcl = "\n".join(["set throttle off", 'after time 14 { type "\\r" }', f'after time 22 {{ type "{typed}" }}',
                     f"after time 200 {{ set f [open {{{fl}}} w]; "
                     "if {[debug read memory 0xFCAF] == 0} {set b [expr {[debug read memory 0xF3B3] + 256*[debug read memory 0xF3B4]}]; set w 40} "
                     "else {set b [expr {[debug read memory 0xF3BD] + 256*[debug read memory 0xF3BE]}]; set w 32}; "
                     "binary scan [debug read_block VRAM $b [expr {$w*24}]] H* h; puts $f \"SCREEN $w $h\"; close $f; exit }"])
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
    img2 = open(dsk, "rb").read()
    after = chain(img2, fat, first_clus(img2, root, b"C       DAT"))
    bgone = first_clus(img2, root, b"B       DAT")
    for ln in open(fl).read().splitlines():
        if ln.startswith("SCREEN "):
            w, b = int(ln.split()[1]), bytes.fromhex(ln.split()[2])
            txt = "".join(chr(c) if 32 <= c < 127 else " " for c in b)
            print("   screen: " + " / ".join(r.strip() for r in (txt[i:i + w] for i in range(0, len(txt), w)) if r.strip()))
    print(f"== {m}: before A={before['A']} B={before['B']} C={before['C']}  after: B "
          f"{'gone' if bgone is None else 'STILL THERE'}, C={after}")
    ok = after == PIN and bgone is None
    if not after:
        rc = max(rc, 2)
    elif not ok:
        rc = max(rc, 1)
    print(f"allocorder: {'SAME as the CF-3300' if ok else 'DIVERGES'} (C {after}, the CF-3300 {PIN})")
sys.exit(rc)
