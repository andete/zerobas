#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DSKIOMEDIA (2026-12-02): which media bytes the CF-3300's DSKIO takes -- PHYDIO READ of sector 0 of the
720 KB test disk with C = each byte in --bytes, both machines (disk_probe_phydioerr's own read(); run with
ZEROBAS_REFCACHE=0 to measure the reference rather than replay it)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "disk"))
import disk_probe_phydioerr as p  # noqa: E402

byts = [int(x, 16) for x in (sys.argv[1] if len(sys.argv) > 1 else
        "00,EE,F0,F1,F2,F3,F4,F5,F6,F7,F8,F9,FA,FB,FC,FD,FE,FF").split(",")]
for b in byts:
    got = {side: p.read(m, f"{side}_m{b:02X}", False, 0, "rw", 1, b)[0] for side, m in (("CF", p.REF), ("ZB", p.OURS))}
    print(f"MEDIA ${b:02X}  CF={got['CF']}  ZB={got['ZB']}  {'SAME' if got['CF'] == got['ZB'] else 'DIFFERS'}",
          flush=True)
