#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""placer -- improve the disk ROM's layout one paying move at a time, and write the moves into the source.

Built from the D-SPACETOOL measurements (evidence/space_pack.py@dd72c8bd6, space_place.py@d4379450c). pasmo has no linker, so the
layout IS the source order; this tool edits the source and leaves plain pasmo source behind.

Model (pasmo's `-d` trace of the disk ROM, refused unless it rebuilds build/disk.rom byte for byte):
  * BLOCKS: runs of instructions with no fall-through in or out: they end only after JP / JR / RET / RETI / RETN /
    JP (rr) (data may be executed: `db $01` runs as `ld bc,nn`). PADS are `ds $PIN - $`; the FDC window
    $7F80..$7FBF is never room. A PIN is a pad's end, or a label named for its own address (k_5465 = $5465), which
    has no pad: the code back to the previous pin keeps its exact size. A BIN runs from one pin to the next.
  * FIXED (never moved): the block at each pin and at $4000; fmt_off's (page-sensitive); blocks the source map cannot
    match line for line (macros, IF, another file such as a shared basic/*-body.inc); the blocks beside a line that
    reads `$`, and every block a `$ - label` measures.
  * FROZEN branch forms: a block with a jump before its last record or data before an instruction (a jump table,
    a skip byte); neighbouring one-jump blocks (a labelled table) are also fixed.
  * KEPT TOGETHER, branch forms frozen: blocks between two labels the source subtracts (`x_end - x_tmpl`: RAM
    templates, table sizes); blocks a `label + n` operand points into.
  * MOVES (Joost 2026-12-07): a block ending in `jp X` / `jr X` loses that jump when X's block is put right after
    it; a conditional just before it may be flipped so its target follows instead. Starting from today's layout,
    each move is kept only if the whole ROM gets smaller once every branch has its best form (JP <-> JR by reach,
    to a fixpoint). A full bin passes blocks on to the bin the move emptied, or to
    others with room. A DJNZ is never broken
    (DEC B + JP NZ would change the flags).
Every result goes through an independent verifier before anything is written.

    python3 tools/placer.py --plan     # what it would do; writes nothing
    python3 tools/placer.py --apply    # edit disk/*.asm; writes scratch/placer_expect.json
    python3 tools/placer.py --check    # after `make`: every label at the address the plan predicted
"""
import argparse
import collections
import itertools
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "probes", "lib"))
import probe_tmp                       # noqa: E402,F401 -- one temp root
PASMO = os.environ.get("PASMO", "pasmo")
REC = re.compile(r"^([0-9A-F]{4}):([0-9A-F]*)(?:\t(.*))?$")   # one record of pasmo's -d trace


def trace(args, src, cwd):
    """pasmo -d over src; returns (last pass's lines, the image pasmo wrote, rc)."""
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "img.bin")
        r = subprocess.run([PASMO, "-d", *args, src, out], cwd=cwd, capture_output=True, text=True)
        img = open(out, "rb").read() if os.path.exists(out) else b""
    lines = r.stdout.splitlines()
    # every pass prints the same opening lines; the last pass starts at the last place they recur
    head = lines[:40]
    starts = [i for i in range(len(lines)) if lines[i:i + len(head)] == head]
    return lines[starts[-1]:] if starts else [], img, r.returncode

IMG, SYM = "build/disk.rom", "build/disk.sym"
EXPECT = os.path.join(REPO, "scratch", "placer_expect.json")
BASE, TOP, DEAD = 0x4000, 0x8000, (0x7F80, 0x7FC0)
SENSITIVE = {"fmt_off"}
NEAR = 8                                # lines: a block this close to a line that reads `$` stays
TEXT = re.compile(r'"[^"]*"')           # a "$" in a text is no location counter
ALTERNATIVES, SLACK = 6, 12             # ways tried to make room for one move; how many bytes more than needed may leave a bin
ORDER = None                            # a random.Random: the moves are tried in its order
LINES = int(os.environ.get("PLACER_LINES", "1000"))
PIN = re.compile(r"^\s*ds\s+\$([0-9A-Fa-f]{4})\s*-\s*\$", re.I)
TERM = re.compile(r"^(JP|JR) [0-9A-F]{4}$|^JP ?\((HL|IX|IY)\)$|^RET[IN]?$")
BR = re.compile(r"^(JP|JR|DJNZ) (?:(NZ|Z|NC|C|PO|PE|P|M), ?)?([0-9A-F]{4})$")
SUB = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*-\s*([A-Za-z_][A-Za-z0-9_]*)\b")
PLUS = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\+\s*[0-9$(]")
LOC = re.compile(r"(?<![0-9A-Za-z_'])\$(?![0-9A-Fa-f'])")    # the location counter, not a $hex literal
SHORTABLE_CC = (None, "NZ", "Z", "NC", "C")
FLIP = {"Z": "NZ", "NZ": "Z", "C": "NC", "NC": "C", "PO": "PE", "PE": "PO", "P": "M", "M": "P"}
NONEMIT = {"equ", "defl", "public", "local"}
STOP = {"include", "org", "if", "ifdef", "ifndef", "else", "endif", "macro", "endm", "rept", "irp", "end"}
OPMAP = {"db": "DEFB", "defb": "DEFB", "defm": "DEFB", "dw": "DEFW", "defw": "DEFW", "ds": "DEFS", "defs": "DEFS"}


# ---------------------------------------------------------------- the trace and the cut

def records():
    lines, img, rc = trace(["-I", "disk", "--bin"], "disk/disk.asm", REPO)
    if rc or img != open(os.path.join(REPO, IMG), "rb").read():
        sys.exit(f"REFUSING: the trace did not rebuild {IMG} byte for byte -- run `make -s all` first")
    recs, labels, incs = [], collections.defaultdict(list), ["disk/disk.asm"]
    for ln in lines:
        mi = re.match(r"^\s*INCLUDE (\S+)", ln)
        if mi:
            incs.append(mi.group(1) if "/" in mi.group(1) else "disk/" + mi.group(1))
            continue
        m = REC.match(ln)
        if not m:
            continue
        a, hexb, what = int(m.group(1), 16), m.group(2), (m.group(3) or "").strip()
        if what.startswith("label "):
            labels[a].append(what[6:])
        elif what:
            recs.append([a, len(hexb) // 2, what])
        elif hexb and recs:
            recs[-1][1] += len(hexb) // 2
    return recs, labels, incs, img


def cut():
    recs, labels, incs, img = records()
    pins = set()
    for f in incs:
        p = os.path.join(REPO, f)
        if os.path.exists(p):
            pins |= {int(m.group(1), 16) for ln in open(p, errors="replace") for m in [PIN.match(ln)] if m}
    pins = {p for p in pins if BASE <= p < TOP}
    # a label named for its own address (k_5465 = $5465) is an entry even without a pad: it is held only by the
    # exact size of the code before it, back to the previous pin
    implicit = {a for a, ns in labels.items() for n in ns
                if re.search(r"_([0-9A-Fa-f]{4})$", n) and int(n[-4:], 16) == a and BASE <= a < TOP} - pins
    pins |= implicit
    pads, blocks, cur, prev = [], [], None, None
    for r in recs:
        a, n, what = r
        if what.startswith("DEFS") and (a + n) in pins:
            pads.append((a, n))
            cur = prev = None
            continue
        if cur is None or a in pins or a == BASE or (labels.get(a) and prev is not None and TERM.match(prev[2])):
            cur = {"start": a, "size": 0, "recs": [], "labels": []}
            blocks.append(cur)
        cur["recs"].append(r)
        cur["size"] = a + n - cur["start"]
        cur["labels"] += labels.get(a, [])
        prev = r
    used = sum(b["size"] for b in blocks) + sum(n for _, n in pads)
    if used != len(img) or len(img) != TOP - BASE:
        sys.exit(f"REFUSING: blocks + pads = {used} B, image {len(img)} B -- the cut misread the trace")
    live = sum(max(0, min(a + n, DEAD[0]) - a) + max(0, a + n - max(a, DEAD[1])) for a, n in pads)
    return dict(recs=recs, labels=labels, pins=pins, implicit=implicit, anchors=sorted(pins | {BASE}), blocks=blocks,
                pads=pads,
                incs=[f for f in dict.fromkeys(incs) if os.path.exists(os.path.join(REPO, f))], free=live)


# ---------------------------------------------------------------- the source map

def split(line):
    """(label or None, code without label and comment, comment text incl. ';' or '')."""
    code, sep, com = line.partition(";")
    com = sep + com if sep else ""
    m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):?(?=\s|$)", code) if code[:1] not in (" ", "\t") else None
    if m:
        rest = code[m.end():]
        if rest.strip().split(None, 1)[:1] and rest.strip().split(None, 1)[0].lower() in NONEMIT | {"macro"}:
            return None, code, com
        return m.group(1), rest, com
    return None, code, com


def source_map(c):
    """block -> (file, first line, last line, [line of each record]) for the blocks that match line for line."""
    blocks, files = c["blocks"], {}
    label_line = {}
    for f in c["incs"]:
        lines = open(os.path.join(REPO, f), errors="replace").read().split("\n")
        files[f] = lines
        for n, ln in enumerate(lines):
            lab, _, _ = split(ln)
            if lab:
                label_line.setdefault(lab.lower(), (f, n))
    smap, why = {}, collections.Counter()
    for i, b in enumerate(blocks):
        locs = sorted(label_line[x.lower()] for x in b["labels"] if x.lower() in label_line)
        if not locs:
            why["no label at its start"] += 1
            continue
        f, n0 = locs[0]
        if not f.startswith("disk/") or any(lf != f for lf, _ in locs):
            why["not in disk/*.asm"] += 1
            continue
        own = {x.lower() for r in b["recs"] for x in c["labels"].get(r[0], [])}
        lines, k, n, at, ok = files[f], 0, n0, [], True
        while k < len(b["recs"]) and n < len(lines):
            lab, code, _ = split(lines[n])
            tok = code.strip().split(None, 1)
            op = tok[0].lower() if tok else ""
            if lab and lab.lower() not in own:          # another block's label before this one's records ran out
                ok = False
                break
            if op in STOP or PIN.match(lines[n]) or LOC.search(code):
                ok = False
                break
            if op and op not in NONEMIT:
                want = re.match(r"^[A-Z]+", b["recs"][k][2]).group(0)
                if OPMAP.get(op, op.upper()) != want:
                    ok = False
                    break
                at.append(n)
                k += 1
            n += 1
        if not ok or k != len(b["recs"]):
            why["lines do not match the records"] += 1
            continue
        top = n0
        while top > 0 and lines[top - 1].startswith(";"):   # an indented comment continues the line above it
            top -= 1
        # the block's own comment starts at the line that names it ("; hdl_direct -- ..."), else at its
        # `; --- x ---` / `; === x ===` header, else after the last empty `;` line; what is above belongs elsewhere
        name = re.escape(b["labels"][0]) if b["labels"] else None
        named = [t for t in range(top, n0) if name and re.match(rf"^;\s*(-+\s*|=+\s*)?{name}\b", lines[t], re.I)]
        heads = [t for t in range(top, n0) if re.match(r"^;\s*(-{2,}|={2,}).*(-{2,}|={2,})\s*$", lines[t])]
        blank = [t + 1 for t in range(top, n0) if lines[t].strip() == ";"]
        top = (named or heads or blank or [top])[-1]
        hi = at[-1]
        while hi + 1 < len(lines) and re.match(r"^\s+;", lines[hi + 1]):   # its last line's comment, continued
            hi += 1
        smap[i] = (f, top, hi, at)
    return smap, files, why


# ---------------------------------------------------------------- constraints

def constraints(c, smap, files):
    blocks = c["blocks"]
    label_addr = {n.lower(): a for a, ns in c["labels"].items() for n in ns}
    starts = sorted((b["start"], i) for i, b in enumerate(blocks))
    fixed = {i for i, b in enumerate(blocks) if b["start"] in c["anchors"] or set(b["labels"]) & SENSITIVE}
    fixed |= {i for i in range(len(blocks)) if i not in smap}
    groups, offset = [], set()
    addr_block = {b["start"] + o: i for i, b in enumerate(blocks) for o in range(b["size"])}
    line_block = {(f, n): i for i, (f, lo, hi, _) in smap.items() for n in range(lo, hi + 1)}
    for f in c["incs"]:
        for n, ln in enumerate(files[f]):
            code = ln.split(";", 1)[0]
            for x, y in SUB.findall(code):
                ax, ay = label_addr.get(x.lower()), label_addr.get(y.lower())
                if ax is not None and ay is not None and ax != ay:
                    lo, hi = min(ax, ay), max(ax, ay)
                    groups.append([i for s, i in starts if s <= hi and s + blocks[i]["size"] > lo])
            for x in PLUS.findall(code):
                a = label_addr.get(x.lower())
                if a in addr_block:
                    offset.add(addr_block[a])
            if LOC.search(TEXT.sub("", code)) and not PIN.match(ln):
                # a location-counter line: the blocks around it stay; `$ - x` also fixes everything back to x
                near = [i for (ff, nn), i in line_block.items() if ff == f and abs(nn - n) <= NEAR]
                before = [i for s, i in starts if smap.get(i, ("", 0))[0] == f and smap[i][2] < n]
                after = [i for s, i in starts if smap.get(i, ("", 0))[0] == f and smap[i][1] > n]
                fixed |= set(near) | set(before[-1:]) | set(after[:1])
                for x in re.findall(r"\$\s*-\s*([A-Za-z_][A-Za-z0-9_]*)", code):
                    a = label_addr.get(x.lower())
                    if a is not None and before:
                        end = blocks[before[-1]]["start"] + blocks[before[-1]]["size"]
                        fixed |= {i for s, i in starts if a <= s < end}
    # the code between a pin and an implicit pin after it must keep its exact size: nothing moves, no form changes
    exact = set()
    anchors = c["anchors"]
    for n, p in enumerate(anchors):
        if p in c["implicit"] and n:
            exact |= {i for s, i in starts if anchors[n - 1] <= s < p}
    fixed |= exact
    # a block with a jump that is not its last record (a jump table) or with data before an instruction (`db $01`
    # executed as `ld bc,nn`): its sizes are part of how it runs
    tricky = set()
    for i, b in enumerate(blocks):
        rs = b["recs"]
        if any(TERM.match(r[2]) for r in rs[:-1]) or any(r[2].startswith("DEF") and not q[2].startswith("DEF")
                                                         for r, q in zip(rs, rs[1:])):
            tricky.add(i)
    # neighbouring one-jump blocks: a table of labelled entries, reached by a computed offset -- keep it whole
    single = [i for s, i in starts if len(blocks[i]["recs"]) == 1 and TERM.match(blocks[i]["recs"][0][2])
              and not blocks[i]["recs"][0][2].startswith("RET")]
    for i, j in zip(single, single[1:]):
        if blocks[i]["start"] + blocks[i]["size"] == blocks[j]["start"]:
            fixed |= {i, j}
            tricky |= {i, j}
    offset |= exact | tricky
    spans = merge_groups([g for g in groups if len(g) > 1])
    for s in spans:
        if any(i in fixed for i in s):
            fixed |= set(s)
    return fixed, spans, offset


def merge_groups(groups):
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for g in groups:
        for i in g[1:]:
            parent[find(i)] = find(g[0])
    out = collections.defaultdict(set)
    for g in groups:
        for i in g:
            out[find(i)].add(i)
    return [sorted(v) for v in out.values()]


# ---------------------------------------------------------------- layout, branch forms, verifier

class Model:
    def __init__(self, c, fixed, spans, frozen_blocks):
        self.c, self.blocks, self.fixed, self.spans = c, c["blocks"], fixed, spans
        where = {r[0]: (i, k) for i, b in enumerate(self.blocks) for k, r in enumerate(b["recs"])}
        self.items = []
        for i, b in enumerate(self.blocks):
            row = []
            for a, n, what in b["recs"]:
                m = BR.match(what)
                br = None
                if m and int(m.group(3), 16) in where:
                    br = dict(op=m.group(1), cc=m.group(2), tgt=where[int(m.group(3), 16)], orig=int(m.group(3), 16),
                              form="short" if m.group(1) in ("JR", "DJNZ") else "long", sticky=False,
                              frozen=i in frozen_blocks)
                row.append([n, br])
            self.items.append(row)
        self.orig = {(i, k): br["form"] for i, row in enumerate(self.items) for k, (_, br) in enumerate(row) if br}
        # only a pin (or $4000) holds an address: its `ds $PIN - $` pad absorbs what moves before it. Every other
        # unmovable block keeps its place in the source order but takes whatever address that gives it.
        self.pinned = {i for i, b in enumerate(self.blocks) if b["start"] in c["anchors"]}
        fx = sorted(self.pinned, key=lambda i: self.blocks[i]["start"])
        self.bins_tmpl = []
        for n, i in enumerate(fx):
            lo = self.blocks[i]["start"]
            hi = self.blocks[fx[n + 1]]["start"] if n + 1 < len(fx) else TOP
            self.bins_tmpl.append([lo, min(hi, DEAD[0]) if lo < DEAD[0] < hi else hi])
        self.today = [(lo, hi, []) for lo, hi in self.bins_tmpl]
        for i, b in sorted(enumerate(self.blocks), key=lambda x: x[1]["start"]):
            n = max(k for k, (lo, hi, _) in enumerate(self.today) if lo <= b["start"])
            self.today[n][2].append(i)

    def size(self, i, drop):
        n, row = 0, self.items[i]
        for k, (sz, br) in enumerate(row):
            if drop.get(i) and k == len(row) - 1:
                continue
            n += sz if br is None or br["frozen"] else (2 if br["form"] == "short" else 3)
        return n

    def layout(self, bins, drop):
        addr, over = {}, 0
        for lo, hi, seq in bins:
            cur = lo
            for i in seq:
                addr[i] = cur
                cur += self.size(i, drop)
            over += max(0, cur - hi)
        return addr, over

    def rec_addr(self, i, k, addr, drop):
        row = self.items[i]
        return addr[i] + sum(sz if br is None or br["frozen"] else (2 if br["form"] == "short" else 3)
                             for sz, br in row[:k])

    def reset(self):
        for (i, k), f in self.orig.items():
            br = self.items[i][k][1]
            br["form"], br["sticky"] = f, False

    def relax(self, bins, drop, ret):
        """Branch forms to a fixpoint. Returns (addr, overflow, ok); ok is False if a DJNZ would break."""
        for _ in range(200):
            addr, over = self.layout(bins, drop)
            changed = False
            for i, row in enumerate(self.items):
                for k, (_, br) in enumerate(row):
                    if br is None or (drop.get(i) and k == len(row) - 1):
                        continue
                    tb, tk = ret.get((i, k), br["tgt"])
                    d = self.rec_addr(tb, tk, addr, drop) - (self.rec_addr(i, k, addr, drop) + 2)
                    reach = -128 <= d <= 127
                    if br["frozen"]:
                        if br["op"] in ("JR", "DJNZ") and not reach:
                            return addr, over, False     # a frozen JR / DJNZ cannot change: the move is refused
                        continue
                    if br["form"] == "short" and not reach:
                        if br["op"] == "DJNZ":
                            return addr, over, False
                        br["form"], br["sticky"], changed = "long", True, True
                    elif br["form"] == "long" and reach and not br["sticky"] and br["op"] == "JP" \
                            and br["cc"] in SHORTABLE_CC:
                        br["form"], changed = "short", True
            if not changed:
                return addr, over, True
        sys.exit("REFUSING: branch forms did not converge in 200 rounds")

    def verify(self, bins, drop, ret, addr):
        errs = []
        seen = [i for _, _, seq in bins for i in seq]
        if sorted(seen) != list(range(len(self.blocks))):
            errs.append("a block is missing or placed twice")
        errs += [f"pinned block {i} moved" for i in self.pinned if addr[i] != self.blocks[i]["start"]]
        for i, b in enumerate(self.blocks):              # fmt_off's loop compares a pointer's low byte: one page
            if set(x.lower() for x in b["labels"]) & SENSITIVE and (addr[i] >> 8) != ((addr[i] + b["size"] - 1) >> 8):
                errs.append(f"page-sensitive block {i} straddles a page")
        stay = [i for _, _, seq in bins for i in seq if i in self.fixed]
        if stay != sorted(stay, key=lambda i: self.blocks[i]["start"]):
            errs.append("an unmovable block changed its place in the source order")
        for s in self.spans:
            if [addr[j] - addr[s[0]] for j in s] != [self.blocks[j]["start"] - self.blocks[s[0]]["start"] for j in s]:
                errs.append(f"span {s} not kept together")
        for lo, hi, seq in bins:
            cur = lo
            for n, i in enumerate(seq):
                if addr[i] != cur:
                    errs.append(f"block {i} not contiguous")
                cur += self.size(i, drop)
                if drop.get(i):                          # flipped: the condition's old target follows
                    k2 = len(self.items[i]) - 2
                    t = self.items[i][k2][1]["tgt"] if (i, k2) in ret else self.items[i][-1][1]["tgt"]
                    if n + 1 >= len(seq) or seq[n + 1] != t[0] or t[1] != 0:
                        errs.append(f"dropped jump in block {i} does not fall into its target")
            if cur > hi:
                errs.append(f"bin at ${lo:04X} overflows by {cur - hi} B")
        for i, row in enumerate(self.items):
            for k, (_, br) in enumerate(row):
                if not br or (drop.get(i) and k == len(row) - 1):
                    continue
                tb, tk = ret.get((i, k), br["tgt"])
                d = self.rec_addr(tb, tk, addr, drop) - (self.rec_addr(i, k, addr, drop) + 2)
                short = br["form"] == "short" if not br["frozen"] else br["op"] in ("JR", "DJNZ")
                if short and not -128 <= d <= 127:
                    errs.append(f"short branch in block {i} out of reach ({d})")
        return errs


# ---------------------------------------------------------------- the search

def search(m, smap, files):
    blocks, items, fixed = m.blocks, m.items, m.fixed
    in_span = {i for s in m.spans for i in s}

    def total(bins, drop, ret):
        m.reset()
        addr, over, ok = m.relax(bins, drop, ret)
        return sum(m.size(i, drop) for _, _, seq in bins for i in seq), over if ok else 1 << 20

    cand = []
    for a, row in enumerate(items):
        if a in in_span or a not in smap or not row:
            continue
        sz, br = row[-1]
        if not br or br["cc"] or br["op"] == "DJNZ" or br["tgt"][1] != 0 or br["frozen"]:
            continue
        cand.append((sz, a, br["tgt"][0], None))
        prev = row[-2][1] if len(row) >= 2 else None
        if prev and prev["cc"] and prev["op"] != "DJNZ" and prev["tgt"][1] == 0 and not prev["frozen"] \
                and blocks[a]["recs"][-1][0] not in m.c["labels"]:
            cand.append((sz, a, prev["tgt"][0], br["tgt"][0]))
    cand.sort(key=lambda e: (-e[0], e[1]))
    if ORDER:
        ORDER.shuffle(cand)
    st = dict(bins=[(lo, hi, list(seq)) for lo, hi, seq in m.today], drop={}, ret={}, glued=set(), moved=set())
    st["best"], _ = total(st["bins"], st["drop"], st["ret"])
    # source files stay near 1,000 lines, which is no hard limit: a move that only saves bytes may not take a file past
    # it (PLACER_LINES), nor grow one already over; a routine that goes to its own fixed address may
    st["file"] = {i: smap[i][0] for i in smap}
    st["lines"] = {f: len(ls) for f, ls in files.items()}
    limit = {f: max(LINES, n) for f, n in st["lines"].items()}
    span_lines = {i: smap[i][2] - smap[i][1] + 1 for i in smap}
    why = collections.Counter()

    def run_of(seq, i):
        k = seq.index(i)
        lo = hi = k
        while lo > 0 and (seq[lo - 1], seq[lo]) in st["glued"]:
            lo -= 1
        while hi + 1 < len(seq) and (seq[hi], seq[hi + 1]) in st["glued"]:
            hi += 1
        return lo, hi

    def room(trial, n, drop):
        lo, hi, seq = trial[n]
        return hi - lo - sum(m.size(i, drop) for i in seq)

    def seat(seq):
        """Where a block can join a bin: right behind its last block with source lines that nothing ties to the next one."""
        for k in range(len(seq) - 1, -1, -1):
            nxt = seq[k + 1] if k + 1 < len(seq) else None
            if seq[k] in smap and (seq[k], nxt) not in st["glued"] and not (seq[k] in in_span and nxt in in_span):
                return k
        return None

    def pass_on(trial, na, nb, keep, drop, fl, lines, own):
        """Choices of blocks of bin na that must go for the rest to fit, each with a bin that has room for it (the bin the
        move emptied first) and whose file may grow; the tightest first, ALTERNATIVES at most. Up to three blocks, none joined to another."""
        def movable(i):
            return i in smap and i not in fixed and i not in in_span and i not in keep and not any(i in g for g in st["glued"])

        def homes(blocks_):
            left, got, ls = {n: room(trial, n, drop) for n in range(len(trial)) if n != na}, [], dict(lines)
            into = {n: fl[trial[n][2][k]] for n in left for k in [seat(trial[n][2])] if k is not None}
            for i in sorted(blocks_, key=lambda i: -m.size(i, drop)):
                fits = [n for n, x in left.items() if n in into and x >= m.size(i, drop)
                        and (own or into[n] == fl[i] or ls[into[n]] + span_lines[i] <= limit[into[n]])]
                if not fits:
                    return None
                n = nb if nb in fits else min(fits, key=lambda n: (left[n], n))
                left[n] -= m.size(i, drop)
                ls[fl[i]] -= span_lines[i]
                ls[into[n]] += span_lines[i]
                got.append((i, n))
            return got

        need = -room(trial, na, drop)
        size = {i: m.size(i, drop) for i in trial[na][2] if movable(i)}
        given = tried = 0
        for k in (1, 2, 3):
            pool = sorted(size, key=size.get)[:None if k < 3 else 40]
            picks = sorted((t, q) for q in itertools.combinations(pool, k) for t in [sum(size[i] for i in q)] if need <= t <= need + SLACK)
            for _, pick in picks[:200]:
                tried += 1
                got = homes(pick)
                if got:
                    yield got
                    given += 1
                    if given >= ALTERNATIVES:
                        return

    def try_move(sz, a, b, inv):
        bins = st["bins"]
        if a in st["drop"]:
            return "jumper already joined"
        if b in fixed or b in in_span or b == a or any(g[1] == b for g in st["glued"]):
            return "target fixed, in a span, or already joined"
        na = next(n for n, (_, _, q) in enumerate(bins) if a in q)
        nb = next(n for n, (_, _, q) in enumerate(bins) if b in q)
        lo, hi = run_of(bins[nb][2], b)
        if bins[nb][2][lo] != b:
            return "target is inside a joined run"
        if na == nb and a in bins[nb][2][lo:hi + 1]:
            return "target run holds the jumper"
        trial = [(l, h, list(q)) for l, h, q in bins]
        run = trial[nb][2][lo:hi + 1]
        del trial[nb][2][lo:hi + 1]
        qa = trial[na][2]
        k = qa.index(a) + 1
        qa[k:k] = run
        moved = set(run)
        fl, lines = dict(st["file"]), dict(st["lines"])

        def carry(blocks_, dest):
            for i in blocks_:
                lines[fl[i]] -= span_lines[i]
                lines[dest] += span_lines[i]
                fl[i] = dest
        carry(run, fl[a])
        own = len(items[a]) == 1 and blocks[a]["start"] in m.c["pins"]     # a routine goes to its own fixed address
        d2, r2 = dict(st["drop"]), dict(st["ret"])
        d2[a] = True
        if inv is not None:
            r2[(a, len(items[a]) - 2)] = (inv, 0)
        start, answer = (trial, fl, lines, moved), "does not fit, even passing blocks on"
        for out in pass_on(trial, na, nb, run + [a], d2, fl, lines, own) if room(trial, na, d2) < 0 else [()]:
            trial = [(l, h, list(q)) for l, h, q in start[0]]
            fl, lines, moved = dict(start[1]), dict(start[2]), set(start[3])
            for i, n in out:                             # the jumper's bin passes blocks on
                trial[na][2].remove(i)
                k = seat(trial[n][2])
                carry([i], fl[trial[n][2][k]])
                trial[n][2].insert(k + 1, i)
                moved.add(i)
            if room(trial, nb, d2) < 0:
                continue
            if not own and any(lines[f] > limit[f] and lines[f] > st["lines"][f] for f in lines):
                answer = "would grow a file past its limit"
                continue
            used, over = total(trial, d2, r2)
            if over:
                answer = "overflows (or breaks a DJNZ) after branch forms"
                continue
            if used >= st["best"]:
                answer = "no net gain"
                continue
            st.update(best=used, bins=trial, drop=d2, ret=r2, file=fl, lines=lines)
            st["glued"].add((a, b))
            st["moved"] |= moved
            return "JOINED"
        return answer

    passes, progress, last = 0, True, collections.Counter()
    while progress and passes < 10:
        passes += 1
        got = [(e, try_move(*e)) for e in cand]
        if os.environ.get("PLACER_V"):
            for (_, i, b, _), r in got:
                if len(items[i]) == 1:
                    print(f"  ${blocks[i]['start']:04X} -> {blocks[b]['labels'][:1]}: {r}")
        last = collections.Counter(r for _, r in got)
        why["JOINED"] += last["JOINED"]
        progress = last["JOINED"] > 0
    for k, v in last.items():
        if k != "JOINED":
            why[k] = v
    m.reset()
    addr, over, ok = m.relax(st["bins"], st["drop"], st["ret"])
    errs = m.verify(st["bins"], st["drop"], st["ret"], addr)
    if errs or over or not ok:
        sys.exit(f"REFUSING: the verifier rejects the result: {errs[:5]} overflow {over}")
    return st, addr, why, passes


def gather(m, smap, st, rng, seconds, pieces, need):
    """Make room for new code: NEED {a bin's end: bytes} and one bin for each of PIECES (bytes), chosen by RNG. Blocks change
    places between a bin that is short and one that is not, as long as nothing overflows. Then every block that can go back to
    its old place does, as the source reads best in the order it has. Changes st; returns ({bin: bytes it is short}, the needs)."""
    in_span = {i for s in m.spans for i in s}
    glued = {i for g in st["glued"] for i in g}
    can = {i for i in smap if i not in m.fixed and i not in in_span and i not in glued}
    after = dict(st["glued"])

    def rooms(bins):
        return [hi - lo - sum(m.size(i, st["drop"]) for i in seq) for lo, hi, seq in bins]

    def seats(seq):
        return [k for k, i in enumerate(seq) if i in smap and i not in after
                and not (i in in_span and k + 1 < len(seq) and seq[k + 1] in in_span)]

    def fits(bins):
        m.reset()
        _, over, ok = m.relax(bins, st["drop"], st["ret"])
        return ok and not over
    home = {i: (n, k) for n, (_, _, q) in enumerate(m.today) for k, i in enumerate(q)}
    fits(st["bins"])
    free = rooms(st["bins"])
    keep = collections.Counter({n: need.get(hi, 0) for n, (lo, hi, _) in enumerate(st["bins"])})
    big = [n for n in range(len(free)) if sum(i in can for i in st["bins"][n][2]) >= 8]
    for size in pieces:
        keep[max(big, key=lambda n: free[n] - keep[n] + rng.random() * 30)] += size

    def short(free):
        return {n: keep[n] - f for n, f in enumerate(free) if f < keep[n]}
    end = time.monotonic() + seconds
    stuck = 0
    while time.monotonic() < end and short(free):
        stuck += 1
        t = rng.choice(list(short(free)))
        n = rng.randrange(len(free))
        if n == t or n in short(free) or not seats(st["bins"][n][2]):
            continue
        size = {i: m.size(i, st["drop"]) for q in (t, n) for i in st["bins"][q][2] if i in can}
        mine, its = ([i for i in st["bins"][q][2] if i in can] for q in (t, n))
        picks = []
        for _ in range(300):
            x = rng.sample(mine, min(len(mine), rng.choice((1, 1, 1, 2))))
            y = rng.sample(its, min(len(its), rng.choice((0, 1, 1, 1, 2))))
            gain = sum(size[i] for i in x) - sum(size[i] for i in y)
            if (0 if stuck > 80 else 1) <= gain <= free[n] - keep[n]:
                cost = sum((home[i][0] != q) + (smap[i][0] != smap[st["bins"][q][2][seats(st["bins"][q][2])[-1]]][0]) for z, q in ((x, n), (y, t)) for i in z)
                picks.append((gain * 3 - 2 * cost + rng.random(), x, y))
        if not picks:
            continue
        _, x, y = max(picks)
        bins = [(lo, hi, [i for i in q if i not in x and i not in y] if k in (t, n) else q) for k, (lo, hi, q) in enumerate(st["bins"])]
        if not all(seats(bins[q][2]) for q in (t, n)):
            continue
        for new, q in ((x, n), (y, t)):
            for i in new:
                bins[q][2].insert(rng.choice(seats(bins[q][2])) + 1, i)
        if not fits(bins):
            continue
        now = rooms(bins)
        was, is_ = (sum(short(f).values()) for f in (free, now))
        if is_ <= was:
            if is_ < was:
                stuck = 0
            st["bins"], free = bins, now
            st["moved"] |= set(x) | set(y)
    end = time.monotonic() + 4 * seconds

    def back(bins, i):
        """bins with block i behind its old predecessor, or the nearest one before it that is in the old bin."""
        n, k = home[i]
        bins = [(lo, hi, [j for j in q if j != i]) for lo, hi, q in bins]
        q = bins[n][2]
        for j in reversed(m.today[n][2][:k]):
            if j in q and q.index(j) in seats(q):
                q.insert(q.index(j) + 1, i)
                return bins
        return None
    again = True
    while again and time.monotonic() < end:
        again = False
        at = {i: n for n, (_, _, q) in enumerate(st["bins"]) for i in q}
        away = [i for i in can if at[i] != home[i][0]]
        tries = [(i,) for i in away] + [(i, j) for i in away for j in away if i < j and home[i][0] == at[j] and home[j][0] == at[i]]
        tries += [(i, j) for i in away for j in away if i != j and home[i][0] == at[j] and (min(i, j), max(i, j)) not in tries]
        rng.shuffle(tries)
        for pick in tries:
            if time.monotonic() > end:
                break
            if any(at[i] == home[i][0] for i in pick):
                continue
            bins = st["bins"]
            for i in pick:
                bins = bins and back(bins, i)
            if bins and fits(bins) and not short(rooms(bins)):
                st["bins"], again = bins, True
                at.update({i: home[i][0] for i in pick})
    fits(st["bins"])
    free = rooms(st["bins"])
    # a block that is behind the same block as before has not moved
    was = {i: q[k - 1] if k else None for _, _, q in m.today for k, i in enumerate(q)}
    is_ = {i: q[k - 1] if k else None for _, _, q in st["bins"] for k, i in enumerate(q)}
    st["moved"] = {i for i in can | glued if i in smap and was[i] != is_[i] and is_[i] in smap}
    return short(free), {st["bins"][n][1]: k for n, k in keep.items() if k}


def room_for(m, smap, files, seed, need):
    """search(), the best of three with other choices, then gather() for NEED."""
    global ALTERNATIVES, SLACK, ORDER
    rng, best = random.Random(seed), None
    for k in range(3):
        ALTERNATIVES, SLACK, ORDER = rng.choice([6, 20, 40]), rng.choice([6, 12, 24, 60]), random.Random(seed * 1000 + k)
        found = search(m, smap, files)
        if best is None or found[0]["best"] < best[0]["best"]:
            best = found
    st = best[0]
    lack, _ = gather(m, smap, st, random.Random(seed), 11, [], need)
    m.reset()
    addr, over, ok = m.relax(st["bins"], st["drop"], st["ret"])
    errs = m.verify(st["bins"], st["drop"], st["ret"], addr)
    if lack or over or not ok or errs:
        sys.exit(f"no room with this seed: short of {sum(lack.values())} B {errs[:3]}")
    return st, addr, best[2], best[3]


# ---------------------------------------------------------------- writing the source

def apply(m, smap, files, st, addr):
    blocks, items = m.blocks, m.items
    drop, ret = st["drop"], st["ret"]
    edits, log = {}, []                             # (file, line) -> replacement lines (list); the review log
    label_of = {}
    for a, ns in m.c["labels"].items():
        label_of.setdefault(a, ns[0])
    for i, row in enumerate(items):
        if i not in smap:
            continue
        f, _, _, at = smap[i]
        for k, (_, br) in enumerate(row):
            if not br or br["frozen"]:
                continue
            n = at[k]
            ln = files[f][n]
            lab, code, com = split(ln)
            pre = ln[:len(ln) - len(code) - len(com)] if lab else ""
            if drop.get(i) and k == len(row) - 1:
                # a dropped jump keeps its label and its comment, labelled or not (tools/entry_table.py reads
                # which BDOS function an entry is from it; others state the registers at the fall-through);
                # only the instruction goes
                kept = (ln[:len(ln) - len(code) - len(com)] + " " * len(code) + com).rstrip()
                edits[(f, n)] = [kept] if kept.strip() else []
                log.append(f"fall-through  {f}:{n + 1}  {code.strip()}  (removed)")
                continue
            new = code
            if (i, k) in ret:                       # flipped: jump where the dropped jump went
                dropped = files[f][at[-1]]
                target = split(dropped)[1].strip().split(None, 1)[1].strip()
                new = re.sub(r"\b(jp|jr)(\s+)(nz|z|nc|c|po|pe|p|m)\s*,\s*[^;]*",
                              lambda mm: f"{mm.group(1)}{mm.group(2)}{FLIP[mm.group(3).upper()].lower()}, {target}",
                              new, count=1, flags=re.I).rstrip() + " "
            want = "jr" if br["form"] == "short" else "jp"
            if br["op"] in ("JP", "JR") and m.orig[(i, k)] != br["form"]:
                new = re.sub(r"\b(jp|jr)\b", want, new, count=1, flags=re.I)
            if new != code:
                edits[(f, n)] = [pre + new + com] if lab else [new + com]
                log.append(f"{'flipped' if (i, k) in ret else 'form':12}  {f}:{n + 1}  {code.strip()}  ->  {new.strip()}")
    # order: blocks the search moved go right after their new predecessor
    pred = {}
    for _, _, seq in st["bins"]:
        for k, i in enumerate(seq):
            pred[i] = seq[k - 1] if k else None
    moved = st["moved"]
    for i in moved:
        if i not in smap or pred[i] is None or pred[i] not in smap:
            sys.exit(f"REFUSING: moved block {i} or its new predecessor has no source lines")
    posword = re.compile(r"\b(below|above|next|previous|follows?|falls? (in|into|through)|preceding)\b", re.I)
    for i in sorted(moved, key=lambda i: blocks[i]["start"]):
        f, lo, hi, _ = smap[i]
        for n in range(lo, hi + 1):
            if posword.search(split(files[f][n])[2]):
                log.append(f"CHECK comment  {f}:{n + 1} (moves with {blocks[i]['labels'][0]})  {split(files[f][n])[2].strip()[:90]}")
    for i in sorted(moved, key=lambda i: blocks[i]["start"]):
        log.append(f"moved         {blocks[i]['labels'][0] if blocks[i]['labels'] else i} ({smap[i][0]})  now after  "
                   f"{blocks[pred[i]]['labels'][0] if blocks[pred[i]]['labels'] else pred[i]} ({smap[pred[i]][0]})")
    follow = collections.defaultdict(list)
    for _, _, seq in st["bins"]:
        for k, i in enumerate(seq):
            if i in moved:
                follow[pred[i]].append(i)
    inside = {(smap[i][0], n): i for i in moved for n in range(smap[i][1], smap[i][2] + 1)}
    ends = {(f, hi): i for i, (f, lo, hi, _) in smap.items()}

    def text(i):
        f, lo, hi, _ = smap[i]
        out = []
        for n in range(lo, hi + 1):
            out += edits.get((f, n), [files[f][n]])
        for j in follow.get(i, []):
            out += text(j)
        return out
    newfiles = {}
    for f, lines in files.items():
        if not f.startswith("disk/"):
            continue
        out = []
        for n, ln in enumerate(lines):
            if (f, n) in inside:
                continue
            out += edits.get((f, n), [ln])
            i = ends.get((f, n))
            if i is not None and i not in moved:
                for j in follow.get(i, []):
                    out += text(j)
        if out != lines:
            newfiles[f] = out
    return newfiles, log


def expectations(m, st, addr):
    exp = {}
    for i, b in enumerate(m.blocks):
        for k, r in enumerate(b["recs"]):
            for lab in m.c["labels"].get(r[0], []):
                exp[lab.lower()] = m.rec_addr(i, k, addr, st["drop"])
    return exp


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--plan", action="store_true")
    g.add_argument("--apply", action="store_true")
    g.add_argument("--check", action="store_true")
    ap.add_argument("--need", default="", help="room for new code: END:BYTES,... (END = the hex address a bin ends at)")
    ap.add_argument("--seed", type=int, default=1, help="with --need: the order of the random choices; try several")
    a = ap.parse_args()
    if a.check:
        exp = json.load(open(EXPECT))
        sym = {}
        for ln in open(os.path.join(REPO, SYM)):
            mm = re.match(r"^(\S+)\s+EQU\s+0?([0-9A-F]+)H", ln)
            if mm:
                sym[mm.group(1).lower()] = int(mm.group(2), 16)
        bad = [(k, v, sym.get(k)) for k, v in exp.items() if sym.get(k) != v]
        print(f"placer --check: {len(exp) - len(bad)}/{len(exp)} labels where the plan put them")
        for k, v, s in bad[:20]:
            print(f"  {k}: planned ${v:04X}, built {'$%04X' % s if s is not None else 'missing'}")
        return 1 if bad else 0
    c = cut()
    smap, files, why_map = source_map(c)
    fixed, spans, offset = constraints(c, smap, files)
    frozen = set(offset) | {i for s in spans for i in s} | {i for i in range(len(c["blocks"])) if i not in smap}
    m = Model(c, fixed, spans, frozen)
    addr, over = m.layout(m.today, {})
    if any(addr[i] != b["start"] for i, b in enumerate(m.blocks)) or over:
        sys.exit("REFUSING: the layout function does not reproduce today's image")
    print(f"disk ROM: {len(m.blocks)} blocks; source-mapped {len(smap)} "
          f"({', '.join(f'{v} {k}' for k, v in why_map.items())}); fixed {len(fixed)}; {len(spans)} spans; "
          f"{c['free']} B free today")
    if a.need:
        st, addr, why, passes = room_for(m, smap, files, a.seed, {int(x, 16): int(n) for x, n in (w.split(":") for w in a.need.split(","))})
    else:
        st, addr, why, passes = search(m, smap, files)
    used = sum(m.size(i, st["drop"]) for _, _, seq in st["bins"] for i in seq)
    t = collections.Counter()
    for (i, k), f in m.orig.items():
        br = m.items[i][k][1]
        if st["drop"].get(i) and k == len(m.items[i]) - 1:
            t["fall-through"] += 1
        elif f != br["form"]:
            t[f"{br['op']} -> {'JR' if br['form'] == 'short' else 'JP'}"] += 1
    saved = sum(b["size"] for b in m.blocks) - used
    print(f"plan ({passes} passes): {len(st['glued'])} joins ({sum(1 for v in st['ret'])} by a flipped condition), "
          f"{len(st['moved'])} blocks move; " + ", ".join(f"{k} {v}" for k, v in sorted(t.items()))
          + f"; net {saved:+d} B: {c['free'] + saved} B free; verifier OK")
    print("  last pass: " + "; ".join(f"{k} {v}" for k, v in why.items() if k != "JOINED"))
    if not a.apply:
        return 0
    newfiles, log = apply(m, smap, files, st, addr)
    print("\n".join(sorted(log)))
    for f, lines in newfiles.items():
        open(os.path.join(REPO, f), "w").write("\n".join(lines))
    os.makedirs(os.path.dirname(EXPECT), exist_ok=True)
    json.dump(expectations(m, st, addr), open(EXPECT, "w"), indent=0, sort_keys=True)
    print(f"wrote {len(newfiles)} file(s): {', '.join(sorted(newfiles))}; expectations in "
          f"{os.path.relpath(EXPECT, REPO)} -- now `make -s all` and `python3 tools/placer.py --check`")
    return 0


if __name__ == "__main__":
    sys.exit(main())
