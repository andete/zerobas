#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Where in the picture a screen call comes back.

A cartridge of our own waits for the interrupt, lets D quarters of a frame go by and calls a published BIOS entry, with the interrupts off or on.
The row of the picture that the VDP is at when the call returns is printed for D = 0, 1, 2 and 3. A call that waits for the end of the picture
comes back at the same row four times.

Measured are only the call's own time and place; nothing of a ROM is read.

    python3 probes/bios/modeframe_probe.py --record              six originals to evidence/modeframe_probe.out
    python3 probes/bios/modeframe_probe.py --check [MACHINE...]  ours against the original of the same generation
"""
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import probe_tmp  # noqa: E402,F401 -- temporary files go to the shared folder
import msxrun  # noqa: E402

CALLS = [("CHGMOD %d" % m, 0x5F, m) for m in range(9)] + [
    ("INITXT", 0x6C, 0), ("INIT32", 0x6F, 0), ("INIGRP", 0x72, 0), ("INIMLT", 0x75, 0), ("SETTXT", 0x78, 0), ("SETGRP", 0x7E, 0),
    ("CLS", 0xC3, 0), ("TOTEXT", 0xD2, 0), ("DISSCR", 0x41, 0), ("ENASCR", 0x44, 0),
    ("SETT32", 0x7B, 0), ("SETMLT", 0x81, 0), ("SETPAG", 0x1013D, 0), ("CHGMDP", 0x101B5, 5)]           # from $10000 on: the sub-ROM's
REFS = ["Philips_VG_8020", "National_CF-3300", "Philips_NMS_8250", "Sony_HB-F700P", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT"]
PAIRS = {"zerobas_MSX1_EU": "Philips_VG_8020", "zerobas_MSX2_EU": "Philips_NMS_8250", "zerobas_MSX2P_JP": "Panasonic_FS-A1WSX",
         "zerobas_MSXTR_JP": "Panasonic_FS-A1GT"}
START = 0x4010
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "modeframe_probe.out")


def cartridge(calls):
    """For each call: SCREEN 1, EI HALT, a wait of D, DI or EI, A = the mode, the call, and a marked place behind it."""
    code = bytearray([0xF3, 0x31, 0x00, 0xE0])                      # di; ld sp,$E000
    marks = []
    for _, entry, mode in calls:
        for ints in (0xF3, 0xFB):
            for d in range(4):
                code += bytes([0xFB, 0x3E, 0x01, 0xCD, 0x5F, 0x00, 0xFB, 0x76])     # ei; CHGMOD 1; ei; halt
                wait = d * 690 + 60                                 # times 26 cycles: a quarter of a frame each
                code += bytes([0x11, wait & 255, wait >> 8, 0x1B, 0x7A, 0xB3, 0x20, 0xFB])
                code += bytes([ints, 0x3E, mode, 0xB7])             # A = the mode, NC and NZ or Z as the mode says
                if entry == 0xC3:
                    code += bytes([0xAF])                           # CLS wants Z
                code += bytes([0xCD, entry & 255, entry >> 8]) if entry < 0x10000 else bytes([0xDD, 0x21, entry & 255, entry >> 8 & 255, 0xCD, 0x5F, 0x01])
                marks.append(START + len(code))
                code += bytes([0x00])
    marks.append(START + len(code))
    code += bytes([0xF3, 0x18, 0xFE])
    rom = bytearray(0x4000)
    rom[0:4] = bytes([0x41, 0x42, START & 255, START >> 8])
    rom[START - 0x4000:START - 0x4000 + len(code)] = code
    return bytes(rom), marks


TCL = '''set throttle off
set ::mf_r {}
proc mf_mark {} { lappend ::mf_r [machine_info VDP_line_in_frame] }
proc mf_end {} { puts stderr "ROWS $::mf_r"; exit }
foreach a {MARKS} { debug set_bp $a {[pc_in_slot 1]} mf_mark }
debug set_bp LAST {[pc_in_slot 1]} mf_end
after realtime 90 mf_end
'''


def rows(machine):
    msx1 = "MSX1" in machine or machine in REFS[:2]
    calls = [c for c in CALLS if not (msx1 and c[1] >= 0x10000)]
    rom, marks = cartridge(calls)
    with tempfile.NamedTemporaryFile(suffix=".rom", prefix="modeframe_") as f:
        f.write(rom)
        f.flush()
        script = TCL.replace("MARKS", " ".join(map(str, marks[:-1]))).replace("LAST", str(marks[-1]))
        run = msxrun.start(machine, script, args=["-carta", f.name, "-romtype", "Normal4000"], timeout=110)
    got = [int(x) for line in (str(run.messages or "") + str(run.out or "")).splitlines() if line.startswith("ROWS") for x in line.split()[1:]]
    return {(calls[i // 8][0], "on" if i % 8 > 3 else "off"): got[i:i + 4] for i in range(0, len(got), 4)}


def table(machines):
    with ThreadPoolExecutor(4) as pool:
        return dict(zip(machines, pool.map(rows, machines)))


def waits(four):
    """The four returns lie within an interrupt routine of each other, across the end of the frame as well."""
    return len(four) == 4 and any(all((r - s) % lines < 35 for r in four) for s in four for lines in (262, 313))


def main(args):
    if args[:1] == ["--record"]:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/bios/modeframe_probe.py --record\n# MACHINE: call, interrupts at the call, the row at the return for D = 0 to 3\n")
            for m, t in table(REFS).items():
                f.writelines(f"{m}: {name}, {ints}: {' '.join(map(str, r))}\n" for (name, ints), r in t.items())
        return 0
    want = {}
    with open(OUT) as f:
        for line in f:
            if line[0] != "#":
                m, call, r = line.split(": ")
                want[m, call] = [int(x) for x in r.split()]
    bad = 0
    for m, t in table([a for a in args if a != "--check"] or list(PAIRS)).items():
        wrong = 0
        for (name, ints), r in t.items():
            o = want[PAIRS[m], f"{name}, {ints}"]
            if waits(r) != waits(o) or waits(o) and ints == "off" and name.startswith(("CHGMOD", "INI")) and max(map(abs, (a - b for a, b in zip(r, o)))) > 3:
                wrong += 1
                print(f"WRONG {m} {name}, interrupts {ints}: original {o}, ours {r}")
        n = len(CALLS) * 2 - 4 * ("MSX1" in m)
        wrong += len(t) != n
        print(f"modeframe {m}: {len(t) - wrong} of {n} calls come back at the moment the {PAIRS[m]} does")
        bad += wrong
    return bad > 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["--check"]))
