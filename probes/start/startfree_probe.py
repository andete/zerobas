#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: the text screen of machines emulated in openMSX, read after a start. No ROM byte is read, no code is followed.
"""The start-up header: which machines name the free memory, and on which row the prompt stands.

    python3 probes/start/startfree_probe.py --record      the originals' answers to evidence/startfree_probe.out
    python3 probes/start/startfree_probe.py --check       ours against them, each against the originals of its generation and country"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "probes/lib"))
import msxrun  # noqa: E402

OUT = os.path.join(R, "evidence/startfree_probe.out")
NO_DRIVE = "after time 0.5 { keymatrixdown 6 1 }\nafter time 12 { keymatrixup 6 1 }\n"     # SHIFT keeps an original's own disk ROM out
# kind -> the originals, ours
KINDS = {
    "MSX1": ("Philips_VG_8020 Toshiba_HX-10", "zerobas_MSX1_EU"),
    "MSX2 Europe": ("Philips_NMS_8250/ Sony_HB-F700P/", "zerobas_MSX2_EU"),
    "MSX2 Europe, drive": ("Philips_NMS_8250 Sony_HB-F700P Philips_VG_8230 Philips_NMS_8255", "zerobas_MSX2_EU_DISK"),
    "MSX2 Japan": ("Sony_HB-F1XD/ Sony_HB-F900/", "zerobas_MSX2_JP"),
    "MSX2 Japan, drive": ("Sony_HB-F1XD Sony_HB-F900", "zerobas_MSX2_JP_DISK"),
    "MSX2+": ("Panasonic_FS-A1WSX/ Panasonic_FS-A1FX/", "zerobas_MSX2P_JP"),
    "MSX2+, drive": ("Panasonic_FS-A1WSX Panasonic_FS-A1FX", "zerobas_MSX2P_JP_DISK"),
    "turbo R, drive": ("Panasonic_FS-A1ST Panasonic_FS-A1GT", "zerobas_MSXTR_JP_DISK"),
}


def look(machine):
    """the header's rows: "free" for the free memory, "disk" for the disk ROM's line, "-" for an empty one, up to the prompt"""
    s = msxrun.session(machine.rstrip("/"), ["PRINT 1"], silent=6, limit=60, before=NO_DRIVE if machine.endswith("/") else "")
    rows = [x.strip() for x in s.screens[-1]] if s.screens else []
    if "Ok" not in rows:
        return "no prompt: " + s.messages.strip()[-200:]
    return " ".join("free" if re.fullmatch(r"\d+ Bytes free", x) else "disk" if x.startswith("Disk BASIC") else "-" if not x else "text" for x in rows[:rows.index("Ok")])


def main():
    record = "--record" in sys.argv
    jobs = [m for refs, ours in KINDS.values() for m in (refs.split() if record else [ours])]
    with ThreadPoolExecutor(6) as pool:
        got = dict(zip(jobs, pool.map(look, jobs)))
    if record:
        with open(OUT, "w") as f:
            f.write("# command: python3 probes/start/startfree_probe.py --record\n# the rows of the start-up header above the prompt; a machine with / was started without its drive\n")
            for kind, (refs, _) in KINDS.items():
                f.writelines(f"{kind}\t{m}\t{got[m]}\n" for m in refs.split())
        return print(open(OUT).read())
    want = {}
    for line in open(OUT):
        if not line.startswith("#"):
            kind, _, rows = line.rstrip("\n").split("\t")
            want.setdefault(kind, set()).add(rows)
    bad = 0
    for kind, (_, ours) in KINDS.items():
        ok = {got[ours]} == want[kind]
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {ours}: {got[ours]}" + ("" if ok else f"; the originals: {sorted(want[kind])}"))
    print(f"{len(KINDS) - bad} of {len(KINDS)} kinds of machine as the originals")
    return bad and 1


if __name__ == "__main__":
    sys.exit(main())
