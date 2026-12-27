# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
# CLEAN-ROOM: black-box use only: typed lines, what they print, and what is on the disk afterwards.
"""CLEAR with a memory top over the disk ROM's own memory: how much is free, and what a SAVE then does to the disk.

    python3 evidence/cleartop_probe.py [MACHINE...]

The disks are throwaway copies of disk/test720.dsk."""
import concurrent.futures
import os
import sys
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "probes", "lib")]
import omsx_repl

TOPS = ("DE00", "E595", "E600", "F000", "F380")
CASES = {"no CLEAR": [], "CLEAR 200,&HF380": ["CLEAR 200,&HF380"],
         "the same, with 1,000 characters of strings": ["CLEAR 4000,&HF380", 'A$=STRING$(250,"x"):B$=A$+"":C$=B$+"":D$=C$+""']}
MACHINES = ("National_CF-3300", "zerobas_MSX1_EU_DISK")


def disk(img, was):
    """the disk against what it was: the name in the directory, and the clusters the FAT gives it"""
    b = open(img, "rb").read()
    name = any(b[3584 + 32 * i:3584 + 32 * i + 11] == b"ZQ      BAS" for i in range(112))
    fat = b[512:2048] != was[512:2048]
    return {(True, True): "the file is there", (True, False): "DAMAGED: the name without its data",
            (False, False): "not saved", (False, True): "DAMAGED: clusters without a name"}[name, fat]


def run(m, lines):
    img = omsx_repl.private_image("disk/test720.dsk", "cleartop.dsk")
    was = open(img, "rb").read()
    kw = {"boot": 14.0, "reset": ("", "SCREEN 0")} if m.startswith("National") else {}
    s = str(omsx_repl.run_cases(m, [("direct", lines)], batch=False, diska=img, **kw)[0])
    return s, disk(img, was)


def one(job):
    m, name = job
    if name in CASES:
        return f"{m:24} SAVE after {name}: " + run(m, CASES[name] + ["10 REM hello", 'SAVE "ZQ.BAS"'])[1]
    s = run(m, [f"CLEAR 200,&H{name}:PRINT FRE(0)"])[0]
    return f"{m:24} CLEAR 200,&H{name}: " + " ".join(x for x in s.split() if x.isdigit())[-5:] + " bytes free"


if __name__ == "__main__":
    print("# command: python3 evidence/cleartop_probe.py")
    with concurrent.futures.ThreadPoolExecutor(5) as ex:
        for r in ex.map(one, [(m, n) for m in sys.argv[1:] or MACHINES for n in (*TOPS, *CASES)]):
            print(r, flush=True)
