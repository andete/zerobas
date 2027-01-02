#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""slot0calls_probe.py -- RDSLT, WRSLT and EXTROM into page 0 of the BIOS's own slot, on machines with everything in slot 0's subslots.

    python3 probes/disk/slot0calls_probe.py --check       # ours against evidence/slot0calls_probe.out (part of make sharedslot-acceptance)
    python3 probes/disk/slot0calls_probe.py --refs        # a CF-3300 and an NMS 8250 laid out so, printed

Our own program calls WRSLT, RDSLT and CALSLT with the slot of the RAM or the sub-ROM and prints what comes back. The machines are made from
installed ones by probes/disk/sharedslot_probe.py. In the text a call into RAM (CALSLT) is only asked of the originals: it hangs there.
CLEAN-ROOM: own code, published entries; the bytes written and read are our own.
"""
import concurrent.futures
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "probes", d) for d in ("lib", "disk")]
import basrun  # noqa: E402
import probe_tmp  # noqa: E402,F401
import sharedslot_probe as shared  # noqa: E402

OUT = os.path.join(ROOT, "evidence", "slot0calls_probe.out")
MACHINES = {"MSX1": ("National_CF-3300", "zerobas_MSX1_EU_DISK", {"all in slot 0": ({"B": "0-0", "F": "0-1", "R": "0-2"}, 0x88, None),
                                                                "RAM 0-1": ({"B": "0-0", "F": "0-3", "R": "0-1"}, 0x84, None)}),
            "MSX2": ("Philips_NMS_8250", "zerobas_MSX2_EU_DISK", {"all in slot 0": ({"B": "0-0", "S": "0-1", "R": "0-2", "F": "0-3"}, 0x88, 0x84),
                                                                "RAM 0-1, sub-ROM 0-3": ({"B": "0-0", "S": "0-3", "R": "0-1", "F": "0-2"}, 0x84, 0x8C)})}
# store: the interrupt state (P/V of LD A,I), A, E and HL at $D200, then port $A8 and page 3's subslots
STORE = "F5 D5 E5 ED 57 F5 E1 7D E6 04 32 00 D2 E1 22 03 D2 E1 7D 32 02 D2 F1 32 01 D2 DB A8 32 05 D2 3A FF FF 2F 32 06 D2 FB C9"
CALLS = {"WRSLT, RAM page 0": ("ram", "FB 21 00 2F 1E 44 3E SS CD 14 00"),
         "RDSLT, RAM page 0": ("ram", "21 00 2F 1E 5A 3E SS CD 14 00 FB 21 00 2F 1E 00 3E SS CD 0C 00"),
         "RDSLT, RAM page 1": ("ram", "21 00 6F 1E 5B 3E SS CD 14 00 FB 21 00 6F 1E 00 3E SS CD 0C 00"),
         "CALSLT, RAM page 0": ("ram", "21 00 2F 1E C9 3E SS CD 14 00 FB DD 21 00 2F FD 21 00 SS 21 34 12 CD 1C 00"),
         "EXTROM, GETPLT": ("sub", "FB 1E 00 DD 21 49 01 3E 04 21 34 12 CD 5F 01"),
         "CALSLT, GETPLT": ("sub", "FB 1E 00 DD 21 49 01 FD 21 00 SS 3E 04 21 34 12 CD 1C 00")}


def program(code, slot):
    data = [b for b in (code.replace("SS", f"{slot:02X}") + " " + STORE).split()]
    return ("10 CLEAR 200,&HCFFF:DEFINT A-Z:FOR I=0 TO " + str(len(data) - 1) + ':READ A$:POKE &HD000+I,VAL("&H"+A$):NEXT\n20 DEFUSR=&HD000:A=USR(0)\n'
            '30 FOR I=0 TO 6:LPRINT RIGHT$("0"+HEX$(PEEK(&HD200+I)),2);" ";:NEXT:LPRINT:END\n'
            + "".join(f"{100 + i} DATA {','.join(data[i:i + 20])}\n" for i in range(0, len(data), 20)))


def ask(job):
    machine, code, slot = job
    got = basrun.run(program(code, slot), [machine], {}, 45)
    got = list(got.values())[0] if isinstance(got, dict) else got[0]
    m = re.match(r"(\w\w) (\w\w) (\w\w) (\w\w) (\w\w) (\w\w) (\w\w)", " ".join(got.printer))
    return "interrupts {} A={} E={} HL={}{} $A8={} subslots={}".format("on," if m[1] == "04" else "off,", m[2], m[3], m[5], m[4], m[6], m[7]) if m else "hangs"


def main():
    refs = "--refs" in sys.argv
    with tempfile.TemporaryDirectory(prefix="slot0_") as td:
        folder = os.path.join(td, "share")
        shared.share(folder)
        os.environ["OPENMSX_USER_DATA"] = folder
        jobs = {}
        for gen, (ref, ours, layouts) in MACHINES.items():
            source = os.path.join(os.environ["OPENMSX_SYSTEM_DATA"] if refs else shared.BASE, "machines", (ref if refs else ours) + ".xml")
            for i, (name, (places, ram, sub)) in enumerate(layouts.items()):
                shared.built_in(folder, f"slot0{gen}{i}", source, places)
                for call, (kind, code) in CALLS.items():
                    slot = ram if kind == "ram" else sub
                    if slot and (refs or call != "CALSLT, RAM page 0"):
                        jobs[f"{gen}, {name}: {call}"] = (f"slot0{gen}{i}", code, slot)
        with concurrent.futures.ThreadPoolExecutor(6) as ex:
            got = dict(zip(jobs, ex.map(ask, jobs.values())))
    if refs:
        print("# command: OPENMSX_SYSTEM_DATA=... python3 probes/disk/slot0calls_probe.py --refs")
        print("# A National CF-3300 (MSX1) and a Philips NMS 8250 (MSX2) with their ROMs, RAM and drive moved to subslots of slot 0, the BIOS in 0-0")
        for k, v in got.items():
            print(f"{k} = {v}")
        return 0
    want = dict(ln.split(" = ", 1) for ln in open(OUT).read().splitlines() if " = " in ln)
    bad = [k for k in got if got[k] != want.get(k) and k not in KNOWN]
    for k in bad:
        print(f"FAIL {k}: {got[k]}\n     the original: {want.get(k)}")
    print(f"slot0calls: {len(got)} calls, {len(bad)} differ, {sum(got[k] != want[k] for k in KNOWN)} known")
    return bool(bad)


# D-SLOT0MSX1; and after a CALSLT to the sub-ROM our interrupts are as the routine left them, on, as on the machines with the sub-ROM in slot 3
KNOWN = [f"MSX1, {n}: {c}" for n in MACHINES["MSX1"][2] for c in ("WRSLT, RAM page 0", "RDSLT, RAM page 0")] + [
    f"MSX2, {n}: CALSLT, GETPLT" for n in MACHINES["MSX2"][2]]

if __name__ == "__main__":
    sys.exit(main())
