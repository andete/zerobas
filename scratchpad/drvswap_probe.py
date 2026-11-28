#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW (Joost "investigated further"): where does the reference keep zerobas's DSK_CURDRV (which logical
drive the one physical drive holds) and DSK_STAMP (the JIFFY at the last sector command, DSKCHG's clock)? The
VALUES of the CF-3300's per-command cells -- $F1A8-$F1C8, $F237-$F246, $F2FE-$F30C, $F336-$F33F (work-area RAM)
-- after each step of an MSX-DOS session that idles (REM, no disk) and swaps drives (DIR B:, a key, DIR A:, a key).
A cell that moves across an idle step is a clock; one that follows A: / B: is the drive. Values only, no code.
    python3 -u scratchpad/drvswap_probe.py [MACHINE ...]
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
D.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4), ("dir", "DIR README.TXT", 6),
             ("idle1", "REM", 3), ("idle2", "REM", 3), ("swapb", "DIR B:README.TXT", 6), ("keyb", "", 6),
             ("idle3", "REM", 3), ("swapa", "DIR A:README.TXT", 6), ("keya", "", 6), ("idle4", "REM", 3)]
NOPROMPT = {"boot", "swapb", "swapa"}
SPANS = [(0xF1A8, 0xF1C8), (0xF237, 0xF246), (0xF2FE, 0xF30C), (0xF336, 0xF33F)]
ZB = [0xF022, 0xEDBD, 0xEDBE, 0xEFF6]          # zerobas's own DSK_CURDRV, DSK_STAMP, DSK_MEDIA (for the zerobas row)
for m in machines:
    td = tempfile.mkdtemp()
    dsk = os.path.join(td, "d.dsk")
    subprocess.run(["cp", os.path.expanduser("~/Documents/msx/msx/disks/test.dsk"), dsk], check=True)
    out = os.path.join(td, "o.txt")
    tcl = D.tcl(out)
    a = "{boot datecmd basic basicmem}"
    assert tcl.count(a) == 1
    tcl = tcl.replace(a, "{" + " ".join(sorted(NOPROMPT | {"datecmd", "basic", "basicmem"})) + "}")
    a = "  close $f }"
    assert tcl.count(a) == 1
    cells = [x for lo, hi in SPANS for x in range(lo, hi + 1)] + (ZB if "C-BIOS" in m else [])
    rd = " ".join(f"[format %02X [rd {c}]]" for c in cells)
    tcl = tcl.replace(a, f"  puts $f \"VAL $tag [rd16 0xFC9E] {rd}\"\n" + a)
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
    print(f"== {m}   (log {td})")
    rows = [ln.split() for ln in open(out).read().splitlines() if ln.startswith("VAL ")]
    if not rows:
        print("   NO READING -- instrument failed")
        continue
    names = [f"{c:04X}" for c in cells]
    prev = None
    for r in rows:
        v = r[3:]
        if prev is None:
            print(f"   {r[1]:6s} JIFFY {int(r[2]):6d}  " + " ".join(f"{n}={x}" for n, x in zip(names, v)))
        else:
            ch = [f"{n}:{p}>{x}" for n, p, x in zip(names, prev, v) if p != x]
            print(f"   {r[1]:6s} JIFFY {int(r[2]):6d}  changed: {' '.join(ch) or '-'}")
        prev = v
