#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""putkanji_probe.py -- PUT KANJI: its arguments, the order they are looked at, what it leaves in the work area, whether something is drawn.

    python3 probes/kanji/putkanji_probe.py REFERENCE...          the answers, for putkanji_probe.out
    python3 probes/kanji/putkanji_probe.py --check MACHINE...    each machine's answers beside the recorded HB-F1XD's

Each statement stands in line 15 of a small program in SCREEN 5 that leaves the error at $C001. An answer: the error, GXPOS, GYPOS, GRPACX, GRPACY, ATRBYT,
LOGOPR, and whether the picture changed. The shapes are not compared: every machine has a font of its own, or none (then a solid block).
CLEAN-ROOM: typed lines go in; read back are the byte our program put in RAM, published work-area cells, and how many bytes of the picture are not 0.
"""
import concurrent.futures, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
OUT = os.path.join(ROOT, "evidence", "putkanji_probe.out")
CASES = r'''
PUT KANJI(0,0),&H3021
GET KANJI(0,0),&H3021
PUT DATE A$
GET DATE A$
PUT TIME A$
PUT KANJ
PUT KANJI,&H3021,
PUT KANJI(0,0),&H3021,15,
PUT KANJI(0,0),&H3021,15,PSET,
PUT KANJI(0,0),&H3021,,
PUT KANJI(0,0),&H3021,,XOR
PUT KANJI(0,0),&H3021,,XOR,1
PUT KANJI(0,0),&H3021,15,1
PUT KANJI(0,0),&H3021,15,,
PUT KANJI(0,0),&H3021,15,,-1
PUT KANJI(0,0),&H3021,15,,256
PUT KANJI(0,0),&H3021,15,,3
PUT KANJI(0,0),&H3021,-1
PUT KANJI(0,0),&H3021,256
PUT KANJI(0,0),&H3021,15,PSET,0,1
PUT KANJI(0,0),&H3021X
PUT KANJI(0,0),70000
PUT KANJI(0,0),-1
PUT KANJI(0,0),12321.5
PUT KANJI(0,0),12321!
PUT KANJI(0,0),32768
PUT KANJI(0,0),65535
PUT KANJI(0,0),65536
PUT KANJI@(0,0),&H3021
PUT KANJI-(5,5),&H3021
PUT KANJI(0,0)-(5,5),&H3021
PUT KANJI(0,0)&H3021
PUT KANJI&H3021
PUT KANJI(300,300),&H3021
PUT KANJI(-20,-20),&H3021
PUT KANJI(40000,0),&H3021
PUT KANJI(255,0),&H3021
PUT KANJI(0,205),&H3021
PUT KANJI(0,0),A$
PUT KANJI(A$,0),1
PUT KANJI (0,0),&H3021
PUT K ANJI(0,0),&H3021
PUT kanji(0,0),&H3021
PUTKANJI(0,0),&H3021
PUT KANJI(0,0),&H3021,15,TXOR,2
PUT KANJI(0,0),&H3021,15,PRESET
PUT KANJI(0,0),&H3021,15,TOR
PUT KANJI(0,0),&H3021,15,AND
PUT KANJI(0,0),&H3021,15,OR
PUT KANJI(0,0),&H3021,15,NOT
PUT KANJI(5,6),&H3021,X$
PUT KANJI(5,6),70000
PUT KANJI(5,6),&H3021,256
PUT KANJI(5,6),&H3021,8,1
PUT KANJI(5,6),&H3021,8,XOR,3
PUT KANJI(5,6)
PUT KANJI(5,6),-1,8,XOR
PUT KANJI(5,6),&H3021,8:PUT KANJI,&H3022
PSET(1,1),8:PUT KANJI(5,6),&H3021
COLOR 9:PUT KANJI(5,6),&H3021
PUT KANJI(5,6),&H3021,8,XOR:PUT KANJI,&H3022
PSET(1,1),8,XOR:PUT KANJI(5,6),&H3021
SCREEN 2:PUT KANJI
SCREEN 2:PUT KANJI(5,6),A$
SCREEN 2:PUT KANJI(5,6),1,2,3
SCREEN 6:PUT KANJI(5,6),&H3021,3
SCREEN 6:PUT KANJI(5,6),&H3021,4
SCREEN 6:PUT KANJI(5,6),&H3021,31
SCREEN 6:PUT KANJI(5,6),&H3021,32
SCREEN 8:PUT KANJI(5,6),&H3021,255
SCREEN 7:PUT KANJI(5,6),&H3021,16
SCREEN 0:PUT DATE A$
SCREEN 0:PUT DATE
PUT DATE 1,2,3
PUT TIME X
PUT KANJI STEP(3,3),&H3021:PUT KANJI STEP(3,3),&H3021
PSET(20,30):PUT KANJI,&H3021
PUT KANJI(5,6),&H3021,,,2
PUT KANJI(5,6),&H3021,8,,1:PUT KANJI,&H3021
PUT KANJI(5,6),&H3021:PUT KANJI(5,6),&H7F7F
GET KANJI
GET KANJI A$
PUT KANJI(5,6),&H3021,8,PSET:PRINT 1/0
PUT KANJI:PRINT 5
PUT KANJI(5,6),&H2120
'''.strip().splitlines()
PROG = ["10 POKE&HC000,1:ON ERROR GOTO 90:E=99:COLOR 15,4,7:KEY OFF:SCREEN 5", "15 %s", "20 POKE&HC001,E", "30 POKE&HC000,3:GOTO 30", "90 E=ERR:RESUME 20", "RUN"]
PARTS = 3
TCL = r"""
set throttle off
set ::f [open {%s} w]; set ::i 0
proc empty {} { expr {[debug read memory 0xF3F8] == [debug read memory 0xF3FA] && [debug read memory 0xF3F9] == [debug read memory 0xF3FB]} }
proc go {k} { set c [lindex $::c $::i]
  if {$k >= [llength $c]} { after time 1.2 cap; return }
  if {![empty]} { after time 0.1 "go $k"; return }
  set s {}; foreach b [lindex $c $k] { append s [format %%c $b] }; __key $s; after time 0.35 "go [expr {$k + 1}]" }
proc cap {} { set r {}; foreach a {0xC000 0xC001 0xFCB3 0xFCB4 0xFCB5 0xFCB6 0xFCB7 0xFCB8 0xFCB9 0xFCBA 0xF3F2 0xFB02 0xFCAF} { append r [format %%02X [debug read memory $a]] }
  binary scan [debug read_block "VRAM" 0 27136] cu* l; set n 0; foreach v $l { if {$v} { incr n } }; puts $::f "$r $n"
  incr ::i; if {$::i >= [llength $::c]} { puts $::f "@@END"; close $::f; exit }; reload %s {after time 0.2 {go 0}} }
after time 13 {__key "\r"}
after time 17 {__key "CLEAR 200,&HC000\r"}
after time 19 {savestate %s; go 0}
"""


def part(job):
    machine, cases = job
    td = tempfile.mkdtemp(prefix="putkanji_")
    st, out, script = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl")
    with open(script, "w") as f:
        f.write(omsx_repl.key_proc() + "\nset ::c {}\n")
        for case in cases:
            keys = [b[i:i + 30] for b in ((x.replace("%s", case) + "\r").encode() for x in PROG) for i in range(0, len(b), 30)]
            f.write("lappend ::c {" + " ".join("{" + " ".join(map(str, k)) + "}" for k in keys) + "}\n")
        f.write(TCL % (out, st, st))
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none", "-script", script], out, 200)
    got = []
    for line in text.splitlines():
        b, n = line.split()
        r = bytes.fromhex(b)
        drawn = "" if r[12] != 5 else ", nothing drawn" if n == "0" else ", drawn"
        got.append("no answer" if r[0] != 3 else ("ok" if r[1] == 99 else f"error {r[1]}") + " " + " ".join(b[i:i + 4] for i in range(4, 20, 4)) + f" {b[20:22]} {b[22:24]}{drawn}")
    assert len(got) == len(cases), machine
    return got


def answers(machine, ex):
    out = [""] * len(CASES)
    for i, r in enumerate(ex.map(part, [(machine, CASES[i::PARTS]) for i in range(PARTS)])): out[i::PARTS] = r
    return [f"{c}  => {a}" for c, a in zip(CASES, out, strict=True)]


if __name__ == "__main__":
    check, machines = "--check" in sys.argv, [a for a in sys.argv[1:] if not a.startswith("-")]
    with concurrent.futures.ThreadPoolExecutor(6) as ex: res = {m: answers(m, ex) for m in machines}
    if not check:
        print("# command: python3 probes/kanji/putkanji_probe.py " + " ".join(machines))
        print("# error, GXPOS, GYPOS, GRPACX, GRPACY (low byte first), ATRBYT, LOGOPR. The first machine in full; of the others only what differs")
        for m in machines:
            print(f"== {m}\n" + "\n".join(r for r, a in zip(res[m], res[machines[0]], strict=True) if m == machines[0] or r != a))
        sys.exit(0)
    want = open(OUT).read().split("== ")[1].split("\n")[1:len(CASES) + 1]
    bad = 0
    for m in machines:
        diff = [(w, g) for w, g in zip(want, res[m], strict=True) if w != g]
        bad += len(diff)
        print(f"{m}: {len(want)} cases beside the HB-F1XD, {len(diff)} different")
        for w, g in diff: print(f"   want {w}\n   got  {g.split('  => ')[-1]}")
    sys.exit(1 if bad else 0)
