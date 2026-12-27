#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""diskwait_probe.py -- what happens between the sectors of a SAVE, and to keys typed while the disk works.

    python3 evidence/diskwait_probe.py MACHINE...            for diskwait_probe.out

A program of six long lines is saved. Each command written to the disk controller is logged: the time since the one before, the
command, the sector, and the time since the last data byte. `again` marks a command for the sector just done: it was lost. Then how
long an interrupt takes, from $0038 to the next look at the controller's status, and how many of 22 typed characters arrive in three
runs of a long PRINT# + CLOSE. CLEAN-ROOM: the controller's registers, the time at the published address $0038, and the screen.
"""
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "probes", d) for d in ("lib", "disk")]
import probe_tmp  # noqa: E402,F401
import omsx_preflight as op  # noqa: E402
import omsx_repl  # noqa: E402
import disk_probe_fdcdi as keys  # noqa: E402
DISK = os.path.join(HERE, "..", "disk", "test720.dsk")
TCL = r"""
set ::tr 0; set ::se 0; set ::last 0; set ::ti 0; set ::T {}
proc arm {} { set B @B@
 debug set_watchpoint write_mem ${B}A {} { set ::se $::wp_last_value }
 debug set_watchpoint write_mem ${B}8 {} { puts $::f "[format {%.4f %02X s%d} [machine_info time] $::wp_last_value $::se] [format %.4f $::last]" }
 debug set_bp 0x0038 {} { set ::ti [machine_info time] }
 debug set_watchpoint read_mem ${B}8 {$::ti > 0} { set d [expr {[machine_info time]-$::ti}]; set ::ti 0; if {$d < 0.003} { lappend ::T [format %.1f [expr {$d*1000}]] } }
 debug set_watchpoint read_mem ${B}B {} { set ::last [machine_info time] }
 debug set_watchpoint write_mem ${B}B {} { set ::last [machine_info time] } }
"""


def run(m):
    d = tempfile.mkdtemp(prefix="dwait_")
    o, img = d + "/o", omsx_repl.private_image(DISK, "dwait_" + m)
    t = 8.0 if m.startswith("zerobas") else 21.0
    s = ["set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off", f"set f [open {{{o}}} w]; fconfigure $f -buffering line",
         omsx_repl.key_proc(), TCL.replace("@B@", "0x7FB" if m.startswith("zerobas") or "National" in m else "0x7FF"), 'after time %g {__key "\\r"}' % (t - 3)]
    lines = [f"{n} REM " + "ABCDEFGHIJ" * 18 for n in range(10, 70, 10)] + ['SAVE"T1.BAS"']
    for x in lines:
        if x.startswith("SAVE"):
            t += 3
            s.append(f"after time {t - 1:g} arm")
        x += "\r"
        for a in range(0, len(x), 30):
            s.append("after time %g {__key [subst -nocommands -novariables {%s}]}" % (t, x[a:a + 30].replace("\r", "\\r")))
            t += .45
    s.append("after time %g {puts $f [concat TT $::T]; close $f; exit}" % (t + 8))
    open(d + "/t.tcl", "w").write("\n".join(s))
    subprocess.run(op.guarded([op.find_omsx(), "-machine", m, "-diska", img, "-script", d + "/t.tcl"]), capture_output=True, timeout=100)
    out, before, sector, cells = open(o).read().split("\n"), None, None, []
    for w in (x.split() for x in out if re.match(r"\d", x)):
        a = float(w[0])
        gap = (a - float(w[3])) * 1000
        cells.append(f"+{(a - before) * 1000 if before else 0:.0f} {w[1]} {w[2]} {gap if gap < 999 else 0:.1f}" + (" again" if w[2] == sector and w[1][0] in "8A" and gap < 0.2 else ""))
        before, sector = a, w[2]
    ti = sorted(float(x) for x in next(x for x in out if x.startswith("TT")).split()[1:])
    return cells, f"{ti[0]} to {ti[-1]} ms, half of them under {ti[len(ti) // 2]}" if ti else "none seen"


def typed(j):
    m, delay = j
    v = keys.run(delay, m, 12 if m.startswith("zerobas") else 17)
    return "none" if v is None else len(keys.PLAIN) if v == "WHOLE" else keys.kept(v[5:])


if __name__ == "__main__":
    ms = sys.argv[1:]
    with ThreadPoolExecutor(4) as ex:
        a, b = ex.map(run, ms), ex.map(typed, [(m, d) for m in ms for d in keys.DELAYS])
        print("# command: python3 evidence/diskwait_probe.py " + " ".join(ms))
        b = list(b)
        for i, (m, (cells, ti)) in enumerate(zip(ms, a)):
            print(f"== {m}\n  SAVE: ms since the command before, command, sector, ms since the last data byte")
            for k in range(0, len(cells), 6):
                print("    " + " | ".join(cells[k:k + 6]))
            print(f"  an interrupt takes {ti}\n  of {len(keys.PLAIN)} typed characters arrive: " + ", ".join(map(str, b[i * 3:i * 3 + 3])))
