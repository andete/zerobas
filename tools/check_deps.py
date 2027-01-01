#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""check_deps -- every source a ROM includes is a prerequisite of that ROM, or an edit to it rebuilds nothing.

The includes are followed from each image's own source; the prerequisites are what `make` itself says they are.

    python3 tools/check_deps.py              # make deps-check
    python3 tools/check_deps.py --selftest   # a prerequisite taken away must be found
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES = {"build/zerobas-main-eu.rom": ["basic/main.asm", "basic/island-0160.asm", "basic/island-0b18.asm", "basic/island-0f36.asm", "basic/island-1502.asm", "basic/island-font.asm"],
          "build/disk.rom": ["disk/disk.asm"]}
INCLUDE = re.compile(r'^[^;"]*\binclude\s+"([^"]+)"', re.I)
GENERATED = "cbios/derived/"


def sources(path, seen):
    """Every file `path` includes, itself too, as paths from the repository's root."""
    if path in seen:
        return seen
    seen.add(path)
    with open(os.path.join(ROOT, path), encoding="utf-8", errors="replace") as f:
        names = [m.group(1) for m in map(INCLUDE.match, f) if m]
    top = path.split("/")[0]
    for name in names:
        for base in ("", os.path.dirname(path), top, "cbios/src"):
            full = os.path.normpath(os.path.join(base, name))
            if os.path.isfile(os.path.join(ROOT, full)):
                sources(full, seen)
                break
        else:
            raise SystemExit(f"check_deps: {path} includes {name!r}, which was not found")
    return seen


def prerequisites():
    out = subprocess.run(["make", "-pnq", "deps-check"], cwd=ROOT, capture_output=True, text=True).stdout
    return {k: set(m.group(1).split()) for k in IMAGES for m in [re.search(rf"^{re.escape(k)}: (.*)$", out, re.M)] if m}


def missing(dep):
    return [(image, s) for image, tops in IMAGES.items() for top in tops for s in sorted(sources(top, set()))
            if s not in dep.get(image, set()) and not s.startswith(GENERATED)]


def main():
    dep = prerequisites()
    miss = missing(dep)
    if "--selftest" in sys.argv:
        dep["build/zerobas-main-eu.rom"].discard("basic/print.asm")
        ok = ("build/zerobas-main-eu.rom", "basic/print.asm") in missing(dep)
        print("check_deps --selftest: " + ("a prerequisite taken away is found" if ok else "FAIL: not found"))
        return 0 if ok else 1
    for image, s in miss:
        print(f"  MISSING: {s} is no prerequisite of {image}")
    n = sum(len(sources(t, set())) for tops in IMAGES.values() for t in tops)
    print(f"deps-check: {n} included sources, {len(miss)} missing")
    return 1 if miss else 0


if __name__ == "__main__":
    sys.exit(main())
