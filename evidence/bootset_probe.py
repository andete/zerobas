#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What an MSX2 does at the start with what SET TITLE, SET PASSWORD, SET PROMPT and SET SCREEN keep in the clock chip.

Each case types a statement, resets the machine (the clock chip keeps its memory), sends keys at fixed times and notes:
the background (palette entry 1 at 2.5 s, by name, since every logo has its own shades), and when the start goes on:
`at once`, `after the keys` or `never` (within 24 s). It goes on when the sub-ROM's SDFSCR ($0185) or SETSCR ($0189)
is called, the entries docs/msx2/index.md lists. The screen cases note the settings BASIC's prompt comes up with.
Block 3's nibbles can be changed before the reset, to see which of them count.

    python3 evidence/bootset_probe.py MACHINE...             measure
    python3 evidence/bootset_probe.py --check MACHINE...     compare with bootset_probe.out

CLEAN-ROOM: typed statements and keys in; the palette, the documented work area and the moment two published entries are
called out. No ROM byte is read.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402

X, Y, A, BS, RET, STOP, SELECT, SHIFT, F1, RIGHT = \
    (5, 32), (5, 64), (2, 64), (7, 32), (7, 128), (7, 16), (7, 64), (6, 1), (6, 32), (8, 128)
PW, T6 = 'SET PASSWORD "xy"', 'SET TITLE "ABCDEF"'


def keys(t, *ks):
    """each key 0.15 s down, one every 0.4 s from t on"""
    out = []
    for r, b in ks:
        out += [(t, f"keymatrixdown {r} {b}"), (round(t + 0.15, 2), f"keymatrixup {r} {b}")]
        t = round(t + 0.4, 2)
    return out


def held(t0, t1):
    return [(t0, "keymatrixdown 6 4; keymatrixdown 7 16"), (t1, "keymatrixup 6 4; keymatrixup 7 16")]


# name, statement, keys, changed nibbles (39 = block 3's first, 26 = block 2's)
CASES = [
    ("no title", 'SET TITLE ""', [], {}),
    ("a title of 3", 'SET TITLE "ABC",3', [], {}),
    ("a title of 3 and 3 spaces", 'SET TITLE "ABC   "', keys(14, X), {}),
    ("a title of 6, no key", T6, [], {}),
    ("a title of 6, a letter", T6, keys(14, X), {}),
    ("a title of 6, SHIFT", T6, keys(14, SHIFT), {}),
    ("a title of 6, F1", T6, keys(14, F1), {}),
    ("a title of 6, cursor right", T6, keys(14, RIGHT), {}),
    ("a title of 6, SELECT", T6, keys(14, SELECT), {}),
    ("a title of 6, STOP", T6, keys(14, STOP), {}),
    ("a title of 6, GRAPH and STOP held", T6, held(0.01, 9), {}),
    ("a title of 6, its third character 0", T6, [], {42: 0, 43: 0}),
    ("colour 1", T6 + ",1", [], {}),
    ("colour 2", T6 + ",2", [], {}),
    ("colour 3", T6 + ",3", [], {}),
    ("colour 4", T6 + ",4", [], {}),
    ("colour 3 without a title", "SET TITLE ,3", [], {}),
    ("colour 3 and a prompt", 'SET TITLE ,3:SET PROMPT "AB"', [], {}),
    ("a prompt of 6", 'SET PROMPT "ABCDEF"', [], {}),
    ("register 0 is 3", T6, [], {39: 3}),
    ("register 0 is 8", T6, [], {39: 8}),
    ("a title, block 2 without its mark", T6, [], {26: 3}),
    ("password, no key", PW, [], {}),
    ("password x y", PW, keys(12, X, Y, RET), {}),
    ("password x a BS y", PW, keys(12, X, A, BS, Y, RET), {}),
    ("password BS x y", PW, keys(12, BS, X, Y, RET), {}),
    ("password a RETURN x y", PW, keys(12, A, RET, X, Y, RET), {}),
    ("password x RETURN y", PW, keys(12, X, RET, Y, RET), {}),
    ("password x y a", PW, keys(12, X, Y, A, RET), {}),
    ("password empty, RETURN", 'SET PASSWORD ""', keys(12, RET), {}),
    ("password, GRAPH and STOP held from the start", PW, held(0.01, 4.5), {}),
    ("password, GRAPH and STOP later", PW, held(12, 13), {}),
    ("password, STOP held from the start", PW, [(0.01, "keymatrixdown 7 16"), (4.5, "keymatrixup 7 16")], {}),
    ("password, marks 1 0 0 0", PW, [], {40: 0, 41: 0, 42: 0}),
    ("password, marks 1 1 0 0", PW, [], {41: 0, 42: 0}),
    ("password, marks 1 1 2 0", PW, [], {42: 0}),
    ("password, block 2 without its mark", PW, [], {26: 3}),
    ("screen as it comes", "SET SCREEN", [], None),
    ("screen 0, width 30, colours", "SCREEN 0:WIDTH 30:COLOR 1,7,5:KEY OFF:SET SCREEN", [], None),
    ("screen 0, width 80", "SCREEN 0:WIDTH 80:SET SCREEN", [], None),
    ("screen 1, width 20", "SCREEN 1:WIDTH 20:SET SCREEN", [], None),
]

TCL = r"""
set renderer none; set sound_driver null; set throttle off
set f [open {%(out)s} w]; set on 0; set when never
proc insub {} { set e [debug read memory 0xFAF8]; expr {[catch {pc_in_slot [expr {$e&3}] [expr {($e>>2)&3}]} r]?0:$r} }
proc goes_on {} { set t [expr {[machine_info time]-$::t0}]; set ::on 0; set ::when [expr {$t<11.5?"at once":"after the keys"}]
  if {!%(screen)d} { after time 0.1 finish } }
proc finish {} { puts $::f "%(line)s"; close $::f; exit }
foreach a {0x185 0x189} { debug set_bp $a {$::on && [insub]} goes_on }
proc shade {} { set r [debug read {VDP palette} 2]; set g [debug read {VDP palette} 3]
  set b [expr {$r&15}]; set r [expr {$r>>4}]
  expr {$r>$b && $r>$g ? ($g>4?"orange":"red") : ($g>$b?"green":"blue")} }
proc m {a} { debug read memory $a }
after time %(boot)d { type {%(stmt)s}; after time 3 {type "\r"}; after time 5.5 {
  %(nib)s set t0 [machine_info time]; set on 1; reset
  after time 2.5 { set ::shade [shade] }
  %(keys)s
  after time %(end)d finish } }
"""
START = "$::when, $::shade"
SCREEN = ("mode [m 0xFCAF] width [m 0xF3B0] colours [m 0xF3E9],[m 0xF3EA],[m 0xF3EB] "
          "key line [expr {[m 0xF3DE]?1:0}] click [expr {[m 0xF3DB]?1:0}]")


def run(machine, case):
    name, stmt, ks, nib = case
    out = probe_tmp.tmp(f"bootset-{machine}-{CASES.index(case)}")
    with open(out + ".tcl", "w") as f:
        f.write(TCL % dict(out=out, boot=9 if machine.startswith("zerobas") else 24, stmt=stmt,
                           nib=" ".join("debug write {Real time clock SRAM} %d %d;" % n for n in (nib or {}).items()),
                           keys=" ".join("after time %s {%s};" % k for k in ks), line=SCREEN if nib is None else START,
                           screen=nib is None, end=16 if nib is None else 24))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-script", out + ".tcl"]),
                   capture_output=True, text=True, timeout=200)
    try:
        return open(out).read().strip()
    except OSError:
        return "no answer"


def main(argv):
    check = "--check" in argv
    machines = [a for a in argv if not a.startswith("--")]
    want = {}
    if check:
        for l in open(os.path.join(HERE, "bootset_probe.out")):
            if " | " in l and not l.startswith("#"):
                n, v = l.rstrip("\n").split(" | ")[:2]
                want[n.strip()] = v.strip().removesuffix(" (all)")
    bad = 0
    with ThreadPoolExecutor(5) as ex:
        got = list(ex.map(lambda a: run(*a), [(m, c) for c in CASES for m in machines]))
    if not check:
        print("# case | " + " | ".join(machines))
    for i, c in enumerate(CASES):
        row = got[i * len(machines):(i + 1) * len(machines)]
        if check:
            for m, v in zip(machines, row):
                if v != want.get(c[0]):
                    bad += 1
                    print(f"DIFF {m} {c[0]}: {v}, the references {want.get(c[0])}")
        else:
            print(f"{c[0]:46} | " + " | ".join(row if len(set(row)) > 1 else [f"{row[0]}" + (" (all)" if len(row) > 1 else "")]))
    if check:
        print(f"bootset: {len(CASES) * len(machines) - bad} of {len(CASES) * len(machines)} as the references")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
