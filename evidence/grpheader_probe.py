#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""PRINT # to "GRP:" and the BIOS's GRPPRT ($008D): who handles the CHR$(1) header?

A: PRINT #1,CHR$(1);"A" and friends in SCREEN 2; every arrival at the published entries $008D and $00AB, with A and GRPHED.
B: a machine-code call of $008D with the listed bytes; GRPHED ($FCA6), GRPACX and whether anything was drawn (POINT) after it.
CLEAN-ROOM: black box. Breakpoints only at published BIOS entries; registers, work-area cells and VRAM through BASIC.

usage: grpheader_probe.py MACHINE[:SCREEN]...
"""
import os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import probe_tmp  # noqa: F401,E402
import omsx_preflight  # noqa: E402
CALLS = [(1,), (1, 65), (65,), (1, 13), (1, 48), (1, 1, 65), (1, 96), (2,)]
PRINTS = ['CHR$(1);"A"', '"A"', 'CHR$(1);CHR$(13)', 'CHR$(1);"0"', 'CHR$(1);CHR$(1);"A"', 'CHR$(7);"B"']


def program(mode=2):
    p = [f'10 SCREEN{mode}:OPEN"GRP:"FOR OUTPUT AS#1:DEFUSR=&HD000']
    n = 20
    for i, s in enumerate(PRINTS):
        p.append(f"{n} OUT&H2E,{i}:PSET(8,8),4:PRINT#1,{s};"); n += 10
    for i, c in enumerate(CALLS):
        code = [b for x in c for b in (0x3E, x, 0xCD, 0x8D, 0)] + [0xC9]
        p.append(f"{n} CLS:PSET(8,8),4:POKE&HFCA6,0:RESTORE{n + 1}:FORI=0TO{len(code) - 1}:READA:POKE&HD000+I,A:NEXT:OUT&H2E,{100 + i}:A=USR(0):OUT&H2F,0")
        p.append(f"{n + 1} DATA{','.join(map(str, code))}")
        p.append(f"{n + 2} T=0:FORY=8TO15:FORX=8TO15:T=T-(POINT(X,Y)=15):NEXT:NEXT:OUT&H2D,T"); n += 10
    return p + [f"{n} OUT&H2C,0"]


def run(arg):
    m, _, mode = arg.partition(":"); mode = mode or "2"
    td = tempfile.mkdtemp(); out, f, bas = td + "/o", td + "/s.tcl", td + "/x.bas"
    lines = "".join(x + "\\r" for x in program(mode)).replace('"', '\\"').replace("$", "\\$").replace("[", "\\[")
    open(f, "w").write(f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off
set o [open {{{out}}} w]; fconfigure $o -buffering line
proc st {{}} {{ return "GRPHED=[format %02X [peek 0xFCA6]] GRPACX=[expr {{[peek 0xFCB7]+256*[peek 0xFCB8]}}] GRPACY=[expr {{[peek 0xFCB9]+256*[peek 0xFCBA]}}]" }}
debug set_watchpoint write_io 0x2E {{}} {{ puts $::o "-- $::wp_last_value" }}
debug set_watchpoint write_io 0x2F {{}} {{ puts $::o "after: [st]" }}
debug set_watchpoint write_io 0x2D {{}} {{ puts $::o "lit pixels: $::wp_last_value" }}
debug set_watchpoint write_io 0x2C {{}} {{ close $::o; exit }}
debug set_bp 0x008D {{}} {{ puts $::o "GRPPRT A=[format %02X [reg A]] [st]" }}
debug set_bp 0x00AB {{}} {{ puts $::o "CNVCHR A=[format %02X [reg A]] [st]" }}
after realtime 90 exit
after time 9 {{ type "\\r"; after time 2 {{ type "{lines}RUN\\r" }} }}
''')
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", m, "-script", f]), capture_output=True, text=True)
    txt = open(out).read()
    for i, s in list(enumerate(PRINTS)): txt = txt.replace(f"-- {i}\n", f"-- PRINT#1,{s};\n")
    for i, c in list(enumerate(CALLS)): txt = txt.replace(f"-- {100 + i}\n", f"-- $008D with {' '.join('%02X' % x for x in c)}\n")
    return f"== {m}, SCREEN {mode}\n{txt}"


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as ex:
        print("# command: python3 evidence/grpheader_probe.py " + " ".join(sys.argv[1:]))
        for t in ex.map(run, sys.argv[1:]): print(t, end="")
