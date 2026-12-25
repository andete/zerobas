# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How long LIST takes for a line, and how long a typed line takes to be stored.

    python3 evidence/listspeed_probe.py [MACHINE...]

CLEAN-ROOM: lines are typed. Milliseconds of machine time from taking RETURN out of the keyboard buffer (the last write to GETPNT)
to the next H.MAIN. No ROM byte is read.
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

LINES = ["10 A=1", "20 FORI=1TO10:PRINTI;:NEXT", "30 IFA=1THEN10ELSEGOSUB20", "40 XSWAPYVAL=LONGNAME+OTHERNAME", "50 A=1.234567:B=2.5E10:C=1234567#",
         "60 A=&H1234:B=&O17:C=200:D=30000", "70 A$=LEFT$(MID$(B$,1,2),1)+RIGHT$(C$,2)", "80 VPOKEVPEEK(1),PEEK(2):OUT1,INP(2)", "90 REMTHE QUICK BROWN FOX JUMPS",
         "100 DATA1,2,3,4,5,6,7,8,9,10,11,12", "110 TROFF:TRON:SWAPA,B:WIDTH37:WAIT1,2"]
TCL = """set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false
set f [open {%s} w]; fconfigure $f -buffering line; set t0 0
debug set_watchpoint write_mem 0xF3FA {} {set t0 [machine_info time]}
debug set_bp 0xFF0C {} {if {$t0 != 0} {puts $f [format "T %%.2f" [expr {([machine_info time]-$t0)*1000}]]; set t0 0}}
"""


def run(m):
    d = tempfile.mkdtemp()
    out, tcl = os.path.join(d, "o"), os.path.join(d, "t.tcl")
    s = [TCL % out, omsx_repl.key_proc()]
    t = 8.0 if m.startswith("zerobas") else 24.0
    ts = ["SCREEN0:WIDTH37"] + LINES
    ts += ["CLS:LIST" + x.split()[0] for x in LINES]
    for i, x in enumerate(ts):
        s.append("after time %g {puts $f {C %d}}" % (t, i))
        x = x.replace('"', '\\"').replace("$", "\\$")
        while x:
            s.append('after time %g {__key "%s"}' % (t + .1, x[:30].rstrip("\\") if len(x) > 30 else x))
            x, t = x[len(x[:30].rstrip("\\")) if len(x) > 30 else len(x):], t + .4
        s.append('after time %g {__key "\\r"}' % (t + .1))
        t += 1.5
    s.append("after time %g {close $f; exit}" % t)
    with open(tcl, "w") as f:
        f.write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", tcl]), capture_output=True, timeout=600)
    g, k = {}, None
    for x in open(out):
        if x[0] == "C":
            k = int(x[2:])
        elif k is not None:
            g[k] = float(x[2:])
    n = len(LINES)
    return [(g.get(i + 1), g.get(i + 1 + n)) for i in range(n)]


if __name__ == "__main__":
    ms = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(run, ms))
    print("# command: python3 evidence/listspeed_probe.py " + " ".join(ms))
    print("# milliseconds, stored / listed, a pair of columns per machine: " + " ".join(ms))
    for i, n in enumerate(LINES):
        print("  ".join("%7.2f %7.2f" % (g[i][0] or -1, g[i][1] or -1) for g in got) + "  " + n)
