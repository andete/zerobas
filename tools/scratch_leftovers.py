#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""scratch_leftovers.py -- list untracked files in evidence/ that nobody decided about.

evidence/ holds only files that something cites. New run output goes to the
gitignored scratch/; a file belongs in evidence/ only once it is cited and
committed. An untracked, non-ignored file under evidence/ older than --days is
uncited output: commit it and cite it, or move it to scratch/ (or delete it).

It does not hide anything: there is no ignore rule for stray output, on purpose.
Not listed: a file that tracked code in tools/, probes/ or tests/ names by path
(tool state such as gate_last_green.json).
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
    p = subprocess.run(["git", "-C", ROOT, "grep", "-ohE", r"evidence/[A-Za-z0-9_./-]+",
                        "--", "tools", "probes", "tests", "Makefile"], capture_output=True, text=True)
    return {x.rstrip(".") for x in p.stdout.split()}


def leftovers(days: float) -> list[tuple[float, str]]:
    p = subprocess.run(["git", "-C", ROOT, "ls-files", "--others", "--exclude-standard",
                        "--", "evidence"], capture_output=True, text=True, check=True)
    state = tool_state()
    cutoff = time.time() - days * 86400
    out = []
    for f in p.stdout.splitlines():
        if f in state:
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
    print(f"scratch-leftovers: {len(rows)} untracked file(s) in evidence/ older than {a.days:g} days "
          f"-- uncited output: commit and cite it, or move it to scratch/")
    for m, f in rows if a.list else rows[:5]:
        print(f"  {time.strftime('%Y-%m-%d', time.localtime(m))}  {f}")
    if not a.list and len(rows) > 5:
        print(f"  ... {len(rows) - 5} more (--list)")
    return 1 if a.strict else 0


if __name__ == "__main__":
    sys.exit(main())
