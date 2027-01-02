#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The subslot register ($FFFF): what the prompt finds in it after a start with a disk, and which disk statements keep a program's value.

A program that wants RAM in all four pages may set it by POKE -1. The first row is page 0's subslot at the prompt, `RAM` when it is
that of page 3; the others are the register after the statement: `kept`, or `page 1` when page 1 alone has gone back to what it had
at the prompt.

    python3 probes/bios/subslot_probe.py [MACHINE ...]          five originals, or the machines named
    python3 probes/bios/subslot_probe.py --check MACHINE ...    ours against the originals' answers

MACHINE@2 is a turbo R in MSX-DOS 2 mode. With the disk ROM in a cartridge (MACHINE+EXTENSION) page 1 has no subslot of its own to go
back to, and every row is `kept`.

CLEAN-ROOM: typed commands, our own files, the subslot register through PEEK(-1) and the text screen.
"""
import pathlib
import struct
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "probes/lib")]
import msxrun  # noqa: E402

REFS = ["Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT@2", "Philips_NMS_8250+msxdos2"]
KEPT = ["REM", "FILES", "A=DSKF(0)", 'BLOAD"X"', 'BLOAD"X",R', 'BSAVE"Y",&HC000,&HC010', 'SAVE"P"', 'OPEN"T"FORINPUTAS#1', "INPUT#1,A$", "CLOSE",
        'OPEN"U"FOROUTPUTAS#1:PRINT#1,"X":CLOSE', "A$=DSKI$(0,3)", 'KILL"U"', 'NAME"T"AS"T2"', 'COPY"T2"TO"T"',
        'OPEN"T"AS#1:FIELD#1,1ASA$:GET#1,1:CLOSE', 'RUN"P"', 'LOAD"P",R']
PAGE1 = ['LOAD"P"', 'KILL"NO"', 'LOAD"NO"']
KNOWN = {'LOAD"P"': "kept"}  # ours, a listed difference: nothing runs after a LOAD but what is typed
SHOW = "?HEX$(255-PEEK(&HFFFF))"


def answer(rows):
    text = [r.strip() for r in rows if r.strip()]
    try:
        return int(text[text.index(SHOW) + 1], 16)
    except (ValueError, IndexError):
        return None


def run(name):
    machine, _, dos2 = name.partition("@")  # @2: the disk goes in after the start
    late = {"before": "diska eject\n"} if dos2 else {}
    head = ["!diska $::dir/a.dsk"] if dos2 else [""]
    start = struct.pack("<BHHHB", 0xFE, 0xC000, 0xC000, 0xC000, 0xC9)
    disk = msxrun.disk({"X": start, "T": "HELLO\r\n", "P": "10 REM\r\n"})
    first = answer(msxrun.session(machine, [*head, "SCREEN0:WIDTH37:CLS", SHOW], disks={"a": disk}, silent=8, limit=90, **late).screens[-1])
    if first is None:
        return ["?"]
    ram = first >> 6
    value = ram * 0x55
    lines = [*head, "SCREEN0:WIDTH37"]
    for statement in KEPT + PAGE1:
        lines += [f"POKE-1,{value}", statement, "CLS", SHOW]
    screens = msxrun.session(machine, lines, disks={"a": disk}, silent=8, limit=600, **late).screens
    out = ["RAM" if first & 3 == ram else "not RAM"]
    for k in range(len(KEPT + PAGE1)):
        got = answer(screens[5 + 4 * k]) if len(screens) > 5 + 4 * k else None
        out.append("kept" if got == value else "page 1" if got == value & 0xF3 | first & 0x0C else "?" if got is None else f"{got:02X}")
    return out


def main():
    check = "--check" in sys.argv
    machines = [a for a in sys.argv[1:] if a != "--check"] or REFS
    want = ["RAM"] + ["kept"] * len(KEPT) + ["page 1"] * len(PAGE1)
    bad = 0
    with ThreadPoolExecutor(4) as ex:
        for machine, got in zip(machines, ex.map(run, machines)):
            print(machine)
            for name, g, w in zip(["page 0 at the prompt", *KEPT, *PAGE1], got + ["?"] * len(want), want):
                w = "kept" if "+" in machine and w == "page 1" else w
                wrong = check and g != KNOWN.get(name, w)
                bad += wrong
                if wrong or not check:
                    print(f"  {name}: {g}" + (f"   WRONG, expected: {KNOWN.get(name, w)}" if wrong else ""))
    if check:
        print("FAIL" if bad else "ALL PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
