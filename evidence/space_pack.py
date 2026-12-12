#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""space_pack -- D-SPACETOOL step 2: what would packing the disk ROM gain? A READ-ONLY measurement; no source changes.

Instrument: pasmo's `-d` trace of the disk ROM (tools/check_asm_strict.trace, refused unless it rebuilds build/disk.rom
byte for byte). The image is cut into:
  * ANCHORS: $4000 and every pinned address (`ds $XXXX - $` in a file the disk build includes);
  * PADS: a DEFS that ends at an anchor (free room); the FDC window $7F80..$7FBF is never room;
  * BLOCKS: runs of trace records with no fall-through in or out. A block ends after an unconditional JP / JR / RET /
    RETI / RETN / JP (rr) and before the next record that carries a label; data (DEFB / DEFW / DEFS) followed by a
    labelled instruction also ends one. Data followed by labelled data does not (a table may be indexed across it).
  * CLUSTERS: blocks joined by a JR / DJNZ between them; a cluster moves as one, in its current order, so no JR
    distance grows.
A cluster is FIXED when it holds the block at an anchor, spans two regions, or holds fmt_off (its code compares a
pointer's low byte, so it must not straddle a page). Every other cluster is MOVABLE.
The image must RECONCILE: blocks + pads + dead window = 16384 B, or the run refuses.

Reports:
  A. consolidation: today's largest pad vs the largest contiguous hole after first-fit-decreasing every movable
     cluster into the gaps between fixed blocks, for each gap as the one kept free;
  B. veneers: pins whose first instruction is `jp body`; how many bodies could sit at the pin instead (each saves 3 B),
     and whether the packing still fits with them placed there.
Not measured here: JP -> JR after a repack (needs the fixpoint loop of design A), and a body split at the pin
(head at the pin, a jump to its tail), which saves nothing unless the split falls on a terminator.
Usage: python3 -u scratchpad/space_pack.py"""
import collections
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "tools"))
import check_asm_strict as cas   # noqa: E402

IMG = "build/disk.rom"
BASE, TOP = 0x4000, 0x8000
DEAD = (0x7F80, 0x7FC0)
SENSITIVE = {"fmt_off"}
PIN = re.compile(r"^\s*ds\s+\$([0-9A-Fa-f]{4})\s*-\s*\$", re.I | re.M)
TERM = re.compile(r"^(JP|JR) [0-9A-F]{4}$|^JP ?\((HL|IX|IY)\)$|^RET[IN]?$")
REL = re.compile(r"^(JR|DJNZ)\b.*?([0-9A-F]{4})$")
VENEER = re.compile(r"^JP ([0-9A-F]{4})$")


def records():
    lines, img, rc = cas.trace(["-I", "disk", "--bin"], "disk/disk.asm", REPO)
    if rc or img != open(os.path.join(REPO, IMG), "rb").read():
        sys.exit(f"REFUSING: the trace did not rebuild {IMG} byte for byte -- run `make -s all` first")
    recs, labels, incs = [], collections.defaultdict(list), ["disk/disk.asm"]
    for ln in lines:
        mi = re.match(r"^\s*INCLUDE (\S+)", ln)
        if mi:
            incs.append(mi.group(1) if "/" in mi.group(1) else "disk/" + mi.group(1))
            continue
        m = cas.REC.match(ln)
        if not m:
            continue
        a, hexb, what = int(m.group(1), 16), m.group(2), (m.group(3) or "").strip()
        if what.startswith("label "):
            labels[a].append(what[6:])
        elif what:
            recs.append([a, len(hexb) // 2, what])
        elif hexb and recs:
            recs[-1][1] += len(hexb) // 2               # a long DEFB / DEFS continues on bare hex lines
    return recs, labels, incs, img


def cut():
    """The step-2 cut: pins, pads and blocks, refused unless they reconcile to the image. Shared with space_place.py."""
    recs, labels, incs, img = records()
    pins = set()
    for f in incs:
        p = os.path.join(REPO, f)
        if os.path.exists(p):
            pins |= {int(x, 16) for x in PIN.findall(open(p, errors="replace").read())}
    pins = {p for p in pins if BASE <= p < TOP}
    anchors = sorted(pins | {BASE})

    # pads, then blocks
    pads, blocks, cur, prev = [], [], None, None
    for r in recs:
        a, n, what = r
        if what.startswith("DEFS") and (a + n) in pins:
            pads.append((a, n))
            cur, prev = None, None
            continue
        isdata = what.startswith("DEF")
        start = (cur is None or a in pins or a == BASE
                 or (labels.get(a) and prev is not None and (TERM.match(prev[2]) or
                                                             (prev[2].startswith("DEF") and not isdata))))
        if start:
            cur = {"start": a, "size": 0, "recs": [], "labels": []}
            blocks.append(cur)
        cur["recs"].append(r)
        cur["size"] = a + n - cur["start"]
        cur["labels"] += labels.get(a, [])
        prev = r

    # reconcile
    deadb = DEAD[1] - DEAD[0]
    used = sum(b["size"] for b in blocks) + sum(n for _, n in pads)
    if used != len(img) or img and len(img) != TOP - BASE:
        sys.exit(f"REFUSING: blocks + pads = {used} B, image {len(img)} B -- the cut misread the trace")
    live = lambda a, n: max(0, min(a + n, DEAD[0]) - a) + max(0, a + n - max(a, DEAD[1]))   # noqa: E731
    padfree = sum(live(a, n) for a, n in pads)
    return dict(recs=recs, labels=labels, pins=pins, anchors=anchors, blocks=blocks, pads=pads, img=img,
                padfree=padfree, live=live, used=used)


def main():
    c = cut()
    recs, labels, pins, anchors, blocks, pads, img, padfree, live, used = (
        c[k] for k in ("recs", "labels", "pins", "anchors", "blocks", "pads", "img", "padfree", "live", "used"))
    deadb = DEAD[1] - DEAD[0]
    region_of = lambda a: max(i for i, x in enumerate(anchors) if x <= a)   # noqa: E731
    print(f"disk ROM: {len(anchors) - 1} pins + $4000, {len(blocks)} blocks, {len(pads)} pads, "
          f"{padfree} B free (dead window {deadb} B excluded); reconciles to {used} B")

    # clusters by JR / DJNZ edges
    where = {}
    for i, b in enumerate(blocks):
        for a in range(b["start"], b["start"] + b["size"]):
            where[a] = i
    parent = list(range(len(blocks)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    jr_edges = 0
    for i, b in enumerate(blocks):
        for _, _, what in b["recs"]:
            m = REL.match(what)
            if m:
                t = where.get(int(m.group(2), 16))
                if t is not None and t != i:
                    jr_edges += 1
                    parent[find(i)] = find(t)
    clusters = collections.defaultdict(list)
    for i in range(len(blocks)):
        clusters[find(i)].append(i)

    fixed, why = set(), collections.Counter()
    for root, members in clusters.items():
        regs = {region_of(blocks[i]["start"]) for i in members}
        if any(blocks[i]["start"] in anchors for i in members):
            fixed.add(root); why["holds a pinned block"] += 1
        elif len(regs) > 1:
            fixed.add(root); why["spans two regions"] += 1
        elif any(set(blocks[i]["labels"]) & SENSITIVE for i in members):
            fixed.add(root); why["page-sensitive"] += 1
    movable = {r: sum(blocks[i]["size"] for i in m) for r, m in clusters.items() if r not in fixed}
    print(f"clusters: {len(clusters)} ({jr_edges} JR / DJNZ edges between blocks); fixed {len(fixed)} "
          f"({', '.join(f'{v} {k}' for k, v in why.items())}); movable {len(movable)}, "
          f"{sum(movable.values())} B, largest {max(movable.values(), default=0)} B")

    # gaps between fixed blocks, all movable code evicted (the dead window cut out)
    fixed_spans = sorted((blocks[i]["start"], blocks[i]["start"] + blocks[i]["size"])
                         for r in fixed for i in clusters[r])
    gaps, pos = [], BASE
    for s, e in fixed_spans + [(TOP, TOP)]:
        if s > pos:
            for lo, hi in ((pos, min(s, DEAD[0])), (max(pos, DEAD[1]), s)):
                if hi > lo:
                    gaps.append([lo, hi - lo])
        pos = max(pos, e)
    slack = sum(n for _, n in gaps) - sum(movable.values())
    print(f"gaps between fixed blocks: {len(gaps)}, {sum(n for _, n in gaps)} B; minus movable code = {slack} B "
          f"(must equal the free pads: {'OK' if slack == padfree else 'MISMATCH'})")

    def pack(gap_list, items, keep=None):
        """FFD items into gaps (gap `keep` last); returns the room left in `keep`, or None if something does not fit."""
        room = [n for _, n in gap_list]
        order = sorted(range(len(room)), key=lambda g: room[g]) if keep is None else \
            [g for g in sorted(range(len(room)), key=lambda g: room[g]) if g != keep] + [keep]
        for size in sorted(items, reverse=True):
            g = next((g for g in order if room[g] >= size), None)
            if g is None:
                return None
            room[g] -= size
        return room if keep is None else room[keep]

    # A. consolidation
    best = max(((pack(gaps, movable.values(), keep=k) or -1), k) for k in range(len(gaps)))
    bound = min(padfree, max(n for _, n in gaps))
    print(f"A. largest free pad today: {max((live(a, n) for a, n in pads), default=0)} B; after packing, the largest "
          f"contiguous hole: {best[0]} B at ${gaps[best[1]][0]:04X} (FFD, a lower bound; the upper bound is "
          f"{bound} B, all free room in one gap)")

    # B. veneers
    head = {blocks[i]["start"]: i for i in range(len(blocks))}
    stats, cands = collections.Counter(), []
    for p in sorted(pins):
        i = head.get(p)
        if i is None:
            stats["no block at the pin"] += 1
            continue
        rs = blocks[i]["recs"]
        m = VENEER.match(rs[0][2])
        if not (len(rs) == 1 and m):
            stats["body at the pin already"] += 1
            continue
        t = int(m.group(1), 16)
        if not BASE <= t < TOP:
            stats["veneer out of the ROM"] += 1
            continue
        if t in pins:
            stats["veneer to another pin"] += 1
            continue
        j = head.get(t)
        if j is None:
            stats["body is fallen into (mid-block)"] += 1
            continue
        root = find(j)
        if root in fixed:
            stats["body's cluster is fixed"] += 1
            continue
        g = next((k for k, (lo, n) in enumerate(gaps) if lo == p + 3), None)
        room = (gaps[g][1] + 3) if g is not None else 3
        if movable[root] > room:
            stats["body larger than the room at the pin"] += 1
            continue
        stats["CANDIDATE"] += 1
        cands.append((p, root, g, room))
    print("B. veneers at pins: " + "; ".join(f"{k} {v}" for k, v in stats.items()))
    # place candidates greedily (each body into its own pin's gap), then check the rest still packs
    g2, items, placed, taken = [list(x) for x in gaps], dict(movable), 0, set()
    for p, root, g, room in cands:
        if root in taken or g is None or g2[g][1] < movable[root] - 3:
            continue
        g2[g][1] -= movable[root] - 3            # the veneer's 3 B become part of the body's room
        taken.add(root)
        del items[root]
        placed += 1
    left = pack(g2, items.values())
    print(f"   placed {placed} bodies at their pins (saving {3 * placed} B); the remaining movable code "
          f"{'still packs: ' + str(sum(left)) + ' B free' if left is not None else 'NO LONGER PACKS'}")


if __name__ == "__main__":
    main()
