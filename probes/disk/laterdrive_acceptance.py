#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: black box: typed BASIC lines and the text screen.
"""laterdrive -- the disk ROM as the second disk interface, behind one that came first. `make laterdrive-acceptance`.

    python3 probes/disk/laterdrive_acceptance.py             our disk ROM behind another copy of itself, compared with the recorded answers
    python3 probes/disk/laterdrive_acceptance.py --record    the VG-8020 with an NMS 1200 and an HBD-F1
    python3 probes/disk/laterdrive_acceptance.py --behind    ours behind each of those two, on the VG-8020 (needs their ROMs)

Each interface has one drive with a disk of its own. The answers are in evidence/laterdrive_ref.out. With CTRL held at power-on each drive
has one letter. The rows go back to the first interface after the second one was used: the later driver has to leave its cells alone.
"""
import concurrent.futures
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import msxrun  # noqa: E402

REF = os.path.join(ROOT, "evidence", "laterdrive_ref.out")
RECORD, BEHIND = "--record" in sys.argv, "--behind" in sys.argv
OURS = ["zerobas_MSX1_EU+zerobas-disk+zerobas-disk"]
MAKERS = ["Philips_VG_8020+Philips_NMS_1200+zerobas-disk", "Philips_VG_8020+Sony_HBD-F1+zerobas-disk"]
SETUPS = ["Philips_VG_8020+Philips_NMS_1200+Sony_HBD-F1"] if RECORD else MAKERS if BEHIND else OURS
# name, CTRL held, the lines typed; "~" in front: no Enter behind it
ROWS = [("files, and back to A:", 0, ['FILES"C:"', 'FILES"A:"', 'FILES"C:"', 'FILES"A:"', 'RUN"C:P2.BAS"', 'RUN"A:P1.BAS"']),
        ("copies both ways", 0, ['COPY"A:DISK1.TXT"TO"C:"', 'COPY"C:DISK2.TXT"TO"A:"', 'COPY"C:DISK1.TXT"TO"C:X"', "CLS", 'FILES"C:"', 'FILES"A:"', "PRINT DSKF(1);DSKF(3)"]),
        ("save, load, kill", 0, ["10 PRINT 6*7", 'SAVE"C:NEW"', 'SAVE"A:OLD",A', 'KILL"C:P2.BAS"', 'KILL"A:P1.BAS"', "NEW", 'RUN"C:NEW"', 'FILES"C:"', 'FILES"A:"']),
        ("the letter D:", 0, ['FILES"C:"', 'FILES"D:"', "~ ", 'FILES"A:"', 'FILES"D:"', 'FILES"E:"']),
        ("CTRL held", 1, ['FILES"A:"', 'FILES"B:"', 'COPY"B:DISK2.TXT"TO"A:"', 'FILES"A:"', 'FILES"C:"', "PRINT DSKF(2)"])]


def run(job):
    machine, (name, ctrl, lines) = job
    disks = {drive: msxrun.disk({f"DISK{i}.TXT": f"hello from {i}", f"P{i}.BAS": f"10 PRINT {i}"}) for i, drive in ((1, "a"), (2, "b"))}
    held = "keymatrixdown 6 2\nafter time 10 { keymatrixup 6 2 }\n" if ctrl else ""
    got = msxrun.session(machine, ["SCREEN 0", *lines], disks=disks, before=held)
    if len(got.screens) <= len(lines):
        return f"== {name}\n| did not run: {got.messages}"
    rows = [" ".join("".join(c if " " <= c < "\x7f" else "." for c in x).split()) for x in got.screens[-1]]
    return "\n".join(["== " + name] + ["| " + x for x in rows if x and not x.startswith("color")])


jobs = [(s, r) for s in SETUPS for r in ROWS]
with concurrent.futures.ThreadPoolExecutor(4) as ex:
    got = list(ex.map(run, jobs))
if RECORD:
    open(REF, "w").write("# command: python3 probes/disk/laterdrive_acceptance.py --record\n" + "\n".join(got) + "\n")
    print(open(REF).read(), end="")
    sys.exit()
want = ["== " + x.rstrip("\n") for x in re.split(r"(?m)^== ", open(REF).read())[1:]] * len(SETUPS)
bad = [(j, w, g) for j, w, g in zip(jobs, want, got) if w != g]
for (s, _), w, g in bad:
    print("%s: the reference:\n%s\nours:\n%s\n" % (s, w, g))
print("laterdrive: %d of %d cases as the VG-8020 with an NMS 1200 and an HBD-F1" % (len(got) - len(bad), len(want)))
sys.exit(bool(bad) or len(want) != len(got))
