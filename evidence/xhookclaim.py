#!/usr/bin/env python3
"""Which MS-BASIC channel hooks does a disk ROM claim? After boot, the first byte of each hook cell: $F7 (RST 30,
claimed) or $C9 (RET, empty). The VG-8020 + NMS 1200 against the VG-8020 + ours. Clean-room: RAM cells only."""
import os, shutil, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl, probe_tmp  # noqa: E402
NAMES = ["GETP", "SETF", "NOFO", "NULO", "NTFL", "MERG", "SAVE", "BINS", "BINL", "FILE", "DGET", "FILO", "INDS",
         "RSLF", "SAVD", "LOC", "LOF", "EOF", "FPOS", "BAKU", "PARD", "NODE", "POSD", "DEVN", "GEND"]
line = 'FOR I=0 TO 24:PRINT HEX$(PEEK(&HFE4E+5*I));" ";:NEXT'
for m in ("REF_VG_8020_NMS_1200", "ZB_FOREIGN_VG_8020"):
    dsk = probe_tmp.tmp(f"hookclaim_{m}.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    scr = omsx_repl.run_cases(m, [("direct", [line])], batch=False, diska=dsk, boot=14.0,
                              reset=("", "SCREEN 0:WIDTH 40", "CLS"), step=2.0, run_gap=20.0)[0] or ""
    toks = [t for t in scr.replace("\n", " ").split() if len(t) <= 2 and all(c in "0123456789ABCDEF" for c in t)]
    vals = toks[-25:]
    print(f"== {m}")
    print("  claimed: " + " ".join(n for n, v in zip(NAMES, vals) if v == "F7"))
    print("  empty:   " + " ".join(n for n, v in zip(NAMES, vals) if v == "C9"))
    print("  other:   " + " ".join(f"{n}={v}" for n, v in zip(NAMES, vals) if v not in ("F7", "C9")))
