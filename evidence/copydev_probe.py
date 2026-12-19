#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/copydev_probe.py > evidence/AE_copydev.out
"""COPY with a device name, the CF-3300 against ours: `COPY "SMALL.TXT" TO "CON"` and `COPY "NUL" TO "X.TXT"` in a
program with ON ERROR (the screen shows each statement's ERR, or 0), then the disk image read as files: whether X.TXT
and a file named CON exist, and their bytes. Clean-room: keys in, the screen and the disk image out.
"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "evidence")]
os.environ["ZEROBAS_REFCACHE"] = "0"
import omsx_repl                                    # noqa: E402
import probe_tmp                                    # noqa: E402
import loadrun_probe as LR                          # noqa: E402

LINES = ['10 ON ERROR GOTO 90', '20 COPY"SMALL.TXT"TO"CON"', '30 PRINT"[A0]":GOTO 50',
         '50 ON ERROR GOTO 95:COPY"NUL"TO"X.TXT":PRINT"[B0]":END', '90 PRINT"[A";ERR;"]":RESUME 50',
         '95 PRINT"[B";ERR;"]":END', 'RUN']

for tag, m in (("CF-3300", "National_CF-3300"),
               ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"))):
    dsk = probe_tmp.tmp(f"copydev_{m}.dsk")
    LR.write_files(dsk, {"SMALL   TXT": b"HELLO\r\n"})
    scr = omsx_repl.run_cases(m, [("direct", LINES)], batch=False, diska=dsk, boot=14.0, step=4.0,
                              reset=("", "SCREEN 0:WIDTH 40"))[0] or ""
    rows = [r.strip() for r in str(scr).split("\n") if r.strip()]
    run = " | ".join(rows)
    print(f"== {tag}: " + run[run.find("RUN"):][:200])
    img = open(dsk, "rb").read()
    g = LR.geom(img)
    print(f"   X.TXT: {LR.read_file(img, g, 'X       TXT')}   a file named CON: {LR.read_file(img, g, 'CON        ')}")
