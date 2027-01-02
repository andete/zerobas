#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The key click: which keys give one, how often, and what switches it off. CLIKSW ($F3DB), CLIKFL ($FBD9), port $AB.

Every key of the matrix is pressed alone and with SHIFT, CTRL, GRAPH, CODE and two pairs of these, while a short program of our own only waits with
interrupts on. Read each time: how many clicks (a write of $0F to port $AB) and how many characters stand in the key buffer. Then the cases below: a full
buffer, the switch, a key held, STOP, a trapped function key. On an original only the published cells, that port and the keys are used.

    python3 probes/bios/keyclick_probe.py [MACHINE...]              prints the record (default: the six originals)
    python3 probes/bios/keyclick_probe.py --check [MACHINE...]      our machines against the original of their generation
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib"))
import msxrun  # noqa: E402

RECORD = os.path.join(HERE, "..", "..", "evidence", "keyclick_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = {"zerobas_MSX1_EU": "Philips_VG_8020", "zerobas_MSX1_JP": "National_CF-3300", "zerobas_MSX2_EU": "Sony_HB-F700P", "zerobas_MSX2P_JP": "Panasonic_FS-A1WSX",
        "zerobas_MSXTR_JP": "Panasonic_FS-A1GT"}
MODS = {"alone": [], "SHIFT": [1], "CTRL": [2], "GRAPH": [4], "CODE": [16], "SHIFT+GRAPH": [1, 4], "SHIFT+CODE": [1, 16]}
KEYS = [(r, b) for r in range(11) for b in range(8) if not (r == 6 and b < 5)]
STEP = 0.075        # a key is down this long: more than the three frames between two scans
CASES = [
    ("a key", "kc_pr {{2 64}} .1"), ("two keys at once", "kc_pr {{2 64} {3 1}} .1"), ("a key held, not read", "kc_pr {{2 64}} 1"),
    ("the switch 0", "kc_poke 0xF3DB 0; kc_pr {{2 64}} .1"), ("the switch 2", "kc_poke 0xF3DB 2; kc_pr {{2 64}} .1"), ("the switch 128", "kc_poke 0xF3DB 128; kc_pr {{2 64}} .1"),
    ("the buffer full", "kc_poke 0xF3DB 1; kc_full; kc_pr {{2 64}} .1"), ("the buffer full, F1", "kc_full; kc_pr {{6 32}} .1"), ("the buffer full, STOP", "kc_full; kc_pr {{7 16}} .1"),
    ("the buffer full, CTRL+STOP", "kc_full; kc_pr {{6 2} {7 16}} .1"), ("CTRL+STOP", "kc_pr {{6 2} {7 16}} .1"), ("CAPS", "kc_pr {{6 8}} .1"),
    ("F1 with an empty text", "kc_poke 0xF87F 0; kc_pr {{6 32}} .1"),
]
TCL = r'''
set ::on 0; set ::clicks 0; set ::res {}; set ::up 0; set ::pulse {}
debug set_watchpoint write_io 0xAB {} {
  if {$::on} { if {$::wp_last_value==15} {incr ::clicks; set ::up [machine_info time]}
               if {$::wp_last_value==14 && $::up} {lappend ::pulse [expr {([machine_info time]-$::up)*1e6}]; set ::up 0} } }
proc kc_poke {a v} { debug write memory $a $v }
proc kc_cell {a} { expr {[debug read memory $a]+256*[debug read memory [expr {$a+1}]]} }
proc kc_clean {} { kc_poke 0xF3FA [debug read memory 0xF3F8]; kc_poke 0xF3FB [debug read memory 0xF3F9]; foreach c {0xFCAB 0xFCAC 0xFC9B} {kc_poke $c 0} }
proc kc_full {} { set p [expr {[kc_cell 0xF3F8]+1}]; if {$p==0xFC18} {set p 0xFBF0}; kc_poke 0xF3FA [expr {$p&255}]; kc_poke 0xF3FB [expr {$p>>8}] }
proc kc_typed {} { expr {([kc_cell 0xF3F8]-[kc_cell 0xF3FA]+40)%40} }
proc kc_start {} { kc_clean; set ::clicks 0; set ::on 1 }
proc kc_group {name mods keys rest} {
  foreach m $mods { keymatrixdown 6 $m }
  lappend ::res "| $name"
  after time STEP [list kc_next $mods $keys $rest] }
proc kc_next {mods keys rest} {
  if {[llength $keys]==0} { foreach m $mods { keymatrixup 6 $m }; after time STEP $rest; return }
  lassign [lindex $keys 0] r m; kc_start; keymatrixdown $r $m; after time STEP [list kc_done $mods $keys $rest] }
proc kc_done {mods keys rest} {
  lassign [lindex $keys 0] r m; lappend ::res $::clicks[expr {[kc_typed]>0 ? "t" : "-"}]; keymatrixup $r $m; kc_next $mods [lrange $keys 1 end] $rest }
proc kc_pr {ks hold} { set ::clicks 0; set ::on 1; foreach k $ks {keymatrixdown [lindex $k 0] [lindex $k 1]}; after time $hold [list kc_rel $ks] }
proc kc_rel {ks} { foreach k $ks {keymatrixup [lindex $k 0] [lindex $k 1]} }
proc kc_say {} { lappend ::res "| $::clicks"; kc_clean }
'''.replace("STEP", str(STEP))


def one(m):
    keys = " ".join(f"{{{r} {1 << b}}}" for r, b in KEYS)
    chain = "{set ::on 0; mr_note [join $::res { }]; mr_note \"P [lindex $::pulse 0]\"; mr_end}"
    for i, (_, c) in reversed(list(enumerate(CASES))):
        chain = "{%s; after time 1.3 {kc_say; eval %s}}" % (c, chain)
    for name, mods in reversed(MODS.items()):
        chain = "{kc_group {%s} {%s} {%s} %s}" % (name, " ".join(map(str, mods)), keys, chain)
    s = msxrun.session(m, ["", "SCREEN 0:KEY OFF", "POKE&HD000,&HFB:POKE&HD001,&H18", "POKE&HD002,&HFE:DEFUSR=&HD000", "!after time 1 " + chain, "?USR(0)"],
                       silent=120, limit=140, before=TCL)
    got = str(s.notes)
    parts = [x.strip() for x in re.split(r"\|", got.split("P ")[0])[1:]]
    out = []
    for name, p in zip(MODS, parts):
        v = p[len(name):].split()
        if len(v) != len(KEYS):
            raise SystemExit(f"{m}: {name}: {len(v)} answers for {len(KEYS)} keys")
        per = {}
        for (r, b), x in zip(KEYS, v):
            per.setdefault(x, []).append(f"{r}.{b}")
        out.append(f"{name}: " + "; ".join(f"{what} {len(per.get(k, []))}" + ("" if k == "1t" else " " + " ".join(per.get(k, []))).rstrip()
                                           for k, what in (("1t", "types and clicks"), ("1-", "clicks only"), ("0t", "types without a click"), ("0-", "neither"))))
        odd = {k for k in per} - {"1t", "1-", "0t", "0-"}
        if odd:
            out[-1] += f"; MORE THAN ONE CLICK {sorted(odd)}"      # (never seen)
    for (name, _), p in zip(CASES, parts[len(MODS):]):
        out.append(f"{name}: {p.split()[0]}")
    a = msxrun.session(m, ["", "SCREEN 0:KEY OFF", "10 ON KEY GOSUB 50:KEY(1) ON", "20 GOTO 20", "50 CLIK=1:RETURN", "RUN",
                           "!kc_pr {{6 32}} .1; after time .5 {mr_note $::clicks; mr_end}"], silent=3, limit=60, before=TCL)
    out.append(f"F1 with a trap: {str(a.notes).strip()[-3:].strip(chr(39) + '[]() ')}")
    out.append(f"the output is up for {round(float(re.search(r'P ([0-9.]+)', got)[1]), -1):.0f} microseconds")
    return m, out


def states(line):
    """a line of the keys as {key: (it types, it clicks)}; a key that is not named does both"""
    out = {}
    for part, v in zip(line.split(": ", 1)[1].split("; ")[1:4], ((False, True), (True, False), (False, False))):
        out.update((k, v) for k in re.findall(r"\d+\.\d", part))
    return out


def same(a, b):
    """The same click? A key that types on one of the two only (another country's keyboard, or three keys down on a real matrix) clicks there only."""
    if "types and clicks" not in a:
        return a == b or a.startswith("the output is up")
    x, y = states(a), states(b)
    pairs = [(x.get(k, (True, True)), y.get(k, (True, True))) for k in {**x, **y}]
    return "MORE" not in b and all(p == q or p[0] != q[0] and (p[0] <= p[1] and q[0] <= q[1]) for p, q in pairs)


def main(argv):
    check = "--check" in argv
    ms = [a for a in argv if not a.startswith("--")] or (list(OURS) if check else REFS)
    with ThreadPoolExecutor(6) as ex:
        got = dict(ex.map(one, ms))
    if not check:
        print("# command: python3 probes/bios/keyclick_probe.py " + " ".join(argv) + "\n# a key is ROW.BIT of the keyboard matrix")
        for m in ms:
            print(f"\n== {m}\n" + "\n".join(got[m]))
        return 0
    want = {b.split("\n", 1)[0]: b.strip().split("\n")[1:] for b in open(RECORD).read().split("\n== ")[1:]}
    bad = 0
    for m in ms:
        w = want[OURS[m]]
        diff = [(a, b) for a, b in zip(w, got[m]) if not same(a, b)]
        print(f"{m}: {len(w) - len(diff)} of {len(w)} as on the {OURS[m]}")
        for a, b in diff:
            print(f"   original: {a}\n   zerobas:  {b}")
        bad += len(diff)
    return bad > 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
