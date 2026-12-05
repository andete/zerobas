#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""precommit_bookkeeping -- the gate's FAST bookkeeping units, at commit time (tools/git-hooks/pre-commit).

Joost 2026-12-05 (approved): the reds that cost gate cycles were bookkeeping, found 30-40 minutes into a gate --
counted over 738 gate logs (scratchpad/gate_wt/*.log `RED:` lines): tiers-md 28, todo-marker 13, todo-citation 12,
ram-map 10, disk-mount 10, wall-assertion 7, temp-root 6, switch-build 6, redundant-load 4, probe-reach 3,
battery-membership 3 ... ; and the citation audit that stops the gate's warm-up. Each of these runs in seconds
(timed 2026-12-05: all <= 10 s; selftest-check, 71 s, is left to the gate; tiers-md is precommit_generated's).

Builds the ROMs first (`make -s all`, a no-op when fresh), then runs the units IN PARALLEL and REFUSES the commit
(exit 1) on a red, printing the tail of its log. They read the WORKING tree, so a partially staged commit can differ
from what the gate sees -- the gate stays the check of record.
Bypass (e.g. a WIP commit that will be fixed before the gate): ZB_SKIP_BOOKKEEPING=1 git commit ...
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402  -- preflight-check: a variable argv must be guarded (a no-op without -machine)
UNITS = ["todo-marker-check", "todo-citation-check", "line-citation-check", "todo-items-check", "ram-map-check", "disk-mount-check",
         "wall-assertion-check", "temp-root-check", "switch-build-check", "redundant-load-check", "dead-alias-check",
         "rom-parts-check", "battery-membership-check", "probe-reach-check", "preflight-check"]
DIRECT = {"audit-citations": ["python3", "tools/audit_citations.py"]}


def run(name, cmd):
    t = time.time()
    r = subprocess.run(omsx_preflight.guarded(cmd), cwd=ROOT, capture_output=True, text=True)
    return name, r.returncode, time.time() - t, (r.stdout + r.stderr)


def main():
    if os.environ.get("ZB_SKIP_BOOKKEEPING") == "1":
        print("precommit_bookkeeping: SKIPPED (ZB_SKIP_BOOKKEEPING=1) -- the gate will run these units")
        return 0
    t0 = time.time()
    # every build artefact a unit READS is built HERE, before the units run in parallel: redundant-load-check has
    # build/basic-reloc.sym as a prerequisite (not in `all`), so a stale one was rebuilt by it WHILE ram-map-check
    # read it -- a half-written .sym, `KeyError: 'HORNER_PTR'`, twice on 2026-12-05, never alone
    b = subprocess.run(["make", "-s", "all", "build/basic-reloc.sym"], cwd=ROOT, capture_output=True, text=True)
    if b.returncode:
        print("precommit_bookkeeping: the build FAILED -- refusing (bypass: ZB_SKIP_BOOKKEEPING=1)")
        print("\n".join((b.stdout + b.stderr).splitlines()[-15:]))
        return 1
    jobs = [(u, ["make", "-s", u]) for u in UNITS] + list(DIRECT.items())
    with ThreadPoolExecutor(max_workers=8) as ex:
        res = list(ex.map(lambda j: run(*j), jobs))
    red = [r for r in res if r[1]]
    for name, rc, dt, out in red:
        print(f"🔴 {name} (rc={rc}, {dt:.0f} s):")
        print("   " + "\n   ".join(out.strip().splitlines()[-12:]))
    print(f"precommit_bookkeeping: {len(res) - len(red)}/{len(res)} green in {time.time() - t0:.0f} s"
          + (" -- REFUSING the commit (fix, or bypass: ZB_SKIP_BOOKKEEPING=1)" if red else ""))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
