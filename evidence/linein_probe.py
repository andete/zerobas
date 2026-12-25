# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which line reader of the BIOS a prompt, AUTO, INPUT and LINE INPUT use, and with what.

    python3 evidence/linein_probe.py [MACHINE...]

CLEAN-ROOM: lines are typed; logged is each arrival at the published entries PINLIN ($00AE), INLIN ($00B1), QINLIN ($00B4) and
their hooks ($FDDB, $FDE5, $FDE0), with the cells AUTFLG, CSRY / CSRX, FSTPOS and CURLIN; and at H.READ, H.MAIN and H.DIRD. No ROM byte is read.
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

POINTS = {0x00AE: "PINLIN", 0x00B1: "INLIN", 0x00B4: "QINLIN", 0xFDDB: "H.PINL", 0xFDE5: "H.INLI", 0xFDE0: "H.QINL",
          0xFF07: "H.READ", 0xFF0C: "H.MAIN", 0xFF11: "H.DIRD"}
CASES = [("a typed line", ["PRINT 1"]), ("an error", ["ERROR 5"]), ("a stored line", ["10 REM"]), ("an empty line", [""]),
         ("AUTO", ["AUTO 100", "REM A", "REM B", "\x03"]), ("INPUT", ["INPUT A", "5"]), ("INPUT with a text", ['INPUT"X";A', "5"]),
         ("INPUT, too little", ["INPUT A,B", "5", "6"]), ("INPUT, redo", ["INPUT A", "Q", "5"]),
         ("LINE INPUT", ["LINEINPUT A$", "HI"]), ("LINE INPUT with a text", ['LINEINPUT"X";A$', "HI"]), ("the prompt after Ctrl-C", ["PR\x03", "PRINT 2"])]
TCL = """set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false
set f [open {%s} w]; fconfigure $f -buffering line
proc w {a} {expr {[peek $a]+256*[peek [expr {$a+1}]]}}
proc hit {n} {puts $::f [format "H %%s AUTFLG=%%d row %%d col %%d FSTPOS=%%04X CURLIN=%%d HL=%%04X" $n [peek 0xF6AA] [peek 0xF3DC] [peek 0xF3DD] [w 0xFBCA] [w 0xF41C] [reg hl]]}
"""


def run(m):
    d = tempfile.mkdtemp()
    out, tcl = os.path.join(d, "o"), os.path.join(d, "t.tcl")
    s = [TCL % out, omsx_repl.key_proc()] + ["debug set_bp %#x {} {hit %s}" % (a, n) for a, n in POINTS.items()]
    t = 8.0 if m.startswith("zerobas") else 24.0
    for i, (n, ls) in enumerate(CASES):
        s.append('after time %g {__key "SCREEN0:NEW\\r"}' % t)
        t += 1.5
        s.append("after time %g {puts $f {C %d}}" % (t, i))
        for x in ls:
            x = x.replace("\x03", "\\003").replace('"', '\\"').replace("$", "\\$")
            s.append('after time %g {__key "%s%s"}' % (t + .1, x, "" if x.endswith("\\003") else "\\r"))
            t += 1.0
        t += .5
        s.append("after time %g {puts $f {E}}" % t)
    s.append("after time %g {close $f; exit}" % t)
    with open(tcl, "w") as f:
        f.write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", tcl]), capture_output=True, timeout=600)
    g, k = {}, None
    for x in open(out):
        if x[0] == "C":
            k = int(x[2:])
            g[k] = []
        elif x[0] == "E":
            k = None
        elif k is not None:
            g[k].append(x[2:].rstrip())
    return [g.get(i) for i in range(len(CASES))]


if __name__ == "__main__":
    ms = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(run, ms))
    print("# command: python3 evidence/linein_probe.py " + " ".join(ms))
    for i, (n, ls) in enumerate(CASES):
        print(f"== {n}: {ls}")
        for m, g in zip(ms, got):
            if m != ms[0] and g[i] == got[0][i]:
                print(f"  {m}: the same")
                continue
            print(f"  {m}")
            for x in g[i] or ["nothing"]:
                print("    " + x)
