#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW step 3 S0 / M2 (2026-12-01): what does the CF-3300 do with a DIRTY FAT image at a mount more than 2 s
later? Disk BASIC: OPEN a file and PRINT# ~8 KB (clusters allocated, no CLOSE: the FAT changed in RAM only), wait, then
DSKF(0) (a mount), wait, then CLOSE. Every WD2793 command in order -- its register VALUES (command, track, sector)
and the phase byte at $C000 (our POKE) -- so the FAT's reads and writes show where they happen. Clean room: I/O
register values and our own RAM marker; no PC, no ROM byte.
    python3 -u scratchpad/m2dirty_probe.py [MACHINE ...]
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "probes", "disk")]
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

machines = sys.argv[1:] or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
PROG = b"10 REM\r\n\x1a"
TYPED = ['POKE &HC000,1:OPEN "M.TXT" FOR OUTPUT AS #1:FOR I=1 TO 40:PRINT #1,STRING$(200,65):NEXT',
         'POKE &HC000,2', 'POKE &HC000,3:PRINT DSKF(0)', 'POKE &HC000,4', 'POKE &HC000,5:CLOSE', "POKE &HC000,6"]
AT = [20, 120, 130, 160, 170, 200]   # 10 s between the PRINT#s' end and DSKF: well past the 2 s rule
END = 220


def esc(s):
    return s.replace('"', '\\"').replace("$", "\\$").replace("[", "\\[").replace("]", "\\]")


for m in machines:
    td = tempfile.mkdtemp(prefix="fdcchan_", dir=probe_tmp.tmp(""))
    dsk = os.path.join(td, "d.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    img = bytearray(open(dsk, "rb").read())
    fat12_add(img, "B", "BAS", PROG)
    open(dsk, "wb").write(img)
    fl = os.path.join(td, "out.txt")
    tcl = ["set throttle off", f"set ::fl [open {{{fl}}} w]", "array set ::fc {}", "array set ::t0 {}",
           "array set ::t1 {}", "set ::seq {}",
           "debug set_watchpoint write_mem 0x7FB8 {} { set v $::wp_last_value; set p [debug read memory 0xC000]; "
           "set k [expr {$v >= 0x80 && $v < 0xA0 ? {R} : $v >= 0xA0 && $v < 0xC0 ? {W} : {O}}]; "
           "lappend ::seq \"$p:$k:[peek 0x7FB9]:[peek 0x7FBA]:[format %.2f [machine_info time]]\"; "
           "if {[info exists ::fc($p,$k)]} {incr ::fc($p,$k)} else {set ::fc($p,$k) 1}; "
           "set t [machine_info time]; if {![info exists ::t0($p)]} {set ::t0($p) $t}; set ::t1($p) $t }",
           "debug set_watchpoint write_mem 0xC000 {} { puts $::fl \"MARK $::wp_last_value [machine_info time]\" }",
           'after time 14 { type "\\r" }']
    for a, line in zip(AT, TYPED):
        tcl.append(f'after time {a} {{ type "{esc(line)}\\r" }}')
    tcl.append(f"after time {END} {{ foreach k [lsort [array names ::fc]] {{ puts $::fl \"FDC $k $::fc($k)\" }}; "
               "foreach p [lsort [array names ::t0]] { puts $::fl \"SPAN $p $::t0($p) $::t1($p)\" }; "
               "puts $::fl \"SEQ $::seq\"; "
               "if {[debug read memory 0xFCAF] == 0} {set b [expr {[debug read memory 0xF3B3] + 256*[debug read memory 0xF3B4]}]; set w 40} "
               "else {set b [expr {[debug read memory 0xF3BD] + 256*[debug read memory 0xF3BE]}]; set w 32}; "
               "binary scan [debug read_block VRAM $b [expr {$w*24}]] H* h; puts $::fl \"SCREEN $w $h\"; "
               "close $::fl; exit }")
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write("\n".join(tcl))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1800)
    print(f"== {m}   (log {td})")
    if not os.path.exists(fl):
        print("   NO READING")
        continue
    for ln in open(fl).read().splitlines():
        if ln.startswith("SCREEN "):
            w, b = int(ln.split()[1]), bytes.fromhex(ln.split()[2])
            txt = "".join(chr(c) if 32 <= c < 127 else " " for c in b)
            print("   screen: " + " / ".join(r.strip() for r in (txt[i:i + w] for i in range(0, len(txt), w)) if r.strip()))
        elif ln.startswith("SEQ "):
            runs = []
            for e in ln.split()[1:]:
                p, k, trk, sc, t = e.split(":")
                if k == "O":
                    continue
                area = "FAT" if trk == "0" and 2 <= int(sc) <= 7 else "T0" if trk == "0" else "D"
                key = (p, k, area)
                if runs and runs[-1][0] == key:
                    runs[-1][1] += 1
                    runs[-1][2].append(sc if area != "D" else "")
                else:
                    runs.append([key, 1, [sc if area != "D" else ""], t])
            for (p, k, area), n, secs, t in runs:
                ss = ",".join(x for x in secs if x)
                print(f"   phase {p} {k} {area:3s} x{n:<3d} @{t}" + (f" [{ss}]" if ss else ""))
        elif not ln.startswith("FDC "):
            print("   " + ln)
