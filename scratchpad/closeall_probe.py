#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Joost 2026-12-01: "do you think doing a save load or merge closes all file descriptors?" -- measured, both machines.
Per statement V: OPEN "F.TXT" FOR OUTPUT AS #1, then V, then PRINT #1,"Z" (an error if V closed #1), then CLOSE,
reopen F.TXT for input and POKE its LOF into $C000 + k ("Z" CR LF + the EOF mark = 4: #1 survived V; less: V
closed it first; 255 = the result line never ran), and the screen after each verb. The cells are read from RAM at the end.
Statements: tokenised SAVE, SAVE ,A, tokenised LOAD, ASCII LOAD, MERGE, BSAVE, BLOAD, RUN (control: closes).
    python3 -u scratchpad/closeall_probe.py [MACHINE ...]
"""
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib")]
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402

machines = sys.argv[1:] or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
VERBS = [("SAVE", 'SAVE "P.BAS"'), ("SAVE,A", 'SAVE "A.BAS",A'), ("LOAD", 'LOAD "P.BAS"'),
         ("LOAD ascii", 'LOAD "A.BAS"'), ("MERGE", 'MERGE "A.BAS"'), ("BSAVE", 'BSAVE "B.BIN",&HC100,&HC10F'),
         ("BLOAD", 'BLOAD "B.BIN"'), ("RUN", "RUN")]
LINES = ["10 REM X", 'SAVE "P.BAS"', 'SAVE "A.BAS",A', 'BSAVE "B.BIN",&HC100,&HC10F',
         "FOR I=0 TO 15:POKE &HC000+I,255:NEXT"]
for k, (_, v) in enumerate(VERBS):
    LINES += ['OPEN "F.TXT" FOR OUTPUT AS #1', v, 'PRINT #1,"Z"',
              f'CLOSE:OPEN "F.TXT" FOR INPUT AS #1:POKE &HC000+{k},LOF(1):CLOSE']
GAP = 12   # emulated seconds per typed line (4 s dropped keys while a disk statement ran, 2026-12-01)


def esc(s):
    return s.replace('"', '\\"').replace("$", "\\$").replace("[", "\\[").replace("]", "\\]")


for m in machines:
    td = tempfile.mkdtemp(prefix="closeall_", dir=probe_tmp.tmp(""))
    dsk = os.path.join(td, "d.dsk")
    shutil.copyfile(os.path.join(REPO, "disk", "test720.dsk"), dsk)
    fl = os.path.join(td, "out.txt")
    tcl = ["set throttle off", f"set ::fl [open {{{fl}}} w]", 'after time 14 { type "\\r" }']
    t = 20
    for i, ln in enumerate(LINES):
        tcl.append(f'after time {t} {{ type "{esc(ln)}\\r" }}')
        t += GAP
        if i >= 5 and (i - 5) % 4 == 3:   # after each verb's result line: the screen's last rows
            tcl.append(f"after time {t - 0.5} {{ if {{[debug read memory 0xFCAF] == 0}} {{set b [expr {{[debug read memory 0xF3B3] + 256*[debug read memory 0xF3B4]}}]; set w 40}} "
                       f"else {{set b [expr {{[debug read memory 0xF3BD] + 256*[debug read memory 0xF3BE]}}]; set w 32}}; "
                       f"binary scan [debug read_block VRAM $b [expr {{$w*24}}]] H* h; puts $::fl \"SCREEN {(i - 5) // 4} $w $h\" }}")
    tcl.append(f"after time {t + 4} {{ binary scan [debug read_block memory 0xC000 {len(VERBS)}] H* h; "
               "puts $::fl \"CELLS $h\"; close $::fl; exit }")
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write("\n".join(tcl))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
    print(f"== {m}")
    h = ""
    if os.path.exists(fl):
        for ln in open(fl).read().splitlines():
            if ln.startswith("CELLS "):
                h = ln.split()[1]
    if not h:
        print("   NO READING")
        continue
    scr = {}
    for ln in open(fl).read().splitlines():
        if ln.startswith("SCREEN "):
            _, k, w, hx = ln.split()
            b = bytes.fromhex(hx)
            txt = "".join(chr(c) if 32 <= c < 127 else " " for c in b)
            rows = [txt[i:i + int(w)].strip() for i in range(0, len(txt), int(w))]
            scr[int(k)] = " / ".join(r for r in rows if r)[-260:]
    for k, (name, _) in enumerate(VERBS):
        v = int(h[2 * k:2 * k + 2], 16)
        tail = scr.get(k, "?")
        verdict = ("INVALID (a typed line was garbled)" if "Syntax error" in tail.split(VERBS[k][1][:4])[-1]
                   or tail.count("Syntax error") else "#1 KEPT OPEN" if v == 4 else "#1 CLOSED" if v < 4 else "NO RESULT")
        print(f"   {name:11s} LOF={v:3d}  {verdict:36s} screen tail: {tail[-200:]}")
