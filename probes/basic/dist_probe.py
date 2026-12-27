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
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402

VERSION = {"MSX1": "1.0", "MSX2": "2.0", "MSX2P": "3.0", "MSX2+": "3.0", "MSXTR": "4.0", "MSXturboR": "4.0"}


def one(home, machine, ext=""):
    out = os.path.join(home, f"{machine}{ext}.txt")
    with open(out + ".tcl", "w") as f:      # an MSX1 with a drive asks for the date first
        f.write("set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off\n"
                'after time 12 {type "\\r"}\nafter time 17 {type "PRINT 6*7\\r"}\n'
                f"after time 20 {{set f [open {{{out}}} w]; puts $f [get_screen]; close $f; exit}}\n")
    cmd = [omsx_preflight.find_omsx(), "-machine", machine, "-script", out + ".tcl"]
    if ext:
        cmd += ["-ext", ext]
    drive = machine.endswith("_DISK") or "turboR" in machine       # C-BIOS's turbo R always has one
    if drive:
        cmd += ["-diska", os.path.join(ROOT, "disk", "test720.dsk") if "C-BIOS" in machine else os.path.join(home, "test720.dsk")]
    r = subprocess.run(omsx_preflight.guarded(cmd), env=dict(os.environ, HOME=home), capture_output=True, text=True, timeout=200)
    rows = [x.strip() for x in open(out).read().split("\n") if x.strip()] if os.path.exists(out) else []
    disk = drive or ext in ("zerobas-disk", "C-BIOS_Disk", "C-BIOS_Disk_2drives")
    ok = ("42" in rows and "C-BIOS BASIC version " + VERSION[machine.split("_")[1]] in rows and any("Disk BASIC" in x for x in rows) == disk)
    return ok, " | ".join(rows[:5]) or r.stderr[-300:]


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
    os.environ.update(OPENMSX_HOME=home, OPENMSX_USER_DATA=os.path.join(home, "share"))        # the guard looks there too
    cases = [(os.path.basename(p)[:-4], "") for p in sorted(glob.glob(os.path.join(home, "share", "machines", "*.xml")))]
    machines = len(cases)
    cases += ([("C-BIOS_MSX1_EU", "C-BIOS_Disk"), ("C-BIOS_MSX1_EU", "C-BIOS_Disk_2drives"), ("C-BIOS_MSX2_EU", "C-BIOS_MSX-MUSIC"),
               ("C-BIOS_MSX2_EU_DISK", "C-BIOS_MSX-DOS2")] if cbios else [("zerobas_MSX1_EU", "zerobas-disk"), ("zerobas_MSX2_EU", "zerobas-music")])
    with ThreadPoolExecutor(5) as ex:
        got = list(ex.map(lambda c: one(home, *c), cases))
    for (m, e), (ok, text) in zip(cases, got):
        print("ok  " if ok else "FAIL", m + (" + " + e if e else ""), "" if ok else text)
    bad = sum(not ok for ok, _ in got) + (machines != (28 if cbios else 32))
    print(f"dist: {machines} machines, {len(cases)} cases, {'PASS' if not bad else 'FAIL'}")
    return bool(bad)


if __name__ == "__main__":
    raise SystemExit(main())
