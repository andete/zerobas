#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""dos2undel.py -- what ASCII's UNDEL.COM takes from the bytes 26-63 of a file info block, found on OUR kernel.

    DOS2DISK=... DOS2TOOLS=(a folder with UNDEL.COM) python3 probes/dos2/dos2undel.py [--rom build/dos2.rom]
The specification calls those bytes internal, so they are not read on another kernel. Here T.TXT is deleted, UNDEL T.TXT starts, and just after
its "find first" its block gets other bytes. Noted: the sectors it reads (2F) and writes (30) through $0005. On 2.20 the same UNDEL reads
1-5 and writes 5, 1, 2: the directory and the FAT.
CLEAN-ROOM: only our kernel runs with changed bytes; UNDEL.COM is not read, only its calls at $0005 are noted.
"""
import argparse
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

import dos2entry as E
import probe_tmp  # noqa: F401

TCL = r"""
set throttle off
set ::o [open {%s} w]; set ::u 0
debug set_bp 0x0005 {} { if {[reg c] == 0x31 && [reg ix] < 0x4000} { set ::u 1; foreach {i b} {%s} { debug write memory [expr {[reg ix] + $i}] $b } }
 if {$::u && ([reg c] == 0x2F || [reg c] == 0x30)} { puts -nonewline $::o "[format %%02X [reg c]]:[reg de] " } }
after time 25 { close $::o; exit }
"""
NAME = b"T       TXT"
ROWS = [("as our kernel fills it", ()), ("the directory 35h = 0000h", (53, 0, 54, 0)), ("the directory 35h = 0003h", (53, 3, 54, 0)), ("the directory 35h = 0100h", (53, 0, 54, 1))]
ROWS += [(f"the name at {at:02X}h only", [x for i in range(26, 53) for x in (i, NAME[i - at] if 0 <= i - at < 11 else 0)]) for at in (0x1F, 0x20, 0x21)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rom", default=os.path.join(E.ROOT, "build", "dos2.rom"))
    a = ap.parse_args()
    E.BATCH = ["MODE 80", "DEL T.TXT", "UNDEL T.TXT"]
    img = bytearray(E.disk(b"\xc9")[0])
    E.fat12_add(img, "UNDEL", "COM", open(os.path.join(os.environ["DOS2TOOLS"], "UNDEL.COM"), "rb").read())
    img[0x20:0x2B] = b"VOL_ID\0\x12\x34\x56\x78"

    def one(poke):
        td = tempfile.mkdtemp(prefix="dos2undel_")
        dsk, out, tcl = (os.path.join(td, x) for x in ("d.dsk", "o", "t.tcl"))
        open(dsk, "wb").write(img)
        open(tcl, "w").write(TCL % (out, " ".join(map(str, poke))))
        subprocess.run(E.omsx_preflight.guarded([E.omsx_preflight.find_omsx(), "-machine", "Philips_NMS_8250", "-cart", a.rom, "-romtype", "MSXDOS2", "-diska", dsk,
                                                 "-command", "set renderer none; set sound_driver null", "-script", tcl]), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=100)
        return open(out).read().strip() or "nothing"
    with ThreadPoolExecutor(int(os.environ.get("DOS2_JOBS", 3))) as ex:
        for (what, _), got in zip(ROWS, ex.map(one, [p for _, p in ROWS])):
            print(f"{what:28}{got}")


if __name__ == "__main__":
    main()
