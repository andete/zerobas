# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# command: python3 -u evidence/filesdev_probe.py > evidence/AE_filesdev.out
"""FILES of a device name, and FILES's attribute rules: what the references' FILES lists.

The CF-3300's FILES searches with the kernel's SFIRST / SNEXT (evidence/AE_basdup.out), and its SFIRST answers a
device name (CON, NUL, ...) with a made-up entry. Does FILES "CON" then list CON? And which entries does a bare
FILES skip (the volume label, hidden and system files)? Typed in direct mode; the screen only. The disk is
disk/test720.dsk with a volume label, a hidden and a system file added on the host.
"""
import os, sys, shutil
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "evidence"))
import omsx_repl                                    # noqa: E402
import probe_tmp                                    # noqa: E402
import loadrun_probe as LR                          # noqa: E402

LINES = ['FILES "CON":PRINT "[A]"',
         'FILES "NUL.TXT":PRINT "[B]"',
         'FILES "PRN":PRINT "[C]"',
         'FILES "C?N":PRINT "[D]"',
         'FILES:PRINT "[E]"',
         'FILES "*.*":PRINT "[F]"']


def disk(path):
    LR.write_files(path, {"PLAIN   TXT": b"p\r\n", "HID     TXT": b"h\r\n", "SYS     TXT": b"s\r\n"})
    d = bytearray(open(path, "rb").read())
    for o in range(7 * 512, 14 * 512, 32):
        nm = bytes(d[o:o + 11])
        if nm == b"HID     TXT":
            d[o + 11] = 0x22                         # hidden + archive
        elif nm == b"SYS     TXT":
            d[o + 11] = 0x24                         # system + archive
        elif d[o] == 0:
            d[o:o + 32] = b"MYLABEL    " + bytes([0x08]) + bytes(20)   # a volume label
            break
    open(path, "wb").write(d)


for side, m in (("CF-3300", "National_CF-3300"), ("VG-8020+NMS1200", "Philips_VG_8020_NMS1200"),
                ("zerobas", os.environ.get("ZEROBAS_BASIC_MACHINE", "C-BIOS_MSX1_EU_REPACK_DISK"))):
    print(f"== {side}", flush=True)
    for i, ln in enumerate(LINES):
        dsk = probe_tmp.tmp(f"filesdev_{m}_{i}.dsk")
        disk(dsk)
        scr = omsx_repl.run_cases(m, [("direct", [ln])], batch=False, diska=dsk, boot=14.0,
                                  reset=("", "SCREEN 0:WIDTH 40"), step=8.0, run_gap=30.0)[0] or ""
        flat = "".join(scr) if isinstance(scr, list) else scr.replace("\n", "")
        rows = [flat[j:j + 40].rstrip() for j in range(0, len(flat), 40)]   # SCREEN 0, WIDTH 40
        k = max((j for j, r in enumerate(rows) if r.startswith("FILES")), default=0)
        k += (len(ln) + 39) // 40                                          # past the typed line
        shown = [r for r in rows[k:k + 8] if r.strip() and not r.startswith("color")]
        print(f"  {i + 1} {ln}")
        for r in shown:
            print(f"      | {r}")
