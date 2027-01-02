#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""precommit_bookkeeping -- the gate's FAST bookkeeping units, at commit time (tools/git-hooks/pre-commit).

Joost 2026-12-05 (approved): the reds that cost gate cycles were bookkeeping, found 30-40 minutes into a gate --
counted over 738 gate logs (evidence/gate_wt/*.log `RED:` lines): tiers-md 28, todo-marker 13, todo-citation 12,
ram-map 10, disk-mount 10, wall-assertion 7, temp-root 6, redundant-load 4, probe-reach 3,
battery-membership 3 ... ; and the citation audit that stops the gate's warm-up. Each of these runs in seconds
(timed 2026-12-05: all <= 10 s; selftest-check, 71 s, is left to the gate; tiers-md is precommit_generated's).

Builds the ROMs first (`make -s all`, a no-op when fresh), runs the units that rewrite a tracked source alone
(run_gates.MUTATORS), then the rest IN PARALLEL, and REFUSES the commit
(exit 1) on a red, printing the tail of its log. They read the WORKING tree, so a partially staged commit can differ
from what the gate sees -- the gate stays the check of record.
When the commit stages a ROM source, the tracked files the build regenerates (BUILT_TRACKED) are staged after
the build, as precommit_generated stages the generated docs pages.
Bypass (e.g. a WIP commit that will be fixed before the gate): ZB_SKIP_BOOKKEEPING=1 git commit ...
"""
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import omsx_preflight  # noqa: E402  -- preflight-check: a variable argv must be guarded (a no-op without -machine)
UNITS = ["todo-marker-check", "line-citation-check", "doc-link-check", "todo-items-check", "evidence-index-check", "ram-map-check", "disk-mount-check",
         "temp-root-check", "redundant-load-check", "dead-alias-check",
         "rom-parts-check", "battery-membership-check", "probe-reach-check", "preflight-check"]
DIRECT = {"audit-citations": ["python3", "tools/audit_citations.py"],
          "citation-paths": ["python3", "tools/check_citation_paths.py"],
          # reads the staged set, so it belongs here and not in the static gate
          "new-evidence-header": ["python3", "tools/check_new_evidence_header.py"],
          # a routine that games or the disk ROM call with other memory at $4000 must stay below it
          "diskrom-reach": ["python3", "tools/check_diskrom_reach.py"],
          # a generated rule table edited by hand, or its rules file changed without the page
          "staged-rules": ["python3", "tools/check_staged_rules.py"],
          "private-words": ["python3", "tools/check_private_words.py"],
          # a patch applied with conflicts leaves these lines in the file, and `git add` takes them
          "conflict-markers": ["sh", "-c", "! git grep --cached -nE '^(<{7}|>{7}) '"]}

# tracked files `make all` regenerates from the sources (Makefile rules); never edited by hand
BUILT_TRACKED = ["disk/basic-resident-abi.inc"]
SOURCE = re.compile(r"^(basic|disk|sub|tape)/.+\.(asm|inc)$")


def staged():
    return subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=ROOT, capture_output=True,
                          text=True).stdout.split()


def run(name, cmd):
    t = time.time()
    r = subprocess.run(omsx_preflight.guarded(cmd), cwd=ROOT, capture_output=True, text=True)
    return name, r.returncode, time.time() - t, (r.stdout + r.stderr)


def main():
    if os.environ.get("ZB_SKIP_BOOKKEEPING") == "1":
        print("precommit_bookkeeping: SKIPPED (ZB_SKIP_BOOKKEEPING=1) -- the gate will run these units")
        return 0
    t0 = time.time()
    # every build artefact a unit reads is built here, before any unit runs, so no unit rebuilds one while
    # another reads it (redundant-load-check has build/basic-reloc.sym as a prerequisite, and `all` does not build it)
    b = subprocess.run(["make", "-s", "all", "build/basic-reloc.sym"], cwd=ROOT, capture_output=True, text=True)
    if b.returncode:
        print("precommit_bookkeeping: the build FAILED -- refusing (bypass: ZB_SKIP_BOOKKEEPING=1)")
        print("\n".join((b.stdout + b.stderr).splitlines()[-15:]))
        return 1
    # files the build itself writes and git tracks: when the commit stages a source, the build's output for it is
    # staged too, so no check refuses on an output nobody had to decide about
    if any(SOURCE.match(p) for p in staged()):
        regen = [f for f in BUILT_TRACKED
                 if subprocess.run(["git", "diff", "--quiet", "--", f], cwd=ROOT).returncode]
        if regen:
            subprocess.run(["git", "add", "--", *regen], cwd=ROOT)
            print("precommit_bookkeeping: rebuilt and staged " + ", ".join(regen))
    # a unit that temporarily rewrites a tracked source to test itself (run_gates.MUTATORS) runs alone, first, so
    # no other unit reads the source mid-swap. run_gates serialises the same list.
    import run_gates
    serial = [u for u in UNITS if u in run_gates.MUTATORS]
    res = [run(u, ["make", "-s", u]) for u in serial]
    jobs = [(u, ["make", "-s", u]) for u in UNITS if u not in serial] + list(DIRECT.items())
    with ThreadPoolExecutor(max_workers=8) as ex:
        res += list(ex.map(lambda j: run(*j), jobs))
    red = [r for r in res if r[1]]
    for name, rc, dt, out in red:
        print(f"🔴 {name} (rc={rc}, {dt:.0f} s):")
        print("   " + "\n   ".join(out.strip().splitlines()[-12:]))
    # a report, never a refusal: run output nobody has committed or deleted yet
    lo = subprocess.run(["python3", "tools/scratch_leftovers.py"], cwd=ROOT, capture_output=True, text=True)
    print(lo.stdout.rstrip())
    print(f"precommit_bookkeeping: {len(res) - len(red)}/{len(res)} green in {time.time() - t0:.0f} s"
          + (" -- REFUSING the commit (fix, or bypass: ZB_SKIP_BOOKKEEPING=1)" if red else ""))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
