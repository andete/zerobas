#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What a turbo R writes to its PCM's two ports, $A4 and $A5, while it starts.

CLEAN-ROOM: only the port writes and their times are read.

    python3 evidence/pcmboot_probe.py [MACHINE ...]      (default: the two references and ours)
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402,F401
import tempfile  # noqa: E402

SCRIPT = """set save_settings_on_exit false
set renderer none
set sound_driver null
set throttle off
set f [open {%s} w]
foreach p {0xA4 0xA5} { debug set_watchpoint write_io $p {} { puts $::f [format {$%%02X=$%%02X} [expr {$::wp_last_address & 255}] $::wp_last_value] } }
after time 25 { close $::f; exit }
"""


def one(m):
    d = tempfile.mkdtemp()
    with open(d + "/s.tcl", "w") as f:
        f.write(SCRIPT % (d + "/log"))
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", m, "-script", d + "/s.tcl"]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    return m, open(d + "/log").read().split()


ms = sys.argv[1:] or ["Panasonic_FS-A1GT", "Panasonic_FS-A1ST", "zerobas_CBIOS_MSXTR_JP_DISK"]
print("# command: python3 evidence/pcmboot_probe.py " + " ".join(ms))
with ThreadPoolExecutor(3) as ex:
    for m, w in ex.map(one, ms):
        print(m, "in 25 s:", " ".join(w) or "no write")
