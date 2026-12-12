#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW, Joost 2026-11-28 "Measure callers first": is anything CALLING the reference's $F371 / $F374 vectors
(JP $F327 / JP $F32C on the CF-3300; C9 on zerobas)? Counts the READS of $F371 / $F374 (and, for scale, $F368 /
$F36B / $F36E / $F37D) per step of the standard MSX-DOS session -- a call through a vector reads its first byte.
COUNTS ONLY: no PC, no value (clean room); a count says THAT a step reaches the vector, not who.
    python3 -u scratchpad/f371_probe.py [MACHINE ...]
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
VEC = [0xF368, 0xF36B, 0xF36E, 0xF371, 0xF374, 0xF37D]
order = [t for t, _, _ in D.SESSION]
CMD = "set ::step boot; set ::cnt [dict create]\n" + "".join(
    f"debug set_watchpoint read_mem 0x{v:04X} {{}} {{ dict incr ::cnt \"$::step:{v:04X}\" }}\n" for v in VEC)
for m in machines:
    td = tempfile.mkdtemp()
    dsk = os.path.join(td, "d.dsk")
    img = bytearray(open(os.path.expanduser("~/Documents/msx/msx/disks/test.dsk"), "rb").read())
    D.fat12_add(img, "HELLO", "TXT", D.HELLO)       # the session's own files, as disk_probe_dossession.run lays them
    D.fat12_add(img, "P1TEST", "COM", D.P1TEST)
    open(dsk, "wb").write(img)
    out = os.path.join(td, "o.txt")
    fl = os.path.join(td, "cnt.txt")
    tcl = D.tcl(out)
    tcl = tcl.replace("set throttle off", "set throttle off\n" f"set ::fl [open {{{fl}}} w]\n" + CMD, 1)
    a = "  close $f }"
    assert tcl.count(a) == 1
    hook = "".join(f"  if {{$tag eq \"{k}\"}} {{set ::step {v}}}\n" for k, v in zip(order, order[1:]))
    hook += f"  if {{$tag eq \"{order[-1]}\"}} {{puts $::fl \"CNT $::cnt\"; flush $::fl}}\n"
    tcl = tcl.replace(a, hook + a)
    tcl = tcl.replace("$::tries > 240", "$::tries > 2000")
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    print(f"== {m}   (log {td})", flush=True)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=open(os.path.join(td, "err.txt"), "w"), stderr=subprocess.STDOUT, timeout=2400)
    cl = next((ln for ln in open(fl).read().splitlines() if ln.startswith("CNT ")), "CNT").split()[1:]
    if not cl:
        print("   THE SESSION NEVER REACHED ITS LAST STEP -- instrument failed, not a finding")
        continue
    c = {}
    for i in range(0, len(cl) - 1, 2):
        s, v = cl[i].split(":")
        c[(s, v)] = int(cl[i + 1])
    print("   step       " + " ".join(f"${v:04X}" for v in VEC))
    for s in order:
        row = [c.get((s, f"{v:04X}"), 0) for v in VEC]
        if any(row):
            print(f"   {s:10s} " + " ".join(f"{n:5d}" for n in row))
