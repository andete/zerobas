#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-COPYSLOW, Joost 2026-11-28 "Measure per kind first" -- the MSX-DOS side: where does the reference keep the BDOS's
per-operation state (the RDBLK / WRBLK / SEQ cursors, the FAT engine's scratch)? One MSX-DOS session, one command
kind per step (DIR, TYPE, COPY, REN, DEL); every RAM write in $F195-$F37F (the DPB + the fixed area) recorded PER
BYTE per step, and the 16-byte blocks written in $DE77-$F194 outside the measured buffer spans. ADDRESSES ONLY:
no byte read, no PC (clean room).
    python3 -u scratchpad/doskinds_probe.py [MACHINE ...]
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "disk"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import disk_probe_dossession as D  # noqa: E402
import omsx_preflight  # noqa: E402

machines = sys.argv[1:] or ["National_CF-3300", "C-BIOS_MSX1_EU_REPACK_DISK"]
SRC = os.path.expanduser("~/Documents/msx/msx/disks/test.dsk")
STEPS = [("dir", "DIR B*.*"), ("type", "TYPE README.TXT"), ("copy", "COPY MSXDOS.SYS X.SYS"),
         ("ren", "REN X.SYS Y.SYS"), ("del", "DEL Y.SYS")]
D.SESSION = [("boot", None, 14), ("date", "", 5), ("mode", "MODE 40", 4)] + [(t, x, 4) for t, x in STEPS]
BUFS = [(0xDF94, 0xF194)]   # the CF's FAT images + 512 B buffers (docs/disk/work-area.md)
order = ["mode"] + [t for t, _ in STEPS]
CMD = ("set ::step mode; set ::cells [dict create]\n"
       "debug set_watchpoint write_mem {0xDE77 0xF37F} {$::counting} { set a $::wp_last_address; "
       "if {$a >= 0xF195} { dict incr ::cells \"$::step:B$a\" } else { dict incr ::cells \"$::step:[expr {$a >> 4}]\" } }\n")
for m in machines:
    td = tempfile.mkdtemp()
    dsk = os.path.join(td, "d.dsk")
    subprocess.run(["cp", SRC, dsk], check=True)
    out = os.path.join(td, "o.txt")
    fl = os.path.join(td, "cells.txt")
    tcl = D.tcl(out)
    tcl = tcl.replace("set throttle off", "set throttle off\nset ::counting 0\n"
                      f"set ::fl [open {{{fl}}} w]\n" + CMD, 1)
    a = "  close $f }"
    assert tcl.count(a) == 1
    # VALUES=1: the CF's kernel working cells' VALUES ($F2B8-$F30C, work-area RAM) at each step's end -- what kind of
    # state each span holds (a working FCB copy? a cluster? a count?)
    hook = ("  set kv {}; for {set i 0xF2B8} {$i <= 0xF30C} {incr i} {lappend kv [format %02X [rd $i]]}; "
            "puts $::fl \"KV $tag $kv\"\n" if os.environ.get("VALUES") == "1" else "")
    hook += "  if {$tag eq \"mode\"} {set ::counting 1}\n"
    for k, v in zip(order, order[1:]):
        hook += f"  if {{$tag eq \"{k}\"}} {{set ::step {v}}}\n"
    hook += f"  if {{$tag eq \"{order[-1]}\"}} {{set ::counting 0; puts $::fl \"CELLS $::cells\"; flush $::fl}}\n"
    tcl = tcl.replace(a, hook + a)
    tcl = tcl.replace("$::tries > 240", "$::tries > 12000")
    sf = os.path.join(td, "s.tcl")
    open(sf, "w").write(tcl)
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", m, "-diska", dsk, "-command",
                   "set renderer none; set sound_driver null", "-script", sf]),
                   stdout=open(os.path.join(td, "err.txt"), "w"), stderr=subprocess.STDOUT, timeout=2400)
    print(f"== {m}   (log {td})")
    for ln in open(fl).read().splitlines():
        if ln.startswith("KV "):
            p_ = ln.split()
            v = p_[2:]
            print(f"   values after {p_[1]:5s} $F2B8: {' '.join(v[:13])} | $F2DC: {' '.join(v[0x24:0x48])} | $F302: {' '.join(v[0x4A:])}")
    cl = next((ln for ln in open(fl).read().splitlines() if ln.startswith("CELLS ")), "CELLS").split()[1:]
    if not cl:
        print("   NO WRITES RECORDED -- instrument failed, not a finding")
    byte, blk = {}, {}
    for i in range(0, len(cl) - 1, 2):
        step, k = cl[i].split(":")
        if k.startswith("B"):
            byte.setdefault(step, set()).add(int(k[1:]))
        else:
            a16 = int(k) * 16
            if not any(lo <= a16 and a16 + 15 <= hi for lo, hi in BUFS):
                blk.setdefault(step, set()).add(a16)

    def runs(addrs, step=1):
        out, st, pv = [], None, None
        for a_ in sorted(addrs):
            if st is None or a_ != pv + step:
                if st is not None:
                    out.append((st, pv))
                st = a_
            pv = a_
        if st is not None:
            out.append((st, pv))
        return out
    for step in order[1:]:
        b = " ".join(f"${lo:04X}-${hi:04X}" if hi > lo else f"${lo:04X}" for lo, hi in runs(byte.get(step, ())))
        k = " ".join(f"${lo:04X}-${hi + 15:04X}" for lo, hi in runs(blk.get(step, ()), 16))
        print(f"   {step:5s} $F195+: {b}\n         below, outside the buffers: {k or '-'}")
