#!/usr/bin/env python3
"""Slice C: two docs that still said BIOS FORMAT on a host without zerobas BASIC is refused (Cy = 1). Anchored."""
import sys


def edit(path, pairs):
    s = open(path).read()
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"REFUSING {path}: anchor found {n}x: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w").write(s)
    print(f"{path}: {len(pairs)} edits")


edit("docs/disk/cbios-integration.md", [
    ("| BIOS FORMAT ($0147) on a host that is not zerobas BASIC | formats | returns Cy = 1 | "
     "[D-BIOSFORMAT](../../todo/open/D-BIOSFORMAT.md) |\n",
     ""),   # no longer a difference (closed 2026-12-04, D-FOREIGNBASIC slice C): the row goes
])
edit("docs/disk/port-readiness.md", [
    ("whose handler needed zerobas BASIC and CRASHED; now refused (Cy = 1) unless zerobas BASIC's marker ZB_HOST ($FD09, "
     "slot 0's own SLTWRK entry, written by zerobas BASIC before the scan) is set "
     "([D-BIOSFORMAT](../../todo/open/D-BIOSFORMAT.md)).",
     "whose handler needed zerobas BASIC and CRASHED; refused (Cy = 1) from then unless zerobas BASIC's marker ZB_HOST "
     "($FD09, slot 0's own SLTWRK entry, written by zerobas BASIC before the scan) is set, and since 2026-12-04 run "
     "without it: the dialogue with keys through the disk ROM's own CHGET body and the work area from $8000, as the "
     "CF-3300's ([D-BIOSFORMAT](../../todo/done/D-BIOSFORMAT.md))."),
])
