#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Hooks a boot sector's code plants before it starts BASIC through $4022: do they stay?

CLEAN-ROOM: our own boot code; hook cells it planted, a counter and the text screen; no ROM byte is read.

    python3 -u evidence/basent_boothook_probe.py [MACHINE ...]

The boot code points H.CHPU ($FDA4) at a routine at $C080 that counts its calls at $C0F0, plants `ret` with a mark behind it
(C9 5A) in H.ISFL ($FEDF), H.OUTD ($FEE4), H.TOTE ($FDBD) and H.SCNE ($FF98 + 0), then jumps to $4022.
"""
import os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "disk"), os.path.join(REPO, "probes", "lib")]
import disk_probe_wrblk_roundtrip as RT     # noqa: E402
import omsx_preflight                       # noqa: E402
import probe_tmp                            # noqa: E402

HOOKS = [0xFEDF, 0xFEE4, 0xFDBD, 0xFF98]
COUNT = bytes.fromhex("e5" "2af0c0" "23" "22f0c0" "e1" "c9")
CODE = bytes.fromhex("d0" "f3" "210000" "22f0c0" "2180c0" "22a5fd" "3ec3" "32a4fd") \
    + b"".join(b"\x21\xC9\x5A\x22" + h.to_bytes(2, "little") for h in HOOKS) + bytes.fromhex("c32240")
MACHINES = ["National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT", "zerobas_MSX1_EU_DISK",
            "zerobas_MSX2_EU_DISK"]


def run(m):
    t = probe_tmp.tmp(f"bbh_{m}")
    img = bytearray(open(RT.DEFAULT_DOS, "rb").read())
    img[0x1E:0x1E + len(CODE)] = CODE
    img[0x80:0x80 + len(COUNT)] = COUNT
    open(t + ".dsk", "wb").write(img)
    if os.path.exists(t + ".out"):
        os.remove(t + ".out")
    cells = " ".join(f"[format %02X%02X [debug read memory {h}] [debug read memory {h + 1}]]" for h in HOOKS)
    open(t + ".tcl", "w").write(
        "set save_settings_on_exit false\nset renderer none\nset throttle off\n"
        'after time 16 { type "\\r" }\n'
        f"after time 26 {{ set f [open {{{t}.out}} w]\n"
        '  puts $f "H.CHPU calls [expr {[debug read memory 0xC0F0]+256*[debug read memory 0xC0F1]}] hook [format %02X%02X%02X '
        '[debug read memory 0xFDA4] [debug read memory 0xFDA5] [debug read memory 0xFDA6]] planted ' + cells + '"\n'
        '  binary scan [debug read_block VRAM 0 960] a* s; puts $f [regsub -all { +} [regsub -all {[^ -~]} $s { }] { }]; close $f; exit }\n')
    subprocess.run(omsx_preflight.guarded([RT.OMSX, "-machine", m, "-diska", t + ".dsk", "-script", t + ".tcl"]),
                   timeout=100, capture_output=True)
    return f"{m:22} " + (open(t + ".out").read().strip().replace("\n", "\n    ") if os.path.exists(t + ".out") else "no answer")


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(run, sys.argv[1:] or MACHINES):
            print(line[:330], flush=True)
