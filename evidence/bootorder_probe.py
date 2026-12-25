#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The start with a cartridge that holds a BASIC program: does it run, on which screen, and after which hooks.

Our own cartridge (built below) runs `10 OUT 46,1` / `20 GOTO 20`. At the OUT the work area is noted: the mode, the
width, the function-key line, the cursor's row; and whether H.STKE has been called since the last H.RUNC. An MSX2's
clock chip holds SCREEN 0, width 30, colours 1,7,5 at power-on. The drive, if there is one, is empty.

    python3 evidence/bootorder_probe.py MACHINE...             measure
    python3 evidence/bootorder_probe.py --check MACHINE...     compare with the reference PAIR names, from the .out

CLEAN-ROOM: our own cartridge in; the documented work area and the published hooks' calls out. No ROM byte is read.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "probes", "lib"))
import omsx_preflight  # noqa: E402
import probe_tmp  # noqa: E402

PAIR = {"zerobas_MSX1_EU": "Philips_VG_8020", "zerobas_MSX1_EU_DISK": "REF_VG_8020_NMS_1200",
        "ZB_FOREIGN_VG_8020": "REF_VG_8020_NMS_1200", "zerobas_MSX2_EU": "Panasonic_FS-A1",
        "zerobas_MSX2_EU_DISK": "Philips_NMS_8250"}


def cartridge():
    def line(at, number, body):
        n = at + len(body) + 5
        return bytes((n & 255, n >> 8, number, 0)) + body + b"\0"
    first = line(0x8011, 10, b"\x9c \x0f\x2e,\x12")          # OUT 46,1
    second = line(0x8011 + len(first), 20, b"\x89 \x0e\x14\0")  # GOTO 20
    head = b"AB" + bytes(6) + b"\x10\x80" + bytes(6) + b"\0"
    path = probe_tmp.tmp("bootorder.rom")
    with open(path, "wb") as f:
        f.write((head + first + second + b"\0\0").ljust(16384, b"\xff"))
    return path


TCL = r"""
set renderer none; set sound_driver null; set throttle off
set f [open {%(out)s} w]; set hooks {}
foreach {a v} {26 10 27 0 28 0 29 0 30 14 31 1 32 1 33 7 34 5 35 3 36 1 37 0 38 0} {
  catch {debug write {Real time clock SRAM} $a $v} }
debug set_bp 0xFECB {} { set hooks {no H.STKE} }
debug set_bp 0xFEDA {} { set hooks {H.STKE called} }
proc m {a} { debug read memory $a }
debug set_watchpoint write_io 0x2E {} { puts $f "runs: mode [m 0xFCAF] width [m 0xF3B0] \
key line [expr {[m 0xF3DE]?1:0}] row [m 0xF3DC], $hooks"; close $f; exit }
after time 25 { puts $f "does not run"; close $f; exit }
"""


def run(machine):
    out = probe_tmp.tmp(f"bootorder-{machine}")
    with open(out + ".tcl", "w") as f:
        f.write(TCL % dict(out=out))
    subprocess.run(omsx_preflight.guarded(["openmsx", "-machine", machine, "-carta", ROM, "-script", out + ".tcl"]),
                   capture_output=True, text=True, timeout=200)
    try:
        return open(out).read().strip()
    except OSError:
        return "no answer"


ROM = cartridge()


def main(argv):
    machines = [a for a in argv if not a.startswith("--")]
    with ThreadPoolExecutor(5) as ex:
        got = dict(zip(machines, ex.map(run, machines)))
    if "--check" not in argv:
        for m in machines:
            print(f"{m:24} | {got[m]}")
        return 0
    want = dict([x.strip() for x in l.split(" | ")] for l in open(os.path.join(HERE, "bootorder_probe.out")) if " | " in l)
    bad = [m for m in machines if got[m] != want.get(PAIR.get(m, m))]
    for m in bad:
        print(f"DIFF {m}: {got[m]}, the reference {want.get(PAIR.get(m, m))}")
    print(f"bootorder: {len(machines) - len(bad)} of {len(machines)} as the references")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
