# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long collecting the free string space takes, by the number of strings, empty strings and other variables.

    python3 evidence/gcwalk_probe.py [MACHINE...]

CLEAN-ROOM: lines are typed; the emulated time from H.CRUN (the line is crunched) to H.MAIN (the next line is read). No ROM byte is read.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402

LINES = ["CLEAR3000:DEFINTI:DIMA$(400)"]
FILL = "FORI=%dTO%d:A$(I)=\"A\"+\"B\":NEXT"
FRE = "X=FRE(\"\")"
CASES = [FRE, FILL % (0, 49), FRE, FILL % (50, 99), FRE, FILL % (100, 199), FRE, FILL % (200, 399), FRE,
         "FORI=0TO399:A$(I)=\"\":NEXT", FRE, "DIMB(300):" + FILL % (0, 49), FRE,
         'CLEAR3000:DIMA$(99):FORI=0TO99:A$(I)="A"+"B":NEXT', FRE, "FORI=0TO99:A$(I)=STRING$(29,65):NEXT", FRE, FRE,
         'CLEAR3000:B$="A"+"B":C$=B$+B$:D$=C$+B$:E$=D$+B$:F$=E$+B$:G$=F$+B$:H$=G$+B$:J$=H$+B$:K$=J$+B$', FRE]
TCL = """set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false
set f [open {%s} w]; set t 0
debug set_bp 0xFF20 {} {set t [machine_info time]}
debug set_bp 0xFF0C {} {if {$t} {puts $f [expr {([machine_info time] - $t) * 1000}]}; set t 0}
"""


def run(m):
    d = tempfile.mkdtemp()
    out, tcl = os.path.join(d, "o"), os.path.join(d, "t.tcl")
    s = [TCL % out, omsx_repl.key_proc()]
    t = 8.0 if m.startswith("zerobas") else 24.0
    for x in LINES + CASES:
        for k in range(0, len(x), 30):
            s.append('after time %g {__key "%s"}' % (t + k / 60, x[k:k + 30].replace('"', '\\"').replace("$", "\\$")))
        s.append('after time %g {__key "\\r"}' % (t + 2.5))
        t += 40.0
    s.append("after time %g {close $f; exit}" % t)
    with open(tcl, "w") as f:
        f.write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", tcl]), capture_output=True, timeout=600)
    v = [float(x) for x in open(out)]
    assert len(v) == len(LINES) + len(CASES), (m, len(v))
    return [sum(v[:len(LINES)])] + v[len(LINES):]


if __name__ == "__main__":
    ms = sys.argv[1:] or ["Philips_VG_8020"]
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(run, ms))
    print("# command: python3 evidence/gcwalk_probe.py " + " ".join(ms))
    print("# milliseconds, a column per machine: " + " ".join(ms))
    for i, x in enumerate(["(the first lines)"] + CASES):
        print(" ".join(f"{g[i]:8.1f}" for g in got) + "  " + x)
