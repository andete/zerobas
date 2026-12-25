# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What a typed line and LIST pass through: the hooks, and the order in which the work area is written.

    python3 evidence/crunchflow_probe.py [MACHINE...]

CLEAN-ROOM: lines are typed. Logged from H.CRUN (or H.LIST) to the next H.READ: each arrival at the hooks of the tokeniser and
of LIST, at CHPUT ($00A2) with its character, and each data write to KBUF ($F41F), BUF ($F55E), FBUFFR ($F7C5), DAC ($F7F6) and to
the number cells from $F663 to $F67F. No ROM byte is read.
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

HOOKS = {0xFF20: "H.CRUN", 0xFF25: "H.CRUS", 0xFF2A: "H.ISRE", 0xFF2F: "H.NTFN", 0xFF34: "H.NOTR", 0xFF39: "H.SNGF", 0xFF89: "H.LIST",
         0xFF8E: "H.BUFL", 0xFF98: "H.SCNE", 0xFE62: "H.NTFL", 0xFF1B: "H.FINE", 0xFF16: "H.FINI"}
AREAS = [("KBUF", 0xF41F, 0xF55C), ("BUF", 0xF55D, 0xF65F), ("cell", 0xF663, 0xF67F), ("FBUF", 0xF7C5, 0xF7EF), ("DAC", 0xF7F6, 0xF805)]
CASES = ["PRINT 1", "10 A=1", "20 A=12345", "30 A=1.5:B=2#", "40 A=1E5", "50 A=&HFF:B=&O17", "60 GOTO 10,20", "70 REM ab 1", "80 DATA x,1:A=1", "90 'hi",
         "100 ?ABS(A1)", "110 CALL X(1)", "120 A$=\"x1\"", "130 IFA THEN10ELSE 20", "LIST10", "LIST20", "LIST30", "LIST40", "LIST50", "LIST60", "LIST70",
         "LIST80", "LIST90", "LIST100", "LIST130"]
TCL = """set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false
set f [open {%s} w]; fconfigure $f -buffering line; set on 0
proc hook {n} {if {$n eq "H.CRUN" || $n eq "H.LIST"} {set ::on 1}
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
        t += 2.0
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
            if last == ("W", a - 1):
                out[-1] += " " + e[2]
            else:
                out.append(f"{n}+{a - lo:<3d} {e[2]}" if n != "cell" else f"${a:04X}    {e[2]}")
            last = ("W", a)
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
    print("# command: python3 evidence/crunchflow_probe.py " + " ".join(ms))
    for i, n in enumerate(CASES):
        print(f"== {n}")
        for m, g in zip(ms, got):
            if m != ms[0] and g[i] == got[0][i]:
                print(f"  {m}: the same")
                continue
            print(f"  {m}")
            for x in g[i] or ["nothing"]:
                print("    " + x)
