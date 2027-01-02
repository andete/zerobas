#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What stops the sound: which of BEEP, an error, a break, END, NEW, RUN and CLEAR reset the PSG and PLAY's settings, and through which BIOS call.

CLEAN-ROOM: black box. Breakpoints at the published entries GICINI ($0090) and BEEP ($00C0) count the calls; two seconds after the event the
PSG's registers 0, 1 and 7 to 10 and the work-area cells MUSICF and PLYCNT and bytes 15-19 of voice A's buffer are read.

The last of the five bytes is left out by --check while PLAY's settings are not the defaults: zerobas keeps its own value there.

usage: soundreset_probe.py [MACHINE ...]
       soundreset_probe.py --check MACHINE     that machine against soundreset_probe.out (the VG-8020 for an MSX1, else the NMS 8250); exit 1 on a difference
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own
import omsx_repl, probe_tmp                              # noqa: E402

CHECK = sys.argv[1:2] == ["--check"]
MACHINES = sys.argv[1 + CHECK:] or ["Philips_VG_8020", "Philips_NMS_8250"]
SET = 'PLAY"T200O2L64V9C":FOR I=0TO 500:NEXT:SOUND 7,190:SOUND 8,5:SOUND 9,6:SOUND 10,4'
LONG = 'PLAY"T32L1V9CDEFG","L1V8CDEFG":FOR I=0TO 500:NEXT'
EVENTS = [("nothing", "GOTO 40"), ("BEEP", "BEEP:GOTO 40"), ("an error", "ERROR 5"), ("a trapped error", "ON ERROR GOTO 50:ERROR 5"), ("STOP", "STOP"), ("END", "END"), ("a break", "POKE&HFC9B,3:GOTO 40"), ("NEW", "NEW"),
          ("CLEAR", "CLEAR:GOTO 40"), ("RUN 60", "RUN 60"), ("the prompt after SCREEN 2", "SCREEN 2:END"), ("SOUND 7,0", "SOUND 7,0:GOTO 40")]
CASES = [(f"{w}, {n}", s, e) for w, s in (("after SOUND", SET), ("during PLAY", LONG)) for n, e in EVENTS]


def run(m):
    log = probe_tmp.tmp(f"soundreset-{m}.log"); open(log, "w").close()
    pro = (f'set ::ck [open "{log}" a]; fconfigure $::ck -buffering line; set ::g 0; set ::b 0; set ::n 0\n'
           'debug set_bp 0x0090 {} { incr ::g }\ndebug set_bp 0x00C0 {} { incr ::b }\n'
           'proc rep {} { set s ""; foreach r {0 1 7 8 9 10} { append s "R$r=[format %02X [debug read {PSG regs} $r]] " }; set v ""; for {set i 0} {$i<5} {incr i} { append v [format %02X [debug read memory [expr {0xFB41+15+$i}]]] }\n'
           ' puts $::ck "$::n GICINI=$::g BEEP=$::b ${s}MUSICF=[debug read memory 0xFB3F] PLYCNT=[debug read memory 0xFB40] A=$v" }\n'
           'debug set_watchpoint write_mem 0xE000 {$::wp_last_value>0 && $::wp_last_value<100 && $::n==0} { set ::n $::wp_last_value; set ::g 0; set ::b 0; after time 2 rep }\n')
    progs = [("stored", [s, f"POKE&HE000,{i + 1}", e, "GOTO 40", "GOTO 50", "GOTO 60"]) for i, (_n, s, e) in enumerate(CASES)]
    omsx_repl.run_cases(m, progs, batch=False, step=14.0, prologue=(pro,))
    return {int(x.split()[0]): x.strip().split(" ", 1)[1] for x in open(log) if x.strip()}


R = {m: run(m) for m in MACHINES}
if CHECK:
    ref = "Philips_VG_8020" if "MSX1" in MACHINES[0] else "Philips_NMS_8250"
    want, case = {}, None
    for x in open(os.path.join(HERE, "..", "..", "evidence", "soundreset_probe.out")).read().split("\n")[2:]:
        if x[:1].strip(): case = x
        elif x.strip().startswith(ref): want[case] = x.split(None, 1)[1]
    def cut(a):                                          # not compared: how the BIOS call was reached, and the byte named above
        w = [q for q in a.split() if not q.startswith(("GICINI=", "BEEP="))]
        return " ".join(w if w[-1] == "A=04047888FF" else w[:-1] + [w[-1][:-2]])
    bad = 0
    for i, c in enumerate(CASES):
        w, got = cut(want[c[0]]), cut(R[MACHINES[0]].get(i + 1, "no answer"))
        if w != got: bad += 1; print(f"DIFFERS: {c[0]}\n  {ref} {w}\n  {MACHINES[0]} {got}")
    print(f"RESULT: {len(CASES)} cases on {MACHINES[0]}, {bad} differ from the {ref}")
    sys.exit(bad > 0)
print("# command: python3 probes/basic/soundreset_probe.py " + " ".join(sys.argv[1:]))
print("# calls of GICINI and BEEP, the PSG's registers, and MUSICF, PLYCNT and voice A's octave, length, tempo, volume and envelope byte two seconds later")
for i, c in enumerate(CASES):
    print("\n" + c[0])
    for m in MACHINES: print(f"   {m:20} {R[m].get(i + 1, 'no answer')}")
