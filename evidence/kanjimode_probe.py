#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""kanjimode_probe.py -- the kanji text mode, CALL KANJI: what it and the screen statements after it set in the work area and the VDP.

    python3 evidence/kanjimode_probe.py MACHINE...    # the first machine's answers; those of the others only where they differ

Every case is one typed line, from SCREEN 0 with 40 characters and the function keys shown. The first line gives every variable, the next ones what is
different from it: LINLEN and CRTCNT are the characters on a line and the lines, CSRY and CSRX the cursor. VDP: registers 0 to 9; "=" is as in the first line.
CLEAN-ROOM: a typed line goes in; read back are work-area variables and the VDP's registers.
"""
import concurrent.futures, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
import probe_tmp  # noqa: E402,F401
BYTES = dict(SCRMOD=0xFCAF, OLDSCR=0xFCB0, LINL40=0xF3AE, LINL32=0xF3AF, LINLEN=0xF3B0, CRTCNT=0xF3B1, CNSDFG=0xF3DE, FORCLR=0xF3E9, BAKCLR=0xF3EA, BDRCLR=0xF3EB, CSRY=0xF3DC, CSRX=0xF3DD)
WORDS = dict(HIMEM=0xFC4A, MEMSIZ=0xF672, STKTOP=0xF674, TXTTAB=0xF676)
CASES = ('CALL KANJI0|SCREEN 1:CALL KANJI0|CALL KANJI0:CALL ANK|SCREEN 1:CALL KANJI0:CALL ANK|CALL KANJI0:SCREEN 0|CALL KANJI0:SCREEN 1|CALL KANJI0:SCREEN 5|CALL KANJI0:SCREEN 1:SCREEN 0|CALL KANJI0:WIDTH 20|'
         'CALL KANJI0:WIDTH 32|CALL KANJI0:WIDTH 33|CALL KANJI0:WIDTH 40|CALL KANJI0:WIDTH 64|CALL KANJI0:WIDTH 80|CALL KANJI0:WIDTH 26|CALL KANJI1:WIDTH 41|CALL KANJI1:WIDTH 80|CALL KANJI1:WIDTH 64|'
         'WIDTH 80:CALL KANJI0|WIDTH 80:CALL KANJI1|WIDTH 26:CALL KANJI0|WIDTH 32:CALL KANJI1|CALL KANJI2:WIDTH 80|CALL KANJI3:WIDTH 80|CALL KANJI0:CLS|CALL KANJI0:KEY OFF|KEY OFF:CALL KANJI0:|'
         'CALL KANJI0:KEY OFF:KEY ON|CALL KANJI0:LOCATE 5,5|CALL KANJI0:LOCATE 31,11|CALL KANJI0:LOCATE 5,12|CALL KANJI0:LOCATE 40,5|CALL KANJI0:COLOR 1,15,8|CALL KANJI0:COLOR 1,15,8:CLS|CALL KANJI0:CALL CLS|CALL KANJI0:CALL KANJI1|'
         'CALL KANJI0:CALL KANJI0|CALL KANJI0:CALL PALETTE|COLOR 1,15,8:CALL KANJI0:|CALL KANJI0:PRINT STRING$(31,65)+CHR$(136)+CHR$(159)+"B"|CALL KANJI0:PRINT STRING$(32,65)|CALL KANJI0:PRINT STRING$(30,65)+CHR$(136)+CHR$(159)+"B"|CALL KANJI0:PRINT CHR$(136);:PRINT CHR$(159);"B"|CALL KANJI0:PRINT CHR$(12);"A"|CALL KANJI0:PRINT CHR$(27);"Y";CHR$(35);CHR$(40);"A"|'
         'CALL KANJI0:SCREEN 5:PRINT 5|CALL KANJI0:SCREEN ,3|CALL KANJI0:CLEAR 200|CALL KANJI0:NEW|CALL KANJI0:MAXFILES=3|CALL KANJI0:SCREEN 0,0|CALL KANJI0:SCREEN 2:SCREEN 0|CALL KANJI0:WIDTH 1|CALL KANJI0:WIDTH 0'
         "|REM").split("|")
TCL = r"""
set save_settings_on_exit false
set throttle off
set ::f [open {%s} w]; set ::i 0
proc w {a} {expr {[debug read memory $a] + 256 * [debug read memory [expr {$a + 1}]]}}
proc rep {} { set r "R"; foreach {k a} {%s} {append r " $k=[debug read memory $a]"}; foreach {k a} {%s} {append r [format { %%s=%%04X} $k [w $a]]}
 append r " VDP"; for {set i 0} {$i < 10} {incr i} {append r [format { %%02X} [debug read {VDP regs} $i]]}; puts $::f $r
 incr ::i; if {$::i >= [llength $::c]} { puts $::f @@END; close $::f; exit }; reload %s {after time 0.2 {go 0}} }
proc go {k} { set c [lindex $::c $::i]
  if {$k >= [llength $c]} { after time 4 rep; return }
  if {[w 0xF3F8] != [w 0xF3FA]} { after time 0.1 "go $k"; return }
  set s {}; foreach b [lindex $c $k] { append s [format %%c $b] }; __key $s; after time 0.35 "go [expr {$k + 1}]" }
after time 13 {__key "\r"}
after time 16 {__key "SCREEN0:WIDTH40:KEYON\r"}
after time 18 {savestate %s; go 0}
"""


def part(job):
    machine, cases = job
    td = tempfile.mkdtemp(prefix="kanjimode_")
    st, out, script = os.path.basename(td), os.path.join(td, "o"), os.path.join(td, "s.tcl")
    with open(script, "w") as f:
        f.write(omsx_repl.key_proc() + "\nset ::c {}\n")
        for case in cases:
            b = (case + "\r").encode()
            f.write("lappend ::c {" + " ".join("{" + " ".join(map(str, b[k:k + 30])) + "}" for k in range(0, len(b), 30)) + "}\n")
        f.write(TCL % (out, " ".join(f"{k} {v}" for k, v in BYTES.items()), " ".join(f"{k} {v}" for k, v in WORDS.items()), st, st))
    text = omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none; set sound_driver null", "-script", script], out, 60)
    r = [x[2:] for x in text.split("\n") if x.startswith("R")]
    assert len(r) == len(cases), machine
    return r


def took(got, case):
    top = lambda c: int(got[c].split("HIMEM=")[1][:4], 16)
    return top("REM") - top(case)


def main():
    machines, n = sys.argv[1:], 4
    jobs = [(m, CASES[i::n]) for m in machines for i in range(n)]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        res = list(ex.map(part, jobs))
    got = {}
    for (m, cases), r in zip(jobs, res):
        got.setdefault(m, {}).update(zip(cases, r))
    print("# command: python3 evidence/kanjimode_probe.py " + " ".join(machines))
    first = got[machines[0]]
    base, bvdp = first[CASES[0]].split(" VDP ")
    for i, c in enumerate(CASES):
        h, v = first[c].split(" VDP ")
        print(f"{c}  =>  " + (" ".join(x for x, y in zip(h.split(), base.split()) if i == 0 or x != y) + (f" VDP {v}" if i == 0 or v != bvdp else "")).strip() or "=")
    print(f"# CALL KANJI0 takes {took(first, 'CALL KANJI0')} bytes")
    for m in machines[1:]:
        # where the memory ends depends on what else is in the machine: only what the mode takes of it counts
        same = lambda c, a: [x for x in a.split() if x.split("=")[0] not in WORDS] + [f"takes {took(got[m] if a is got[m][c] else first, c)}"]
        d = [c for c in CASES if same(c, got[m][c]) != same(c, first[c])]
        print(f"== {m}: {len(d)} of {len(CASES)} different")
        for c in d:
            a, b = same(c, first[c]), same(c, got[m][c])
            print(f"   {c}  =>  " + " ".join(y for x, y in zip(a, b) if x != y))


if __name__ == "__main__":
    main()
