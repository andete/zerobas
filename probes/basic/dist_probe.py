#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dist_probe.py -- the openMSX package as a user gets it: every machine in it starts and calculates.

    python3 probes/basic/dist_probe.py          after `make dist`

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

VERSION = {"MSX1": "1.0", "MSX2": "2.0", "MSX2P": "3.0", "MSXTR": "4.0"}


def one(home, machine, ext=""):
    out = os.path.join(home, f"{machine}{ext}.txt")
    with open(out + ".tcl", "w") as f:      # an MSX1 with a drive asks for the date first
        f.write("set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off\n"
                'after time 12 {type "\\r"}\nafter time 17 {type "PRINT 6*7\\r"}\n'
                f"after time 20 {{set f [open {{{out}}} w]; puts $f [get_screen]; close $f; exit}}\n")
    cmd = [omsx_preflight.find_omsx(), "-machine", machine, "-script", out + ".tcl"]
    if ext:
        cmd += ["-ext", ext]
    if machine.endswith("_DISK"):
        cmd += ["-diska", os.path.join(home, "test720.dsk")]
    env = dict(os.environ, OPENMSX_HOME=home, OPENMSX_USER_DATA=os.path.join(home, "share"), HOME=home)
    r = subprocess.run(omsx_preflight.guarded(cmd), env=env, capture_output=True, text=True, timeout=200)
    rows = [x.strip() for x in open(out).read().split("\n") if x.strip()] if os.path.exists(out) else []
    disk = machine.endswith("_DISK") or ext == "zerobas-disk"
    ok = ("42" in rows and "C-BIOS BASIC version " + VERSION[machine.split("_")[1]] in rows and any("Disk BASIC" in x for x in rows) == disk)
    return ok, " | ".join(rows[:5]) or r.stderr[-300:]


def main():
    home = tempfile.mkdtemp(prefix="dist_")
    with zipfile.ZipFile(os.path.join(ROOT, "build", "zerobas-openmsx.zip")) as z:
        z.extractall(home)
    cases = [(os.path.basename(p)[:-4], "") for p in sorted(glob.glob(os.path.join(home, "share", "machines", "*.xml")))]
    machines = len(cases)
    cases += [("zerobas_MSX1_EU", "zerobas-disk"), ("zerobas_MSX2_EU", "zerobas-music")]
    with ThreadPoolExecutor(5) as ex:
        got = list(ex.map(lambda c: one(home, *c), cases))
    for (m, e), (ok, text) in zip(cases, got):
        print("ok  " if ok else "FAIL", m + (" + " + e if e else ""), "" if ok else text)
    bad = sum(not ok for ok, _ in got) + (machines != 32)
    print(f"dist: {machines} machines, {len(cases)} cases, {'PASS' if not bad else 'FAIL'}")
    return bool(bad)


if __name__ == "__main__":
    raise SystemExit(main())
