#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2drives.py -- several disk interfaces in one machine: the drives in DRVTBL, HIMEM and the screen after the start.

    python3 probes/dos2/dos2drives.py [--record]     all combinations; --record writes evidence/dos2k_drives.out

The rows "real" have original ROMs only and tell what ours should do. CLEAN-ROOM: published cells ($FB21, $FC4A) and the screen.
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402,F401

DOS2 = ["-cart", os.path.join(ROOT, "build", "dos2.rom"), "-romtype", "MSXDOS2"]
OURS, OURS_2, SONY, REF2 = ["-ext", "zerobas-disk"], ["-ext", "zerobas-disk-2drives"], ["-ext", "Sony_HBD-F1"], ["-ext", "msxdos2"]
EXP = ["-ext", "slotexpander"]
ROWS = [("real: NMS 8255", "Philips_NMS_8255", []),
        ("real: NMS 8250 + HBD-F1", "Philips_NMS_8250", SONY),
        ("real: NMS 8255 + HBD-F1", "Philips_NMS_8255", SONY),
        ("real: NMS 8255 + DOS 2.20 + HBD-F1", "Philips_NMS_8255", REF2 + SONY),
        ("real: NMS 8250 + HBD-F1 + DOS 2.20", "Philips_NMS_8250", SONY + REF2),
        ("NMS 8250 + HBD-F1 + our DOS 2", "Philips_NMS_8250", SONY + DOS2),
        ("NMS 8255 + our DOS 2", "Philips_NMS_8255", DOS2),
        ("NMS 8255 + our DOS 2 + HBD-F1", "Philips_NMS_8255", DOS2 + SONY),
        ("NMS 8250 + our disk ROM", "Philips_NMS_8250", OURS),
        ("our MSX2 + our disk ROM twice", "zerobas_MSX2_EU", OURS + OURS),
        ("our MSX2 with two drives + our disk ROM", "zerobas_MSX2_EU_DISK", OURS),
        ("our MSX2 with two drives + our DOS 2 + HBD-F1", "zerobas_MSX2_EU_DISK", DOS2 + SONY),
        ("our MSX2 + our disk ROM with two drives + DOS 2.20", "zerobas_MSX2_EU", OURS_2 + REF2),
        ("our MSX2 + our disk ROM with two drives + our DOS 2", "zerobas_MSX2_EU", OURS_2 + DOS2),
        ("our MSX2 + slot expander: DOS 2.20 + our disk ROM with two drives + HBD-F1", "zerobas_MSX2_EU", EXP + REF2 + OURS_2 + SONY),
        ("our MSX2 + slot expander: our DOS 2 + our disk ROM with two drives + HBD-F1", "zerobas_MSX2_EU", EXP + DOS2 + OURS_2 + SONY)]
TCL = """set throttle off
after time 25 { set o [open {%s} w]; set d {}
 for {set i 0} {$i < 8} {incr i 2} { lappend d [format %%d:%%02X [debug read memory [expr {0xFB21 + $i}]] [debug read memory [expr {0xFB22 + $i}]]] }
 puts $o "DRVTBL $d HIMEM [format %%04X [expr {[debug read memory 0xFC4A] + 256 * [debug read memory 0xFC4B]}]]"
 if {[catch {get_screen} s]} { set s "no text screen" }; puts $o $s; close $o; exit }
"""


def run(row):
    name, machine, more = row
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "o")
        open(os.path.join(d, "t"), "w").write(TCL % out)
        subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, *more, "-script", os.path.join(d, "t")]), capture_output=True, timeout=60)
        s = open(out, encoding="latin1").read().split("\n") if os.path.exists(out) else ["did not run"]
    return [name, "  " + s[0]] + ["  | " + "".join(c if " " <= c < "\x7f" else "." for c in x).strip() for x in s[1:] if x.strip()][:6]


with concurrent.futures.ThreadPoolExecutor(3) as ex:
    text = "# command: python3 probes/dos2/dos2drives.py --record\n" + "\n".join("\n".join(r) for r in ex.map(run, ROWS)) + "\n"
print(text, end="")
if "--record" in sys.argv:
    open(os.path.join(ROOT, "evidence", "dos2k_drives.out"), "w").write(text)
