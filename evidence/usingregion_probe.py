#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""PRINT USING's string fields and currency sign on Japanese and international machines.

CLEAN-ROOM: one BASIC program and what it sends to the printer; no ROM byte is read.

    python3 -u evidence/usingregion_probe.py [MACHINE ...]

$5C is `\\` on an international machine and the yen sign on a Japanese one; it is built with CHR$(92) here.
"""
import os, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
sys.path.insert(0, os.path.join(REPO, "probes", "programs"))
import run_programs                         # noqa: E402

STR = ['"!"', 'Y$+"  "+Y$', 'Y$+Y$', '"&  &"', '"&&"', '"&"', '"& "', '"@"', '"[@]"', '"a@b@c"']
NUM = ['"$$###"', 'Y$+Y$+"###"', '"**$###"', '"**"+Y$+"###"', 'Y$+"###"', '"$###"', '"&###"', '"@###"', '"**###"', 'Y$+Y$+"###.##-"']
CASES = [(f, '"abcdefg"') for f in STR] + [(f, '"abc";"defgh"') for f in ('"&  &-"', 'Y$+"  "+Y$+"-"', '"@-"', '"&-"')] + [(f, "42") for f in NUM]
MACHINES = ["Philips_NMS_8250", "Sony_HB-F700P", "Sony_HB-F1XD", "Sony_HB-F900", "Panasonic_FS-A1WSX", "Panasonic_FS-A1GT",
            "zerobas_MSX2_EU_DISK", "zerobas_MSX2P_JP_DISK", "zerobas_MSXTR_JP_DISK"]


def program():
    out = ["1 CLEAR 500:Y$=CHR$(92):ON ERROR GOTO 9000"]
    for i, (f, v) in enumerate(CASES):
        n = 100 + 10 * i
        out += [f'{n} LPRINT "{i}[";:LPRINT USING {f};{v};:LPRINT "]"']
    return "\n".join(out + ["8000 END", '9000 LPRINT "] ERR";ERR:RESUME NEXT']) + "\n"


def run(m):
    lpt = run_programs.run(m, "using", program(), disk_load=True)[1].replace("\r", "")
    return m, {l.split("[", 1)[0]: l.split("[", 1)[1] for l in lpt.split("\n") if "[" in l}


if __name__ == "__main__":
    ms = sys.argv[1:] or MACHINES
    with ThreadPoolExecutor(4) as ex:
        res = dict(ex.map(run, ms))
    print("| case | " + " | ".join(m.split("_", 1)[1] if m[0] != "z" else m for m in ms) + " |")
    for i, (f, v) in enumerate(CASES):
        print(f"| {f};{v} | " + " | ".join(res[m].get(str(i), "?") for m in ms) + " |")
