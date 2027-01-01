#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dist_probe.py -- the openMSX package as a user gets it: every machine in it starts and calculates.

    python3 probes/basic/dist_probe.py          after `make dist`
    python3 probes/basic/dist_probe.py ZIP      C-BIOS's own package, from `make dist` in the tree tools/cbios_handover.py makes

build/zerobas-openmsx.zip is unpacked into an empty openMSX folder, so nothing of this checkout is in reach. Each machine is started, with the
package's own disk image when it has a drive, and has to answer PRINT 6*7. The extensions are tried in a machine too.
CLEAN-ROOM: only our own ROMs run.
"""
import glob
import os
import re
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402,F401

VERSION = {"MSX1": "1.0", "MSX2": "2.0", "MSX2P": "3.0", "MSX2+": "3.0", "MSXTR": "4.0", "MSXturboR": "4.0"}


def one(home, machine, ext=""):
    drive = machine.endswith("_DISK") or "turboR" in machine       # C-BIOS's turbo R always has one
    image = os.path.join(ROOT if "C-BIOS" in machine else home, "disk" if "C-BIOS" in machine else "", "test720.dsk")
    arabic, plus = "_AR" in machine, re.match(r"(C-BIOS_MSX2\+|zerobas_MSX2P)", machine)
    lines = ["PRINT 6*7"] + ["CALL LATIN"] * arabic + ["PRINT 70+(PEEK(&HFB20)AND 1)"] * bool(plus)
    empty = "turboR" in machine            # with an MSX-DOS 1 disk in the drive a turbo R starts as if it had MSX-DOS 1 only
    got = msxrun.session([machine, ext] if ext else [machine], lines, disks={"a": image} if drive and not empty else {}, limit=60, timeout=200)
    rows = [x.strip() for s in got.screens for x in s if x.strip()]
    disk = drive or ext in ("zerobas-disk", "C-BIOS_Disk", "C-BIOS_Disk_2drives")
    dos2 = "turboR" in machine or ext == "C-BIOS_MSX-DOS2"         # MSX-DOS 2 is there when its Disk BASIC gives the title
    ok = ("42" in rows and "C-BIOS BASIC version " + VERSION[machine.split("_")[1]] in rows and any("Disk BASIC" in x for x in rows) == disk
          and (not dos2 or "Disk BASIC version 2.01" in rows)
          and "Syntax error" not in rows                            # CALL LATIN: the Arabic ROM is there
          and (not plus or "71" in rows))                           # the kanji dictionary gives the extended BIOS
    return ok, " | ".join(rows[:5]) or got.messages[-300:]


def cbios_folders(home):
    """C-BIOS's package has the files in folders of its own: put them where its README says"""
    for kind, where in (("configs/openMSX/*.xml", "machines"), ("configs/openMSX/extensions/*.xml", "extensions"), ("roms/*.rom", "systemroms")):
        os.makedirs(os.path.join(home, "share", where), exist_ok=True)
        for p in glob.glob(os.path.join(home, "cbios-*", kind)):
            os.rename(p, os.path.join(home, "share", where, os.path.basename(p)))


def main():
    home = tempfile.mkdtemp(prefix="dist_")
    cbios = len(sys.argv) > 1
    with zipfile.ZipFile(sys.argv[1] if cbios else os.path.join(ROOT, "build", "zerobas-openmsx.zip")) as z:
        z.extractall(home)
    if cbios:
        cbios_folders(home)
    os.environ.update(HOME=home, OPENMSX_HOME=home, OPENMSX_USER_DATA=os.path.join(home, "share"))        # the guard looks there too
    cases = [(os.path.basename(p)[:-4], "") for p in sorted(glob.glob(os.path.join(home, "share", "machines", "*.xml")))]
    machines = len(cases)
    cases += ([("C-BIOS_MSX1_EU", "C-BIOS_Disk"), ("C-BIOS_MSX1_EU", "C-BIOS_Disk_2drives"), ("C-BIOS_MSX2_EU", "C-BIOS_MSX-MUSIC"),
               ("C-BIOS_MSX2_EU_DISK", "C-BIOS_MSX-DOS2")] if cbios else [("zerobas_MSX1_EU", "zerobas-disk"), ("zerobas_MSX2_EU", "zerobas-music")])
    with ThreadPoolExecutor(5) as ex:
        got = list(ex.map(lambda c: one(home, *c), cases))
    for (m, e), (ok, text) in zip(cases, got):
        print("ok  " if ok else "FAIL", m + (" + " + e if e else ""), "" if ok else text)
    bad = sum(not ok for ok, _ in got) + (machines != (32 if cbios else 36))
    print(f"dist: {machines} machines, {len(cases)} cases, {'PASS' if not bad else 'FAIL'}")
    return bool(bad)


if __name__ == "__main__":
    raise SystemExit(main())
