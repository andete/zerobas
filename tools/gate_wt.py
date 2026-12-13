#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""A private openMSX share for a worktree, and the key that says when the knives must run again.

What the morning run (tools/morning.py) and the agent worktrees (tools/agent_wt.py) share. A library; it has no
command line.

Why a worktree gets a private share: the installed openMSX machines name one checkout's build/*.rom by absolute
path, so a plain `make` in another checkout would change what a running probe booted, and `make repack-machine`
rewrites the shared machine XMLs. openMSX reads `$OPENMSX_USER_DATA` as its user share dir (machines, extensions,
settings.xml, systemroms), so such a worktree gets machines of its own under the same names
(tools/openmsx_paths.find_user_share and every site that uses it).

  seed_share(dst)   the user share's `machines/` and `extensions/` copied with ROOT's path rewritten to WT's,
                    `settings.xml` copied (the user's own is never written), everything else linked
  knife_key(wt)     sha256 over the built ROMs, their .sym files and the knife / corpus harness; the morning run
                    skips the knives and the tape corpus while it matches the last passing run (KNIFE_STAMP)
  stamp_only(a, b)  two JSON texts that differ in nothing but a top-level "written" stamp
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import openmsx_paths  # noqa: E402

# the worktree whose share seed_share builds (the caller sets it)
WT = os.path.abspath(os.environ.get("ZEROBAS_GATE_WT")
                     or os.path.join(os.path.dirname(ROOT), "zerobas-gate"))
OUTDIR = os.path.join(ROOT, "scratch", "gate_wt")
# The knives and the tape corpus read only the built ROM images (and their .sym) and their own harness. A pass is
# remembered by a hash of exactly those, and a build that hashes the same skips them: the same bytes were
# already knifed.
KNIFE_STAMP = os.path.join(OUTDIR, "knife_inputs.json")
REWRITE_DIRS = ("machines", "extensions")

KNIFE_HARNESS = ("probes/basic/kwknife.py", "probes/lib/knife_guard.py", "tools/tier_table.py",
                 "probes/basic/basic_probe_kwsweep.py", "probes/tape/tapecorpus_run.py")


def knife_key(wt: str) -> str:
    """sha256 over the built ROMs, their .sym files and the knife / corpus harness, by path."""
    files = sorted(glob.glob(os.path.join(wt, "build", "*.rom"))
                   + glob.glob(os.path.join(wt, "build", "*.sym")))
    if not files:
        raise SystemExit("FAIL: knife_key: no built ROM in the worktree -- refusing to key a skip "
                         "on an empty build")
    h = hashlib.sha256()
    harness = [os.path.join(wt, x) for x in KNIFE_HARNESS]
    harness += sorted(glob.glob(os.path.join(wt, "probes", "basic", "kwsweep_rows_*.py")))   # the sweep's rows
    for f in files + harness:
        h.update(os.path.relpath(f, wt).encode() + b"\0")
        h.update(open(f, "rb").read())
    return h.hexdigest()


def user_share_real() -> str:
    """The user's own share dir -- never the private one, even when run nested."""
    return os.path.join(openmsx_paths.find_user(), "share")


def seed_share(dst: str) -> None:
    src = user_share_real()
    os.makedirs(dst)
    old, new = ROOT + "/", WT + "/"
    for name in sorted(os.listdir(src)):
        s, d = os.path.join(src, name), os.path.join(dst, name)
        if name in REWRITE_DIRS and os.path.isdir(s):
            os.makedirs(d)
            for fn in sorted(os.listdir(s)):
                fs = os.path.join(s, fn)
                if not os.path.isfile(fs):
                    os.symlink(fs, os.path.join(d, fn))
                    continue
                with open(fs, "rb") as fh:
                    blob = fh.read()
                with open(os.path.join(d, fn), "wb") as fh:
                    fh.write(blob.replace(old.encode(), new.encode()))
        elif name == "settings.xml":
            shutil.copyfile(s, d)           # openMSX rewrites it on exit: copy
        else:
            os.symlink(s, d)


def stamp_only(old: str, new: str) -> bool:
    """True when two JSON texts differ in nothing but a top-level "written" stamp."""
    try:
        a, b = json.loads(old), json.loads(new)
    except ValueError:
        return False
    if isinstance(a, dict) and isinstance(b, dict):
        a.pop("written", None)
        b.pop("written", None)
    return a == b

