#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""scratch_leftovers.py -- list run output nobody decided about, in evidence/ and in scratch/.

evidence/ holds only files that something cites. New run output goes to the
gitignored scratch/; a file belongs in evidence/ only once it is cited and
committed. An untracked, non-ignored file under evidence/ older than --days is
uncited output: commit it and cite it, or move it to scratch/ (or delete it).

scratch/ is ignored by git, so `git status` never shows what piles up there. This
report does: a file in scratch/ older than --days is a run nobody cited or deleted.
Not listed: a file that tracked code in tools/, probes/ or tests/ names by path
(tool state such as scratch/gate_last_green.json, or everything under a named
directory such as scratch/gate_wt/, which gate_wt.py prunes itself).
A cited file that is not committed is check_citation_paths.py's finding, not this one.

Exit status: 0, or 1 with --strict when there is a leftover. Without --strict it is
a report (precommit_bookkeeping prints it and does not refuse).

Usage:  python3 tools/scratch_leftovers.py [--days N] [--strict] [--list]
"""
import argparse
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tool_state() -> set[str]:
    p = subprocess.run(["git", "-C", ROOT, "grep", "-ohE", r"(evidence|scratch)/[A-Za-z0-9_./-]+",
                        "--", "tools", "probes", "tests", "Makefile"], capture_output=True, text=True)
    return {x.rstrip(".").rstrip("/") for x in p.stdout.split()}


def is_state(f: str, state: set[str]) -> bool:
    parts = f.split("/")
    return any("/".join(parts[:i]) in state for i in range(2, len(parts) + 1))


def scratch_files() -> list[str]:
    out = []
    for dp, _, fs in os.walk(os.path.join(ROOT, "scratch")):
        out += [os.path.relpath(os.path.join(dp, f), ROOT) for f in fs]
    return out


def leftovers(days: float) -> list[tuple[float, str]]:
    p = subprocess.run(["git", "-C", ROOT, "ls-files", "--others", "--exclude-standard",
                        "--", "evidence"], capture_output=True, text=True, check=True)
    state = tool_state()
    cutoff = time.time() - days * 86400
    out = []
    for f in p.stdout.splitlines() + scratch_files():
        if is_state(f, state):
            continue
        try:
            m = os.path.getmtime(os.path.join(ROOT, f))
        except FileNotFoundError:
            continue
        if m < cutoff:
            out.append((m, f))
    return sorted(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=3)
    ap.add_argument("--strict", action="store_true", help="exit 1 when there is a leftover")
    ap.add_argument("--list", action="store_true", help="list every leftover, not only the oldest")
    a = ap.parse_args()
    rows = leftovers(a.days)
    if not rows:
        print(f"scratch-leftovers: none older than {a.days:g} days")
        return 0
    ev = sum(1 for _, f in rows if f.startswith("evidence/"))
    print(f"scratch-leftovers: {ev} untracked file(s) in evidence/ and {len(rows) - ev} in scratch/ older than "
          f"{a.days:g} days -- cite and commit what is evidence (in evidence/), delete the rest")
    for m, f in rows if a.list else rows[:5]:
        print(f"  {time.strftime('%Y-%m-%d', time.localtime(m))}  {f}")
    if not a.list and len(rows) > 5:
        print(f"  ... {len(rows) - 5} more (--list)")
    return 1 if a.strict else 0


if __name__ == "__main__":
    sys.exit(main())
