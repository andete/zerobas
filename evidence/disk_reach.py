#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""Disk ROM reachability map (2026-12-03, for Joost's "catalog what the 16 KB holds"): which ROOT reaches each byte of
OUR disk ROM -- BIOS (the $4010.. vectors), INIT ($4002's word), BASIC (hook_tab's handlers), DOS (bdos_tab, bdos_entry,
the pinned k_XXXX kernel entries). Own code only: pasmo's own listing of disk/disk.asm (pasmo -d), never a reference ROM.
Control flow: fall-through, JP / JR / CALL / DJNZ targets inside $4000..$7FFF; `LD rr,nnnn` into the ROM marks that
address DATA (a table or text) up to the next labelled address -- words inside data are NOT followed (so INIT's reading
of hook_tab does not reach every handler). Prints bytes per root combination, the unreached bytes, and per-label rows.
  python3 scratchpad/disk_reach.py DBG_FILE  (pasmo -d -I disk --bin disk/disk.asm X.bin X.sym > DBG_FILE)"""
import collections
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dbg = sys.argv[1]
rom = open(os.path.join(REPO, "build/disk.rom"), "rb").read()

ins = {}       # addr -> (size, mnemonic)
for ln in open(dbg, errors="replace"):
    m = re.match(r"^([0-9A-F]{4}):([0-9A-F]*)\t(.*)$", ln.rstrip("\n"))
    if not m:
        continue
    a = int(m.group(1), 16)
    if not 0x4000 <= a < 0x8000:
        continue
    ins[a] = (len(m.group(2)) // 2, m.group(3).strip())   # the last pass wins

labels = {}
for ln in open(os.path.join(REPO, "build/disk.sym")):
    m = re.match(r"(\S+)\s+EQU\s+0?([0-9A-F]+)H", ln)
    if m:
        v = int(m.group(2), 16)
        if 0x4000 <= v < 0x8000:
            labels.setdefault(v, m.group(1))
# labels defined in our sources (not EQUs onto main-ROM addresses)
defined = set()
for d in ("disk", "basic"):
    for f in os.listdir(os.path.join(REPO, d)):
        if f.endswith((".asm", ".inc")) and (d == "disk" or f.endswith(".inc")):
            for ln in open(os.path.join(REPO, d, f), errors="replace"):
                m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):", ln)
                if m:
                    defined.add(m.group(1))
lab_addrs = sorted(v for v, n in labels.items() if n in defined)


def next_label(a):
    for v in lab_addrs:
        if v > a:
            return v
    return 0x8000


def w(a):
    return rom[a - 0x4000] | rom[a - 0x3FFF] << 8


sym = {n: v for v, n in labels.items()}
roots = collections.defaultdict(set)
for v in (0x4010, 0x4013, 0x4016, 0x4019, 0x401C, 0x401F, 0x4022):
    roots["BIOS"].add(v)
roots["INIT"].add(w(0x4002))
ht = sym["hook_tab"]
while rom[ht - 0x4000] != 0xFF:
    roots["BASIC"].add(w(ht + 1))
    ht += 3
roots["DOS"].add(sym.get("bdos_entry", 0))
bt = sym.get("bdos_tab")
if bt:
    for k in range(0, 0x80):
        t = w(bt + 2 * k)
        if 0x4000 <= t < 0x8000 and (bt + 2 * k) < next_label(bt) + 0x100:
            roots["DOS"].add(t)
        if bt + 2 * k + 2 >= next_label(bt):
            break
for v, n in labels.items():
    if re.match(r"^k_[0-9A-F]{4}$", n):
        roots["DOS"].add(v)

TERM = re.compile(r"^(JP [0-9A-F]{4}$|JR [0-9A-F]{4}$|RET$|RETI|RETN|JP \((HL|IX|IY)\))")
reach = collections.defaultdict(set)   # addr -> set(root)
for root, starts in roots.items():
    seen = set()
    work = [s for s in starts if s in ins]
    while work:
        a = work.pop()
        if a in seen or a not in ins:
            continue
        seen.add(a)
        size, mn = ins[a]
        for k in range(max(size, 1)):
            reach[a + k].add(root)
        if mn.startswith(("DEFB", "DEFW", "DEFS")):
            continue
        tgt = re.search(r"(?:JP|JR|CALL|DJNZ)(?: [A-Z]+,)? ?([0-9A-F]{4})$", mn)
        if tgt:
            t = int(tgt.group(1), 16)
            if 0x4000 <= t < 0x8000:
                work.append(t)
        dat = re.match(r"^LD (?:HL|DE|BC|IX|IY|SP), ([0-9A-F]{4})$", mn)
        if dat:
            t = int(dat.group(1), 16)
            if 0x4000 <= t < 0x8000:
                if t in ins and not ins[t][1].startswith(("DEFB", "DEFW", "DEFS")):
                    work.append(t)          # a code address taken (a template, a continuation)
                else:
                    for b in range(t, next_label(t)):
                        reach[b].add(root)
        if not TERM.match(mn):
            work.append(a + size)

combo = collections.Counter()
for b in range(0x4000, 0x8000):
    k = "+".join(sorted(reach[b])) if reach[b] else ("(zero / pad)" if rom[b - 0x4000] == 0 else "UNREACHED")
    combo[k] += 1
print("BYTES BY ROOT COMBINATION (BIOS = $4010.. vectors, INIT = $4002, BASIC = hook_tab handlers, DOS = BDOS)")
for k, n in combo.most_common():
    print(f"  {n:6d}  {k}")
# per label: the root set of its first byte, its size
print("\nLABELS BY ROOT SET, LARGEST FIRST (size to the next own label)")
rows = []
for i, v in enumerate(lab_addrs):
    end = lab_addrs[i + 1] if i + 1 < len(lab_addrs) else 0x8000
    rs = set()
    for b in range(v, end):
        rs |= reach[b]
    rows.append(("+".join(sorted(rs)) or "UNREACHED", end - v, labels[v], v))
by = collections.defaultdict(list)
for r in rows:
    by[r[0]].append(r)
for k in sorted(by, key=lambda k: -sum(x[1] for x in by[k])):
    items = sorted(by[k], key=lambda x: -x[1])
    print(f"\n[{k}] {sum(x[1] for x in items)} B in {len(items)} labels; largest:")
    for r in items[:12]:
        print(f"    {r[1]:5d}  ${r[3]:04X}  {r[2]}")

# --- per BASIC hook: the bytes ONLY that handler reaches (what dropping / rewriting it frees or costs) -----------------
if "--per-hook" in sys.argv:
    def walk(starts):
        seen, out = set(), set()
        work = [s for s in starts if s in ins]
        while work:
            a = work.pop()
            if a in seen or a not in ins:
                continue
            seen.add(a)
            size, mn = ins[a]
            out.update(range(a, a + max(size, 1)))
            if mn.startswith(("DEFB", "DEFW", "DEFS")):
                continue
            tgt = re.search(r"(?:JP|JR|CALL|DJNZ)(?: [A-Z]+,)? ?([0-9A-F]{4})$", mn)
            if tgt and 0x4000 <= int(tgt.group(1), 16) < 0x8000:
                work.append(int(tgt.group(1), 16))
            dat = re.match(r"^LD (?:HL|DE|BC|IX|IY|SP), ([0-9A-F]{4})$", mn)
            if dat:
                t = int(dat.group(1), 16)
                if 0x4000 <= t < 0x8000:
                    if t in ins and not ins[t][1].startswith(("DEFB", "DEFW", "DEFS")):
                        work.append(t)
                    else:
                        out.update(range(t, next_label(t)))
            if not TERM.match(mn):
                work.append(a + size)
        return out
    hooks = []
    ht = sym["hook_tab"]
    while rom[ht - 0x4000] != 0xFF:
        hooks.append((rom[ht - 0x4000], w(ht + 1)))
        ht += 3
    others = {"BIOS": walk(roots["BIOS"]), "INIT": walk(roots["INIT"]), "DOS": walk(roots["DOS"])}
    per = {h: walk([t]) for h, t in hooks}
    print("\nPER BASIC HOOK (hook_tab order): bytes reached by this handler / ONLY by it (no other hook, BIOS, INIT, DOS)")
    HN = ["DSKO", "SYST", "NAME", "KILL", "?", "COPY", "?", "DSKF", "DSKI"]
    for h, t in hooks:
        rest = set()
        for k, v in per.items():
            if k != h:
                rest |= v
        for v in others.values():
            rest |= v
        only = per[h] - rest
        print(f"  index {h:3d} cell ${0xFDEF + 5 * h:04X}  {labels.get(t, '?'):18s} reaches {len(per[h]):5d}  only {len(only):5d}")
