#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Build zerobas's pinned pasmo fork into a per-commit cache directory (`make pasmo-fork`).

The fork (github.com/andete/pasmo) is pasmo 0.5.5 with stricter errors and no new syntax. zerobas
uses the commit tools/pasmo-fork.pin names, and nothing else: the build clones that commit from
GitHub into a temporary directory, so work in progress in a local pasmo checkout never reaches
zerobas's builds. The binary lands in ~/.cache/zerobas/pasmo-<commit>/pasmo ($XDG_CACHE_HOME if set);
the Makefile uses it when it exists and stock `pasmo` otherwise. Moving to a newer fork is a pin
change in zerobas. CI builds the same pin the same way and caches the directory.

  --path   print the binary's path if it is built, else nothing (exit 0 either way)
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
import probe_tmp                       # noqa: E402,F401 -- one temp root

URL = "https://github.com/andete/pasmo"
PIN = os.path.join(ROOT, "tools", "pasmo-fork.pin")


def pin() -> str:
    sha = open(PIN).read().strip()
    if len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
        sys.exit(f"pasmo_fork: {PIN} must hold one full commit hash, not {sha!r}")
    return sha


def binary(sha: str) -> str:
    cache = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(cache, "zerobas", "pasmo-" + sha, "pasmo")


def build(sha: str, out: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        repo, src, tar = os.path.join(tmp, "repo"), os.path.join(tmp, "pasmo"), os.path.join(tmp, "pasmo.tar")
        subprocess.run(["git", "clone", "-q", "--no-checkout", URL, repo], check=True)
        # `git archive`, not a checkout: a checkout dates every file now, in no fixed order, so make may
        # find configure.ac newer than its outputs and rerun aclocal / automake (absent on a CI runner).
        # The archive gives every file the commit's time, and the committed configure is used as is.
        subprocess.run(["git", "-C", repo, "archive", "--format=tar", "-o", tar, sha], check=True)
        os.makedirs(src)
        subprocess.run(["tar", "-xf", tar, "-C", src], check=True)
        subprocess.run(["sh", "./configure", "-q"], cwd=src, check=True)
        subprocess.run(["make", "-s"], cwd=src, check=True)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        part = out + ".part"
        shutil.copy2(os.path.join(src, "pasmo"), part)
        os.replace(part, out)             # whole or absent: a half-copied binary is never used


def main() -> int:
    sha = pin()
    out = binary(sha)
    if "--path" in sys.argv[1:]:
        if os.path.isfile(out):
            print(out)
        return 0
    if os.path.isfile(out):
        print(f"pasmo_fork: {out} (already built)")
        return 0
    build(sha, out)
    print(f"pasmo_fork: built {sha[:12]} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
