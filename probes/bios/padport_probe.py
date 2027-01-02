#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""PAD(0) to PAD(7) with a paddle, a pad, a mouse or a trackball in a joystick port. `none`: PAD does not come back.

    python3 probes/bios/padport_probe.py            six originals and zerobas, into evidence/padport_probe.out
    python3 probes/bios/padport_probe.py --check    zerobas only, against that file

Clean room: our own BASIC and openMSX's own devices; the printer out.
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))
import basrun  # noqa: E402

ORIGINALS = ["Philips_VG_8020+Sony_HBD-F1", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = ["zerobas_MSX1_EU_DISK", "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]
DEVICES = ["a paddle", "b paddle", "a arkanoidpad", "b arkanoidpad", "a touchpad", "b touchpad", "a mouse", "a trackball"]
OUT = os.path.join(HERE, "..", "..", "evidence", "padport_probe.out")


def one(job):
    device, machine = job
    a = basrun.one(machine, ["10 FORI=0TO7:P(I)=PAD(I):NEXT:FORI=0TO7:LPRINTP(I);:NEXT:LPRINT"], {}, 25, f"plug joyport{device}\n")
    if not a.printer and not a.error.startswith("no Ok"):
        raise SystemExit(f"padport: {machine} {device}: {a.error}")
    return " ".join(a.printer[0].split()) if a.printer else "none"


def main():
    check = "--check" in sys.argv
    jobs = [(d, m) for d in DEVICES for m in (OURS if check else ORIGINALS + OURS)]
    with ThreadPoolExecutor(8) as ex:
        lines = [f"{d:14s} {m:28s} {x}" for (d, m), x in zip(jobs, ex.map(one, jobs))]
    if not check:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/padport_probe.py\n# the port and what is in it, the machine, PAD(0) to PAD(7)\n" + "\n".join(lines) + "\n")
        print("\n".join(lines))
        return 0
    known = open(OUT).read().split("\n")
    wrong = [x for x in lines if x not in known]
    print("\n".join(wrong + [f"padport: {len(lines) - len(wrong)} of {len(lines)} as recorded"]))
    return bool(wrong)


if __name__ == "__main__":
    raise SystemExit(main())
