#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""CALLF and CALSLT to a page-0 address from a boot sector's code, with RAM in page 0: is the RAM called, or the BIOS paged in?

CLEAN-ROOM: our own boot code; the answers it stores, EXPTBL and $A8 are read; no ROM byte is read.

    python3 -u evidence/bootcallf_gen_probe.py [MACHINE ...]

The boot code puts `ld a,$A5 / ret` at $0141 in page-0 RAM (SNSMAT's address), then calls $0141 with A = 7 four ways: CALLF with slot
$80, CALLF with slot $00, CALSLT with IYH = $80, CALSLT with IYH = $00. A5 = the RAM was called, FF = SNSMAT (no key pressed).
"""
import os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import disk_probe_wrblk_roundtrip as RT     # noqa: E402
import omsx_preflight                       # noqa: E402
import probe_tmp                            # noqa: E402

CODE = bytes.fromhex("d0" "f3" "213ea5" "224101" "3ec9" "324301"        # ret nc / di / ($0141) := 3E A5 C9
                     "3e07" "f7804101" "3200c8" "3e07" "f7004101" "3201c8"
                     "3e07" "dd214101" "fd210080" "cd1c00" "3202c8"
                     "3e07" "dd214101" "fd210000" "cd1c00" "3203c8"
                     "3e5a" "3204c8" "18fe")
MACHINES = ["National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WX", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT",
            "Sony_HB-F1XD", "zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK"]


def run(m):
    t = probe_tmp.tmp(f"bcg_{m}")
    img = bytearray(open(RT.DEFAULT_DOS, "rb").read())
    img[0x1E:0x1E + len(CODE)] = CODE
    open(t + ".dsk", "wb").write(img)
    if os.path.exists(t + ".out"):
        os.remove(t + ".out")
    open(t + ".tcl", "w").write(
        "set save_settings_on_exit false\nset renderer none\nset throttle off\n"
        "proc look {} { if {[debug read memory 0xC804] == 0x5A || [machine_info time] > 40} {\n"
        f"  set f [open {{{t}.out}} w]; binary scan [debug read_block memory 0xC800 5] H* a; binary scan [debug read_block memory 0xFCC1 4] H* e\n"
        '  puts $f "$a exptbl $e a8 [format %02X [debug read ioports 0xA8]] t [format %.1f [machine_info time]]"; close $f; exit }\n'
        "  after time 0.5 look }\nafter time 1 { debug write memory 0xC804 0; look }\n")
    subprocess.run(omsx_preflight.guarded([RT.OMSX, "-machine", m, "-diska", t + ".dsk", "-script", t + ".tcl"]),
                   timeout=100, capture_output=True)
    if not os.path.exists(t + ".out"):
        return f"{m:24} no answer"
    v = open(t + ".out").read().split()
    b = [v[0][i:i + 2].upper() for i in range(0, 10, 2)]
    return f"{m:24} CALLF $80 {b[0]}  $00 {b[1]} | CALSLT $80 {b[2]}  $00 {b[3]} | done {b[4]}  {' '.join(v[1:])}"


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(run, sys.argv[1:] or MACHINES):
            print(line, flush=True)
