#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""space_profile -- step 1 of the space / assembler review (Joost 2026-12-05: "do step 1 only now"): a READ-ONLY size
profile and exact fragmentation map of zerobas's own images (main, sub, disk). Nothing is written but stdout.

Instrument: pasmo's own `-d` trace (pass 2: every emitted instruction with its address and bytes, every label, every
`ds` as "DEFS of N bytes") from the Makefile's exact command line, into a temp file. REFUSES unless that run's image is
byte-identical to the build's -- a profile of a different image would be a plausible table from a misread input.
  * a FREE PAD is a DEFS whose end is a pinned address (`ds $XXXX - $` in the sources) -- exact, not a zero-run guess;
  * other DEFS are reserved data (tables, buffers in ROM);
  * every other emitted byte belongs to the last label before it; a label's FILE is where the sources define it
    (labels are global; a name defined in several files is reported as "a.asm|b.asm").
Our own code and our own build output only (clean room: no reference ROM is read).
Usage: python3 -u scratchpad/space_profile.py [--image main|sub|disk ...] [--top N]"""
import argparse
import collections
import glob
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES = {   # name: (pasmo args, the build's image, source trees)
    "main": (["--bin", "basic/main.asm"], "build/basic-full.bin", ("basic",)),
    "sub": (["-I", "overflow", "--bin", "overflow/overflow.asm"], "build/overflow.rom", ("sub", "basic")),
    "disk": (["-I", "disk", "--bin", "disk/disk.asm"], "build/disk.rom", ("disk", "basic")),
}
# address windows where a $00 pad is NOT room (tools/check_disk_walls.py DEAD_LO / DEAD_HI): the disk ROM's FDC
# registers are memory-mapped at $7F80..$7FBF on this interface -- no code can live there
DEAD = {"disk": [(0x7F80, 0x7FC0)]}
PIN = re.compile(r"^\s*ds\s+\$([0-9A-Fa-f]{4})\s*-\s*\$", re.I | re.M)
LABEL_DEF = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(?::|(?=\s*(?:;|$)))", re.M)
REC = re.compile(r"^([0-9A-F]{4}):([0-9A-F]*)(?:\s+(.*))?$")   # a long DEFB / DEFW continues on bare hex lines


def pasmo_trace(args, want):
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "img.bin")
        r = subprocess.run(["pasmo", "-d", *args[:-1], args[-1], out], cwd=REPO, capture_output=True, text=True)
        img = open(out, "rb").read() if os.path.exists(out) else b""
    if r.returncode or img != open(os.path.join(REPO, want), "rb").read():
        sys.exit(f"REFUSING: `pasmo -d {' '.join(args)}` did not rebuild {want} byte for byte (rc {r.returncode}) "
                 "-- run `make -s all` first; a profile of another image would be a plausible table from a misread input")
    lines = r.stdout.splitlines()
    orgs = [i for i, ln in enumerate(lines) if ln.split("\t")[-1].startswith("ORG ")]
    first = lines[orgs[0]]
    second = next(i for i in orgs[1:] if lines[i] == first)          # pass 2 starts where pass 1's first ORG repeats
    return lines[second:], img


def label_files(trees):
    where = collections.defaultdict(set)
    for t in trees:
        for f in glob.glob(os.path.join(REPO, t, "*.asm")) + glob.glob(os.path.join(REPO, t, "*.inc")):
            src = open(f, errors="replace").read()
            for m in LABEL_DEF.finditer(src):
                rest = src[m.end():m.end() + 12].lstrip(": \t").lower()
                if not rest.startswith(("equ", "defl")):
                    where[m.group(1).lower()].add(os.path.relpath(f, REPO))
    return where


def pins_of(trees):
    pins = set()
    for t in trees:
        for f in glob.glob(os.path.join(REPO, t, "*.asm")) + glob.glob(os.path.join(REPO, t, "*.inc")):
            pins |= {int(m.group(1), 16) for m in PIN.finditer(open(f, errors="replace").read())}
    return pins


def profile(name, top):
    args, want, trees = IMAGES[name]
    lines, img = pasmo_trace(args, want)
    files = label_files(trees)
    pins = pins_of(trees)
    by_label = collections.Counter()
    order = []                                  # (addr, label) in emission order
    pads, reserved = [], []                     # (addr, n)
    cur, emitted = "<before any label>", 0
    cover = []                                  # (addr, n) of every record, for the gap map
    in_defs = False                             # a bare "ADDR:HEX" line continues the record before it
    for ln in lines:
        txt = ln.split("\t")[-1]
        m = REC.match(ln.replace("\t\t", " ").replace("\t", " "))
        bare = "\t" not in ln and m is not None
        if bare and in_defs:
            continue                            # a long DEFS's zeros: already counted by its "of N bytes"
        if not bare:
            in_defs = False
        if txt.startswith("label "):
            cur = txt.split()[1]
            a = ln.split(":")[0]
            if re.fullmatch(r"[0-9A-F]{4}", a):
                order.append((int(a, 16), cur))
            continue
        d = re.search(r"DEFS of (\d+) bytes", txt)
        if d:
            in_defs = True
            n = int(d.group(1))
            if n and m:
                a = int(m.group(1), 16)
                cover.append((a, n))
                if (a + n) in pins:
                    for lo, hi in DEAD.get(name, []):          # cut a dead window out of the pad
                        if a < hi and a + n > lo:
                            reserved.append((max(a, lo), min(a + n, hi) - max(a, lo), "<dead window>"))
                            n2 = max(0, lo - a)
                            if n2:
                                pads.append((a, n2, cur))
                            if a + n > hi:
                                pads.append((hi, a + n - hi, cur))
                            break
                    else:
                        pads.append((a, n, cur))
                else:
                    reserved.append((a, n, cur))
            continue
        if m and m.group(2):
            # a long DEFB / DEFW prints 4 bytes a line, the rest on bare "ADDR:HEX" lines (counted here too). The first
            # run (2026-12-05) skipped those: a 370 B hole in the disk ROM's accounting; "of N" sizing then misread
            # DEFW's "of N words" -- the hex itself is the count
            n = len(m.group(2)) // 2
            cover.append((int(m.group(1), 16), n))
            by_label[cur] += n
            emitted += n
    padb, resb = sum(n for _, n, _ in pads), sum(n for _, n, _ in reserved)
    # RECONCILE: every byte of the image is code / data, reserved, a free pad, or ORG-gap fill -- and the gap is
    # measured from the trailing / interior zero span the trace never covered (printed, so a misread shows)
    gap = len(img) - (emitted + resb + padb)
    print(f"\n==== {name}: {want}, {len(img)} B -- code+data {emitted} B, reserved DEFS {resb} B, "
          f"FREE PADS {padb} B in {len(pads)} pad(s) in front of {len(pins)} pin(s) in the sources")
    base = min(a for a, _ in cover) & 0xC000 if cover else 0
    hit = bytearray(len(img))
    for a, n in cover:
        for i in range(a - base, min(a - base + n, len(img))):
            if 0 <= i:
                hit[i] = 1
    gaps, i = [], 0
    while i < len(img):
        if not hit[i]:
            j = i
            while j < len(img) and not hit[j]:
                j += 1
            gaps.append((base + i, j - i, sum(1 for b in img[i:j] if b)))
            i = j
        else:
            i += 1
    print(f"  reconcile: {len(img)} B image = {emitted} + {resb} + {padb} + {gap} B not emitted by any line "
          "(ORG gaps / the image's tail)")
    print(f"  not emitted by any line, base ${base:04X}: " + ", ".join(
        f"${a:04X}+{n}{' (' + str(nz) + ' non-zero)' if nz else ''}" for a, n, nz in gaps[:40])
        + (f" ... {len(gaps)} ranges" if len(gaps) > 40 else ""))
    hist = collections.Counter(min(n, 64) if n < 64 else 64 for _, n, _ in pads)
    buckets = [(1, 3), (4, 7), (8, 15), (16, 31), (32, 63), (64, 1 << 20)]
    print("  free pads by size: " + "  ".join(
        f"{lo}-{hi if hi < 1 << 20 else ''}B: {sum(1 for _, n, _ in pads if lo <= n <= hi)} pads / "
        f"{sum(n for _, n, _ in pads if lo <= n <= hi)} B" for lo, hi in buckets))
    print("  the largest free pads (address, size, the pin it fronts):")
    for a, n, _ in sorted(pads, key=lambda p: -p[1])[:8]:
        print(f"    ${a:04X}  {n:5d} B  -> ${a + n:04X}")
    if reserved:
        print("  reserved DEFS (not free; tables / buffers in ROM), the largest:")
        for a, n, lab in sorted(reserved, key=lambda p: -p[1])[:5]:
            print(f"    ${a:04X}  {n:5d} B  after label {lab}")
    by_file = collections.Counter()
    for lab, n in by_label.items():
        by_file["|".join(sorted(files.get(lab.lower(), {"?"})))] += n
    print(f"  bytes by source file (top {top}):")
    for f, n in by_file.most_common(top):
        print(f"    {n:6d} B  {100 * n / max(emitted, 1):5.1f}%  {f}")
    print(f"  bytes by label span (top {top}; a span runs to the next label):")
    for lab, n in by_label.most_common(top):
        print(f"    {n:6d} B  {lab}  ({'|'.join(sorted(files.get(lab.lower(), {'?'})))})")
    return padb, len(pads), emitted


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", action="append", choices=list(IMAGES))
    ap.add_argument("--top", type=int, default=25)
    a = ap.parse_args()
    tot = []
    for n in a.image or list(IMAGES):
        tot.append((n, *profile(n, a.top)))
    print("\n==== summary: image, free pad bytes, pads, emitted bytes")
    for n, pb, pc, em in tot:
        print(f"  {n:5} {pb:6d} B free in {pc:3d} pads   {em:6d} B emitted")


if __name__ == "__main__":
    main()
