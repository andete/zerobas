#!/usr/bin/env python3
# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""initmoment_probe -- the picture row at which a machine calls a cartridge's INIT.

    python3 probes/start/initmoment_probe.py --record         the originals, into initmoment_probe.out
    python3 probes/start/initmoment_probe.py --check          ours against that

A cartridge of our own, 16 KB, whose INIT is a RET; most machines see it in page 1 and again in page 2, and call it twice. The row is the VDP's, asked from
openMSX as INIT begins. MSX2: two rows before the end of the picture (row 263 of 313 at 50 Hz, 236 of 262 at 60 Hz), so the interrupt is due right
after it. MSX2+ and turbo R: the FS-A1WSX, FS-A1ST and FS-A1GT make their first call about 6 ms after the interrupt, and so do ours, each time; the
FS-A1FX calls as an MSX2. MSX1: 8 to 11 ms after the interrupt.

CLEAN-ROOM: the moment at which code of our own is called.
"""
import os
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402,F401

OUT = os.path.join(HERE, "..", "..", "evidence", "initmoment_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Philips_NMS_8220", "Sony_HB-F700P", "Panasonic_FS-A1", "Canon_V-25", "Sony_HB-F1XD",
        "National_FS-5500F2", "Panasonic_FS-A1FX", "Panasonic_FS-A1WSX", "Panasonic_FS-A1ST", "Panasonic_FS-A1GT"]
OURS = {"zerobas_MSX1_EU": 121, "zerobas_MSX2_EU": 263, "zerobas_MSX2_JP": 236, "zerobas_MSX2P_JP": 69, "zerobas_MSXTR_JP": 74, "zerobas_MSX2_EU_DISK": 263,
        "zerobas_MSXTR_JP_DISK": 74}
SCRIPT = """set throttle off
debug set_bp 0x4010 {[peek 0x4002]==0x10 && [peek 0x4010]==0xC9 && [peek 0x4004]==0} { puts stderr "IM [machine_info VDP_line_in_frame]" }
after time 9 exit
after realtime 60 exit
"""


def run(machine):
    rom = bytearray(b"\xff" * 16384)
    rom[:17] = b"AB\x10\x40" + bytes(12) + b"\xC9"
    with tempfile.TemporaryDirectory(prefix="initmoment_") as d:
        name = os.path.join(d, "c.rom")
        with open(name, "wb") as f:
            f.write(rom)
        r = msxrun.start(machine, SCRIPT, timeout=80, args=["-carta", name])
    return [int(x) for x in re.findall(r"IM (\d+)", str(r.messages or "") + str(r.out or ""))]


def main():
    record = sys.argv[1:] == ["--record"]
    machines = REFS if record else list(OURS)
    with ThreadPoolExecutor(3) as ex:
        got = dict(zip(machines, ex.map(run, machines)))
    lines = ["%s: INIT at row %s" % (m, ", ".join(map(str, r))) for m, r in got.items()]
    print("\n".join(lines))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/start/initmoment_probe.py --record\n" + "\n".join(lines) + "\n")
        return 0
    seen = {int(x) for l in open(OUT) if not l.startswith("#") for x in l.split("row ")[1].split(",")}
    bad = [m for m, r in got.items() if OURS[m] not in seen or not r or any(abs(x - OURS[m]) > 8 for x in r)]
    print("initmoment: %d of %d machines as the originals" % (len(got) - len(bad), len(got)), *bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
