# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/opendev_probe.py > evidence/AE_opendev.out
"""OPEN of a device name in Disk BASIC: does the reference treat CON / NUL as devices (as its FMAKE / FOPEN do)?

Typed in direct mode on each machine; the screen after each line is printed, then the disk image's root is
read on the host: a file named CON / NUL there means the name was made a file. Black box: the screen and
the disk image only.
"""
import os, sys, shutil
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_repl                                    # noqa: E402
import probe_tmp                                    # noqa: E402

LINES = ['OPEN "CON" FOR OUTPUT AS 1:PRINT #1,"HELLO":CLOSE 1:PRINT "[A]"',
         'OPEN "NUL" FOR OUTPUT AS 1:PRINT #1,"X":CLOSE 1:PRINT "[B]"',
         'OPEN "NUL" FOR INPUT AS 1:PRINT "EOF";EOF(1):CLOSE 1:PRINT "[C]"',
         'OPEN "NUL" AS 1 LEN=16:PUT 1,1:CLOSE 1:PRINT "[D]"',
         'OPEN "CON.TXT" FOR OUTPUT AS 1:PRINT #1,"Y":CLOSE 1:PRINT "[E]"']
for side, m in (("CF-3300", "National_CF-3300"), ("VG-8020+NMS1200", "Philips_VG_8020_NMS1200"),
                ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"))):
    print(f"== {side}", flush=True)
    for i, ln in enumerate(LINES):
        dsk = probe_tmp.tmp(f"opendev_{m}_{i}.dsk")
        shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
        scr = omsx_repl.run_cases(m, [("direct", [ln])], batch=False, diska=dsk, boot=14.0,
                                  reset=("", "SCREEN 0:WIDTH 40"), step=8.0, run_gap=30.0)[0] or ""
        flat = "".join(scr) if isinstance(scr, list) else scr.replace("\n", "")
        rows = [flat[j:j + 40].rstrip() for j in range(0, len(flat), 40)]   # SCREEN 0, WIDTH 40
        k = max((j for j, r in enumerate(rows) if r.startswith("OPEN")), default=0)
        k += (len(ln) + 39) // 40                                          # past the typed line
        shown = [r for r in rows[k:k + 6] if r.strip() and not r.startswith("color")]
        root = open(dsk, "rb").read()[7 * 512:14 * 512]
        names = [root[o:o + 11].decode("latin-1").rstrip() for o in range(0, len(root), 32)
                 if root[o] not in (0, 0xE5) and root[o:o + 3] in (b"CON", b"NUL")]
        print(f"  {i + 1} {ln}")
        for r in shown:
            print(f"      | {r}")
        print(f"      disk: {names or 'no CON / NUL entry'}", flush=True)
