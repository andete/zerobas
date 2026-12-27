#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The typed MSX-DOS session (disk_probe_dossession) on every machine with a drive, against the CF-3300;
the turbo Rs, which have an MSX-DOS 2 kernel, against the FS-A1GT.

    disk_probe_dosall.py [MACHINE ...]      default: the four generations, international, European, Japanese and Brazilian; four at a time

One disk ROM serves them all, in another slot and beside another sub-ROM on each generation.
Exit: 0 every machine green, 2 if a run has no reading, else 1.
CLEAN-ROOM: MSX-DOS runs as a black box; see disk_probe_dossession.
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ALL = [f"zerobas_{g}{c}_DISK" for g in ("MSX1", "MSX2", "MSX2P", "MSXTR") for c in ("", "_EU", "_JP", "_BR")]


def one(machine):
    # a list literal with no `-machine` (tools/check_probe_preflight.py): the session guards its own openMSX launches
    p = subprocess.run(["python3", "-u", "probes/disk/disk_probe_dossession.py"], cwd=REPO, capture_output=True, text=True, timeout=1800,
                       env=dict(os.environ, DOSSESSION_ZB_MACHINE=machine, **({"DOSSESSION_REF_MACHINE": "Panasonic_FS-A1GT"} if "MSXTR" in machine else {})))
    return p.returncode, p.stdout + p.stderr


def main():
    machines = sys.argv[1:] or ALL
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(one, machines))
    for m, (rc, out) in zip(machines, got):
        last = next((x for x in reversed(out.splitlines()) if x.startswith(("PASS", "FAIL", "INSTRUMENT"))), "<none>")
        print(f"{'FAIL' if rc else 'ok  '} {m}: {last}")
        if rc:
            print("\n".join("    | " + x for x in out.splitlines()[:60]))
    bad = [rc for rc, _ in got if rc]
    print(f"dosall: {len(machines) - len(bad)}/{len(machines)} green")
    return 2 if any(rc not in (0, 1) for rc in bad) else int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
