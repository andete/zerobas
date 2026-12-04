#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC 2026-12-04: does a direct-mode error hang the VG-8020 + this disk ROM after the hand-over (step 1b)?
Rows: a BASIC error (5), a disk error (62), each followed by PRINT 3. Screens only."""
import os, shutil, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl, probe_tmp
for m in sys.argv[1:] or ["ZB_FOREIGN_VG_8020"]:
    for lines in (["ERROR 5", "PRINT 3"], ["ERROR 62", "PRINT 3"], ["10 ERROR 62", "RUN", "PRINT 3"]):
        dsk = probe_tmp.tmp("xfberr2.dsk")
        shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
        r = omsx_repl.run_cases(m, [("direct", lines)], batch=False, reset=("", "CLS"), boot=14.0, step=1.5,
                                run_gap=20.0, diska=dsk)[0] or ""
        rows = [r[i:i + 40].rstrip() for i in range(0, len(r), 40)] if "\n" not in r else r.splitlines()
        print(f"== {m} {lines}")
        print("\n".join("  " + x for x in rows if x.strip()))
