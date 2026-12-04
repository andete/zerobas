#!/usr/bin/env python3
"""Slice C (D-FOREIGNBASIC): the suite's format row compares against the CF-3300 (the disk interface whose FORMAT
dialogue our disk ROM implements), not the NMS 1200. Anchored; refuses on a missing / non-unique anchor."""
import sys

P = "probes/disk/foreignbasic_acceptance.py"
s = open(P).read()

EDITS = [
    ('OPEN = {"format", "mki"}   # dski / dsko: slice B, 2026-12-04\n',
     'OPEN = {"format", "mki"}   # dski / dsko: slice B, 2026-12-04\n'
     '# A row whose subject is the DISK INTERFACE, not BASIC, compares against the interface ours implements: the FORMAT\n'
     '# dialogue is the disk ROM\'s (NMS 1200 2 choices, CF-3300 4; scratchpad/AE_step2_format.out), and ours is the\n'
     '# CF-3300\'s -- so that row\'s reference is the CF-3300 (MSX BASIC 1.0 too). D-FOREIGNBASIC slice C, 2026-12-04.\n'
     'REF_FOR = {"format": "National_CF-3300"}\n'),
    ('        ref, zb = run(REF, name, lines), run(ZB, name, lines)\n',
     '        ref, zb = run(REF_FOR.get(name, REF), name, lines), run(ZB, name, lines)\n'),
    ('  REF_VG_8020_NMS_1200   the Philips VG-8020 + the Philips NMS 1200            (tools/install-foreign-machines.py)\n',
     '  REF_VG_8020_NMS_1200   the Philips VG-8020 + the Philips NMS 1200            (tools/install-foreign-machines.py)\n'
     '  National_CF-3300       for the rows in REF_FOR only: the disk interface ours implements (FORMAT\'s dialogue)\n'),
]
for old, new in EDITS:
    n = s.count(old)
    if n != 1:
        sys.exit(f"REFUSING: anchor found {n}x: {old[:60]!r}")
    s = s.replace(old, new)
open(P, "w").write(s)
print(f"{P}: {len(EDITS)} edits")
