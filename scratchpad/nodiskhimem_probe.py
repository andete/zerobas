#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-NODISKHIMEM (2026-12-02): WHEN does the CF-3300 take the last HIMEM piece ($DF93 -> $DE77) on a machine started
with NO disk? HIMEM ($FC4A), MEMSIZ ($F672) and STKTOP ($F674) -- work-area cells -- read at the prompt after each step:
    boot     started with the drive empty (20 s)
    files0   FILES with the drive still empty (the disk error answered by the prompt)
    insert   a disk put in (openMSX `diska`), nothing typed
    files1   FILES with the disk in
Both machines; RAM reads only. Black box: our disk image (disk/test720.dsk), typed keys.
    python3 -u scratchpad/nodiskhimem_probe.py [MACHINE ...]
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import omsx_preflight  # noqa: E402
os.environ["ZEROBAS_DATE_PROMPT"] = "keep"   # this probe measures the prompt: the harness must not answer it

SCR = ("if {[debug read memory 0xFCAF] == 0} {set b [expr {[debug read memory 0xF3B3] + 256*[debug read memory 0xF3B4]}]; set w 40} "
       "else {set b [expr {[debug read memory 0xF3BD] + 256*[debug read memory 0xF3BE]}]; set w 32}; "
       "binary scan [debug read_block VRAM $b [expr {$w*24}]] H* h; puts $f \"SCREEN $w $h\"; close $f; exit}")
machines = sys.argv[1:] or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
RD = ("[format {HIMEM=%04X MEMSIZ=%04X STKTOP=%04X} [expr {[peek 0xFC4A] + 256*[peek 0xFC4B]}] "
      "[expr {[peek 0xF672] + 256*[peek 0xF673]}] [expr {[peek 0xF674] + 256*[peek 0xF675]}]]")
for m in machines:
    td = tempfile.mkdtemp(prefix="ndh_")
    dsk = os.path.join(td, "d.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    out = os.path.join(td, "o.txt")
    tcl = ["set throttle off", f"set f [open {{{out}}} w]",
           f'after time 20 {{puts $f "boot   {RD}"; flush $f}}',
           'after time 21 {type "FILES\\r"}',
           # the empty drive's disk error may ask Abort / Retry on some machines: answer A after it
           'after time 30 {type "a"}',
           f'after time 34 {{puts $f "files0 {RD}"; flush $f}}',
           f'after time 35 {{diska {{{dsk}}}}}',
           f'after time 37 {{puts $f "insert {RD}"; flush $f}}',
           'after time 38 {type "FILES\\r"}',
           f'after time 46 {{puts $f "files1 {RD}"; flush $f}}',
           # a file written and read back with the disk in (the claim not taken: does the file area still work?)
           'after time 47 {type "OPEN\\"T.TXT\\" FOR OUTPUT AS 1:PRINT #1,\\"HELLO\\":CLOSE\\r"}',
           'after time 55 {type "OPEN\\"T.TXT\\" FOR INPUT AS 1:INPUT #1,A$:PRINT A$;FRE(\\"\\"):CLOSE\\r"}',
           f'after time 63 {{puts $f "file   {RD}"; ' + SCR]
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write("\n".join(tcl) + "\n")
    subprocess.run(omsx_preflight.guarded([shutil.which("openmsx") or "openmsx", "-machine", m, "-command",
                                           "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    print("==", m)
    for ln in (open(out).read().splitlines() if os.path.exists(out) else ["NO READING"]):
        if ln.startswith("SCREEN "):
            w, b = int(ln.split()[1]), bytes.fromhex(ln.split()[2])
            t = "".join(chr(c) if 32 <= c < 127 else " " for c in b)
            print("screen: " + " / ".join(r.strip() for r in (t[i:i + w] for i in range(0, len(t), w)) if r.strip())[-160:])
        else:
            print(ln)
