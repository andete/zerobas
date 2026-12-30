#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""sharedslot_probe.py -- MSX-DOS and Disk BASIC on machines whose RAM lies in other slots than usual, our disk ROM a cartridge.

    make -s sharedslot-acceptance                         # ours: the sessions, and the slots against evidence/ramslots_ref.out
    python3 probes/disk/sharedslot_probe.py --refs        # the originals' answers (a VG-8020 with two makers' disk ROMs), printed

SESSIONS: the same lines typed on an ordinary machine and on others (the BIOS and the RAM in one expanded slot, the RAM in two or three slots):
the screens have to be the same. SLOTS: our own S.COM prints port $A8 under MSX-DOS, so which slot each page's RAM comes from; with less than
64 KB there is no MSX-DOS and BASIC starts. The machines are made here from installed ones.
CLEAN-ROOM: our own program, screens only; no ROM byte is read.
"""
import concurrent.futures
import copy
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", "lib")]
import msxrun  # noqa: E402
import probe_tmp  # noqa: E402,F401

BASE = os.environ.get("OPENMSX_USER_DATA") or os.path.join(os.environ.get("OPENMSX_HOME") or os.path.expanduser("~/.openMSX"), "share")
OURS, REF = "zerobas_MSX1_EU", "Philips_VG_8020"
TABLE = os.path.join(ROOT, "evidence", "ramslots_ref.out")
LINES = ["", "DIR", "COPY COMMAND.COM A.COM", "DIR/W", "BASIC", 'PRINT TIME>0;PEEK(&HF368)', 'OPEN"T"FOR OUTPUT AS#1:PRINT#1,"abc":CLOSE', '10 PRINT "hello"', 'SAVE"P"',
         'NEW', 'RUN"P"', 'OPEN"R"AS#1:FIELD#1,9 AS A$:LSET A$="xyz":PUT#1,3:CLOSE', 'COPY"P"TO"Q":KILL"P":NAME"Q"AS"Z"',
         'BSAVE"B",&HC000,&HC300:BLOAD"B"', 'FILES', "CALL SYSTEM", "TYPE T", "DEL A.COM", "DIR/W", "BASIC", 'OPEN"T"FOR INPUT AS#1:INPUT#1,A$:PRINT A$;DSKF(0)',
         'CLOSE:LOAD"Z":LIST']
# A layout: the BIOS's subslot in slot 0 (None: slot 0 is not expanded), then the RAM as (slot, pages) or (slot, subslot, pages).
SESSIONS = {"plain": (None, ("3", "0123")), "bios 0-0, RAM 0-2": (0, ("0-2", "0123")), "bios 0-0, RAM 3-2": (0, ("3-2", "0123")), "RAM 3-1 and 3-2": (None, ("3-1", "01"), ("3-2", "23")),
            "RAM 2 and 3": (None, ("2", "01"), ("3", "23")), "bios 0-0, RAM 0-2 and 0-3": (0, ("0-2", "01"), ("0-3", "23")), "bios 0-0, RAM 3 and 0-2": (0, ("3", "01"), ("0-2", "23")),
            "RAM 2, page 3 in 3": (None, ("2", "012"), ("3", "3")), "RAM 0, 2 and 3": (None, ("0", "2"), ("2", "01"), ("3", "3"))}
SLOTS = {"64K in 3": (("3", "0123"),), "64K in 2 and in 3": (("2", "0123"), ("3", "0123")), "pages 0-1 in 2, all in 3": (("2", "01"), ("3", "0123")),
         "all in 2, pages 2-3 in 3": (("2", "0123"), ("3", "23")), "all in 3-0 and in 3-2": (("3-0", "0123"), ("3-2", "0123")), "pages 0-1 in 3-0, all in 3-1": (("3-0", "01"), ("3-1", "0123")),
         "pages 0-1 in 2-1, all in 2-3 and in 3": (("2-1", "01"), ("2-3", "0123"), ("3", "0123")), "pages 2-3 in 2, 0-1 in 3": (("2", "23"), ("3", "01")),
         "page 0 in 2, 1-3 in 3": (("2", "0"), ("3", "123")), "page 0 in 2, all in 3": (("2", "0"), ("3", "0123")), "page 1 in 2, 0 2 3 in 3": (("2", "1"), ("3", "023")),
         "page 1 in 2, all in 3": (("2", "1"), ("3", "0123")), "page 2 in 0, 0-1 in 2, 3 in 3": (("0", "2"), ("2", "01"), ("3", "3")),
         "no page 0": (("3", "123"),), "no page 1": (("3", "023"),), "pages 2-3 only": (("3", "23"),)}


def share(folder):
    """openMSX's user folder: what is there, and room for own machines."""
    os.makedirs(os.path.join(folder, "machines"))
    for d in (BASE, os.path.join(BASE, "machines")):
        for n in os.listdir(d) if os.path.isdir(d) else ():
            if n not in ("machines", ".filecache"):
                os.symlink(os.path.realpath(os.path.join(d, n)), os.path.join(folder, os.path.relpath(d, BASE), n))


def machine(folder, name, source, bios, *ram):
    """A machine file: SOURCE's with its main ROM and RAM laid out as asked."""
    tree = ET.parse(source)
    dev = tree.getroot().find("devices")
    old = {p.get("slot"): p for p in dev.findall("primary")}
    roms = [copy.deepcopy(r) for r in old["0"].iter("ROM")]
    if any(s == "0" for s, _ in ram):               # the logo ROM is in page 2
        roms = [r for r in roms if "ogo" not in r.get("id")]
    for p in old.values():
        dev.remove(p)
    slots = {n: ET.Element("primary", slot=n) for n in "0123"}

    def place(where):
        p, _, s = where.partition("-")
        if not s:
            return slots[p]
        if not slots[p].findall("secondary"):
            for n in "0123":
                ET.SubElement(slots[p], "secondary", slot=n)
        return slots[p].findall("secondary")[int(s)]
    place("0" if bios is None else f"0-{bios}").extend(roms)
    for i, (where, pages) in enumerate(ram):
        for page in pages:
            r = ET.SubElement(place(where), "RAM", id=f"RAM{i}{page}")
            ET.SubElement(r, "mem", base=hex(0x4000 * int(page)), size="0x4000")
    for p in slots.values():
        if not len(p):
            p.set("external", "true")
    for n in "3210":
        dev.insert(0, slots[n])
    head = "<?xml version='1.0' ?>\n<!DOCTYPE msxconfig SYSTEM 'msxconfig2.dtd'>\n"      # openMSX wants it, and the parser drops it
    open(os.path.join(folder, "machines", name + ".xml"), "w").write(head + ET.tostring(tree.getroot(), encoding="unicode"))


def s_com():
    """Our own program: port $A8, then the subslots of page 3's slot (the inverse of what $FFFF reads), in hexadecimal."""
    nibble = bytes([0xE6, 15, 0xC6, 0x90, 0x27, 0xCE, 0x40, 0x27, 0x5F, 0x0E, 2, 0xC3, 5, 0])       # and 15 / add $90 / daa / adc $40 / daa / BDOS 2
    both = bytes([0xF5, 0x0F, 0x0F, 0x0F, 0x0F, 0xCD, 18, 1, 0xF1])                                 # push af / rrca x 4 / call nibble / pop af, runs into it
    return bytes([0xDB, 0xA8, 0xCD, 9, 1, 0x3A, 0xFF, 0xFF, 0x2F]) + both + nibble                  # in a,($A8) / call both / ld a,($FFFF) / cpl


def slots(machines, dos):
    """{(layout, disk ROM): the answer}: $A8, with the subslots behind it where slot 3 has them, or `BASIC` when MSX-DOS did not start."""
    disk = msxrun.disk({"S.COM": s_com()}, base=dos)
    script = """set save_settings_on_exit false
after time 3 {type_via_keybuf "\\r"}
after time 14 {type_via_keybuf "\\r"}
after time 20 {type_via_keybuf "S\\r"}
after time 25 {catch {puts $::out [get_screen]}; exit}
"""

    def one(job):
        text = msxrun.start(job[1], script, disks={"a": disk}, timeout=60).out
        got = re.search(r"A>S\s+([0-9A-F]{2})([0-9A-F]{2})\s", text)
        name = job[0] if isinstance(job[0], str) else job[0][0]
        return job[0], got[1] + (got[2] if "3-" in name else "") if got else "BASIC" if re.search(r"^\s*Ok\s*$", text, re.M) else "nothing"
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        return dict(ex.map(one, machines))


def main():
    refs = "--refs" in sys.argv
    dos = os.environ.get("ZEROBAS_DOS_DISK") or os.path.join(ROOT, "build", "zerobas-dos-720k.dsk")
    with tempfile.TemporaryDirectory(prefix="sharedslot_") as td:
        folder = os.path.join(td, "share")
        share(folder)
        os.environ["OPENMSX_USER_DATA"] = folder
        source = os.path.join(os.environ["OPENMSX_SYSTEM_DATA"] if refs else BASE, "machines", (REF if refs else OURS) + ".xml")
        for i, ram in enumerate(SLOTS.values()):
            machine(folder, f"slots{i}", source, None, *ram)
        if refs:
            roms = ("Sony_HBD-F1", "Philips_NMS_1200")
            got = slots([((n, r), f"slots{i}+{r}") for i, n in enumerate(SLOTS) for r in roms], dos)
            print("# command: OPENMSX_SYSTEM_DATA=... python3 probes/disk/sharedslot_probe.py --refs")
            print(f"# {REF} with its RAM laid out as named and the disk ROM of {' / '.join(roms)}: port $A8 under MSX-DOS (bits 7-6 page 3's slot ... 1-0 page 0's; then the same of slot 3's subslots), or BASIC")
            for n in SLOTS:
                print(f"{n}: {' / '.join(got[n, r] for r in roms)}")
            return 0
        want = dict(re.findall(r"^([^#:\n]+): (\w+) / \2$", open(TABLE).read(), re.M))
        for i, (bios, *ram) in enumerate(SESSIONS.values()):
            machine(folder, f"session{i}", source, bios, *ram)
        image = open(dos, "rb").read()
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            shown = list(ex.map(lambda i: msxrun.session(f"session{i}+zerobas-disk", LINES, disks={"a": image}, limit=100).screens, range(len(SESSIONS))))
        got = slots([(n, f"slots{i}+zerobas-disk") for i, n in enumerate(SLOTS)], dos)
    bad = 0
    for name, screens in list(zip(SESSIONS, shown)):
        for i, line in enumerate(LINES):
            a, b = (["\n".join(x.rstrip() for x in s[i]).strip() if i < len(s) else None for s in (shown[0], screens)])
            if not a or a != b:
                bad += 1
                print(f"FAIL {name}, after {line!r}\n  the ordinary machine:\n{a}\n  this one:\n{b}")
                break
    for n in SLOTS:
        if got[n] != want.get(n):
            bad += 1
            print(f"FAIL {n}: {got[n]}, the originals {want.get(n)}")
    print(f"sharedslot: {len(SESSIONS)} machines with {len(LINES)} lines, {len(SLOTS)} RAM layouts, {bad} differ")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
