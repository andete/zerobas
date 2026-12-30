#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""drivehook_probe.py -- which of BASIC's file hooks a name with a drive in it reaches, and the device number (A) they get.

    python3 evidence/drivehook_probe.py [--check] MACHINE[+EXTENSION]...      --check: fails when a machine is not as WANT (all six originals)

CLEAN-ROOM: the hooks are published addresses in RAM; read there: register A. Typed commands, our own names.
"""
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hookregs_probe as H  # noqa: E402
import omsx_repl  # noqa: E402

H.HOOKS = {"PARD": 0xFEB2, "NODE": 0xFEB7, "NOFO": 0xFE58, "NULO": 0xFE5D, "SAVE": 0xFE6C, "MERG": 0xFE67}
WANT = {                                    # NODE is called for a name without a device, not on the FS-A1GT, and left out here
    'OPEN"X"FOR OUTPUT AS#1': "PARD NOFO NULO=00", 'OPEN"A:X"FOR OUTPUT AS#1': "PARD NOFO NULO=01", 'OPEN"B:X"FOR OUTPUT AS#1': "PARD NOFO NULO=02",
    'OPEN"b:X"FOR INPUT AS#1': "PARD NOFO NULO=02", 'OPEN"B:X"AS#1': "PARD NOFO NULO=02", 'OPEN"C:X"FOR INPUT AS#1': "PARD",
    'LOAD"B:X': "PARD MERG=02 NULO=02", 'SAVE"B:X': "PARD SAVE=02 NULO=02", 'MERGE"B:X': "PARD MERG=02 NULO=02",
    'BSAVE"B:X",&HC000,&HC001': "PARD NULO=02", 'BLOAD"B:X': "PARD NULO=02", 'KILL"B:X': "PARD", 'FILES"B:X': "PARD", 'NAME"B:X"AS"B:Y"': "PARD"}
H.CASES = list(WANT)
EXT = threading.local()
run_to_end = omsx_repl.run_to_end
omsx_repl.run_to_end = lambda cmd, *a: run_to_end(cmd[:3] + EXT.args + cmd[3:], *a)


def run(machine):
    name, _, ext = machine.partition("+")
    EXT.args = ["-ext", ext] if ext else []
    rows = []
    for calls in H.run(name):
        words = [(c.split(" ")[0], c.split(" ")[1][2:]) for c in calls if c.startswith(tuple(H.HOOKS))]
        rows.append(" ".join(n + ("=" + a if n in ("NULO", "SAVE", "MERG") else "") for n, a in words if n != "NODE"))
    return rows


def main(argv):
    machines, bad = [a for a in argv if not a.startswith("--")], 0
    with ThreadPoolExecutor(8) as ex:
        for m, rows in zip(machines, ex.map(run, machines)):
            wrong = [(c, r) for c, r in zip(H.CASES, rows + [""] * len(H.CASES)) if r != WANT[c]]
            bad += bool(wrong)
            print(f"{m}: {len(WANT) - len(wrong)} of {len(WANT)} as WANT")
            print(*(f"   {c}: {r or 'NOTHING'}, not {WANT[c]}" for c, r in wrong), sep="\n", end="\n" if wrong else "")
    return 1 if bad and "--check" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
