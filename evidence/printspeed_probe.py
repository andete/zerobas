# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long PRINT, STR$ and PRINT USING of a number take: 50 times each, the loop included.

    python3 evidence/printspeed_probe.py [MACHINE...]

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

LINES = ["10 A%=5:B%=-12345:C=1.5:D=1234.56:E#=1234567.8901234#:F=1.5E20"]
ITEMS = ["PRINTA%;", "PRINTB%;", "PRINTC;", "PRINTD;", "PRINTE#;", "PRINTF;", "A$=STR$(B%)", "A$=STR$(E#)", 'PRINTUSING"###";A%;', 'PRINTUSING"####.##";D;',
         'PRINTUSING"**$###,###.##";D;', 'PRINTUSING"##.##^^^^";D;', 'PRINTUSING"&";"abc";', 'PRINTUSING"ab##cd";A%;']
CASES = ["RUN"] + [f"FORI%=1TO50:{x}:NEXT" for x in ITEMS]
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
        t += 9.0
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
    print("# command: python3 evidence/printspeed_probe.py " + " ".join(ms))
    print("# milliseconds, a column per machine: " + " ".join(ms))
    for i, x in enumerate(["(the line)"] + CASES):
        print(" ".join(f"{g[i]:8.1f}" for g in got) + "  " + x)
