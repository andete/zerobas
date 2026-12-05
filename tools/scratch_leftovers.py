#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""scratch_leftovers.py -- list run output in scratchpad/ that nobody decided about.

A run writes its output into scratchpad/. At the end of a slice each output either
becomes evidence (cited and committed) or is deleted. This lists the untracked,
non-ignored files under scratchpad/ older than --days, so the decision is visible
instead of piling up (about 12,000 files had, by 2026-12-05).

It does not hide anything: there is no ignore rule for run output, on purpose.
Not listed: scratchpad/gate_wt/ (gate_wt.py prunes its own run output) and a file
that tracked code in tools/, probes/ or tests/ names by path (tool state such as
gate_last_green.json).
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
    p = subprocess.run(["git", "-C", ROOT, "grep", "-ohE", r"scratchpad/[A-Za-z0-9_./-]+",
                        "--", "tools", "probes", "tests", "Makefile"], capture_output=True, text=True)
    return {x.rstrip(".") for x in p.stdout.split()}


def leftovers(days: float) -> list[tuple[float, str]]:
    p = subprocess.run(["git", "-C", ROOT, "ls-files", "--others", "--exclude-standard",
                        "--", "scratchpad"], capture_output=True, text=True, check=True)
    state = tool_state()
    cutoff = time.time() - days * 86400
    out = []
    for f in p.stdout.splitlines():
        if f.startswith("scratchpad/gate_wt/") or f in state:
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
    print(f"scratch-leftovers: {len(rows)} untracked file(s) in scratchpad/ older than {a.days:g} days "
          f"-- commit as evidence (and cite) or delete")
    for m, f in rows if a.list else rows[:5]:
        print(f"  {time.strftime('%Y-%m-%d', time.localtime(m))}  {f}")
    if not a.list and len(rows) > 5:
        print(f"  ... {len(rows) - 5} more (--list)")
    return 1 if a.strict else 0


if __name__ == "__main__":
    sys.exit(main())
