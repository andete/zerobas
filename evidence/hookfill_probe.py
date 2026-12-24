#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: black box. It watches data writes to $FFCA-$FFFE (the cells after the hooks) during start-up.
# No ROM byte, program counter or hook target is read.
"""What each machine writes above its hooks at start-up: address, and the values in order.

    python3 evidence/hookfill_probe.py [MACHINE ...]
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
import omsx_preflight  # noqa: E402

MACHINES = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Panasonic_FS-A1WX", "Sony_HB-F1XD",
            "zerobas_MSX1_EU", "zerobas_CBIOS_MSX1_EU", "zerobas_CBIOS_MSX2_EU"]
TCL = """set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off
array set ::seen {}
debug set_watchpoint write_mem {0xFFCA 0xFFFE} {} {lappend ::seen([format %04X $::wp_last_address]) [format %02X $::wp_last_value]}
after time 8 {set f [open {OUT} w]; foreach k [lsort [array names ::seen]] {puts $f "$k [join [lrange $::seen($k) 0 5] ,]"}; close $f; exit}
"""


def run(machine):
    with tempfile.TemporaryDirectory(prefix="hookfill_") as td:
        out, script = os.path.join(td, "o.txt"), os.path.join(td, "s.tcl")
        open(script, "w").write(TCL.replace("OUT", out))
        subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-script", script]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        rows = [r.split() for r in open(out)]
    runs = []
    for cell, vals in rows:
        if runs and runs[-1][2] == vals and int(cell, 16) == int(runs[-1][1], 16) + 1:
            runs[-1][1] = cell
        else:
            runs.append([cell, cell, vals])
    return machine, runs


if __name__ == "__main__":
    print("# command: python3 evidence/hookfill_probe.py")
    with ThreadPoolExecutor(4) as ex:
        for machine, runs in ex.map(run, sys.argv[1:] or MACHINES):
            print(f"== {machine}" + ("" if runs else "\n   nothing written"))
            for a, b, v in runs:
                print(f"   {a}-{b} {v}")
