#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""nobasicstart-acceptance: what a C-BIOS machine without BASIC does when no disk starts.

    disk_probe_nobasicstart.py [MACHINE ...]

Three starts per machine: drive A empty, a disk whose boot sector returns, and one whose boot sector goes to BASIC (`jp $4022`, what
the boot code of a disk without MSXDOS.SYS does): the disk ROM leaves a mark at $F33D and restarts the machine, and the BIOS must
keep that mark, or the disk starts again for ever. The disk ROM asks the date on a machine without a
clock chip (MSX1) and reads the chip on one that has it; RETURN is typed.
There is no BASIC to start, so H.RUNC must return, and C-BIOS then shows "No cartridge found."; the CPU must be in
C-BIOS's ROM with its stack in RAM ten seconds later. Exit 0 when every start does, 1 otherwise, 2 without a reading.
CLEAN-ROOM: our own ROMs and C-BIOS only; the screen, PC and SP are read.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402

MACHINES = ["zerobas_CBIOS_MSX1_EU_DISK", "zerobas_CBIOS_MSX2_EU_DISK", "zerobas_CBIOS_MSX2+_JP_DISK"]
WANT = "No cartridge found."

TCL = r'''set throttle off
set o [open {@OUT@} w]
proc screen {} {
  set base [expr {[debug read memory 0xF922] + 256 * [debug read memory 0xF923]}]
  set s ""
  for {set i 0} {$i < 960} {incr i} {
    set c [debug read VRAM [expr {$base + $i}]]
    append s [expr {$c > 31 && $c < 127 ? [format %c $c] : " "}]
  }
  return $s
}
after time 14 { puts $o [screen]; type_via_keybuf "\r" }
after time 24 { puts $o [screen]; puts $o "[reg PC] [reg SP] [get_selected_slot 0]"; close $o; exit }
'''


KINDS = {"no disk": None, "a disk that does not start": b"\xC9",      # ret
         "a disk that goes to BASIC": b"\xD0\xC3\x22\x40"}             # ret nc / jp $4022


def disk(path, code):
    """A 720 KB disk with an empty directory; CODE is its boot sector's."""
    b = bytearray(720 * 1024)
    b[0:3] = b"\xEB\xFE\x90"
    b[3:11] = b"OWNDISK "
    b[11:30] = bytes([0, 2, 2, 1, 0, 2, 112, 0, 0xA0, 5, 0xF9, 3, 0, 9, 0, 2, 0, 0, 0])
    b[0x1E:0x1E + len(code)] = code
    b[510:512] = b"\x55\xAA"
    for f in (1, 4):
        b[f * 512:f * 512 + 3] = b"\xF9\xFF\xFF"
    with open(path, "wb") as f:
        f.write(b)


def start(job):
    machine, kind = job
    code = KINDS[kind]
    with tempfile.TemporaryDirectory(prefix="nobasicstart_") as d:
        out, tcl, dsk = (os.path.join(d, n) for n in ("out", "run.tcl", "own.dsk"))
        if code:
            disk(dsk, code)
        with open(tcl, "w") as f:
            f.write(TCL.replace("@OUT@", out))
        cmd = [omsx_preflight.find_omsx(), "-machine", machine] + (["-diska", dsk] if code else []) + [
            "-command", "set renderer none; set sound_driver null", "-script", tcl]
        subprocess.run(omsx_preflight.guarded(cmd), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
        lines = open(out).read().splitlines() if os.path.exists(out) else []
    if len(lines) != 3:
        return None
    pc, sp, slot = lines[2].split(" ", 2)
    return "Enter date" in lines[0], WANT in lines[1], int(pc) < 0x8000 and slot[0] == "0" and int(sp) > 0xC000, lines


def main():
    jobs = [(m, k) for m in sys.argv[1:] or MACHINES for k in KINDS]
    with ThreadPoolExecutor(3) as pool:
        res = list(pool.map(start, jobs))
    worst = 0
    for (m, k), r in zip(jobs, res):
        name = f"{m}, {k}"
        if r is None:
            print(f"NO READING {name}")
            worst = 2
            continue
        ok = r[0] == ("MSX1" in m) and r[1] and r[2]     # the date is asked only without a clock chip
        print(f"{'ok  ' if ok else 'FAIL'} {name}: date question {r[0]}, message {r[1]}, CPU in the ROM {r[2]} ({r[3][2]})")
        if not ok:
            print("     the screen: " + " ".join(r[3][1].split())[:200])
            worst = max(worst, 1)
    print(f"nobasicstart: {('PASS', 'FAIL', 'INSTRUMENT FAULT')[worst]} ({len(jobs)} starts)")
    return worst


if __name__ == "__main__":
    sys.exit(main())
