#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The order in which a start-up calls H.RUNC ($FECB) and H.STKE ($FEDA), and whether the disk ROM's BDOS door ($F37D) is there.

    python3 evidence/xhookorder_run.py [MACHINE ...] > evidence/AE_xhookorder.out

Two cases: drive A empty, and a disk of our own whose boot sector only counts its calls at $C100 and returns (carry clear: the
first call, carry set: the second). Each line is one arrival at a hook, or at the boot sector's code at $C01E, from
the moment the disk ROM's INIT has lowered HIMEM. RETURN is typed after 25 s, for a disk ROM that asks the date.
CLEAN-ROOM: own code; breakpoints at published hooks and at our own boot sector; published work-area cells only; no ROM
byte is read and no stack content is shown."""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402

MACHINES = ["Philips_NMS_8250", "Sony_HB-F900", "Panasonic_FS-A1WSX"]
CELLS = [("SCRMOD", 0xFCAF), ("LINLEN", 0xF3B0), ("CNSDFG", 0xF3DE), ("CSRY", 0xF3DC), ("HIMEM", 0xFC4A), ("HIMEM+1", 0xFC4B),
         ("F37D", 0xF37D), ("H.PHYD", 0xFFA7), ("H.STKE", 0xFEDA), ("H.RUNC", 0xFECB)]


def disk(path):
    """A 720 KB disk with an empty directory; the boot sector's code at $1E is: LD HL,$C100 / INC (HL) / RET."""
    b = bytearray(720 * 1024)
    b[0:3] = b"\xEB\xFE\x90"
    b[3:11] = b"OWNDISK "
    b[11:30] = bytes([0, 2, 2, 1, 0, 2, 112, 0, 0xA0, 5, 0xF9, 3, 0, 9, 0, 2, 0, 0, 0])
    b[0x1E:0x23] = b"\x21\x00\xC1\x34\xC9"
    b[510:512] = b"\x55\xAA"
    for f in (1, 4):
        b[f * 512:f * 512 + 3] = b"\xF9\xFF\xFF"
    with open(path, "wb") as f:
        f.write(b)


def boot(machine, with_disk):
    with tempfile.TemporaryDirectory(prefix="xhook_") as d:
        out, tcl, dsk = (os.path.join(d, n) for n in ("out", "run.tcl", "own.dsk"))
        disk(dsk)
        cells = " ".join(str(a) for _, a in CELLS)
        with open(tcl, "w") as f:
            f.write(f'''set throttle off
set o [open {{{out}}} w]
set ready 0
proc shot {{name}} {{
  set h [expr {{[debug read memory 0xFC4A] + 256 * [debug read memory 0xFC4B]}}]
  if {{$h > 0xD000 && $h < 0xF380}} {{ set ::ready 1 }}
  if {{!$::ready}} return
  set l [list $name]
  foreach a {{{cells}}} {{ lappend l [debug read memory $a] }}
  puts $::o $l
  flush $::o
}}
debug set_bp 0xFEDA {{}} {{ shot H.STKE }}
debug set_bp 0xFECB {{}} {{ shot H.RUNC }}
debug set_bp 0xC01E {{}} {{ shot BOOT }}
after time 25 {{ type_via_keybuf "\\r" }}
after time 60 {{ set ::ready 1; shot end; close $::o; exit }}
''')
        env = dict(os.environ, OPENMSX_HOME=d)
        env.setdefault("OPENMSX_USER_DATA", os.path.expanduser("~/.openMSX/share"))
        r = subprocess.run([omsx_preflight.find_omsx(), "-machine", machine] + (["-diska", dsk] if with_disk else [])
                           + ["-command", "set renderer none", "-script", tcl], env=env, capture_output=True, text=True,
                           timeout=200)
        lines = [x.split() for x in open(out).read().splitlines()] if os.path.exists(out) else []
        if not lines or lines[-1][0] != "end":
            sys.exit(f"{machine}: no reading: {r.stderr[-300:]}")
        return lines


def main():
    machines = sys.argv[1:] or MACHINES
    print("# command: python3 evidence/xhookorder_run.py " + " ".join(sys.argv[1:]))
    print("# machines: " + ",".join(machines))
    with ThreadPoolExecutor(4) as pool:
        res = {(m, k): pool.submit(boot, m, k) for m in machines for k in (0, 1)}
    for m in machines:
        print("\n" + m)
        for k, name in enumerate(("no disk", "a disk whose boot sector returns")):
            print("  " + name)
            for where, *v in res[m, k].result():
                v = list(map(int, v))
                print(f"    {where:7}SCRMOD={v[0]} LINLEN={v[1]} CNSDFG={v[2]:02X} CSRY={v[3]} HIMEM={v[5]:02X}{v[4]:02X} $F37D={v[6]:02X}"
                      f" H.PHYD={v[7]:02X} H.STKE={v[8]:02X} H.RUNC={v[9]:02X}")


main()
