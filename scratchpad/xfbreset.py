#!/usr/bin/env python3
"""Does the VG-8020's reset (USR(0) -> $0000) keep the disk work-area cell $F33D (BASENT_REQ)? The VG-8020 + our
disk ROM, a data disk. A cheap A>BASIC restart on a foreign host would rely on it. Clean-room: RAM cells, screen."""
import os, shutil, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl, probe_tmp  # noqa: E402
dsk = probe_tmp.tmp("fbreset.dsk")
shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
LINES = ['POKE &HF33D,88:POKE &HF33E,89:POKE &HF33F,90:DEFUSR=0:X=USR(0)', "", "",
         'PRINT "[";PEEK(&HF33D);PEEK(&HF33E);PEEK(&HF33F);PEEK(&HFE12);"]"']
scr = omsx_repl.run_cases("ZB_FOREIGN_VG_8020", [("direct", LINES)], batch=False, diska=dsk, boot=14.0,
                          reset=("", "CLS"), step=8.0, run_gap=20.0)[0] or ""
for i in range(0, len(scr), 40):
    if scr[i:i + 40].strip():
        print("  " + scr[i:i + 40].rstrip())
