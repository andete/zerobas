# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""How a program is changed: what storing a line, DELETE, RENUM and AUTO write, and in which order.

    python3 evidence/linestore_probe.py [MACHINE...]

CLEAN-ROOM: lines are typed. Logged from H.CRUN to the next H.READ or H.MAIN: arrivals at the hooks of the tokeniser, of storing a line
and of an error, CHPUT ($00A2) with its character, and each data write to the program and the published cells from STKTOP
to PRMFLG ($F672-$F6E8). A run of writes to following addresses is one line: `<` for a run downwards. No ROM byte is read.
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

HOOKS = {0xFF20: "H.CRUN", 0xFF16: "H.FINI", 0xFF1B: "H.FINE", 0xFFB1: "H.ERRO", 0xFF0C: "H.MAIN", 0xFEF8: "H.PRGE"}
AREAS = [("prog", 0x8000, 0x80FF), ("cell", 0xF672, 0xF6E8)]
CASES = ["10 A=1", "30 K=K+1:IFK<3THEN10", "20 B=2", "10 A=1234", "20", "20", "15 C=3", "0 IFA THEN END ELSE GOTO 10", "RUN", "40 D=4", "RUN", "LIST", "RENUM", "LIST",
         "RUN", "RENUM 100,10,5", "LIST", "120 IFK<0THENGOTO 55:GOSUB 100", "RENUM", "RENUM 5,30,1", "RENUM ,,0", "RENUM 65000,,500", "DELETE 20-30", "DELETE 77", "LIST", "AUTO 7,3"]
TCL = """set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false
set f [open {%s} w]; fconfigure $f -buffering line; set on 0
proc hook {n} {if {$n eq "H.CRUN"} {set ::on 1}
  if {$::on} {puts $::f [format "H %%s A=%%02X BC=%%04X DE=%%04X HL=%%04X" $n [reg a] [reg bc] [reg de] [reg hl]]}}
proc wr {} {if {$::on} {puts $::f [format "W %%04X %%02X" $::wp_last_address $::wp_last_value]}}
debug set_bp 0xFF07 {} {if {$on} {puts $f "R"}; set on 0}
debug set_bp 0x00A2 {} {if {$on} {puts $f [format "O %%02X" [reg a]]}}
"""


def run(m):
    d = tempfile.mkdtemp()
    out, tcl = os.path.join(d, "o"), os.path.join(d, "t.tcl")
    s = [TCL % out, omsx_repl.key_proc()] + ["debug set_bp %#x {} {hook %s}" % x for x in HOOKS.items()]
    s += ["debug set_watchpoint write_mem {%#x %#x} {} wr" % (a, b) for _, a, b in AREAS]
    t = 8.0 if m.startswith("zerobas") else 24.0
    for i, x in enumerate(CASES):
        s.append("after time %g {puts $f {C %d}}" % (t, i))
        s.append('after time %g {__key "%s\\r"}' % (t + .1, x.replace('"', '\\"').replace("$", "\\$")))
        t += 3.0
    s.append("after time %g {close $f; exit}" % t)
    with open(tcl, "w") as f:
        f.write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", tcl]), capture_output=True, timeout=600)
    g, k = {}, None
    for x in open(out):
        if x[0] == "C":
            k = int(x[2:])
            g[k] = []
        elif k is not None:
            g[k].append(x.split())
    return [tidy(g.get(i, [])) for i in range(len(CASES))]


def tidy(ev):
    """Writes to following cells become one line; so do characters printed one after another."""
    out, last = [], None
    for e in ev:
        if e[0] == "W":
            a = int(e[1], 16)
            n, lo = next((n, lo) for n, lo, hi in AREAS if lo <= a <= hi)
            if last and last[0] == "W" and (a - last[1] == last[2] or last[2] == 0 and abs(a - last[1]) == 1):
                d = a - last[1]
                if d < 0 and last[2] == 0:
                    out[-1] += " <"
                out[-1] += " " + e[2]
            else:
                d = 0
                out.append(f"${a:04X}    {e[2]}")
            last = ("W", a, d)
        elif e[0] == "O":
            c = int(e[1], 16)
            c = chr(c) if 32 <= c < 127 else f"<{c:02X}>"
            if last == "O":
                out[-1] += c
            else:
                out.append("CHPUT    " + c)
            last = "O"
        else:
            out.append(" ".join(e[1:]) or "H.READ")
            last = None
    return out


if __name__ == "__main__":
    ms = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    with ThreadPoolExecutor(3) as ex:
        got = list(ex.map(run, ms))
    print("# command: python3 evidence/linestore_probe.py " + " ".join(ms))
    for i, n in enumerate(CASES):
        print(f"== {n}")
        for m, g in zip(ms, got):
            if m != ms[0] and g[i] == got[0][i]:
                print(f"  {m}: the same")
                continue
            print(f"  {m}")
            for x in g[i] or ["nothing"]:
                print("    " + x)
