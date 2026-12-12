#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-IFACEVALID phase A, check 2: the hook sequence of every foreignbasic row, the reference against ours.

Each row's typed lines go through scratchpad/xchanload.py (hook cells as breakpoints, RAM cells only, no stack
value printed) on REF_VG_8020_NMS_1200 and ZB_FOREIGN_VG_8020; the hook ENTRIES are collapsed into runs
("FILO*12") and the two sequences compared. A row whose sequences differ is printed with both. Rows answered by
another machine (REF_FOR) or booted from the DOS disk (DOS_ROWS) are skipped and named.
Usage: python3 -u scratchpad/xifacetrace.py [--only ROW ...]"""
import argparse
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
import foreignbasic_acceptance as fa  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--only", action="append", default=[])
a = ap.parse_args()

ENTRY = re.compile(r"^  ([A-Z][A-Z0-9]*) AF=")


def seq(machine, lines):
    env = dict(os.environ, ZEROBAS_REFCACHE="0", XCH_CAP="4000")
    out = subprocess.run([sys.executable, "-u", os.path.join(REPO, "scratchpad", "xchanload.py"), "--machine", machine,
                          "--line", " || ".join(lines)], capture_output=True, text=True, env=env).stdout
    names = [m.group(1) for m in map(ENTRY.match, out.splitlines()) if m and m.group(1) != "RUNC"]
    runs = []
    for n in names:
        if runs and runs[-1][0] == n:
            runs[-1][1] += 1
        else:
            runs.append([n, 1])
    return " ".join(n if c == 1 else f"{n}*{c}" for n, c in runs), ("captured" not in out or "MISSING" not in out)


same = diff = 0
for name, lines, _anchor in fa.ROWS:
    if a.only and name not in a.only:
        continue
    if not lines:
        print(f"SKIP   {name} (no typed line: the boot screen)")
        continue
    if name in fa.REF_FOR or name in fa.DOS_ROWS:
        print(f"SKIP   {name} (compared against another machine)")
        continue
    r, rok = seq(fa.REF, lines)
    z, zok = seq(fa.ZB, lines)
    if r == z:
        same += 1
        print(f"SAME   {name}: {r[:150]}")
    else:
        diff += 1
        print(f"DIFF   {name}{'' if rok and zok else ' (a capture is missing)'}\n  ref: {r}\n  zb:  {z}")
    sys.stdout.flush()
print(f"xifacetrace: {same} same, {diff} different (RUNC left out: it fires per typed line on both)")
