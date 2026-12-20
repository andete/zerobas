# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which cells of the system area ($F380-$FFFF) does zerobas's disk ROM write under MS-BASIC that the reference
disk ROM (Sony HBD-F1) leaves alone?

A cell MS-BASIC or the BIOS owns, written by our disk ROM as its own scratch, breaks the host: $FCAC is KANAST
under Microsoft's BIOS, and after FILES a Japanese MSX2 typed kana. One run per (machine, disk interface) of
tools/ram_atlas.py's watchpoint over $F380-$FFFF, on an empty 720 KB disk: Enter at the date prompt, then the
Disk BASIC statements below, then PRINT 123 and the screen. Clean room as the atlas: per write only the address,
the moment and the writing code's page@slot; no value, no program counter. A write is the disk interface's when
its code runs in page 1 or 2 of a slot other than 0 (the main ROM's) after boot.

    python3 -u evidence/sysvarwrites_probe.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ram_atlas  # noqa: E402

STEPS = [
    (12, r"\r"),
    (16, r'OPEN"A.TXT"FOR OUTPUT AS 1:PRINT#1,"HI":CLOSE\r'),
    (20, r'OPEN"A.TXT"FOR INPUT AS 1:INPUT#1,A$:PRINT A$;EOF(1);LOF(1);LOC(1):CLOSE\r'),
    (24, r'10 PRINT 1\rSAVE"P.BAS"\r'),
    (28, r'LOAD"P.BAS"\rSAVE"Q.BAS",A\r'),
    (32, r'BSAVE"B.BIN",&HC000,&HC0FF\rBLOAD"B.BIN"\r'),
    (36, r'FILES\rFILES"*.BAS"\r'),
    (40, r'NAME"Q.BAS"AS"R.BAS"\rKILL"R.BAS"\rPRINT DSKF(0)\r'),
    (44, r'OPEN"R.DAT"AS 1 LEN=32:FIELD 1,8 AS F$:LSET F$=MKI$(5):PUT 1,3:GET 1,1:CLOSE\r'),
    (48, r'COPY"A.TXT"TO"C.TXT"\rA$=DSKI$(0,1)\r'),
    (52, r'MERGE"P.BAS"\rRUN"P.BAS"\r'),
    (56, r'MAXFILES=2\rOPEN"NONE.TXT"FOR INPUT AS 1\r'),
    (60, r'PRINT 123\r'),
]
# ram_atlas types each step inside a Tcl "..." string: a bare " would end it, and the step is never typed.
TCLSTEPS = [(t, k.replace('"', '\\"')) for t, k in STEPS]
ram_atlas.SCENARIOS["diskbasic"] = (os.path.join(ROOT, "disk", "empty720.dsk"), 64, TCLSTEPS, 12)
MACHINES = [("Philips_VG_8020", "VG-8020"), ("Canon_V-25", "V-25")]
LO = 0xF380


def disk_writes(run):
    out = {}
    for a, entries in run.items():
        if a < LO:
            continue
        for e in entries:
            moment, w = e.split(":", 1)
            page, slot = w.split("@")
            if moment != "boot" and page in ("1", "2") and not slot.startswith("0"):
                out.setdefault(a, set()).add(f"{moment}:{w}")
    return out


print("steps: " + " | ".join(f"{t}s {k}" for t, k in STEPS))
for machine, name in MACHINES:
    ours = disk_writes(ram_atlas.run_one("ZD", machine, "zerobas-disk", "diskbasic"))
    ref = disk_writes(ram_atlas.run_one("HBD", machine, "Sony_HBD-F1", "diskbasic"))
    only = sorted(set(ours) - set(ref))
    print(f"\n== {name}: system-area cells the disk interface writes: ours {len(ours)}, HBD-F1 {len(ref)}")
    print(f"   ours only ({len(only)}):")
    for a in only:
        print(f"     ${a:04X}  {' '.join(sorted(ours[a]))}")
    refonly = sorted(set(ref) - set(ours))
    print(f"   the HBD-F1 only ({len(refonly)}): " + " ".join(f"${a:04X}" for a in refonly))
