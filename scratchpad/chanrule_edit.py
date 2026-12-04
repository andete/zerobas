#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""2026-12-04: Joost's two rulings into todo/open/D-FOREIGNCHAN.md (one mechanism; the disk ROM is the hard budget,
main's room is found by carving main), and the daily sweep's FIELD T5 move as a dated note in D-RUNT5NOISE.md.
Anchored; refuses on a missing or non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = {}


def rep(p, old, new):
    if p not in files:
        files[p] = open(os.path.join(REPO, p)).read()
    s = files[p]
    if s.count(old) != 1:
        sys.exit(f"REFUSED {p}: anchor x{s.count(old)}: {old[:80]!r}")
    files[p] = s.replace(old, new)


rep("todo/open/D-FOREIGNCHAN.md", """          disk-ROM bytes, and MS-BASIC brings its own) or DEVICE (stays); price both sides (main / sub room is tight
          too). The disk side under MS-BASIC then shrinks to device primitives.
""", """          disk-ROM bytes, and MS-BASIC brings its own) or DEVICE (stays); price both sides (main / sub room is tight
          too). The disk side under MS-BASIC then shrinks to device primitives.
      🧭 **JOOST 2026-12-04 -- ONE MECHANISM:** "no we only should have one mechanism?" (on my reading that the MS-BASIC
        channel handlers would sit BESIDE the zerobas-convention ones). As for the verbs (D-FOREIGNBASIC, 2026-11-26:
        "not two handler sets"): the disk ROM keeps ONE channel handler set, in MS-BASIC's hook convention (H.PARD /
        H.NOFO / H.NULO / H.GETP / H.FILO / H.INDS / H.NTFL ...), doing the disk DEVICE's operations only; zerobas's main
        drives channels MS-BASIC's way (its file blocks through the published FILTAB / PTRFIL, the hooks called with
        MS-BASIC's registers) and today's zerobas-private channel handlers and their calbak glue GO, not stay beside.
        So the disk-ROM price is a DELTA (likely a saving: the generic layer leaves), not the budget's "500-1500?" added.
      🧭 **JOOST 2026-12-04 -- WHERE THE ROOM IS:** "the disk rom is within budget (16k) while main rom is over budget
        (64k vs 32k)"; "as our main rom is almost twice the size of the official ones, I'd think we can find more savings
        there compared to the disk rom". The disk ROM's 16 KB is the hard limit and is already carved byte by byte; main
        + sub, twice the reference for the same language, has fat to find. So price this item as what LEAVES the disk
        ROM; when main's resident page is tight, carve / compact MAIN -- never keep code in the disk ROM for want of
        main room. Placement in main by speed: per-byte paths (INPUT #, PRINT #) resident, cold ones (OPEN's parse, the
        post-LOAD walk) in the sub ROM.
""")
rep("todo/open/D-RUNT5NOISE.md", """      a T5 cell whose REFERENCE side is a disk row needs either several reference
      samples or a stability rule before it is shown as a number.
""", """      a T5 cell whose REFERENCE side is a disk row needs either several reference
      samples or a stability rule before it is shown as a number.
      📏 **2026-12-04 -- AGAIN, IN THE DAILY SWEEP** (scratchpad/AE_sweeps_1204.out, the first kwtime since bbed95c66,
        11 days): FIELD's T5 0.25× -> 1.2×, and the disk rows moved both ways the same run -- OPEN 0.46 -> 0.34, DSKF 1.1 ->
        0.63, KILL 1.0 -> 0.67, BLOAD 1.0 -> 0.52, BSAVE 0.39 -> 0.53, FILES 0.28 -> 0.61. Not separated from a real change
        (11 days of disk-ROM work lie between); the disk-row mechanism above predicts exactly such a spread.
""")
for p, s in files.items():
    open(os.path.join(REPO, p), "w").write(s)
print("edited", sorted(files))
