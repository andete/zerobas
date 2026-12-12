#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-CTLOUTPUT (1): Ctrl-C and Ctrl-S typed WHILE `TYPE` prints, at A>, on each machine (2026-12-02).

A copy of ~/Documents/msx/msx/disks/test.dsk gets BIG.TXT (200 numbered lines). Driven by disk_probe_dossession's own
Tcl; the step `long` types `TYPE BIG.TXT`, and, per VARIANT, one second later:
    none    nothing -- the control: how long the whole TYPE takes
    ctrlc   Ctrl-C (CTRL held in the key matrix, row 6 bit 1, around `c`)
    ctrls   Ctrl-S, then a SPACE three seconds after it
CTL_AT=S moves the first key to S seconds after the Enter (the default 1.0 lands during the file READ on zerobas,
where its masked interrupts lose keys -- D-FDCDI; 8 lands while the lines print on both). Scored: emulated seconds from the step's Enter to the next A> (the session's own prompt test), and the screen's last
rows there. Black box: typed keys in, the screen out.
    python3 -u scratchpad/ctlout_probe.py [VARIANT ...] [-- MACHINE ...]
"""
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import disk_probe_dossession as D  # noqa: E402
import omsx_preflight  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

args = sys.argv[1:]
machines = ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
if "--" in args:
    machines = args[args.index("--") + 1:]
    args = args[:args.index("--")]
variants = args or ["none", "ctrlc", "ctrls"]
INJECT = {
    "none": "",
    "ctrlc": "after time 1.0 {keymatrixdown 6 2; after time 0.1 {type c}; after time 0.5 {keymatrixup 6 2}}",
    "ctrls": "after time 1.0 {keymatrixdown 6 2; after time 0.1 {type s}; after time 0.5 {keymatrixup 6 2}}; "
             "after time 4.0 {type { }}",
    # round 2 (the details a fix depends on): Ctrl-S then Ctrl-C; a plain letter during the output (kept for the
    # next line, or eaten?); Ctrl-S then a letter (the resuming key eaten, or kept?)
    "ctrlsc": "after time 1.0 {keymatrixdown 6 2; after time 0.1 {type s}; after time 0.5 {keymatrixup 6 2}}; "
              "after time 4.0 {keymatrixdown 6 2; after time 0.1 {type c}; after time 0.5 {keymatrixup 6 2}}",
    "letter": "after time 1.0 {type x}",
    # zerobas only: conout_body's callers during the TYPE, by return address (our own ROM's entry; no reference PC)
    "trace": "set ::rets [dict create]; debug set_bp 0x7BCF {} {dict incr ::rets [format %04X [expr {[peek [reg SP]] + 256*[peek [expr {[reg SP]+1}]]}]]}; after time 15 {set f [open /tmp/zerobas/ctlout_rets.txt w]; puts $f $::rets; close $f}",
    "ctrlsx": "after time 1.0 {keymatrixdown 6 2; after time 0.1 {type s}; after time 0.5 {keymatrixup 6 2}}; "
              "after time 4.0 {type x}",
}
TEXT = b"".join(b"LINE %03d THE QUICK BROWN FOX JUMPS OVER\r\n" % i for i in range(200)) + b"\x1a"
D.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4), ("long", "TYPE BIG.TXT", 1)]
for m in machines:
    for v in variants:
        td = tempfile.mkdtemp(prefix="ctlout_")
        dsk = os.path.join(td, "d.dsk")
        img = bytearray(open(os.path.expanduser("~/Documents/msx/msx/disks/test.dsk"), "rb").read())
        fat12_add(img, "BIG", "TXT", TEXT)
        open(dsk, "wb").write(img)
        out = os.path.join(td, "o.txt")
        tcl = D.tcl(out)
        a = '  if {$tag ne "boot"} { type "$typed\\r" }'
        assert tcl.count(a) == 1, "next's type"
        inj = INJECT[v]
        at = float(os.environ.get("CTL_AT", "1.0"))     # when the first key goes in (s after the Enter); later
        if at != 1.0:                                   # keys keep their distance from it
            inj = inj.replace("after time 1.0 ", f"after time {at} ").replace("after time 4.0 ", f"after time {at + 3} ")
        tcl = tcl.replace(a, a + "\n  if {$tag eq \"long\"} { " + inj + " }")
        for a, b in (('puts $f "$tag W=$w', 'puts $f "$tag T=[format %.2f [machine_info time]] W=$w'),):
            assert tcl.count(a) == 1, a
            tcl = tcl.replace(a, b)
        sf = os.path.join(td, "s.tcl")
        open(sf, "w").write(tcl)
        subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                                               "set renderer none; set sound_driver null", "-script", sf]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
        lines = open(out).read().splitlines() if os.path.exists(out) else []
        t, scr = {}, ""
        for ln in lines:
            p = ln.split()
            if len(p) > 1 and p[1].startswith("T="):
                t[p[0]] = float(p[1][2:])
                if p[0] == "long":
                    scr = ln
        took = f"{t['long'] - t['mode']:.2f} s" if "long" in t and "mode" in t else f"NO READING {sorted(t)}"
        rows = []
        if scr:
            p = scr.split()
            w, hx = int(p[2][2:]), p[4]
            txt = "".join(chr(c) if 32 <= c < 127 else " " for c in bytes.fromhex(hx))
            rows = [txt[i:i + w].rstrip() for i in range(0, len(txt), w)]
            while rows and not rows[-1]:
                rows.pop()
        print(f"{m:30s} {v:6s} {took}")
        for r in rows[-5:]:
            print("      |" + r)
