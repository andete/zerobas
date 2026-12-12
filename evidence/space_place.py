#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""space_place -- D-SPACETOOL's first placer milestone: step 2's packing with branch forms and adjacency in the loop.
A READ-ONLY measurement of the disk ROM; no source changes.

Input: step 2's cut (space_pack.cut(): pins, pads, blocks, refused unless it reconciles to the image).
Model:
  * FIXED blocks stay where they are: the block at each pin and $4000, and fmt_off's (it must not straddle a page).
    A BIN runs from a fixed block to the next one; the FDC window $7F80..$7FBF is never in a bin.
  * SPANS: two labels subtracted anywhere in the build's sources (`ld bc, x_end - x_tmpl`, a RAM template, a table
    size) keep every block between them together, in order, with their branch forms frozen (a template's `jp` into
    the ROM must stay absolute once copied to RAM).
  * ADJACENCY (Joost 2026-12-07): a block ending in an unconditional `jp X` / `jr X` loses it when X's block is
    placed right after (3 B / 2 B). A conditional right before that unconditional lets either target follow, by
    flipping the condition. Chains are joined greedily, biggest saving first; nothing may join a fixed block's front.
  * PLACEMENT: movable chains, largest first, go to the bin with room that holds the most of their branch partners
    (JR / DJNZ count double: breaking one costs bytes), ties to the tightest fit.
  * BRANCH FORMS (Joost 2026-12-07): JP and JP Z / NZ / C / NC become JR when the target is in reach (-1 B); a JR out
    of reach becomes JP (+1 B), a DJNZ becomes DEC B + JP NZ (+2 B); repeat until nothing changes (a branch made long
    stays long, so it converges).
Instrument check: the layout function given today's order and forms must reproduce every record address and every
branch target of the trace, or the run refuses.
Variants: (0) today's layout, branch forms only; (1) placement, no adjacency; (2) adjacency + placement.
Not modelled: putting a once-called body inside its caller (a code transform, step 3), `ret cc` rules (step 3).
Usage: python3 -u scratchpad/space_place.py"""
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import space_pack as sp   # noqa: E402

BR = re.compile(r"^(JP|JR|DJNZ) (?:(NZ|Z|NC|C|PO|PE|P|M), ?)?([0-9A-F]{4})$")
SUB = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*-\s*([A-Za-z_][A-Za-z0-9_]*)\b")
SHORTABLE_CC = (None, "NZ", "Z", "NC", "C")


def spans_of(label_addr, blocks):
    """Groups of block indices that must stay together, from `a - b` label differences in the disk build's sources."""
    files = set()
    for root in ("disk", "basic"):
        for f in os.listdir(os.path.join(sp.REPO, root)):
            if f.endswith((".asm", ".inc")):
                files.add(os.path.join(sp.REPO, root, f))
    starts = sorted((b["start"], i) for i, b in enumerate(blocks))
    groups = []
    for f in sorted(files):
        for ln in open(f, errors="replace").read().splitlines():
            code = ln.split(";", 1)[0]
            for x, y in SUB.findall(code):
                ax, ay = label_addr.get(x.lower()), label_addr.get(y.lower())
                if ax is None or ay is None or ax == ay:
                    continue
                lo, hi = min(ax, ay), max(ax, ay)
                g = [i for s, i in starts if s < hi and s + blocks[i]["size"] > lo]
                if len(g) > 1:
                    groups.append(g)
    # merge overlapping groups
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
    out = collections.defaultdict(list)
    for g in groups:
        for i in g:
            out[find(i)].append(i)
    return [sorted(set(v)) for v in out.values()]


def size_of(row, drop):
    n = 0
    for k, (sz, br) in enumerate(row):
        if drop and k == len(row) - 1:
            continue
        if br is None or br["frozen"]:
            n += sz
        elif br["op"] == "DJNZ":
            n += 2 if br["form"] == "short" else 4
        else:
            n += 2 if br["form"] == "short" else 3
    return n


def layout(bins, items, drop):
    """bins: list of (lo, hi, [block...]); returns (block address, overflow bytes per bin)."""
    addr, over = {}, []
    for lo, hi, seq in bins:
        cur = lo
        for i in seq:
            addr[i] = cur
            cur += size_of(items[i], drop.get(i))
        over.append(max(0, cur - hi))
    return addr, over


def rec_addr(i, k, addr, items, drop):
    return addr[i] + size_of(items[i][:k], False)


def relax(bins, items, drop, retarget):
    """Branch forms to a fixpoint; returns (addr, overflow)."""
    for _ in range(200):
        addr, over = layout(bins, items, drop)
        changed = False
        for i, row in enumerate(items):
            for k, (sz, br) in enumerate(row):
                if br is None or br["frozen"] or (drop.get(i) and k == len(row) - 1):
                    continue
                tb, tk = retarget.get((i, k), br["tgt"])
                d = rec_addr(tb, tk, addr, items, drop) - (rec_addr(i, k, addr, items, drop) + 2)
                reach = -128 <= d <= 127
                if br["form"] == "short" and not reach:
                    br["form"], br["sticky"], changed = "long", True, True
                elif (br["form"] == "long" and reach and not br["sticky"]
                      and (br["op"] == "DJNZ" or br["cc"] in SHORTABLE_CC)):
                    br["form"], changed = "short", True
        if not changed:
            return addr, over
    sys.exit("REFUSING: branch forms did not converge in 200 rounds")


def tally(items, drop, orig_forms):
    t = collections.Counter()
    for i, row in enumerate(items):
        for k, (sz, br) in enumerate(row):
            if drop.get(i) and k == len(row) - 1:
                t["dropped"] += 1
                t["dropped B"] += sz
                continue
            if br is None:
                continue
            was = orig_forms[(i, k)]
            if was == br["form"]:
                continue
            if br["op"] == "JP":
                t["JP -> JR"] += 1
            elif br["op"] == "JR":
                t["JR -> JP"] += 1
            else:
                t["DJNZ -> DEC B / JP NZ"] += 1
    return t


def main():
    c = sp.cut()
    blocks = c["blocks"]
    where = {}
    for i, b in enumerate(blocks):
        for k, r in enumerate(b["recs"]):
            where[r[0]] = (i, k)
    items = []
    for i, b in enumerate(blocks):
        row = []
        for a, n, what in b["recs"]:
            m = BR.match(what)
            br = None
            if m and int(m.group(3), 16) in where:
                t = int(m.group(3), 16)
                br = dict(op=m.group(1), cc=m.group(2), tgt=where[t], orig=t,
                          form="short" if m.group(1) in ("JR", "DJNZ") else "long", sticky=False, frozen=False)
            row.append([n, br])
        items.append(row)
    label_addr = {n.lower(): a for a, ns in c["labels"].items() for n in ns}

    fixed = {i for i, b in enumerate(blocks) if b["start"] in c["anchors"] or set(b["labels"]) & sp.SENSITIVE}
    spans = spans_of(label_addr, blocks)
    in_span = {i: s for s in spans for i in s}
    for s in spans:
        for i in s:
            for sz, br in items[i]:
                if br:
                    br["frozen"] = True
        if any(i in fixed for i in s):
            fixed |= set(s)
    # `label + n` in an operand points INTO a block: a size change inside it would move that byte -- freeze the block
    addr_block = {b["start"] + off: i for i, b in enumerate(blocks) for off in range(b["size"])}
    plus = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\+\s*[0-9$(]")
    offset_frozen = set()
    for root in ("disk", "basic"):
        for f in os.listdir(os.path.join(sp.REPO, root)):
            if f.endswith((".asm", ".inc")):
                for ln in open(os.path.join(sp.REPO, root, f), errors="replace").read().splitlines():
                    for x in plus.findall(ln.split(";", 1)[0]):
                        a_ = label_addr.get(x.lower())
                        if a_ is not None and a_ in addr_block:
                            offset_frozen.add(addr_block[a_])
    for i in offset_frozen:
        for sz, br in items[i]:
            if br:
                br["frozen"] = True
    orig_forms = {(i, k): br["form"] for i, row in enumerate(items) for k, (sz, br) in enumerate(row) if br}

    # bins: from each fixed block to the next; the FDC window cut out
    fx = sorted(fixed, key=lambda i: blocks[i]["start"])
    bins_tmpl = []
    for n, i in enumerate(fx):
        lo = blocks[i]["start"]
        hi = blocks[fx[n + 1]]["start"] if n + 1 < len(fx) else sp.TOP
        if lo < sp.DEAD[0] < hi:
            bins_tmpl.append([lo, sp.DEAD[0], i])
            if sp.DEAD[1] < hi:
                bins_tmpl.append([sp.DEAD[1], hi, None])
        else:
            bins_tmpl.append([lo, hi, i])
    bin_of_fixed = {b[2]: n for n, b in enumerate(bins_tmpl) if b[2] is not None}

    # INSTRUMENT CHECK: today's order and forms reproduce every address and branch target
    today = [(lo, hi, []) for lo, hi, _ in bins_tmpl]
    for i, b in sorted(enumerate(blocks), key=lambda x: x[1]["start"]):
        n = max(k for k, (lo, hi, _) in enumerate(bins_tmpl) if lo <= b["start"])
        today[n][2].append(i)
    addr, over = layout(today, items, {})
    bad = [i for i, b in enumerate(blocks) if addr[i] != b["start"]]
    badbr = [(i, k) for i, row in enumerate(items) for k, (sz, br) in enumerate(row)
             if br and rec_addr(*br["tgt"], addr, items, {}) != br["orig"]]
    if bad or badbr or any(over):
        sys.exit(f"REFUSING: the layout function does not reproduce today's image ({len(bad)} blocks, "
                 f"{len(badbr)} branch targets, overflow {sum(over)} B)")
    nbr = collections.Counter((br["op"], "cc" if br["cc"] else "") for row in items for sz, br in row if br)
    print(f"model: {len(blocks)} blocks, {len(fixed)} fixed, {len(spans)} spans ({sum(map(len, spans))} blocks, branches "
          f"frozen); {len(bins_tmpl)} bins; branches inside the ROM: "
          + ", ".join(f"{op}{' cc' if cc else ''} {v}" for (op, cc), v in sorted(nbr.items())))
    print(f"`label + n` operands point into {len(offset_frozen)} blocks; their branch forms are frozen")
    print(f"instrument check: today's order and forms reproduce all {len(blocks)} block addresses and every branch "
          f"target; {c['padfree']} B free today")

    def reset():
        for row in items:
            for sz, br in row:
                if br:
                    br["sticky"] = False
        for (i, k), f in orig_forms.items():
            items[i][k][1]["form"] = f

    def verify(bins, drop, retarget, addr):
        """Independent of the search: every block once; fixed blocks and spans where they must be; every branch
        reaches its target in the form chosen; a dropped jump's target starts right where the jumper now ends."""
        errs = []
        seen = [i for _, _, seq in bins for i in seq]
        if sorted(seen) != list(range(len(blocks))):
            errs.append("a block is missing or placed twice")
        for i in fixed:
            if addr[i] != blocks[i]["start"]:
                errs.append(f"fixed block {i} moved")
        for sp_ in spans:
            if not any(i in fixed for i in sp_):
                exp = [addr[sp_[0]] + blocks[j]["start"] - blocks[sp_[0]]["start"] for j in sp_]
                if [addr[j] for j in sp_] != exp:
                    errs.append(f"span {sp_} not kept together")
        for lo, hi, seq in bins:
            cur = lo
            for n_, i in enumerate(seq):
                if addr[i] != cur:
                    errs.append(f"block {i} not contiguous")
                cur += size_of(items[i], drop.get(i))
                if drop.get(i):
                    tgt = items[i][-1][1]["tgt"]
                    if n_ + 1 >= len(seq) or seq[n_ + 1] != tgt[0] or tgt[1] != 0:
                        errs.append(f"dropped jump in block {i} does not fall into its target")
            if cur > hi:
                errs.append(f"bin at ${lo:04X} overflows by {cur - hi} B")
        for i, row in enumerate(items):
            for k, (sz, br) in enumerate(row):
                if not br or (drop.get(i) and k == len(row) - 1):
                    continue
                tb, tk = retarget.get((i, k), br["tgt"])
                d = rec_addr(tb, tk, addr, items, drop) - (rec_addr(i, k, addr, items, drop) + 2)
                if (br["form"] == "short" or br["frozen"] and br["op"] in ("JR", "DJNZ")) and not -128 <= d <= 127:
                    errs.append(f"short branch in block {i} out of reach ({d})")
        return errs

    def report(name, bins, drop, retarget):
        addr, over = relax(bins, items, drop, retarget)
        errs = verify(bins, drop, retarget, addr)
        if errs:
            print(f"{name}: VERIFY FAILED: {len(errs)}: {errs[:5]}")
        t = tally(items, drop, orig_forms)
        used = sum(size_of(items[i], drop.get(i)) for _, _, seq in bins for i in seq)
        cap = sum(hi - lo for lo, hi, _ in bins)
        slack = [hi - lo - sum(size_of(items[i], drop.get(i)) for i in seq) for lo, hi, seq in bins]
        net = (sum(b["size"] for b in blocks) - used)
        print(f"{name}: {'FITS' if not any(over) else 'OVERFLOWS ' + str(sum(over)) + ' B'}; "
              f"fall-through drops {t['dropped']} ({t['dropped B']} B); JP -> JR {t['JP -> JR']}; "
              f"JR -> JP {t['JR -> JP']}; DJNZ -> DEC B / JP NZ {t['DJNZ -> DEC B / JP NZ']}; "
              f"net {net:+d} B saved; free {cap - used} B, largest hole {max(slack)} B")
        reset()

    # variant 0: today's layout
    report("0. today's layout, branch forms only", today, {}, {})

    # chains (variant 2 only)
    def chains_for(adjacency):
        chain = {i: [i] for i in range(len(blocks))}
        head = {i: i for i in range(len(blocks))}
        drop, retarget = {}, {}
        for s in spans:                              # a span is one chain, in order
            if any(i in fixed for i in s):
                continue
            h = s[0]
            for i in s[1:]:
                chain[h] += chain.pop(i)
                head[i] = h
        if adjacency:
            edges = []
            for a, row in enumerate(items):
                if a in in_span or not row:
                    continue
                sz, br = row[-1]
                if not br or br["cc"] or br["op"] == "DJNZ" or br["tgt"][1] != 0:
                    continue
                y = br["tgt"][0]
                edges.append((sz, a, y, None))
                prev = row[-2][1] if len(row) >= 2 else None
                if prev and prev["cc"] and prev["op"] != "DJNZ" and prev["tgt"][1] == 0 and not prev["frozen"] \
                        and blocks[a]["recs"][-1][0] not in c["labels"]:   # nothing jumps to the jp itself
                    edges.append((sz, a, row[-2][1]["tgt"][0], y))
            free_cap = {}
            for n, (lo, hi, f) in enumerate(bins_tmpl):
                free_cap[n] = hi - lo - (blocks[f]["size"] if f is not None else 0)
            maxcap = max(free_cap.values())
            for sz, a, b, inv in sorted(edges, key=lambda e: (-e[0], e[1])):
                ha, hb = head[a], head[b]
                if ha == hb or chain[ha][-1] != a or hb != b or b in fixed or b in in_span or a in drop:
                    continue
                size = sum(size_of(items[i], drop.get(i)) for i in chain[ha]) - sz + \
                    sum(size_of(items[i], drop.get(i)) for i in chain[hb])
                limit = (bins_tmpl[bin_of_fixed[ha]][1] - blocks[ha]["start"]) if ha in fixed else maxcap
                if size > limit:
                    continue
                drop[a] = True
                if inv is not None:                    # flip the condition: it now jumps where the dropped jp went
                    retarget[(a, len(items[a]) - 2)] = (inv, 0)
                for i in chain[hb]:
                    head[i] = ha
                chain[ha] += chain.pop(hb)
        return chain, head, drop, retarget

    def place(chain, drop):
        bins = [(lo, hi, list(chain[f]) if f is not None else []) for lo, hi, f in bins_tmpl]
        room = [hi - lo - sum(size_of(items[i], drop.get(i)) for i in seq) for lo, hi, seq in bins]
        bin_of = {}
        for n, (_, _, seq) in enumerate(bins):
            for i in seq:
                bin_of[i] = n
        w = collections.defaultdict(lambda: collections.Counter())
        for i, row in enumerate(items):
            for sz, br in row:
                if br and br["tgt"][0] != i:
                    j = br["tgt"][0]
                    wt = 2 if br["form"] == "short" else (1 if br["cc"] in SHORTABLE_CC else 0)
                    w[i][j] += wt
                    w[j][i] += wt
        movable = [h for h in chain if h not in fixed]
        sizes = {h: sum(size_of(items[i], drop.get(i)) for i in chain[h]) for h in movable}
        for h in sorted(movable, key=lambda h: (-sizes[h], h)):
            score = collections.Counter()
            for i in chain[h]:
                for j, v in w[i].items():
                    if j in bin_of:
                        score[bin_of[j]] += v
            fits = [n for n in range(len(bins)) if room[n] >= sizes[h]]
            if not fits:
                return None
            n = max(fits, key=lambda n: (score[n], -room[n]))
            bins[n][2].extend(chain[h])
            room[n] -= sizes[h]
            for i in chain[h]:
                bin_of[i] = n
        return bins

    # variant 3: today's layout, then one adjacency move at a time, kept only if the whole ROM gets smaller
    def total(bins, drop, retarget):
        reset()
        addr, over = relax(bins, items, drop, retarget)
        used = sum(size_of(items[i], drop.get(i)) for _, _, seq in bins for i in seq)
        return used, sum(over)

    cand = []
    for a_, row in enumerate(items):
        if a_ in in_span or not row:
            continue
        sz, br = row[-1]
        if not br or br["cc"] or br["op"] == "DJNZ" or br["tgt"][1] != 0 or br["frozen"]:
            continue
        cand.append((sz, a_, br["tgt"][0], None))
        prev = row[-2][1] if len(row) >= 2 else None
        if prev and prev["cc"] and prev["op"] != "DJNZ" and prev["tgt"][1] == 0 and not prev["frozen"] \
                and blocks[a_]["recs"][-1][0] not in c["labels"]:          # nothing jumps to the jp itself
            cand.append((sz, a_, prev["tgt"][0], br["tgt"][0]))
    cand.sort(key=lambda e: (-e[0], e[1]))

    bins3 = [(lo, hi, list(seq)) for lo, hi, seq in today]
    drop3, ret3, glued = {}, {}, set()           # glued: (a, b) -- b must stay right after a
    best, _ = total(bins3, drop3, ret3)
    why = collections.Counter()

    def run_of(seq, i):
        k = seq.index(i)
        lo = hi = k
        while lo > 0 and (seq[lo - 1], seq[lo]) in glued:
            lo -= 1
        while hi + 1 < len(seq) and (seq[hi], seq[hi + 1]) in glued:
            hi += 1
        return lo, hi

    def room(trial, n, drop):
        lo, hi, seq = trial[n]
        return hi - lo - sum(size_of(items[i], drop.get(i)) for i in seq)

    def evict(trial, na, nb, keep, drop):
        """Move trailing loose runs of bin na (none of `keep`, none fixed) into bin nb until na has room."""
        qa = trial[na][2]
        while room(trial, na, drop) < 0:
            lo, hi = run_of(qa, qa[-1])
            run = qa[lo:hi + 1]
            if any(i in fixed or i in keep for i in run):
                return False
            del qa[lo:hi + 1]
            trial[nb][2].extend(run)
        return room(trial, nb, drop) >= 0

    def try_move(sz, a_, b_, inv):
        nonlocal best, bins3, drop3, ret3
        if a_ in drop3:
            return "jumper already joined"
        if b_ in fixed or b_ in in_span or b_ == a_ or any(g[1] == b_ for g in glued):
            return "target fixed, in a span, or already joined"
        na = next(n for n, (_, _, seq) in enumerate(bins3) if a_ in seq)
        nb = next(n for n, (_, _, seq) in enumerate(bins3) if b_ in seq)
        sb = bins3[nb][2]
        lo, hi = run_of(sb, b_)
        if sb[lo] != b_:
            return "target is inside a joined run"
        if na == nb and a_ in sb[lo:hi + 1]:
            return "target run holds the jumper"
        trial = [(l, h, list(q)) for l, h, q in bins3]
        run = trial[nb][2][lo:hi + 1]
        del trial[nb][2][lo:hi + 1]
        qa = trial[na][2]
        k = qa.index(a_) + 1
        qa[k:k] = run
        d2, r2 = dict(drop3), dict(ret3)
        d2[a_] = True
        if inv is not None:
            r2[(a_, len(items[a_]) - 2)] = (inv, 0)
        if room(trial, na, d2) < 0 and not evict(trial, na, nb, set(run) | {a_}, d2):
            return "does not fit, even evicting"
        used, over = total(trial, d2, r2)
        if over:
            return "overflows after branch forms"
        if used >= best:
            return "no net gain (broken JR cost more)"
        best, bins3, drop3, ret3 = used, trial, d2, r2
        glued.add((a_, b_))
        return "JOINED"

    passes, progress = 0, True
    while progress and passes < 10:
        passes += 1
        progress = False
        last = collections.Counter()
        for e in cand:
            r = try_move(*e)
            last[r] += 1
            progress |= r == "JOINED"
        why["JOINED"] += last["JOINED"]
    for k, v in last.items():
        if k != "JOINED":
            why[k] = v
    print(f"3. {passes} passes; last pass: " + "; ".join(f"{k} {v}" for k, v in why.items() if k != "JOINED")
          + f"; joined in all {why['JOINED']}")
    reset()
    report("3. today's layout + adjacency moves that pay", bins3, drop3, ret3)

    for name, adj in (("1. placement, no adjacency", False), ("2. adjacency + placement", True)):
        chain, head, drop, retarget = chains_for(adj)
        bins = place(chain, drop)
        if bins is None:
            print(f"{name}: DOES NOT PACK")
            continue
        report(name, bins, drop, retarget)


if __name__ == "__main__":
    main()
