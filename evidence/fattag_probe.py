#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW 2.4b-3: the DIRECTORY / FAT buffer's tag. test720.dsk gets F.DAT first (cluster 2: its FAT entry in FAT
sector 1, its directory entry in directory sector 7), 20 small files (entries spill into directory sector 8), a
400 KB filler, then G.DAT (clusters > 341: FAT sector 2; entry in directory sector 8). Disk BASIC reads 1100 bytes
of F (a cluster boundary -> a FAT lookup), dump s1; then of G, dump s2. A cell 1 -> 2 or 7 -> 8 is a tag candidate.
Work-area VALUES only.
    python3 -u scratchpad/fattag_probe.py [MACHINE ...]
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "probes", "disk")]
import omsx_preflight  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

machines = sys.argv[1:] or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
SPANS = [(0xDE77, 0xDF92), (0xF195, 0xF37F)]
LINES = ['5 CLEAR 1000',
         '10 OPEN "F.DAT" FOR INPUT AS #1:FOR I=1 TO 4:B$=INPUT$(255,1):NEXT:B$=INPUT$(80,1):POKE &HD3C0,1:CLOSE',
         '20 OPEN "G.DAT" FOR INPUT AS #1:FOR I=1 TO 4:B$=INPUT$(255,1):NEXT:B$=INPUT$(80,1):POKE &HD3C1,1:CLOSE',
         '30 PRINT "[DONE]"', "RUN"]
for m in machines:
    td = tempfile.mkdtemp()
    dsk = os.path.join(td, "d.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    img = bytearray(open(dsk, "rb").read())
    body = bytes(0x41 + i % 26 for i in range(2048))
    fat12_add(img, "F", "DAT", body)
    for k in range(20):
        fat12_add(img, f"S{k:02d}", "DAT", b"X" * 16)
    fat12_add(img, "FILLER", "DAT", bytes(409600))
    fat12_add(img, "G", "DAT", body)
    open(dsk, "wb").write(img)
    fl = os.path.join(td, "out.txt")
    rd = " ".join(f"[format %02X [debug read memory {a}]]" for lo, hi in SPANS for a in range(lo, hi + 1))
    typed = "".join(ln.replace('"', '\\"').replace("$", "\\$").replace("[", "\\[").replace("]", "\\]") + "\\r"
                    for ln in LINES)
    tcl = "\n".join([
        "set throttle off", f"set ::fl [open {{{fl}}} w]", "set ::arm 0",
        f"proc dump {{t}} {{ puts $::fl \"$t {rd}\"; flush $::fl }}",
        "debug set_watchpoint write_mem 0xD3C0 {$::arm} { dump s1 }",
        "debug set_watchpoint write_mem 0xD3C1 {$::arm} { dump s2 }",
        "debug set_watchpoint write_mem 0xD3C2 {$::arm} { dump s3 }",
        "debug set_watchpoint write_mem 0xD3C3 {$::arm} { dump s4 }",
        "after time 14 { type \"\\r\" }",
        f"after time 22 {{ set ::arm 1; type \"{typed}\" }}",
        "after time 90 { close $::fl; exit }"])
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    print(f"== {m}   (log {td})")
    rows = {ln.split()[0]: ln.split()[1:] for ln in open(fl).read().splitlines()}
    if "s1" not in rows or "s2" not in rows:
        print("   NO READING (", sorted(rows), ") -- instrument failed")
        continue
    addrs = [a for lo, hi in SPANS for a in range(lo, hi + 1)]
    v1 = {a: int(x, 16) for a, x in zip(addrs, rows["s1"])}
    v2 = {a: int(x, 16) for a, x in zip(addrs, rows["s2"])}
    for lo_, hi_ in ((1, 2), (7, 8)):
        hits = [a for a in addrs if v1[a] == lo_ and v2[a] == hi_]
        print(f"   {lo_} -> {hi_}: " + (" ".join(f"${a:04X}" for a in hits) or "none"))
    ch = [a for a in addrs if v1[a] != v2[a]]
    pts = [k for k in ("s1", "s2", "s3", "s4") if k in rows]
    vs = {k: {a: int(x, 16) for a, x in zip(addrs, rows[k])} for k in pts}
    WATCH = []
    for a in WATCH:
        if a in v1:
            print(f"   ${a:04X}: " + " ".join(f"{vs[k][a]:02X}" for k in pts))
    print(f"   {len(ch)} cells changed between the two dumps: " + " ".join(f"${a:04X}:{v1[a]:02X}>{v2[a]:02X}" for a in ch[:40]))
