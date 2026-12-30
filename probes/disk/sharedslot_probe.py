#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""sharedslot_probe.py -- MSX-DOS and Disk BASIC on a machine with the BIOS in slot 0-0 and the RAM in 0-2, our disk ROM a cartridge.

    make -s sharedslot-acceptance
There page 0 changes between the BIOS and the RAM by the subslot alone. The machine is made from the installed zerobas_MSX1_EU, whose RAM has
a slot of its own; the same lines are typed on both and the screens have to be the same.
CLEAN-ROOM: our own ROMs and zerobas-dos only.
"""
import concurrent.futures
import os
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402,F401

BASE = os.environ.get("OPENMSX_USER_DATA") or os.path.join(os.environ.get("OPENMSX_HOME") or os.path.expanduser("~/.openMSX"), "share")
FROM = "zerobas_MSX1_EU"
LINES = ["", "DIR", "COPY COMMAND.COM A.COM", "DIR/W", "BASIC", 'PRINT TIME>0;PEEK(&HF368)', 'OPEN"T"FOR OUTPUT AS#1:PRINT#1,"abc":CLOSE', '10 PRINT "hello"', 'SAVE"P"',
         'NEW', 'RUN"P"', 'OPEN"R"AS#1:FIELD#1,9 AS A$:LSET A$="xyz":PUT#1,3:CLOSE', 'COPY"P"TO"Q":KILL"P":NAME"Q"AS"Z"',
         'BSAVE"B",&HC000,&HC300:BLOAD"B"', 'FILES', "CALL SYSTEM", "TYPE T", "DEL A.COM", "DIR/W", "BASIC", 'OPEN"T"FOR INPUT AS#1:INPUT#1,A$:PRINT A$;DSKF(0)',
         'CLOSE:LOAD"Z":LIST']


def share(folder):
    """openMSX's user folder with the machine beside what is there."""
    os.makedirs(os.path.join(folder, "machines"))
    for d in (BASE, os.path.join(BASE, "machines")):
        for n in os.listdir(d):
            if n not in ("machines", ".filecache"):
                os.symlink(os.path.realpath(os.path.join(d, n)), os.path.join(folder, os.path.relpath(d, BASE), n))
    tree = ET.parse(os.path.join(BASE, "machines", FROM + ".xml"))
    dev = tree.getroot().find("devices")
    slots = {p.get("slot"): p for p in dev.findall("primary")}
    ram = next(p for p in slots.values() if p.find(".//RAM") is not None)
    zero = slots["0"]
    assert ram is not zero, "the RAM is in slot 0 already"
    rom, sub = list(zero), {}
    for e in rom:
        zero.remove(e)
    for n in "0123":
        sub[n] = ET.SubElement(zero, "secondary", slot=n)
    sub["0"].extend(rom)
    inside = ram.find("secondary") if ram.find("secondary") is not None else ram
    sub["2"].extend(list(inside))
    n = ram.get("slot")
    for e in list(ram):
        ram.remove(e)
    ram.attrib.update(slot=n, external="true")
    head = "<?xml version='1.0' ?>\n<!DOCTYPE msxconfig SYSTEM 'msxconfig2.dtd'>\n"      # openMSX wants it, and the parser drops it
    open(os.path.join(folder, "machines", "sharedslot.xml"), "w").write(head + ET.tostring(tree.getroot(), encoding="unicode"))


def main():
    with tempfile.TemporaryDirectory(prefix="sharedslot_") as td:
        folder = os.path.join(td, "share")
        share(folder)
        os.environ["OPENMSX_USER_DATA"] = folder
        dos = open(os.environ.get("ZEROBAS_DOS_DISK") or os.path.join(ROOT, "build", "zerobas-dos-720k.dsk"), "rb").read()
        with concurrent.futures.ThreadPoolExecutor(2) as ex:
            own, shared = ex.map(lambda m: msxrun.session(m + "+zerobas-disk", LINES, disks={"a": dos}, limit=100), (FROM, "sharedslot"))
    bad = 0
    for i, line in enumerate(LINES):
        a, b = (["\n".join(x.rstrip() for x in s.screens[i]).strip() if i < len(s.screens) else None for s in (own, shared)])
        if not a or a != b:
            bad += 1
            print(f"FAIL after {line!r}\n  RAM in a slot of its own:\n{a}\n  RAM in 0-2:\n{b}")
    print(f"sharedslot: {len(LINES)} lines on two machines, {bad} differ")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
