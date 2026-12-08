#!/usr/bin/env python3
"""A>BASIC on the VG-8020: the reference disk ROM (NMS 1200) against ours. The screen after BASIC, then work-area
cells only: H.DSKF / H.KILL / H.PHYD's first byte (C9 = an empty hook), HIMEM. Clean-room: RAM cells and screens."""
import os, shutil, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl, probe_tmp  # noqa: E402
DOS = os.path.expanduser("~/Documents/msx/msx/disks/test.dsk")
LINES = ["", "", "BASIC", "SCREEN 0:WIDTH 40",
         'PRINT "[";PEEK(&HFE12);PEEK(&HFDFE);PEEK(&HFFA7);PEEK(&HFC4A)+256*PEEK(&HFC4B);"]"']
for m in ("REF_VG_8020_NMS_1200", "ZB_FOREIGN_VG_8020"):
    dsk = probe_tmp.tmp(f"fbbasent_{m}.dsk")
    shutil.copyfile(DOS, dsk)
    scr = omsx_repl.run_cases(m, [("direct", LINES)], batch=False, diska=dsk, boot=14.0,
                              reset=("",), step=5.0, run_gap=20.0)[0] or ""
    rows = [scr[i:i + 40].rstrip() for i in range(0, len(scr), 40)] if "\n" not in scr else scr.splitlines()
    print(f"== {m}")
    for r in rows:
        if r.strip():
            print("  " + r)
