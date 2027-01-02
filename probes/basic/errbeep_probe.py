#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What an error, STOP and a break print, character by character, the beep included, by where the cursor is.

CLEAN-ROOM: black box. The characters are A at the published entry OUTDO ($0018), logged from a POKE of our own until two seconds later, with
the column (CSRX) at each. A write of the beep's tone to PSG register 0 shows as [beep].

usage: errbeep_probe.py [MACHINE ...]
       errbeep_probe.py --check MACHINE     where the beep comes, against errbeep_probe.out (the VG-8020 for an MSX1, else the NMS 8250); exit 1
                                             on a difference
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own
import omsx_repl, probe_tmp                              # noqa: E402

CHECK = sys.argv[1:2] == ["--check"]
MACHINES = sys.argv[1 + CHECK:] or ["Philips_VG_8020", "Philips_NMS_8250", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
EVENTS = [("an error", "ERROR 5"), ("a syntax error", "FOO BAR"), ("an unprintable error", "ERROR 60"), ("STOP", "STOP"), ("END", "END"), ("a break", "POKE&HFC9B,3:GOTO 40"), ("a trapped error", "ON ERROR GOTO 50:ERROR 5"), ("ON ERROR GOTO 0 in a handler", "ON ERROR GOTO 60:ERROR 5")]
PLACES = [("", 'PRINT"A"'), (", the cursor at column 3", 'PRINT"QQQ";'), (", in SCREEN 2", "SCREEN 2"), (", PRINT to a file", 'OPEN"GRP:"FOR OUTPUT AS#1')]
CASES = [(e + w, p, x) for w, p in PLACES for e, x in EVENTS]


def run(m):
    log = probe_tmp.tmp(f"errbeep-{m}.log"); open(log, "w").close()
    pro = (f'set ::ck [open "{log}" a]; fconfigure $::ck -buffering line; set ::on 0; set ::n 0; set ::s ""; set ::r 99\n'
           'debug set_bp 0x0018 {$::on} { set a [reg A]; if {$a>=32 && $a<127} {append ::s [format %c $a]} else {append ::s [format "<%02X>" $a]} }\n'
           'debug set_watchpoint write_io 0xA0 {} { set ::r $::wp_last_value }\n'
           'debug set_watchpoint write_io 0xA1 {$::on && $::r==0 && $::wp_last_value==0x55} { append ::s "\\[beep\\]" }\n'
           'proc rep {} { set ::on 0; puts $::ck "$::n $::s | SCR=[debug read memory 0xFCAF] CSRY=[debug read memory 0xF3DC]" }\n'
           'debug set_watchpoint write_mem 0xE000 {$::wp_last_value>0 && $::wp_last_value<100 && $::n==0} { set ::n $::wp_last_value; set ::on 1; after time 2 rep }\n')
    progs = [("stored", ["SCREEN 0:" + p, f"POKE&HE000,{i + 1}", e, "GOTO 40", "GOTO 50", "ON ERROR GOTO 0"]) for i, (_n, p, e) in enumerate(CASES)]
    omsx_repl.run_cases(m, progs, batch=False, step=14.0, prologue=(pro,))
    return {int(x.split()[0]): x.strip("\n").split(" ", 1)[1] for x in open(log) if x.strip()}


R = {m: run(m) for m in MACHINES}
if CHECK:
    ref = "Philips_VG_8020" if "MSX1" in MACHINES[0] else "Philips_NMS_8250"
    want, case = {}, None
    for x in open(os.path.join(HERE, "..", "..", "evidence", "errbeep_probe.out")).read().split("\n")[2:]:
        if x[:1].strip(): case = x
        elif x.strip().startswith(ref): want[case] = x.strip()[len(ref):].strip()
    def cut(a):                                          # not compared: the prompt, and the line feeds and texts that zerobas prints past OUTDO
        t, _, cells = a.partition("| ")
        t = t.replace("<0A>", "").replace("OOkk", "").replace("Ok", "").replace("ZB", "").strip().removesuffix("<0D>")
        t = t.replace("Unprintable error", "").replace("Bad FAT", "").removesuffix("<0D>")
        return t + " | " + cells
    bad = 0
    for i, c in enumerate(CASES):
        w, got = cut(want[c[0]]), cut(R[MACHINES[0]].get(i + 1, "no answer"))
        if w != got: bad += 1; print(f"DIFFERS: {c[0]}\n  {ref} {w}\n  {MACHINES[0]} {got}")
    print(f"RESULT: {len(CASES)} cases on {MACHINES[0]}, {bad} differ from the {ref}")
    sys.exit(bad > 0)
print("# command: python3 probes/basic/errbeep_probe.py " + " ".join(sys.argv[1:]))
print("# the characters at OUTDO, codes outside $20-$7E as <hex>, the beep's tone as [beep]")
for i, c in enumerate(CASES):
    print("\n" + c[0])
    for m in MACHINES: print(f"   {m:20} {R[m].get(i + 1, 'no answer')}")
