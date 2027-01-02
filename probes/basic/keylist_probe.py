#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which characters KEY LIST prints, and where the cursor ends, by width.

CLEAN-ROOM: black box. The characters are A at the published entry OUTDO ($0018), logged between two POKEs of our own; the cursor and TTYPOS
are work-area cells read afterwards.

usage: keylist_probe.py [MACHINE ...]
       keylist_probe.py --check MACHINE     that machine against the VG-8020's answers in keylist_probe.out; exit 1 on a difference
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
os.environ["ZEROBAS_REFCACHE"] = "0"                     # the answers are in a log of our own
import omsx_repl, probe_tmp                              # noqa: E402

CHECK = sys.argv[1:2] == ["--check"]
MACHINES = sys.argv[1 + CHECK:] or ["Philips_VG_8020", "Philips_NMS_8250"]
FULL = 'KEY 1,"ABCDEFGHIJKLMNO"'
CASES = [("width 36", "SCREEN 0:WIDTH 36"), ("width 36, the cursor at column 5", 'SCREEN 0:WIDTH 36:PRINT"QQQQQ";'), ("width 17", "WIDTH 17"), ("width 16", "WIDTH 16"), ("width 9", "WIDTH 9"), ("width 5", "WIDTH 5"),
         ("KEY 1 of 15 characters", 'SCREEN 0:WIDTH 36:KEY 1,"ABCDEFGHIJKLMNO"'), ("KEY 1 of 17 characters", 'SCREEN 0:WIDTH 36:KEY 1,"ABCDEFGHIJKLMNOPQ"'),
         ("control codes in KEY 1", 'SCREEN 0:WIDTH 36:KEY 1,CHR$(1)+"A"+CHR$(9)+CHR$(127)+CHR$(200)+CHR$(27)+"E"'), ("KEY 1 empty", 'SCREEN 0:WIDTH 36:KEY 1,""'), ("SCREEN 2", "SCREEN 2")]
CASES += [("KEY 1 is " + " ".join(f"{b:02X}" for b in t), "SCREEN 0:WIDTH 36:KEY 1," + "+".join(f"CHR$({b})" for b in t)) for t in ([1, 32, 66], [1, 1, 65], [1, 13, 65], [1, 0x60, 65], [1, 0x5F, 65], [1, 0x40, 1, 0x41], [1], [65, 1], [255, 160], [1, 200, 65])]
CASES += [("KEY 1 is 1 + a letter at the 15th place", 'SCREEN 0:WIDTH 36:KEY 1,STRING$(14,"Q")+CHR$(1)+"A"')]


def run(m):
    log = probe_tmp.tmp(f"keylist-{m}.log"); open(log, "w").close()
    pro = (f'set ::ck [open "{log}" a]; fconfigure $::ck -buffering line; set ::on 0; set ::s ""\n'
           'debug set_watchpoint write_mem 0xE000 {} { set ::on [expr {$::wp_last_value==77}]; set ::s "" }\n'
           'debug set_bp 0x0018 {$::on} { append ::s [format "%02X " [reg A]] }\n'
           'debug set_watchpoint write_mem 0xE001 {$::on} { set ::on 0; puts $::ck "$::wp_last_value $::s| CSRY=[debug read memory 0xF3DC] CSRX=[debug read memory 0xF3DD] TTYPOS=[debug read memory 0xF661]" }\n')
    progs = [("stored", [pre, "POKE&HE000,77:KEY LIST:POKE&HE001," + str(i + 1), 'SCREEN0:WIDTH 40:PRINT"T=1":END']) for i, (_n, pre) in enumerate(CASES)]
    omsx_repl.run_cases(m, progs, batch=False, step=14.0, prologue=(pro,))
    return {int(x.split()[0]): x.strip().split(" ", 1)[1] for x in open(log) if x.strip()}


def lines(got):                                          # the line feed after a return is not compared: zerobas sends it past the entry
    s, _, t = got.partition("|")
    return " ".join(s.replace("0A", "").split()), t.strip()


R = {m: run(m) for m in MACHINES}
if CHECK:
    want, case = {}, None
    for x in open(os.path.join(HERE, "..", "..", "evidence", "keylist_probe.out")).read().split("\n")[2:]:
        if x[:1].strip(): case = x; take = False
        elif x.startswith("   ") and x[3] != " ":
            take = x.strip().startswith("Philips_VG_8020:")
            if take: want[case] = ["", x.split(":", 1)[1].strip()]
        elif x.strip() and take: want[case][0] += " " + x.strip()
    bad = 0
    for i, c in enumerate(CASES):
        ref, got = lines("|".join(want[c[0]])), lines(R[MACHINES[0]].get(i + 1, "no answer"))
        if ref != got: bad += 1; print(f"DIFFERS: {c[0]}\n  VG-8020 {ref}\n  {MACHINES[0]} {got}")
    print(f"RESULT: {len(CASES)} cases on {MACHINES[0]}, {bad} differ from the VG-8020")
    sys.exit(bad > 0)
print("# command: python3 probes/basic/keylist_probe.py " + " ".join(MACHINES))
print("# the character codes at OUTDO, in lines of one key each")
for i, c in enumerate(CASES):
    print("\n" + c[0])
    for m in MACHINES:
        s, _, t = R[m].get(i + 1, "no answer").partition("|")
        print(f"   {m}: {t.strip()}\n      " + s.strip().replace(" 0A ", " 0A\n      "))
