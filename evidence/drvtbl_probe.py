#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW (Joost "investigated further"): do the reference's driver entries need RAM trampolines? Reads the
PUBLISHED work-area table DRVTBL ($F348-$F357: slot, drive count, entry addresses) and DPBLIST ($F355) at the A> prompt
on both machines -- data cells, never a code byte (zerobas's entries point at DRV_TRAMP, RAM stubs; if the CF's point
into its ROM, MSXDOS.SYS makes the inter-slot call itself).
    python3 -u scratchpad/drvtbl_probe.py [MACHINE ...]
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
D.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4)]
for m in machines:
    td = tempfile.mkdtemp()
    dsk = os.path.join(td, "d.dsk")
    subprocess.run(["cp", os.path.expanduser("~/Documents/msx/msx/disks/test.dsk"), dsk], check=True)
    out = os.path.join(td, "o.txt")
    tcl = D.tcl(out)
    a = "  close $f }"
    assert tcl.count(a) == 1
    tcl = tcl.replace(a, "  set tv {}; for {set i 0xF348} {$i <= 0xF357} {incr i} {lappend tv [format %02X [rd $i]]}; "
                         "puts $f \"DRVTBL $tag $tv\"\n" + a)
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    for ln in open(out).read().splitlines():
        if ln.startswith("DRVTBL mode"):
            v = ln.split()[2:]
            w = lambda i: v[i + 1] + v[i]   # little-endian word at offset i
            print(f"== {m}: raw {' '.join(v)}")
            print(f"   +0 slot {v[0]}  +1..2 {w(1)}  +3..4 {w(3)}  +5..6 {w(5)}  +7..8 {w(7)}  +9..10 {w(9)}  +11..12 {w(11)}"
                  f"  +13..14 (DPBLIST) {w(13)}  +15 {v[15]}")
