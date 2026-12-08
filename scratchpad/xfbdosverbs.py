#!/usr/bin/env python3
"""Disk verbs after a DOS boot then BASIC, the VG-8020 + our disk ROM against the CF-3300.
Reuses disk_probe_callsystem's harness with extra rows; its main() mounts a private copy of the DOS disk
(diska=) for every row. Screens only."""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "disk"))
import disk_probe_callsystem as p  # noqa: E402
B = p.TO_BASIC
p.ROWS.clear()
p.ROWS.update({
    "dosfiles": ("dos", B + ['FILES "*.SYS"']),
    "dosdskf":  ("dos", B + ['PRINT "[";DSKF(0);"]"']),
    "doskill":  ("dos", B + ['KILL "COMMAND.COM"', 'FILES "*.COM"']),
    "dosname":  ("dos", B + ['NAME "COMMAND.COM" AS "C.COM"', 'FILES "*.COM"']),
})
sys.argv = [sys.argv[0], "--zb-machine", "ZB_FOREIGN_VG_8020"]
sys.exit(p.main())
