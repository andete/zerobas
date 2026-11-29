#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW 2.4b-1b: after Disk BASIC uses drive B (FILES "B:", the swap prompt answered), what do the two
per-drive DPBs hold -- $F195-$F1A9 (A) and $F1AA-$F1BE (B) -- on the CF-3300 and on zerobas? Work-area VALUES only.
    python3 -u scratchpad/dpbb_probe.py [MACHINE ...]
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight  # noqa: E402

machines = sys.argv[1:] or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
for m in machines:
    td = tempfile.mkdtemp()
    dsk = os.path.join(td, "d.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    fl = os.path.join(td, "out.txt")
    rd = " ".join(f"[format %02X [debug read memory {a}]]" for a in range(0xF195, 0xF1BF))
    tcl = "\n".join([
        "set throttle off", f"set ::fl [open {{{fl}}} w]",
        f"proc dump {{t}} {{ puts $::fl \"$t {rd}\"; flush $::fl }}",
        "after time 14 { type \"\\r\" }",
        "after time 22 { dump boot; type \"FILES \\\"B:\\\"\\r\" }",
        "after time 28 { type \"\\r\" }",
        "after time 36 { dump afterB; type \"FILES \\\"A:\\\"\\r\" }",
        "after time 42 { type \"\\r\" }",
        "after time 50 { dump afterA; close $::fl; exit }"])
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    print(f"== {m}")
    for ln in open(fl).read().splitlines():
        t, *v = ln.split()
        print(f"   {t:7s} A $F195: {' '.join(v[:21])}\n           B $F1AA: {' '.join(v[21:])}")
