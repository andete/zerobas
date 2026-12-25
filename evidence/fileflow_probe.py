#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The way a file statement takes: which published file hooks and tape calls it passes, in order, with A, D and E there.

    python3 evidence/fileflow_probe.py MACHINE...

The log starts at H.DIRD, the typed line's start; H.OUTD, H.ISFL and H.CRDO are left out. A call is NAME:AADDEE; `xN` after it: N times in a row. Then ` / ` and, at the end of the statement: PTRFIL as a file number (`-` none),
the first byte of blocks 0 and 1 (the mode), their byte 4 (the device), and FILNAM.

CLEAN-ROOM: typed lines in; calls at published entries, their registers and work-area cells out. No ROM byte is read.
"""
import os
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402

AT = dict(NOFO=0xFE58, NULO=0xFE5D, NTFL=0xFE62, MERG=0xFE67, SAVE=0xFE6C, BINS=0xFE71, BINL=0xFE76, FILE=0xFE7B, DGET=0xFE80, FILO=0xFE85,
          INDS=0xFE8A, RSLF=0xFE8F, SAVD=0xFE94, LOC=0xFE99, LOF=0xFE9E, EOF=0xFEA3, FPOS=0xFEA8, BAKU=0xFEAD, PARD=0xFEB2, NODE=0xFEB7,
          POSD=0xFEBC, DEVN=0xFEC1, GEND=0xFEC6, RUNC=0xFECB, CLEA=0xFED0, LOPD=0xFED5, STKE=0xFEDA,
          DSKC=0xFEEE, MAIN=0xFF0C, DIRD=0xFF11, FINI=0xFF16, FINE=0xFF1B, LIST=0xFF89, BUFL=0xFF8E, ERRO=0xFFB1,
          TAPION=0xE1, TAPIN=0xE4, TAPIOF=0xE7, TAPOON=0xEA, TAPOUT=0xED, TAPOOF=0xF0, CHPUT=0xA2, LPTOUT=0xA5)
DEVS = [("CRT", 'SAVE"CRT:"|OPEN"CRT:"FOR OUTPUT AS#1|PRINT#1,"X"|PRINT EOF(1)|CLOSE|OPEN"CRT:"FOR INPUT AS#1|LOAD"CRT:"|MERGE"CRT:"'),
        ("LPT", 'OPEN"LPT:"FOR OUTPUT AS#1|PRINT#1,"X"|PRINT LOC(1)|CLOSE#1|SAVE"LPT:",A|LOAD"LPT:"'),
        ("GRP", 'OPEN"GRP:"FOR OUTPUT AS#1|PRINT#1,"X"|CLOSE#1|SAVE"GRP:"|OPEN"GRP:"FOR INPUT AS#1'),
        ("CAS", 'SAVE"CAS:AB"|OPEN"CAS:CD"FOR OUTPUT AS#1|PRINT#1,"X"|CLOSE#1|CSAVE"EF"|BSAVE"CAS:GH",&HC000,&HC002|@play|LOAD"CAS:AB"|'
                'OPEN"CAS:CD"FOR INPUT AS#1|PRINT EOF(1)|INPUT#1,A$|PRINT EOF(1)|CLOSE#1|CLOAD"EF"|BLOAD"CAS:GH"|@play|MERGE"CAS:AB"|OPEN"CAS:"FOR APPEND AS#1'),
        ("DSK", 'SAVE"AB"|SAVE"AC",A|OPEN"CD"FOR OUTPUT AS#1|PRINT#1,"X"|CLOSE#1|BSAVE"GH",&HC000,&HC002|LOAD"AB"|LOAD"AC"|'
                'OPEN"CD"FOR INPUT AS#1|PRINT EOF(1)|INPUT#1,A$|PRINT LOF(1)|PRINT LOC(1)|CLOSE#1|BLOAD"GH"|MERGE"AC"|MERGE"AB"|RUN"AC"|LOAD"ZZ"'),
        ("BAD", 'LOAD"XYZ:A"|SAVE"XYZ:A"|OPEN"XYZ:A"FOR INPUT AS#1|LOAD""|SAVE""|LOAD"CAS:"+CHR$(1)|OPEN"CRT:"FOR OUTPUT AS#0|OPEN"CRT:"FOR OUTPUT AS#9')]
HEAD = """set renderer none; set sound_driver null; set throttle off
set f [open {%s} w]; fconfigure $f -buffering line; set log {}; set last {}; set n 0; set on 0
proc r8 {a} {debug read memory $a}
proc r16 {a} {expr {[r8 $a]+256*[r8 [expr {$a+1}]]}}
proc flush1 {} {global log last n; if {$n>0} {append log " $last"; if {$n>1} {append log "x$n"}}; set n 0; set last {}}
proc hit {name} {global last n on; if {!$on} return
 set k [format "%%s:%%02X%%04X" $name [reg A] [reg DE]]; if {$name in {CHPUT TAPIN TAPOUT LPTOUT INDS DSKC}} {set k $name}
 if {$k eq $last} {incr n} else {flush1; set last $k; set n 1}}
proc begin {} {global on log n last; set log {}; set n 0; set last {}; set on 1}
proc done {s} {global on log f; flush1; set on 0; set t [r16 0xF860]; set p [r16 0xF864]; set w -; set st {}
 for {set i 0} {$i<=[r8 0xF85F]&&$i<2} {incr i} {set b [r16 [expr {$t+2*$i}]]; if {$b==$p} {set w $i}; append st [format " %%02X.%%02X" [r8 $b] [r8 [expr {$b+4}]]]}
 set nm {}; for {set i 0} {$i<11} {incr i} {append nm [format %%02X [r8 [expr {0xF866+$i}]]]}
 set i [string first DIRD $log]; if {$i>=0} {set log " [string range $log $i end]"}; puts $f "$s |$log / $w$st $nm"}
"""


def base(machine, dev, lines):
    """the run's temporary files; a `.dsk` of this name made beforehand is the disk in the drive"""
    return probe_tmp.tmp(f"fileflow-{machine}-{dev}-{zlib.crc32(lines.encode()):08x}")


def run(job, head=HEAD, wait=22):
    machine, (dev, lines) = job
    out = base(machine, dev, lines)
    fast = machine.startswith("z")
    t = 8.0 if fast else 24.0
    s = [head % out] + ["debug set_bp %d {} {hit %s}" % (a, n) for n, a in AT.items()]
    typed = ["NEW", "10 A=1"]
    if dev == "LPT":
        s.append("after time 2 {set printerlogfilename {%s.prn}; catch {plug printerport logger}}" % out)
    if dev == "CAS":
        s.append("after time 2 {cassetteplayer new {%s.wav}}" % out)
    for l in typed + lines.split("|"):
        if l == "@play":
            s.append("after time %g {cassetteplayer insert {%s.wav}; cassetteplayer rewind; cassetteplayer play}" % (t, out))
            t += 1
            continue
        # the keyboard buffer takes 39 characters at a time; the log starts with the Return
        s.append("after time %g {type {%s}}" % (t, l))
        d = t + 0.1 * len(l) + 1
        s.append('after time %g {begin; type "\\r"}' % d)
        t = d + (wait if dev == "CAS" and "CAS:" in l + "CAS:" * l.startswith(("C", "PRINT#", "INPUT")) else 5 if dev == "DSK" else 2)
        s.append("after time %g {done {%s}}" % (t, l))
        t += 0.2
    s.append("after time %g {close $f; exit}" % (t + 0.5))
    open(out + ".tcl", "w").write("\n".join(s) + "\n")
    cmd = ["openmsx", "-machine", machine, "-script", out + ".tcl"]
    if dev == "DSK":
        if not os.path.exists(out + ".dsk"):
            os.makedirs(out + ".dsk")
        cmd[3:3] = ["-diska", out + ".dsk"]
    r = subprocess.run(omsx_preflight.guarded(cmd), capture_output=True, text=True, timeout=400)
    try:
        return [l.rstrip("\n") for l in open(out)][2:]
    except OSError:
        return ["no answer: " + r.stderr[-200:]]


def main(argv):
    # the disk only where there is a drive, which a machine without one answers itself
    jobs = [(m, d) for m in argv for d in DEVS if not (d[0] == "DSK" and m in ("Philips_VG_8020", "zerobas_MSX1_EU", "zerobas_MSX2_EU"))]
    with ThreadPoolExecutor(5) as ex:
        for (m, d), rows in zip(jobs, ex.map(run, jobs)):
            print(f"== {m} {d[0]}")
            for r in rows:
                print("  " + r)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
