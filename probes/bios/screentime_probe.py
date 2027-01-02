#!/usr/bin/env python3
# Copyright (c) 2027 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""screentime_probe -- how long the screen calls take that fill the VDP's memory.

    python3 probes/bios/screentime_probe.py --record         the originals, into screentime_probe.out
    python3 probes/bios/screentime_probe.py --check          ours against that: 13% or 3.5 ms either way

A cartridge of our own calls each entry with interrupts on as the entry leaves them, and openMSX gives the time at the cartridge's own addresses just
before and just after the call. Programs count on these times without saying so: Arkos starts its interrupt 1.3 s after INIGRP with its music data not
ready yet, and Psycho Pig U.X.B. sets its interrupt table up in two steps with CLRSPR before them. In both, a frame that is over sooner than on a real
machine lets an interrupt in too early.

CLEAN-ROOM: times at addresses of our own code.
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

OUT = os.path.join(HERE, "..", "..", "evidence", "screentime_probe.out")
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
OURS = {"zerobas_MSX1_EU": REFS[:1], "zerobas_MSX1_JP": REFS[1:2], "zerobas_MSX2_EU": REFS[2:4], "zerobas_MSX2_JP": REFS[4:5], "zerobas_MSX2P_JP": REFS[5:6],
        "zerobas_MSXTR_JP": REFS[6:]}
MODE = {0: 0x6C, 1: 0x6F, 2: 0x72, 3: 0x75}
# name, entry, screen mode set up before it
CALLS = [("INIGRP", 0x72, 0), ("CLRSPR", 0x69, 2), ("CLS-0", 0xC3, 0), ("CLS-1", 0xC3, 1), ("CLS-2", 0xC3, 2), ("FILVRM", 0x56, 2), ("INITXT", 0x6C, 1), ("INIT32", 0x6F, 0)]


def KEYS(machine):
    """Not compared: INITXT and INIT32, which copy the letters much faster here on purpose, and INIGRP on an MSX2 and up, where it ends with a
    picture, so that its time is a whole number of them."""
    return [n for n, _, _ in CALLS if n not in ("INITXT", "INIT32") and ("MSX1" in machine or n != "INIGRP")]


def SAME(a, b):
    return a is not None and abs(float(a) - float(b)) <= max(0.13 * float(b), 3.5)


def cartridge():
    b, marks = bytearray(b"AB\x10\x40" + bytes(12) + b"\xF3"), []
    for name, entry, mode in CALLS:
        b += bytes([0xCD, MODE[mode], 0, 0xF3])
        if name == "FILVRM":
            b += b"\x21\0\0\x01\0\x08"            # 2048 bytes from 0
        b += b"\xAF"
        marks.append((name, 0x4000 + len(b), 0x4003 + len(b)))
        b += bytes([0xCD, entry, 0, 0xF3])
    b += b"\x18\xFE"
    return bytes(b) + b"\xff" * (16384 - len(b)), marks


def run(machine):
    rom, marks = cartridge()
    here = "{[peek 0x4002]==0x10 && [peek 0x4010]==0xF3}"
    script = "set throttle off\nproc sc_note {w} { puts stderr \"SC $w [machine_info time]\" }\n"
    for name, before, after in marks:
        script += "debug set_bp 0x%04X %s {sc_note %s/a}\ndebug set_bp 0x%04X %s {sc_note %s/b}\n" % (before, here, name, after, here, name)
    script += "after time 18 exit\nafter realtime 80 exit\n"
    with tempfile.TemporaryDirectory(prefix="screentime_") as d:
        name = os.path.join(d, "c.rom")
        with open(name, "wb") as f:
            f.write(rom)
        r = msxrun.start(machine, script, timeout=90, args=["-carta", name])
    t = {}
    for w, x in re.findall(r"SC (\S+) ([\d.]+)", str(r.messages or "") + str(r.out or "")):
        t.setdefault(w, float(x))
    return {n: "%.1f" % (1000 * (t[n + "/b"] - t[n + "/a"])) for n, _, _ in marks if n + "/b" in t}


def main():
    record = sys.argv[1:] == ["--record"]
    machines = REFS if record else OURS
    with ThreadPoolExecutor(4) as ex:
        got = dict(zip(machines, ex.map(run, machines)))
    lines = ["%s: %s" % (m, "  ".join("%s %s" % x for x in r.items())) for m, r in got.items()]
    print("\n".join(lines))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/screentime_probe.py --record\n" + "\n".join(lines) + "\n")
        return 0
    with open(OUT) as f:
        want = {l.split(": ")[0]: dict(x.rsplit(" ", 1) for x in l.strip().split(": ")[1].split("  ")) for l in f if not l.startswith("#")}
    bad = [f"{m} {k}: {got[m].get(k)}, the originals {[want[r][k] for r in rs]}" for m, rs in OURS.items() for k in KEYS(m)
           if not any(SAME(got[m].get(k), want[r][k]) for r in rs)]
    print("screentime_probe: %d machines, %d answers differ" % (len(got), len(bad)), *bad, sep="\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
