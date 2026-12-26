#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""fmbasic_probe.py -- which machines have the MSX-MUSIC statements in BASIC: CALL MUSIC and what comes with it.

    python3 evidence/fmbasic_probe.py [MACHINE...]

CLEAN-ROOM: typed lines in, the text screen out.
"""
import concurrent.futures, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
REFS = ["Panasonic_FS-A1WX", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "Philips_NMS_8250"]
LINES = ["PRINT FRE(0)", "CALL VOICE(@3)", "CALL MUSIC", "PRINT FRE(0)", "CALL VOICE(@3)", "CALL PITCH(442)", "CALL TEMPER(9)", "CALL TRANSPOSE(100)", "CALL BGM(1)",
         'PLAY#2,"CDE"', "CALL PLAY(0,A):PRINT A", "CALL STOPM", "CALL AUDREG(48,0)"]
TCL = r"""
set throttle off
set ::v {}; set ::o {%s}; set ::r {}
after time 13 {__key "\r"}
proc cap {} { set s {}; foreach l [split [get_screen] "\n"] { if {[string trim $l] ne ""} { lappend s [string trim $l] } }; lappend ::r [join $s " / "] }
proc out {} { set f [open $::o w]; puts $f $::v; foreach l $::r { puts $f $l }; close $f; exit }
"""


def run(machine):
    td = tempfile.mkdtemp(prefix="fmbas_")
    out, script = os.path.join(td, "o"), os.path.join(td, "s.tcl")
    text, t = omsx_repl.key_proc() + TCL % out + 'after time 18 {__key "SCREEN 0:WIDTH 40:KEY OFF\\r"}\n', 20.0
    for ln in LINES:
        k = ln.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$")
        text += f'after time {t} {{__key "CLS\\r"}}\nafter time {t + 0.6} {{__key "{k}\\r"}}\nafter time {t + 3} cap\n'
        t += 3.5
    open(script, "w").write(text + f"after time {t} out\n")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none; set sound_driver null", "-script", script]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=100)
    return [x.rstrip("\n") for x in open(out)] if os.path.exists(out) else ["(nothing)"]


if __name__ == "__main__":
    machines = sys.argv[1:] or REFS
    print("# command: python3 evidence/fmbasic_probe.py" + "".join(" " + m for m in sys.argv[1:]))
    with concurrent.futures.ThreadPoolExecutor(5) as ex:
        for m, r in zip(machines, ex.map(run, machines)):
            print(f"== {m}")
            for x in r[1:]: print("   " + x)
