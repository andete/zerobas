#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The published cells after BSAVE and BLOAD to and from a tape, and VARTAB after CSAVE, CLOAD and CLOAD?:
SAVEND $F87D, SAVENT $FCBF, RUNBNF $FCBE, FILNAM $F866, FILNM2 $F871, VARTAB $F6C2, and the bytes a BLOAD has stored.

CLEAN-ROOM: work-area cells and RAM the test itself filled, read at the prompt. Nothing of a ROM is read.

    python3 evidence/tapecells2_probe.py [MACHINE ...]      (default: Philips_VG_8020 Philips_NMS_8250)
"""
import os
import sys
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import probe_tmp  # noqa: E402,F401
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402

FILL = "FORI=0TO3:POKE&HC000+I,I+65:NEXT"
CLR = "POKE&HF87D,0:POKE&HF87E,0:POKE&HFCBF,0:POKE&HFCC0,0"
# name: (lines, lines after the tape is rewound); `#` = read the cells
CASES = {
    "BSAVE, no entry": ([FILL, CLR, 'BSAVE"CAS:AB",&HC000,&HC003', "#"], []),
    "BSAVE, an entry": ([FILL, CLR, 'BSAVE"CAS:AB",&HC000,&HC003,&HC002', "#"], []),
    "BLOAD": ([FILL, 'BSAVE"CAS:AB",&HC000,&HC003,&HC002'], [CLR, 'BLOAD"CAS:"', "#"]),
    "BLOAD, an offset": ([FILL, 'BSAVE"CAS:AB",&HC000,&HC003,&HC002'], [CLR, 'BLOAD"CAS:",&H100', "#"]),
    "BLOAD, R": (["POKE&HC000,201", 'BSAVE"CAS:AB",&HC000,&HC003,&HC000'], [CLR, 'BLOAD"CAS:",R', "#"]),
    # the tape's copy writes 1 to $C300, the one left in memory writes 2: which one did ,R start?
    "BLOAD, R and an offset": (["10 DATA 62,1,50,0,195,201", "RESTORE:FORI=0TO5:READA:POKE&HC000+I,A:NEXT", 'BSAVE"CAS:AB",&HC000,&HC005'],
                               ["POKE&HC001,2", CLR, 'BLOAD"CAS:",R,&H100', "#", "PRINT PEEK(&HC300)"]),
    "CLOAD": (["10 REM ABC", "#", 'CSAVE"X"'], ["NEW", "#", "CLOAD", "#", "PRINT FRE(0)"]),
    "CLOAD?": (["10 REM ABC", 'CSAVE"X"'], ["CLOAD?", "#"]),
    "CLOAD, a double 0 last": (["10 A=0#", "#", 'CSAVE"X"'], ["NEW", "CLOAD", "#", "RUN", "PRINT A"]),
}
READ = ('set r ""; foreach {n a l} {SAVEND 0xF87D 2 SAVENT 0xFCBF 2 RUNBNF 0xFCBE 1 FILNAM 0xF866 6 FILNM2 0xF871 6 VARTAB 0xF6C2 2 '
        'C000 0xC000 4 C100 0xC100 4} {append r " $n="; for {set i 0} {$i<$l} {incr i} {append r [format %02X [debug read memory [expr {$a+$i}]]]}}; puts $f "\\n$r"')


def run(a):
    m, name = a
    before, after = CASES[name]
    d = tempfile.mkdtemp()
    out, wav = os.path.join(d, "o"), os.path.join(d, "t.wav")
    s = ["set renderer none; set sound_driver null; set throttle off; set save_settings_on_exit false",
         "set f [open {%s} w]; fconfigure $f -buffering line; set on 0" % out, omsx_repl.key_proc(),
         "debug set_bp 0xFDA4 {} {if {$on && [reg A]>31} {puts -nonewline $f [format %c [reg A]]}}",
         "proc cells {} {global f; %s}" % READ, "after time 2 {cassetteplayer new {%s}}" % wav]
    t = 8.0 if m.startswith("zerobas") else 24.0

    def key(x, wait):
        nonlocal t
        if x == "#":
            s.append("after time %g {cells}" % t)
            t += 0.5
            return
        while x:
            s.append("after time %g {__key {%s}}" % (t, x[:36]))
            x, t = x[36:], t + 1.0
        s.append('after time %g {__key "\\r"}' % t)
        t += wait
    for ln in before:
        key(ln, 14 if "SAVE" in ln else 1.5)
    s.append("after time %g {cassetteplayer insert {%s}; cassetteplayer rewind; cassetteplayer play; set on 1}" % (t, wav))
    t += 1
    for ln in after:
        key(ln, 16 if "LOAD" in ln else 1.5)
    s.append("after time %g {exit}" % t)
    open(os.path.join(d, "s.tcl"), "w").write("\n".join(s))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-script", os.path.join(d, "s.tcl")]), capture_output=True, timeout=300)
    return [x for x in open(out, encoding="latin-1").read().split("\n") if x.strip()]


def main():
    ms = sys.argv[1:] or ["Philips_VG_8020", "Philips_NMS_8250"]
    print("# command: python3 evidence/tapecells2_probe.py " + " ".join(ms))
    jobs = [(m, c) for c in CASES for m in ms]
    with ThreadPoolExecutor(5) as ex:
        for (m, c), rows in zip(jobs, ex.map(run, jobs)):
            print(f"== {c} -- {m}")
            for r in rows:
                print("  " + r.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
