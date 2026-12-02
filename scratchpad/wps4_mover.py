#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DISKCARVE for D-WPFILE (a) S4 (2026-12-02): move disk.rom routines out of the $607B..$75A5 region into
pin pads that nothing enters (scratchpad/AE_dc_padwatch.out), ONE AT A TIME, with a REAL rebuild after each
(the target deleted first: a same-second `make` keeps a stale ROM). A move whose build fails is undone and
reported; the pad before $75A5 is measured after each kept move.

A block is the routine's label up to the next top-level label (trailing comment / blank lines left behind), plus
the contiguous comment block directly above the label. It refuses a block holding any `jr` / `djnz` (a relative
jump that leaves the block goes out of reach when moved -- scratchpad/movescout.py accepts a closing `jr`).
    python3 scratchpad/wps4_mover.py NAME:FILE:PIN [...]     e.g. fcb_setrec:disk/driver.asm:4462
"""
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "disk", "kernel.asm")
LAB = re.compile(r"^([A-Za-z_]\w*):")


def build() -> bool:
    rom = os.path.join(REPO, "build", "disk.rom")
    if os.path.exists(rom):
        os.remove(rom)
    return subprocess.run(["make", "-s", "build/disk.rom"], cwd=REPO, capture_output=True).returncode == 0


def pad(pin: int) -> int:
    rom = open(os.path.join(REPO, "build", "disk.rom"), "rb").read()
    i = j = pin - 0x4000
    while rom[j - 1] == 0:
        j -= 1
    return i - j


def move(name: str, tfile: str, pin: str) -> str:
    tpath = os.path.join(REPO, tfile)
    before = {SRC: open(SRC).read(), tpath: open(tpath).read()}
    L = before[SRC].split("\n")
    idx = [k for k, ln in enumerate(L) if re.match(rf"^{name}:", ln)]
    if len(idx) != 1:
        return f"REFUSED {name}: {len(idx)} label lines"
    i = idx[0]
    e = next(k for k in range(i + 1, len(L)) if LAB.match(L[k]))
    while e - 1 > i and (not L[e - 1].strip() or L[e - 1].lstrip().startswith(";")):
        e -= 1
    s = i
    while s - 1 >= 0 and L[s - 1].startswith(";"):
        s -= 1
    block = L[s:e]
    if any(re.match(r"^\s+(jr|djnz)\b", x) for x in block):
        return f"REFUSED {name}: a jr / djnz in the block"
    L = L[:s] + [f"; ({name} moved in front of the ${pin} pin by D-DISKCARVE for D-WPFILE (a) S4, 2026-12-02: "
                 f"room before $75A5)"] + L[e:]
    open(SRC, "w").write("\n".join(L))
    T = open(tpath).read().split("\n")
    t = [k for k, ln in enumerate(T) if re.search(rf"ds\s+\${pin}\s*-\s*\$", ln)]
    if len(t) != 1:
        for p, txt in before.items():
            open(p, "w").write(txt)
        return f"REFUSED {name}: {len(t)} `ds ${pin}` lines in {tfile}"
    T = T[:t[0]] + ["; (moved here from the $607B..$75A5 region by D-DISKCARVE, 2026-12-02 -- D-WPFILE (a) S4's "
                    "room; this pad is entered by nothing: scratchpad/AE_dc_padwatch.out)"] + block + T[t[0]:]
    open(tpath, "w").write("\n".join(T))
    if not build():
        for p, txt in before.items():
            open(p, "w").write(txt)
        build()
        return f"UNDONE  {name} -> ${pin}: the build failed ({len(block)} lines)"
    return f"KEPT    {name} -> ${pin}: the $75A5 pad is now {pad(0x75A5)} B"


if __name__ == "__main__":
    assert build(), "the starting tree does not build"
    print(f"start: the $75A5 pad is {pad(0x75A5)} B")
    for arg in sys.argv[1:]:
        n, f, p = arg.split(":")
        print(move(n, f, p))
