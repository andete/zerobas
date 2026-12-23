#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Which values of the BASIC ROM's byte at $401C does a self-starting disk accept?

    python3 evidence/byte401c_probe.py DISK.dsk [HEX ...]

The disk's program reads the byte with RDSLT ($000C) and goes on at $C05E. On our own machine the answer is replaced
there by each value given, and the screen after 40 s is printed. Without values: the ROM's own byte.
CLEAN-ROOM: our own machine and ROM only; the disk's program is run, never decoded; no reference ROM byte is read.
"""
import concurrent.futures
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "probes", "lib"))
import probe_tmp                                                   # noqa: E402,F401
import tempfile                                                    # noqa: E402
import omsx_preflight                                              # noqa: E402

MACHINE = os.environ.get("ZEROBAS_BASIC_MACHINE", "zerobas_MSX1_EU_DISK")


def run(disk, value):
    d = tempfile.mkdtemp(prefix="b401c_")
    shutil.copy(disk, os.path.join(d, "d.dsk"))
    script = os.path.join(d, "s.tcl")
    force = f"debug set_bp 0xC05E {{[reg hl] == 0x401C}} {{reg a 0x{value}}}" if value else ""
    with open(script, "w") as f:
        f.write(f"""set renderer none; set sound_driver null; set throttle off; set power on
{force}
after time 40 {{
  set o ""
  foreach c [split [debug read_block VRAM 0 960] ""] {{scan $c %c k; append o [expr {{$k > 32 && $k < 127 ? $c : " "}}]}}
  puts stderr "SCREEN [string trim [join $o]]"
  exit
}}
""")
    r = subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", MACHINE, "-diska", os.path.join(d, "d.dsk"),
                                               "-script", script]), capture_output=True, text=True, timeout=100)
    line = [t for t in r.stderr.splitlines() if t.startswith("SCREEN")]
    return line[0][7:].strip() if line else "<NO READING>"


def main():
    disk, values = sys.argv[1], sys.argv[2:] or [None]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for v, s in zip(values, pool.map(lambda v: run(disk, v), values)):
            print(f"{'$' + v if v else 'the ROM':8} {s or '(blank: did not start)'}")


if __name__ == "__main__":
    main()
