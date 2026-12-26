#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""basicversion_probe.py -- the version BASIC shows at the start, how many bytes and how many files the RAM disk takes, and the smallest one.

    python3 evidence/basicversion_probe.py [MACHINE...]

One file on MEM: is filled 250 bytes at a time until an error; then files are made until an error; then `CALL MEMINI` with 1022, 1023, 6654 and 6655. CLEAN-ROOM: typed lines in, the text screen out.
"""
import concurrent.futures, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
REFS = ["Philips_NMS_8250", "Philips_NMS_8245", "Philips_NMS_8255", "Sony_HB-F700P", "Canon_V-25", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
LINES = ['10 CLEAR 1000:ON ERROR GOTO 50:A$=STRING$(250,"X"):CALL MEMINI', '20 OPEN"MEM:A"FOR OUTPUT AS#1:N=0', "30 PRINT#1,A$;:N=N+250:GOTO 30",
         '50 PRINT "ERR";ERR;"AFTER";N;"BYTES":CLOSE:CALL MEMINI:N=0:ON ERROR GOTO 80:RESUME 60',
         '60 OPEN"MEM:F"+MID$(STR$(N),2)FOR OUTPUT AS#1:PRINT#1,"X":CLOSE:N=N+1:GOTO 60', '80 PRINT "ERR";ERR;"AFTER";N;"FILES":RESUME 90',
         "90 CALL MEMINI(1022):CALL MEMINI(1023):CALL MEMINI(6654):CALL MEMINI(6655)", '95 PRINT "DONE"', "RUN"]
TCL = r"""
set throttle off
set ::v {no version line seen}; set ::o {%s}
proc see {} { catch { foreach l [split [get_screen] "\n"] { if {[string match -nocase "*MSX BASIC version*" $l]} { set ::v [string trim $l] } } }; if {[machine_info time] < 18} { after time 0.5 see } }
after time 3 see
after time 13 {__key "\r"}
proc out {} { set s [get_screen]; if {[regexp {\nDONE} $s] || [machine_info time] > 500} { set f [open $::o w]; puts $f $::v
  foreach l [split $s "\n"] { if {[string match "*allocated*" $l] || [string match "No RAM*" $l] || [string match "ERR *" $l] || [string match " ERR*" $l]} { puts $f [string trim $l] } }; close $f; exit }; after time 2 out }
"""


def run(machine):
    td = tempfile.mkdtemp(prefix="bver_")
    out, script = os.path.join(td, "o"), os.path.join(td, "s.tcl")
    text, t = omsx_repl.key_proc() + TCL % out, 19.0
    for ln in ["SCREEN 0:WIDTH 40:KEY OFF:CLS"] + LINES:
        for i in range(0, len(ln) + 1, 30):
            k = (ln + "\r")[i:i + 30].replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("\r", "\\r")
            text += f'after time {t} {{__key "{k}"}}\n'
            t += 2.5
    open(script, "w").write(text + f"after time {t + 2} out\n")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none; set sound_driver null", "-script", script]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=160)
    return " | ".join(x.strip() for x in open(out)) if os.path.exists(out) else "(nothing)"


if __name__ == "__main__":
    machines = sys.argv[1:] or REFS
    print("# command: python3 evidence/basicversion_probe.py" + "".join(" " + m for m in sys.argv[1:]))
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for m, r in zip(machines, ex.map(run, machines)): print(f"{m:20s} | {r}")
