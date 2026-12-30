#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""copyscreen_probe.py -- what COPY SCREEN [mode][,mask] writes to the VDP, and for how many frames the digitise bit is on.

    python3 evidence/copyscreen_probe.py [MACHINE...]      fails when a machine does otherwise; without names the four originals and ours

The mask (255) goes to register 7; register 0 gets bit 6 when the blanking ends, in mode 1 only at a field with bit 1 of status register 2 set;
one frame later (mode 1: two) both registers get their values back.

CLEAN-ROOM: writes to the VDP's port $99 between two marks of our own on port $2E, the VDP's status register and its frame count.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "lib"))
import msxrun  # noqa: E402

REFS = ["Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
FORMS = [("", 255, 1), ("0", 255, 1), ("1", 255, 2), (",3", 3, 1), ("1,0", 0, 2), ("0,254", 254, 1), ("1", 255, 2)]
SCREENS = {0: 0x00, 2: 0x02, 5: 0x06, 7: 0x0A, 8: 0x0E}
TCL = r"""
set ::cs_log {}; set ::cs_on 0; set ::cs_v -1
proc cs_mark {} { set ::cs_on $::wp_last_value; set ::cs_v -1; if {$::cs_on} { lappend ::cs_log "|" } }
proc cs_out {} {
  set x $::wp_last_value
  if {$::cs_v < 0} { set ::cs_v $x; return }
  if {$::cs_on && ($x & 0x80) && (($x & 0x3F) != 15)} {
    lappend ::cs_log "[expr {$x & 0x3F}]=$::cs_v=[machine_info VDP_frame_count]=[expr {([debug read {VDP status regs} 2] >> 1) & 1}]" }
  set ::cs_v -1
}
debug set_watchpoint write_io 0x2E {} { cs_mark }
debug set_watchpoint write_io 0x99 {} { cs_out }
debug set_watchpoint read_io 0x99 {} { set ::cs_v -1 }
"""


def program():
    out, line = ["10 DEFINT A-Z", "20 READ S:IF S<0 THEN 800 ELSE SCREEN S"], 100
    for i, (form, _, _) in enumerate(FORMS):
        out += [f"{line} FOR I=0TO{23 * i + 20}:NEXT:OUT&H2E,1", f"{line + 1} COPY SCREEN {form}", f"{line + 2} OUT&H2E,0"]
        line += 10
    return out + ["790 GOTO 20", '800 SCREEN 0:LPRINT"END"', "900 DATA " + ",".join(map(str, SCREENS)) + ",-1"]


def faults(machine):
    r = msxrun.session(machine, program() + ["RUN", "!mr_note [join $::cs_log { }]"], disks={"a": msxrun.disk({})}, before=TCL, silent=25, limit=100)
    text = r.notes if isinstance(r.notes, str) else " ".join(r.notes)
    got, bad = [x.split() for x in text.split("|")[1:]], []
    cases = [(s, f) for s in SCREENS for f in FORMS]
    if len(got) != len(cases):
        return [f"{len(got)} of {len(cases)} statements seen"]
    for (screen, (form, mask, frames)), row in zip(cases, got):
        w = [tuple(map(int, x.split("="))) for x in row]
        ok = (len(w) == 4 and w[0][:2] == (7, mask) and w[1][:2] == (0, SCREENS[screen] | 0x40) and w[2][:2] == (0, SCREENS[screen])
              and w[3][0] == 7 and w[2][2] - w[1][2] == frames and (frames == 1 or w[1][3] == 1))
        if not ok:
            bad.append(f"SCREEN {screen}: COPY SCREEN {form}: {w}")
    return bad


def main(names):
    names = names or REFS + OURS
    with ThreadPoolExecutor(4) as pool:
        result = list(pool.map(faults, names))
    for name, bad in zip(names, result):
        print(f"{name}: {len(SCREENS) * len(FORMS) - len(bad)} of {len(SCREENS) * len(FORMS)} as expected")
        for b in bad:
            print("   ", b)
    return 1 if any(result) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
