# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""When a break empties the keyboard buffer: Ctrl-STOP in a running program, with and without a trap, and in INPUT.

    python3 evidence/breakbuf_probe.py [MACHINE...]

A write that changes nothing is left out: the references clear INTFLG at every look at it.

CLEAN-ROOM: the published cells PUTPNT ($F3F8), GETPNT ($F3FA), INTFLG ($FC9B) and CURLIN ($F41C) are watched for writes, H.CHPU ($FDA4)
gives the printed text. No ROM byte is read.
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

CASES = {
    "a running program": ["10 GOTO 10"],
    "keys typed before the press": ["10 GOTO 10", "TYPE"],
    "ON STOP GOSUB": ["10 ON STOP GOSUB 40:STOP ON", "20 GOTO 20", "40 STOP OFF:PRINT 7:RETURN 50", "50 END"],
    "INPUT": ["10 INPUT A"],
}
TCL = """set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false
set f [open {%s} w]; set on 0; set txt ""
proc w {a} {expr {[peek $a]+256*[peek [expr {$a+1}]]}}
proc flush_t {} {global f txt; if {$txt ne ""} {puts $f "  text $txt"; set txt ""}}
set last "INTFLG 0"
proc ev {s} {global f on last; if {$on && $s ne $last} {flush_t; puts $f "  $s"; set last $s}}
debug set_bp 0xFDA4 {} {if {$on} {set c [reg a]; append txt [expr {$c>32 && $c<127 ? [format %%c $c] : [format <%%02X> $c]}]}}
debug set_watchpoint write_mem 0xF3FB {} {after time 0.00005 {ev "GETPNT-PUTPNT [expr {[w 0xF3FA]-[w 0xF3F8]}]"}}
debug set_watchpoint write_mem 0xFC9B {} {ev "INTFLG $::wp_last_value"}
"""


def run(m, lines):
    d = tempfile.mkdtemp()
    out, tcl = os.path.join(d, "o"), os.path.join(d, "t.tcl")
    s = [TCL % out, omsx_repl.key_proc()]
    t = 8.0 if m.startswith("zerobas") else 12.0
    prog = [x for x in lines if x[0].isdigit()]
    for x in prog + ["RUN"]:
        s.append('after time %g {__key "%s\\r"}' % (t, x))
        t += 1.0
    t += 1.0
    for x in lines:
        if not x[0].isdigit():
            s.append('after time %g {__key "%s"}' % (t, x))
            t += .5
    s.append("after time %g {set on 1; puts $f press; keymatrixdown 6 2; keymatrixdown 7 16}" % t)
    s.append("after time %g {keymatrixup 7 16; keymatrixup 6 2}" % (t + .2))
    s.append("after time %g {flush_t; close $f; exit}" % (t + 1.5))
    with open(tcl, "w") as f:
        f.write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", tcl]), capture_output=True, timeout=300)
    with open(out) as f:
        return f.read().rstrip()


if __name__ == "__main__":
    ms = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    todo = [(m, n) for n, c in CASES.items() for m in ms]
    with ThreadPoolExecutor(4) as ex:
        got = dict(zip(todo, ex.map(lambda j: run(j[0], CASES[j[1]]), todo)))
    print("# command: python3 evidence/breakbuf_probe.py " + " ".join(ms))
    for m, n in todo:
        print(f"== {n}, {m}\n{got[m, n]}")
