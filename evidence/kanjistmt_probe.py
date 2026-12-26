#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""kanjistmt_probe.py -- the kanji statements of BASIC: which a machine knows, their answers and errors, with and without CALL KANJI before them.

    python3 evidence/kanjistmt_probe.py MACHINE...

Each statement stands alone in line 15 of a small program that leaves in RAM: the error (0: none), A, A$ and CSRLIN. The kanji screen is a graphics screen, so
the text screen cannot tell. "stopped" is a program that ended at the statement: CALL KANJI clears the variables and ON ERROR, so an error after it stops.
CLEAN-ROOM: typed lines go in; read back are the bytes our own program put at $C000.
"""
import concurrent.futures, os, re, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
STMTS = """CALL KANJI|CALL KANJI0|CALL KANJI1|CALL KANJI2|CALL KANJI3|CALL KANJI4|CALL KANJI(0)|CALL ANK|CALL CLS|CALL AKCNV(A$,"A")|CALL KACNV(A$,"A")|CALL JIS(A$,"A")|CALL SJIS(A$,"A")
CALL KEXT(A$,"A",0)|CALL KEXT(A$,"A",1)|CALL KEXT(A$,"A",2)|CALL KINSTR(A,"AB","B")|CALL KINSTR(A,2,"ABAB","A")|CALL KLEN(A,"AB")|CALL KLEN(A,"AB",0)|CALL KLEN(A,"AB",1)|CALL KLEN(A,"AB",2)
CALL KLEN(A,"AB",3)|CALL KMID(A$,"ABC",2)|CALL KMID(A$,"ABC",2,1)|CALL KNJ(A$,"2121")|CALL KNJ(A$,"3021")|CALL KTYPE(A,"A",1)|CALL KTYPE(A,"A",2)|CALL PALETTE|CALL PALETTE(1,2,3,4)
CALL PALETTE(16,2,3,4)|CALL KLEN(A)|CALL KLEN|CALL KLEN(B$,"A")|CALL KACNV(A,"A")|CALL AKCNV(A$,1)|SCREEN 0|SCREEN 1|SCREEN 5|WIDTH 40|WIDTH 80|WIDTH 26|CLS|LOCATE 5,5""".replace("\n", "|").split("|")
PUTS = """PUT KANJI,8481|PUT KANJI(0,0),8481|PUT KANJI(0,0),&H3021|PUT KANJI(0,0),&H3021,15|PUT KANJI(0,0),&H3021,16|PUT KANJI(0,0),&H3021,15,XOR|PUT KANJI(0,0),&H3021,15,TPSET
PUT KANJI(0,0),&H3021,15,PSET,0|PUT KANJI(0,0),&H3021,15,PSET,1|PUT KANJI(0,0),&H3021,15,PSET,2|PUT KANJI(0,0),&H3021,15,PSET,3|PUT KANJI(0,0),&H3021,,,1|PUT KANJI STEP(1,1),&H3021
PUT KANJI(0,0),0|PUT KANJI(0,0),&H2020|PUT KANJI(0,0),&H7F7F|PUT KANJI(0,0),&H5021|PUT KANJI(0,0)|PUT KANJI|PUT KANJI(0,0),\"A\"""".replace("\n", "|").split("|")
CASES = [s for s in STMTS] + ["CALL KANJI:" + s for s in STMTS] + ["SCREEN 5:" + s for s in PUTS] + [f"SCREEN {m}:PUT KANJI(0,0),&H3021" for m in "0 1 2 3 4 6 7 8 10 11 12".split()]
PROG = ["10 POKE &HC000,1:ON ERROR GOTO 90:E=99", "15 %s", "20 POKE &HC001,E:POKE &HC002,A AND 255:POKE &HC003,LEN(A$)", "30 POKE &HC004,CSRLIN:I=0",
        "40 IF I<LEN(A$) THEN I=I+1:POKE &HC004+I,ASC(MID$(A$,I)):GOTO 40", "50 POKE &HC000,3:END", "90 E=ERR:RESUME 20", "RUN"]
PARTS = 4
TCL = r"""
set throttle off
set ::f [open {%s} w]; set ::i 0
proc empty {} { expr {[debug read memory 0xF3F8] == [debug read memory 0xF3FA] && [debug read memory 0xF3F9] == [debug read memory 0xF3FB]} }
proc go {k} { set c [lindex $::c $::i]
  if {$k >= [llength $c]} { after time 2.5 cap; return }
  if {![empty]} { after time 0.1 "go $k"; return }
  set s {}; foreach b [lindex $c $k] { append s [format %%c $b] }; __key $s; after time 0.35 "go [expr {$k + 1}]" }
proc cap {} { set r {}; for {set j 0} {$j < 24} {incr j} { append r [format %%02X [debug read memory [expr {0xC000 + $j}]]] }; puts $::f $r
  incr ::i; if {$::i >= [llength $::c]} { puts $::f "@@END"; close $::f; exit }; loadstate %s; after time 0.2 {go 0} }
after time 13 {__key "\r"}
after time 17 {__key "CLEAR 200,&HC000:KEY OFF\r"}
after time 19 {savestate %s; go 0}
"""


def part(job):
    machine, cases = job
    td = tempfile.mkdtemp(prefix="kanjistmt_")
    st, out, script = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl")
    with open(script, "w") as f:
        f.write(omsx_repl.key_proc() + "\nset ::c {}\n")
        for case in cases:
            keys = [b[i:i + 30] for b in ((x.replace("%s", case) + "\r").encode() for x in PROG) for i in range(0, len(b), 30)]
            f.write("lappend ::c {" + " ".join("{" + " ".join(map(str, k)) + "}" for k in keys) + "}\n")
        f.write(TCL % (out, st, st))
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none; set sound_driver null", "-script", script], out, 300)
    got = []
    for r in (bytes.fromhex(x) for x in text.split()):
        cleared = r[1] == 0
        got.append("stopped" if r[0] != 3 else ("" if r[1] in (99, 0) else f"error {r[1]} ") + f"A={r[2]} A$={r[5:5 + min(r[3], 19)].hex() or '-'} CSRLIN={r[4]}" + (", variables cleared" if cleared else ""))
    assert len(got) == len(cases), machine
    return got


if __name__ == "__main__":
    machines = sys.argv[1:]
    res = {}
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        jobs = {m: [ex.submit(part, (m, CASES[i::PARTS])) for i in range(PARTS)] for m in machines}
        for m in machines:
            res[m] = [""] * len(CASES)
            for i, j in enumerate(jobs[m]): res[m][i::PARTS] = j.result()
    print("# command: python3 evidence/kanjistmt_probe.py " + " ".join(machines))
    print("# error: the number; A$ in hex. A line with one answer: all machines agree")
    for i, c in enumerate(CASES):
        a = [res[m][i] for m in machines]
        print(f"{c}  => {a[0]}" if len(set(a)) == 1 else c + "".join(f"\n     {m}: {x}" for m, x in zip(machines, a, strict=True)))
