#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DSKFMTWP (2026-12-02): where zerobas's DSKFMT sits on a write-protected disk -- OURS ONLY (our own ROM's PCs;
never a reference's). Samples PC / A / slot state every 2 s from t=20 to t=60 on a copy of the read-only image."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "disk"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
from omsx_session import OmsxRun, OURS_MACHINE  # noqa: E402

src = sys.argv[1]
d = tempfile.mkdtemp()
dsk = os.path.join(d, "wp.dsk")
shutil.copy2(src, dsk)
arm = "".join(f'after time {t} {{ emit "S t={t} pc=[format %04X [reg pc]] a=[format %02X [reg a]] '
              f'sp=[format %04X [reg sp]]" }}\n' for t in range(20, 61, 2))
raw = OmsxRun(machine=OURS_MACHINE, diska=dsk, symfile="").run_job_raw('emit "END"', settle=62, arm=arm)
for l in raw:
    if l.startswith("S ") or l.startswith("END"):
        print(l)
shutil.rmtree(d, ignore_errors=True)
