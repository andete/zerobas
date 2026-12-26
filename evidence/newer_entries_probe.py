#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The BIOS entries of newer machines called on older ones: does the call return, and with which registers?

CLEAN-ROOM: our own machine code in RAM calling published entry addresses; registers stored in RAM; no ROM byte is read.

    python3 -u evidence/newer_entries_probe.py [MACHINE ...]

CHGCPU ($0180) and GETCPU ($0183) are the turbo R's, RDRES ($017A) and WRRES ($017D) the MSX2+'s. A program written for all of them
often calls CHGCPU without a test. Each call starts with AF = $8100, BC = $1122, DE = $3344, HL = $5566, interrupts on. Each entry has
a run of its own, so one that does not return hides nothing.
"""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib")]
import omsx_preflight       # noqa: E402
import probe_tmp            # noqa: E402

ENTRIES = [("RSLREG (control)", 0x138), ("CHGCPU", 0x180), ("GETCPU", 0x183), ("RDRES", 0x17A), ("WRRES", 0x17D)]
MACHINES = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX",
            "zerobas_MSX1_EU", "zerobas_MSX2_EU", "zerobas_MSX2P_JP"]


def code(a):
    return (bytes.fromhex("ed7310c1" "210081" "e5" "f1" "012211" "114433" "216655" "cd") + a.to_bytes(2, "little")
            + bytes.fromhex("ed7312c1" "3108c1" "f5" "c5" "d5" "e5" "ed7b10c1" "3e5a" "320ac1" "c9"))


def run(job):
    m, (name, a) = job
    t = probe_tmp.tmp(f"newent_{m}_{a}")
    if os.path.exists(t + ".out"):
        os.remove(t + ".out")
    c = code(a)
    pokes = "".join(f"debug write memory [expr {{0xC000+{i}}}] {b}; " for i, b in enumerate(c))
    open(t + ".tcl", "w").write(
        "set save_settings_on_exit false\nset renderer none\nset throttle off\n"
        'after time 14 { type "\\r" }\n'
        f'after time 18 {{ {pokes} for {{set i 0}} {{$i<32}} {{incr i}} {{ debug write memory [expr {{0xC100+$i}}] 0 }}; type "DEFUSR=&HC000:A=USR(0)\\r" }}\n'
        f"after time 23 {{ set f [open {{{t}.out}} w]; binary scan [debug read_block memory 0xC100 20] cu* v; puts $f $v; close $f; exit }}\n")
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", m, "-script", t + ".tcl"]), timeout=90, capture_output=True)
    if not os.path.exists(t + ".out"):
        return f"{m:20} {name}: no answer"
    v = [int(x) for x in open(t + ".out").read().split()]
    w = lambda i: v[i] + 256 * v[i + 1]
    if v[10] != 0x5A:
        return f"{m:20} {name}: does not return"
    af, bc, de, hl = w(6), w(4), w(2), w(0)
    return f"{m:20} {name}: returns, AF {af:04X} BC {bc:04X} DE {de:04X} HL {hl:04X}" + \
        ("  nothing changed" if (af, bc, de, hl) == (0x8100, 0x1122, 0x3344, 0x5566) else "")


if __name__ == "__main__":
    with ThreadPoolExecutor(5) as pool:
        for line in pool.map(run, [(m, e) for m in (sys.argv[1:] or MACHINES) for e in ENTRIES]):
            print(line, flush=True)
