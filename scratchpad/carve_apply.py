#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DISKCARVE (2026-12-02, the second re-read pass): apply byte-saving edits to the disk ROM ONE AT A TIME.

Each edit is (name, file, old text, new text); the old text must occur exactly once. After each, a REAL rebuild
(build/disk.rom deleted first -- a same-second `make` keeps a stale ROM and "builds") -- a failed build undoes the
edit. Prints the bytes the edit freed, read as the growth of the pad in front of every pin (a 0x00 run before the
pin), so a saving that landed in another region than expected shows.
    import carve_apply; carve_apply.run([("name", "path", "old", "new"), ...])
"""
import os
import re
import subprocess

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRCS = ("disk/disk.asm", "disk/init.asm", "disk/driver.asm", "disk/fat.asm", "disk/kernel.asm", "disk/runtime.asm",
        "disk/pageenv.asm", "basic/fat-prim-body.inc")


def build() -> bool:
    rom = os.path.join(REPO, "build", "disk.rom")
    if os.path.exists(rom):
        os.remove(rom)
    return subprocess.run(["make", "-s", "build/disk.rom"], cwd=REPO, capture_output=True).returncode == 0


def pads() -> dict:
    src = "".join(open(os.path.join(REPO, f)).read() for f in SRCS)
    pins = sorted(set(int(x, 16) for x in re.findall(r"ds\s+\$([0-9A-Fa-f]{4})\s*-\s*\$", src)))
    rom = open(os.path.join(REPO, "build", "disk.rom"), "rb").read()
    out = {}
    for pin in pins:
        if not 0x4000 < pin <= 0x8000:
            continue
        i = j = pin - 0x4000
        while j > 0 and rom[j - 1] == 0:
            j -= 1
        out[pin] = i - j
    return out


def run(edits):
    assert build(), "the starting tree does not build"
    before = pads()
    total = 0
    for name, path, old, new in edits:
        p = os.path.join(REPO, path)
        s = open(p).read()
        if s.count(old) != 1:
            print(f"REFUSED {name}: the anchor occurs {s.count(old)} times")
            continue
        open(p, "w").write(s.replace(old, new))
        if not build():
            open(p, "w").write(s)
            build()
            print(f"UNDONE  {name}: the build failed")
            continue
        after = pads()
        grown = {k: after[k] - before.get(k, 0) for k in after if after[k] != before.get(k, 0)}
        gain = sum(grown.values())
        total += gain
        print(f"KEPT    {name}: {gain:+d} B " + " ".join(f"${k:04X}{v:+d}" for k, v in grown.items()))
        before = after
    print(f"TOTAL   {total:+d} B; the $75A5 pad is now {before.get(0x75A5)} B")
