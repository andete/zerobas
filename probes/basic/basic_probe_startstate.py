#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Every test starts with the same clock-chip memory: what one launch leaves there, the next does not see.

CLEAN-ROOM: our own MSX2 machine and openMSX's clock-chip memory; no reference is started.

An MSX2 keeps its start-up screen mode, width and colours in the clock chip's memory, and openMSX saves that memory in a file. The first launch
types SET SCREEN in SCREEN 1 with width 20; in the second, a launch of its own, the memory has to hold what a first start puts there: SCREEN 0, width
37. The same pair in one home that is kept (ZEROBAS_STATE=keep) has to show SCREEN 1 and width 20, or this test could not see the difference.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import omsx_preflight                                    # noqa: E402

TCL = """set renderer none; set sound_driver null; set throttle off
after time 12 { type "@TYPED@"
  after time 10 { set f [open {@OUT@} w]; foreach i {29 30 31} { lappend n [expr {[debug read {Real time clock SRAM} $i] & 15}] }; puts $f "[lindex $n 0] [expr {[lindex $n 1] + 16 * [lindex $n 2]}]"; close $f; exit } }
"""


def start(td, name, typed, env):
    """The screen mode and the width, 8 seconds after `typed`."""
    out, tcl = os.path.join(td, name), os.path.join(td, name + ".tcl")
    with open(tcl, "w") as f:
        f.write(TCL.replace("@OUT@", out).replace("@TYPED@", typed))
    r = subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", "zerobas_MSX2_EU", "-script", tcl]), env=env,
                       capture_output=True, text=True, timeout=200)
    return open(out).read().strip() if os.path.exists(out) else "no reading: " + r.stderr[-200:]


def pair(td, name, env):
    start(td, name + "1", "SCREEN 1:WIDTH 20:SET SCREEN\\r", env)
    return start(td, name + "2", " ", env)


def main():
    with tempfile.TemporaryDirectory(prefix="startstate_") as td:
        home = os.path.join(td, "home")
        os.mkdir(home)
        share = os.path.abspath(os.environ.get("OPENMSX_USER_DATA") or os.path.expanduser("~/.openMSX/share"))
        keep = dict(os.environ, OPENMSX_HOME=home, OPENMSX_USER_DATA=share, ZEROBAS_STATE="keep")
        plain = {k: v for k, v in os.environ.items() if k != "ZEROBAS_STATE"}
        with ThreadPoolExecutor(2) as pool:
            fresh, kept = pool.submit(pair, td, "fresh", plain), pool.submit(pair, td, "kept", keep)
            fresh, kept = fresh.result(), kept.result()
    ok = fresh == "0 37" and kept == "1 20"
    print(f"mode and width stored at the second start: {fresh} (wanted 0 37); in a home that is kept: {kept} (wanted 1 20)")
    print("startstate:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
