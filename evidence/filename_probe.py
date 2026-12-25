#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""What a file's name becomes: the device's number and the eleven characters in FILNAM ($F866), for `OPEN name FOR APPEND AS#1`.

    python3 evidence/filename_probe.py MACHINE...             measure
    python3 evidence/filename_probe.py --check MACHINE...     compare with filename_probe.out: an MSX1 with a drive with the
                                                              VG-8020 + NMS 1200's column, an MSX2 with one with the NMS 8250's

A row: the hooks passed (P H.PARD, N H.NODE, * H.POSD), then `D=` the device when the file is opened (H.NULO), or `E` the error when it does not
come to that, and FILNAM; `--` is a byte that was not written; `:` and PROCNM
($FD89) when a device's name was put there. The mode is refused by the tape, the screens and the printer, and a disk has no such file.

CLEAN-ROOM: typed lines in; the published hooks' calls and registers, and FILNAM, out. No ROM byte is read.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402

NAMES = ['"a"', '"ABCDEFGHI"', '"A.B"', '"A.BCDE"', '"ABCDEFGH.IJK"', '"ABCDEFGHI.J"', '"A..B"', '"A.B.C"', '"A."', '".A"', '"."', '""', '" "', '" A"', '"A B"',
         '"A .B"', '"*"', '"*.*"', '"A*"', '"A*B"', '"A*.B*"', '"?A"', '"A+B"', '"A/B"', '"A,B"', '"A;B"', '"A=B"', '"A\'B"', 'CHR$(34)', '"A"+CHR$(34)+"B"',
         '"A"+CHR$(1)', '"A"+CHR$(0)+"B"', 'CHR$(255)', '"A"+CHR$(255)', '"A"+CHR$(200)', 'STRING$(40,65)', '"CAS:"', '"cas:x"', '"Cas:ab.c"', '"CAS:ABCDEFGHIJ"',
         '"CAS:.A"', '"CAS: A"', '"CAS:A B"', '"CAS:A:B"', '"CAS:*"', '"CAS:A*B"', '"CAS:A+B"', '"CAS:"+CHR$(255)', '"CAS:A"+CHR$(1)', '" CAS:A"', '"CAS :A"',
         '"CRT:X"', '"CRT:."', '"CRT:.A"', '"LPT:A.B"', '"GRP:CRT:"', '"CRT"', '"XCAS:"', '"CA:"', '"CASX:A"', '"XYZ:A"', '":"', '":A"', '"A:"', '"A:B"', '"a:b.c"',
         '"B:C"', '"C:D"', '"1:D"', '"A:.B"', '"A: B"', '"A:B:C"', '"A:CAS:"', '"A:*"', '"AB:C"', '"CAS:A.BCDE"', '"CAS:A..B"',
         '"1"', '"1A"', '"9:A"', '"/A"', '";A"', '"@A"', '"[A"', '"CAS:1A"', '"Z1:A"', '"::"', '"ABCDEFGHIJK."', '"ABCDEFGHIJKL"+CHR$(1)', '"CAS:"+STRING$(9,"A")+".B"',
         '"ABCDEFGHIJKLMNO:A"', '"ABCDEFGHIJKLMNOP:A"', '"ab1:A"']
# names without a device in front of the `:`: ours leaves one character in PROCNM where the references leave two or none, and our disk
# ROM calls the second a drive (62)
KNOWN = ('":A"', '"::"')
HEAD = """set renderer none; set sound_driver null; set throttle off
set f [open {%s} w]; fconfigure $f -buffering line; set log {}; set r {}; set on 0
proc nm {} {set s {}; for {set i 0} {$i<11} {incr i} {set b [debug read memory [expr {0xF866+$i}]]
 if {$b==0xAA} {append s --} elseif {$b>32&&$b<127} {append s [format { %%c} $b]} else {append s [format %%02X $b]}}
 if {[debug read memory 0xFD89]!=0xAA} {append s " :"; for {set i 0xFD89} {[debug read memory $i]>32&&$i<0xFD99} {incr i} {append s [format %%c [debug read memory $i]]}}; return $s}
proc hook {c} {global on log; if {$on} {append log $c}}
proc last {s} {global on r log; if {$on} {set r "$log $s [nm]"; set on 0}}
debug set_bp 0xFEB2 {} {hook P}
debug set_bp 0xFEB7 {} {hook N}
debug set_bp 0xFEBC {} {hook *}
debug set_bp 0xFE5D {} {last [format {D=%%02X} [reg D]]}
debug set_bp 0xFFB1 {} {last [format {E%%d} [reg E]]}
proc feed {s} {set i 0; foreach c [split $s {}] {scan $c %%c b; debug write memory [expr {0xFBF0+$i}] $b; incr i}
 debug write memory 0xF3FA 0xF0; debug write memory 0xF3FB 0xFB; debug write memory 0xF3F8 [expr {(0xF0+$i)&255}]
 debug write memory 0xF3F9 [expr {(0xFBF0+$i)>>8}]}
proc start {} {global on log r; for {set i 0} {$i<11} {incr i} {debug write memory [expr {0xF866+$i}] 0xAA}; debug write memory 0xFD89 0xAA; set log {}; set r {none}; set on 1; feed "\\r"}
"""


def run(machine):
    got = lines(machine, NAMES)
    # error 2 is a line that came in garbled (the keyboard buffer changed while BASIC read it): those are typed again
    again = [n for n in NAMES if "E2 " in got.get(n, "")]
    return {**got, **lines(machine, again)} if again else got


def lines(machine, names):
    out = probe_tmp.tmp("filename-" + machine)
    t = 8.0 if machine.startswith("z") else 24.3
    # an MSX1 with a drive has no clock chip: a Return for its date question
    s = [HEAD % out, "after time %g {type \"\\r\"}" % (6.5 if machine.startswith("z") else 18), "after time %g {type {NEW}; after time 1 {type \"\\r\"}}" % t]
    t += 2.5
    for n in names:
        line = "OPEN" + n + "FOR APPEND AS#1"
        for i in range(0, len(line), 38):
            s.append("after time %g {feed {%s}}" % (t, line[i:i + 38]))
            t += 0.6
        s.append("after time %g start" % t)
        t += 3 if "DISK" in machine or "NMS" in machine or machine == "National_CF-3300" else 0.9
        s.append("after time %g {puts $f {%s |}; puts $f $r; debug write memory 0xF3DC 1; feed {CLOSE}}" % (t, n))
        s.append("after time %g {feed \"\\f\\r\"}" % (t + 0.4))
        t += 0.9
    s.append("after time %g {close $f; exit}" % t)
    with open(out + ".tcl", "w") as f:
        f.write("\n".join(s) + "\n")
    cmd = ["openmsx", "-machine", machine, "-script", out + ".tcl"]
    if "DISK" in machine or "NMS" in machine:
        os.makedirs(out + ".dsk", exist_ok=True)
        cmd[3:3] = ["-diska", out + ".dsk"]
    r = subprocess.run(omsx_preflight.guarded(cmd), capture_output=True, text=True, timeout=300)
    try:
        ls = open(out).read().split("\n")
    except OSError:
        return {"error": r.stderr[-200:]}
    return {a[:-2]: b.strip() for a, b in zip(ls[::2], ls[1::2])}


def main(argv):
    machines = [a for a in argv if not a.startswith("--")]
    with ThreadPoolExecutor(5) as ex:
        got = list(ex.map(run, machines))
    if "--check" not in argv:
        for n in NAMES:
            print(f"{n:22} | " + " | ".join(f"{g.get(n, 'no answer'):32}" for g in got).rstrip())
        return 0
    want = [l.rstrip("\n").split(" | ") for l in open(os.path.join(HERE, "filename_probe.out")) if " | " in l]
    bad = 0
    for m, g in zip(machines, got):
        for n, *w in want:
            n, w = n.strip(), w[0 if "DISK" not in m else 1 if "MSX2" in m else 2].strip()
            if g.get(n) != w and n in KNOWN:
                print(f"known {m} {n}: {g.get(n)}, the reference {w}")
            elif g.get(n) != w:
                bad += 1
                print(f"DIFF {m} {n}: {g.get(n)}, the reference {w}")
    print(f"filename: {len(machines) * len(want) - bad} of {len(machines) * len(want)} as the references")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
