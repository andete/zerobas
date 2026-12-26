#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""A file whose directory entry names cluster 0 or 1, or whose chain is shorter than its size: what BASIC reads, and what KILL frees.

CLEAN-ROOM: our own disk images, typed BASIC, the printer port, and the disk image afterwards; no ROM byte is read.

    python3 -u evidence/cluster1_probe.py [MACHINE ...]

The machines run side by side, each on its own copy of the disk. Each row: the file, LOF, the lines read, EOF. Then, after a
KILL of ONE.TXT, CL0.TXT and CL1.TXT, the first four links of the file table and the names left in the directory.
"""
import os, struct, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "probes", "lib"), os.path.join(REPO, "tools")]
import make_test_dsk        # noqa: E402
import omsx_preflight       # noqa: E402
import probe_tmp            # noqa: E402

ROOT = 7 * 512
PROG = ['10 ON ERROR GOTO 90', '20 READ F$:IF F$="E" THEN 70',
        '30 LPRINT F$;:OPEN F$ FOR INPUT AS #1:LPRINT " LOF";LOF(1);:FOR I=1 TO 20:IF EOF(1) THEN LPRINT " EOF";I;:GOTO 60',
        '40 LINE INPUT#1,A$:IF I<3 OR LEN(A$)<>98 THEN LPRINT " <";LEFT$(A$,30);LEN(A$);">";', '50 NEXT', '60 CLOSE:LPRINT:GOTO 20',
        '70 KILL"ONE.TXT":KILL"CL0.TXT":KILL"CL1.TXT":LPRINT"KILLED":END',
        '90 LPRINT " ERR";ERR;ERL:CLOSE:RESUME 20',
        '100 DATA ONE.TXT,CL0.TXT,ONE.TXT,CL1.TXT,CL1L.TXT,CL1S.TXT,SHORT.TXT,E']


def image():
    im = make_test_dsk.Fat12Image()
    im.add_file("ONE", "TXT", b"cluster two\r\n\x1a")
    im.add_file("SHORT", "TXT", (b"x" * 98 + b"\r\n") * 11)
    d = bytearray(im.finish())
    d[ROOT + 32 + 28:ROOT + 32 + 32] = struct.pack("<I", 1100)
    fat = d[512:2048]
    link = fat[3 * 3 // 2] | fat[3 * 3 // 2 + 1] << 8
    link |= 0xFFF0                                  # cluster 3 ends the chain: 1024 bytes for a size of 1100
    fat[4], fat[5] = link & 255, link >> 8
    d[512:2048] = d[2048:3584] = fat

    def entry(i, name, cluster, size):
        d[ROOT + 32 * i:ROOT + 32 * i + 32] = name.ljust(8) + b"TXT\x20" + bytes(14) + struct.pack("<HI", cluster, size)
    entry(2, b"CL0", 0, 13)
    entry(3, b"CL1", 1, 40)
    entry(4, b"CL1L", 1, 1100)
    entry(5, b"CL1S", 1, 13)
    d[12 * 512:12 * 512 + 37] = b"in the directory\r\nline two of it\r\n\x1a  "
    return bytes(d)


def tcl_text(s):
    for a in '\\"$[]':
        s = s.replace(a, "\\" + a)
    return s.replace("\r", "\\r")


def run(m):
    t = probe_tmp.tmp(f"cluster1_{m}")
    open(t + ".dsk", "wb").write(image())
    if os.path.exists(t + ".lpt"):
        os.remove(t + ".lpt")
    keys = "".join(p + "\r" for p in PROG) + "RUN\r"
    open(t + ".tcl", "w").write(
        "set save_settings_on_exit false\nset renderer none\nset throttle off\n"
        f"set printerlogfilename {{{t}.lpt}}\nplug printerport logger\n"
        'after time 14 { type "\\r" }\n'            # the CF-3300 asks for the date
        f'after time 20 {{ type "{tcl_text(keys)}" }}\nafter time 110 exit\n')
    subprocess.run(omsx_preflight.guarded([omsx_preflight.find_omsx(), "-machine", m, "-diska", t + ".dsk", "-script", t + ".tcl"]),
                   timeout=100, capture_output=True)
    out = open(t + ".lpt", "rb").read().decode("latin-1").replace("\r", "").rstrip("\n") if os.path.exists(t + ".lpt") else "nothing printed"
    d = open(t + ".dsk", "rb").read()
    links = [(lambda v, c: v >> 4 if c & 1 else v & 0xFFF)(d[512 + c * 3 // 2] | d[513 + c * 3 // 2] << 8, c) for c in range(4)]
    names = [d[ROOT + 32 * i:ROOT + 32 * i + 8].decode("latin-1").strip() for i in range(6) if d[ROOT + 32 * i] != 0xE5]
    return f"{m}\n{out}\nlinks {' '.join('%03X' % x for x in links)}  left: {' '.join(names)}"


if __name__ == "__main__":
    omsx_preflight.require() if hasattr(omsx_preflight, "require") else None
    with ThreadPoolExecutor(4) as pool:
        for text in pool.map(run, sys.argv[1:] or ["National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "zerobas_MSX1_EU_DISK"]):
            print(text + "\n", flush=True)
