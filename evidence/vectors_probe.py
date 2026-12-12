#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW (Joost "investigated further"): where do the reference's published entry vectors point -- the
$F37D BDOS door, the $F368 / $F36B / $F36E / $F371 / $F374 work-area hooks, and (at A>, page 0 = RAM) the $0005 BDOS
call? A target in page 3 means the CF too keeps RAM code there (its ADDRESS only is recorded; the code bytes at it
are never read -- clean room); a target in $4000-$7FFF means the door enters the ROM through the slot. WORK-AREA
CELL VALUES ONLY.
    python3 -u scratchpad/vectors_probe.py [MACHINE ...]
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "disk"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import disk_probe_dossession as D  # noqa: E402
import omsx_preflight  # noqa: E402

machines = sys.argv[1:] or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
D.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4), ("basic", "BASIC", 8)]
CELLS = [0xF37D, 0xF368, 0xF36B, 0xF36E, 0xF371, 0xF374]
for m in machines:
    td = tempfile.mkdtemp()
    dsk = os.path.join(td, "d.dsk")
    subprocess.run(["cp", os.path.expanduser("~/Documents/msx/msx/disks/test.dsk"), dsk], check=True)
    out = os.path.join(td, "o.txt")
    tcl = D.tcl(out)
    a = "  close $f }"
    assert tcl.count(a) == 1
    rd = " ".join(f"[format %02X [rd {c + i}]]" for c in CELLS for i in range(3))
    tcl = tcl.replace(a, f"  puts $f \"VEC $tag {rd} [format %02X [rd 5]] [format %02X [rd 6]] [format %02X [rd 7]]\"\n" + a)
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    print(f"== {m}")
    for ln in open(out).read().splitlines():
        if ln.startswith("VEC ") and ln.split()[1] in ("mode", "basic"):
            p = ln.split()
            v = p[2:]
            cells = "  ".join(f"${c:04X}: {v[3*k]} {v[3*k+2]}{v[3*k+1]}" for k, c in enumerate(CELLS))
            z = f"   $0005: {v[-3]} {v[-1]}{v[-2]}" if p[1] == "mode" else ""
            print(f"   at {p[1]:5s} {cells}{z}")
