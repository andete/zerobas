#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which published BIOS entries does each statement reach? A list of the entries one machine uses and the other does not:
where the reference goes through the BIOS and ours has code of its own, that code may not be needed.
CLEAN-ROOM: black box. Breakpoints only at the published BIOS entries ($0008-$015C); nothing is read but the PC.

usage: biosuse_probe.py REFERENCE OURS
"""
import os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, ".."); sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import probe_tmp  # noqa: F401,E402
import omsx_preflight  # noqa: E402
NAMES = {}
for l in open(os.path.join(ROOT, "cbios/src/main.asm")):
    m = re.match(r"; \$(0[01][0-9A-F]{2})h? +([A-Z0-9_]+)", l)
    if m and 0x0040 < int(m[1], 16) <= 0x015C: NAMES.setdefault(int(m[1], 16), m[2])
ROWS = ["SCREEN1:SCREEN0", "SCREEN2", "SCREEN3", "SCREEN1", "SCREEN,2", "WIDTH30", "COLOR15,4,7", "CLS", "KEYON", "KEYOFF", 'KEY1,"A"', "LOCATE3,3", "LOCATE,,1", 'PRINT"A"', "BEEP",
        "SOUND8,0", 'PLAY"C"', "SCREEN2:PSET(9,9)", "SCREEN2:PRESET(9,9)", "SCREEN2:LINE(0,0)-(50,20)", "SCREEN2:LINE(0,0)-(50,20),4,B", "SCREEN2:LINE(0,0)-(50,20),4,BF",
        "SCREEN2:CIRCLE(50,50),20", "SCREEN2:CIRCLE(50,50),9:PAINT(50,50)", "SCREEN3:CIRCLE(50,50),30:PAINT(50,50)", 'SCREEN2:DRAW"R9"', "SCREEN2:A=POINT(9,9)",
        "SCREEN2:PUTSPRITE0,(9,9),1,1", 'SCREEN2:SPRITE$(0)="AAAAAAAA"', "SCREEN2:A$=SPRITE$(0)", "VPOKE0,1", "A=VPEEK(0)", "A=VDP(1)", "VDP(7)=4", "A=BASE(0)", "BASE(0)=0",
        "A=STICK(0)", "A=STRIG(0)", "A=PDL(1)", "A=PAD(0)", "A$=INKEY$", "A=PLAY(0)", "MOTORON:MOTOROFF", "A=CSRLIN", "A=POS(0)", "A=INP(&HA8)",
        "TIME=0", "ONSTOPGOSUB9:STOPON:STOPOFF", "ONKEYGOSUB9:KEY(1)ON:KEY(1)OFF", "SPRITEON:SPRITEOFF", "INTERVALON:INTERVALOFF", "STRIG(0)ON:STRIG(0)OFF", "A=FRE(0)", "CLEAR",
        'PRINTUSING"##";1', "KEYLIST", "SWAPA,B", "A=RND(1)", "SCREEN2:LINE-(30,30)", "SCREEN2:LINE STEP(3,3)-STEP(4,4)"]


def run(m):
    td = tempfile.mkdtemp(); out, f = td + "/o", td + "/s.tcl"
    prog = [f"{10 + 10 * i} OUT&H2E,{i}:{r}:OUT&H2F,0" for i, r in enumerate(ROWS)] + ["2000 OUT&H2C,0"]
    lines = "".join(x + "\\r" for x in prog).replace('"', '\\"').replace("$", "\\$").replace("[", "\\[")
    bps = "\n".join(f"debug set_bp {a:#06x} {{}} {{ if {{$::on}} {{ dict incr ::d {n} }} }}" for a, n in NAMES.items())
    open(f, "w").write(f'''set save_settings_on_exit false; set renderer none; set sound_driver null; set throttle off
set o [open {{{out}}} w]; fconfigure $o -buffering line; set on 0; set d {{}}
debug set_watchpoint write_io 0x2E {{}} {{ set ::on 1; set ::d {{}}; set ::i $::wp_last_value }}
debug set_watchpoint write_io 0x2F {{}} {{ set ::on 0; puts $::o "$::i [lsort [dict keys $::d]]" }}
debug set_watchpoint write_io 0x2C {{}} {{ close $::o; exit }}
{bps}
after realtime 100 exit
after time 9 {{ type "\\r"; after time 2 {{ type "{lines}RUN\\r" }} }}
''')
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", m, "-script", f]), capture_output=True, text=True)
    return {int(l.split()[0]): set(l.split()[1:]) for l in open(out)}


if __name__ == "__main__":
    A, B = sys.argv[1:3]
    with ThreadPoolExecutor(2) as ex: a, b = ex.map(run, (A, B))
    print(f"# command: python3 evidence/biosuse_probe.py {A} {B}\n# {len(NAMES)} entries watched\n# statement | only the reference | only ours | both")
    for i, r in enumerate(ROWS):
        x, y = a.get(i), b.get(i)
        if x is None or y is None: print(f"{r} | {'no answer' if x is None else ''} | {'no answer' if y is None else ''} |"); continue
        print(f"{r} | {' '.join(sorted(x - y))} | {' '.join(sorted(y - x))} | {' '.join(sorted(x & y))}")
