#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long COMMAND.COM takes to LOAD a .COM program, in emulated seconds, on each machine (D-DISKRUN YOUMAKOR, 2026-12-02).

A copy of ~/Documents/msx/msx/disks/test.dsk gets BIG.COM: SIZE bytes (default 53376, YOUMAKOR's M.COM), the first byte
$C9 (RET), the rest $00 -- so the program returns to the prompt the moment it is loaded, and the time from the typed
`BIG` to the next `A>` is the load. Driven by disk_probe_dossession's own Tcl (as copytime_probe.py); the FDC's command
register counted at every mirror (hardware traffic, no PC, no ROM byte). Black box: our disk image, our program.
    python3 -u scratchpad/comload_probe.py [SIZE] [MACHINE ...]
"""
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import disk_probe_dossession as D  # noqa: E402
import omsx_preflight  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

args = sys.argv[1:]
size = int(args.pop(0)) if args and args[0].isdigit() else 53376
machines = args or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
D.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4), ("big", "BIG", 1)]
for m in machines:
    td = tempfile.mkdtemp(prefix="comload_")
    dsk = os.path.join(td, "d.dsk")
    img = bytearray(open(os.path.expanduser("~/Documents/msx/msx/disks/test.dsk"), "rb").read())
    fat12_add(img, "BIG", "COM", b"\xC9" + bytes(size - 1))
    open(dsk, "wb").write(img)
    out = os.path.join(td, "o.txt")
    tcl = D.tcl(out)
    tcl = tcl.replace("set throttle off", "set throttle off\nset ::fdc [dict create]\nset ::counting 0\n"
        "debug set_watchpoint write_mem {0x7F80 0x7FBF} {$::counting} {if {($::wp_last_address & 7) == 0} {"
        "dict incr ::fdc [expr {$::wp_last_value >> 4}]}}\n"
        "debug set_watchpoint write_mem {0xBF80 0xBFBF} {$::counting} {if {($::wp_last_address & 7) == 0} {"
        "dict incr ::fdc [expr {($::wp_last_value >> 4) + 100}]}}", 1)
    a = "  close $f }"
    assert tcl.count(a) == 1, "snap's close"
    tcl = tcl.replace(a, "  if {$tag eq \"mode\"} {set ::counting 1}\n"
                         "  if {$tag eq \"big\"} {set ::counting 0; puts $f \"FDC $::fdc\"}\n" + a)
    for a, b in (('puts $f "$tag W=$w', 'puts $f "$tag T=[format %.2f [machine_info time]] W=$w'),
                 ("$::tries > 240", "$::tries > 12000")):
        assert tcl.count(a) == 1, a
        tcl = tcl.replace(a, b)
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                                           "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2400)
    lines = open(out).read().splitlines() if os.path.exists(out) else []
    t = {}
    for ln in lines:
        p = ln.split()
        if len(p) > 1 and p[1].startswith("T="):
            t[p[0]] = float(p[1][2:])
    took = f"{t['big'] - t['mode']:.2f} s" if "big" in t and "mode" in t else f"NO READING {sorted(t)}"
    fdc = next((ln for ln in lines if ln.startswith("FDC ")), "FDC -")
    names = {0: "restore", 1: "seek", 8: "read", 9: "readM", 10: "write", 11: "writeM"}
    kv = fdc.split()[1:]
    fdc = " ".join(f"{names.get(int(kv[i]) % 100, kv[i])}{'(p2)' if int(kv[i]) >= 100 else ''}={kv[i + 1]}"
                   for i in range(0, len(kv) - 1, 2))
    print(f"{m:36s} BIG.COM {size} B: {took}  FDC {fdc}")
