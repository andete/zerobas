#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""tier_table — the priority-tier table, compactly.

    make tiers                 summary + every keyword-tier item, one line each
    make tiers ARGS=--keywords per keyword: the worst OPEN tier that names it
    make tiers ARGS=--all      every open item incl. APPARATUS / BUDGET / OTHER
    python3 tools/tier_table.py --selftest

What it reads: the roadmap's "Open — standing residuals" section, one file per
item (todo/open/<id>.md, stubbed in TODO.md), read as the rebuilt single text
`todo_items.full_text()`. Every open item carries a tier line (`TIER n — …` or a
class); the legend at the top of that section is the rule, and this tool prints
it without defining it. The keyword denominator is `basic/kwtable.inc`, the
same table the tokeniser walks, so a keyword cannot be missing from this report
and present on the machine.

What the `--keywords` view is and is not: it maps each keyword to the open items
whose text names it in a backticked token (`LOF(1)`, `PUT#1,255`, `DEF FN`). A
keyword with no open item is reported as "no open gap", which is not
"verified": "is this keyword typed somewhere" is ~100 % and means nothing, and
the column that would mean something (is the keyword's behaviour differentially
scored) needs the `subject:` tag per gate row. Until then this view says where
the known gaps are, tier by tier, and says so in its footer rather than letting
a blank read as a pass.

Backticked tokens only, on purpose: `AND`, `OR`, `IF`, `ON`, `TO`, `KEY` are
English words in prose, and the prose is the bulk of every block.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODO = os.path.join(ROOT, "TODO.md")   # the skeleton; the items are todo/<state>/<id>.md
sys.path.insert(0, os.path.join(ROOT, "tools"))
import todo_items                       # noqa: E402

_LOCS = None


def where(line):
    """a line of todo_items.full_text() -> "todo/open/<id>.md:<n>" (or "TODO.md:<n>" for
    skeleton prose): the file a human opens."""
    global _LOCS
    if _LOCS is None:
        _LOCS, n = {}, 0
        for sl, l in enumerate(todo_items.skeleton().split("\n"), 1):
            m = todo_items.STUB.search(l)
            if m:
                rel = "todo/%s/%s.md" % (m.group(1), m.group(2))
                with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
                    k = fh.read().rstrip("\n").count("\n") + 1
                for j in range(1, k + 1):
                    _LOCS[n + j] = (rel, j)
                n += k
            else:
                n += 1
                _LOCS[n] = ("TODO.md", sl)
    return "%s:%d" % _LOCS.get(line, ("TODO.md", line))
KWTABLE = os.path.join(ROOT, "basic", "kwtable.inc")

# The ladder is a priority order as well as a quality one: RAM fidelity (tier 4)
# sits above on-par speed (tier 5), which records a ratio with no bar and so
# cannot close; under "lowest tier first" an unclosable tier would starve RAM.
# Exhaustive error handling is tier 6.
TIERS = ["TIER 1", "TIER 2", "TIER 3", "TIER 4", "TIER 5", "TIER 6"]
CLASSES = ["APPARATUS", "BUDGET", "STANDING", "OTHER"]
# The tier range is [1-6]. The names and this grammar are two places: a renumber
# that updates only the names leaves items parsing as untagged.
TAG = re.compile(r"^[ \t]*🎚️\s*(TIER [1-6](?: \(latent\))?|APPARATUS|BUDGET|STANDING|OTHER)\s*—\s*(.*)$")
# One denominator: the marker is whatever `make todo-marker-check` says it is; a
# loose regex here disagreed with the gate.
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location("check_todo_markers",
                                     os.path.join(ROOT, "tools", "check_todo_markers.py"))
_ctm = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(_ctm)
GATE_MARKER = _ctm.MARKER            # {emoji: compiled regex}, the gate's own
# The Markdown table names each item by its content-derived id (a digest of the
# headline, tools/todo_inventory.py, the id the citation gate trusts), not its
# line: a line number moves with every TODO.md edit and made the sheet stale.
_spec = _ilu.spec_from_file_location("todo_inventory",
                                     os.path.join(ROOT, "tools", "todo_inventory.py"))
_inv = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(_inv)


_IDS = {}   # full_text() line -> T-id, filled by items() for the text it last parsed
BOX = re.compile(r"^- \[ \] ")
HEAD_END = re.compile(r"^(#{2,3} )|^- \[")
# A tier line that does not parse is worse than a missing one: the item inherits
# the tag of whatever block it swallows next, and no count moves. LOOKALIKE makes
# that loud. It is narrow on purpose: the emoji is also a decorative prefix in
# prose, so it matches only a line that begins like a tag (the emoji, then a
# tier or class word) and fails to finish like one.
LOOKALIKE = re.compile(r"^[ \t]*🎚️\s*(TIER [1-6]|APPARATUS|BUDGET|STANDING"
                       r"|OTHER)\b")
KWENT = re.compile(r'^\s*db\s+\d+,"([A-Z][A-Z$#]*)"')
TICK = re.compile(r"`([^`\n]{1,40})`")
WORD = re.compile(r"[A-Z][A-Z]*\$?")   # a trailing $ is part of STR$/MID$; a # never is (`PUT#1` names PUT)


# The denominator must be the reference's keyword set, not zerobas's own.
# kwtable.inc is the table the tokeniser walks, so a keyword zerobas does not
# tokenise is absent from it by construction, and those are exactly the tier 1
# "missing keyword" rows this table exists to show. No machine-readable
# reference word list exists in the tree, so the missing set is listed here and
# the selftest fails the day one of them shows up in kwtable.
KNOWN_MISSING = []     # selftest S12; TODO.md, "EIGHT KEYWORDS THE REFERENCE TOKENISES"


def kwtable_keywords(path=KWTABLE):
    out = []
    for ln in open(path, encoding="utf-8", errors="replace"):
        m = KWENT.match(ln)
        if m:
            out.append(m.group(1))
    return out


def keywords(path=KWTABLE):
    """kwtable.inc's keywords plus the ones filed as missing, in table order."""
    tab = kwtable_keywords(path)
    return tab + [k for k in KNOWN_MISSING if k not in tab]


def items(text):
    """Open items: dicts with line, tier, tag_text, marker, head, body."""
    lines = text.split("\n")
    starts = [i for i, l in enumerate(lines) if BOX.match(l)]
    res = []
    for k, a in enumerate(starts):
        b = len(lines)
        for j in range(a + 1, len(lines)):
            if HEAD_END.match(lines[j]):
                b = j
                break
        blk = lines[a:b]
        tier, tag_text = "UNTAGGED", ""
        marker = "?"
        bad = []
        for n, l in enumerate(blk):
            m = TAG.match(l)
            if m:
                # The first tag wins: a tier line belongs to the item it follows, and a
                # distant line inside a swallowed block must not override the item's own.
                if tier == "UNTAGGED":
                    tier, tag_text = m.group(1), m.group(2)
            elif LOOKALIKE.match(l):
                bad.append((a + n + 1, l.strip()[:70]))
            for emoji, rx in GATE_MARKER.items():
                if rx.match(l):
                    marker = emoji
        head = lines[a][6:]
        j = a + 1
        while head.count("**") < 2 and j < b and j < a + 6:
            head += " " + lines[j].strip()
            j += 1
        head = re.sub(r"\s+", " ", head).strip()
        e = head.find("**", head.find("**") + 2)
        head = head[:e + 2] if e > 0 else head[:120]
        head = head.replace("**", "")
        res.append(dict(line=a + 1, tier=tier, tag=tag_text, marker=marker,
                        head=head, body="\n".join(blk), badtags=bad))
    # each item's content-derived id, from the SAME text (a selftest passes a fake TODO)
    ids = {b["start"]: b["id"] for b in _inv.blocks(text=text)}
    for it in res:
        it["id"] = ids.get(it["line"])
        _IDS[it["line"]] = it["id"]
    return res


def tag_faults(its):
    """Every way an open item can be in no tier list, as a list of complaints.

    Two cases, neither of which moves a count: a malformed tier line (the item
    inherits a tag from elsewhere in its block, see LOOKALIKE) and an untagged
    open item (it is in no tier list and bars no attainment). A missing tag
    flatters the sheet invisibly, so it is a refusal, not a note.
    """
    out = []
    for it in its:
        for ln, txt in it.get("badtags", ()):
            out.append("%s: 🎚️ line does not parse (wants `TIER n —`, "
                       "`APPARATUS —`, `BUDGET —`, `STANDING —` or `OTHER —`): %s"
                       % (where(ln), txt))
        if it["tier"] == "UNTAGGED":
            out.append("%s: open item carries no 🎚️ tag, so it is in no "
                       "tier list and bars no attainment: %s"
                       % (where(it["line"]), it["head"][:60]))
    return out


def base_tier(t):
    return t.split(" (")[0]


NESTED = re.compile(r"^[ \t]+- \[ \] ")


def nested_open(text):
    """Indented `- [ ]` lines: open work inside a block, which the marker gate, the
    tier tags and this table all key on top-level items and cannot see.
    Reported, never silently counted."""
    return [(k + 1, l.strip()[6:80]) for k, l in enumerate(text.split("\n")) if NESTED.match(l)]


def summary(its):
    counts = defaultdict(int)
    for it in its:
        counts[base_tier(it["tier"])] += 1
    rows = [(t, counts.get(t, 0)) for t in TIERS] + [(c, counts.get(c, 0)) for c in CLASSES]
    if counts.get("UNTAGGED"):
        rows.append(("UNTAGGED", counts["UNTAGGED"]))
    return rows


def item_keywords(it, kwset):
    """The keywords an item is about, sorted so two items about the same set list
    it identically.

    A declaration beats an inference: if the tier line backticks any keyword, or
    says "no single keyword", it is the item's declared subject and the headline
    is not scanned. Only an item whose tier line declares nothing falls back to
    its headline (a headline can name a keyword as the symptom while the finding
    is broader)."""
    def scan(text):
        found = set()
        for tok in TICK.findall(text):
            for w in WORD.findall(tok):
                if w in kwset:
                    found.add(w)
        return sorted(found)
    declared = scan(it["tag"])
    if declared or "no single keyword" in it["tag"]:
        return declared
    return scan(it["head"])


# the tier line's prose without its tier-kind prefix ("happy path: ", "common error: ")
KIND = re.compile(r"^(happy path|common error|on-par speed|reasonable time|[a-z][^:`]{0,40}): ")


def what_is_open(it):
    return KIND.sub("", it["tag"]).strip() or it["head"]


def kw_gaps(its, kws):
    """keyword -> sorted set of (tier, line) for open items naming it in a backtick."""
    kwset = set(kws)
    gaps = defaultdict(set)
    for it in its:
        if base_tier(it["tier"]) not in TIERS:
            continue
        # Headline and tier line only, not the body: a body mentions dozens of
        # keywords in passing, and mentioned is not scored. The headline is the
        # item's subject and the tier line is where it declares its keywords, the
        # item-level `subject:` tag.
        for w in item_keywords(it, kwset):
            gaps[w].add((base_tier(it["tier"]), it["line"]))
    return {k: v for k, v in gaps.items() if v}    # a plain dict: a lookup must not create a key


# The tier a keyword has reached, from the open gaps alone. Every keyword is
# "TIER 0": no tier is established, and the text after it says only what is known
# against the keyword (an open item, a gap the sweep sees, how many rows agree),
# none of which is attainment. Attainment needs breadth (enough agreement points
# to cover a verb's real forms) and non-vacuity (a mutation check showing the
# rows would go red if it broke). An item at tier 2..5 does not hold a keyword
# out of tier 1 (`blocks_tier1`); the real tier 1 blocker is form coverage or
# connectedness, so the label states that first and keeps the item as an "also".
REACHED = {1: "TIER 0 — open TIER 1 item (happy path broken or keyword MISSING)",
           2: "TIER 0 — TIER 1 bar unmet; an open TIER 2 item also stands "
              "(works, but not in reasonable time)",
           3: "TIER 0 — TIER 1 bar unmet; an open TIER 3 item also stands "
              "(a common error situation is wrong)",
           4: "TIER 0 — TIER 1 bar unmet; an open TIER 4 item also stands "
              "(its RAM usage does not match the reference)",
           5: "TIER 0 — TIER 1 bar unmet; an open TIER 5 item also stands "
              "(slower than the reference)",
           6: "TIER 0 — TIER 1 bar unmet; an open TIER 6 item also stands "
              "(an exhaustive error case is wrong)",
           "kwgap": "TIER 0 — a gap kwsweep SEES that no open item files (DIVERGENT/MISSING)",
           # Not tiers: a SUPPORTED verdict says zerobas and the reference produced
           # the same output for one input. That is one agreement point, not a
           # reached tier, and agreement can be vacuous (two machines agreeing
           # about nothing).
           "kw1": "TIER 0 — no known gap; ONE happy-path row agrees",
           "kw1c": "TIER 0 — no known gap; ONE row agrees, and it is CONNECTED "
                   "(a knife cut makes it notice)",
           "kw3": "TIER 0 — no known gap; a happy-path AND an error row agree",
           "kw3c": "TIER 0 — no known gap; two rows agree, and the keyword is "
                   "CONNECTED (a knife cut makes it notice)",
           "t1": "TIER 1 — REACHED: knife-proven CONNECTED, every authored FORM "
                 "covered by an agreeing row, and no open item",
           # Not a gap: MSX1 has no bare `ON`, `DEF`, `GET`, `PUT` or `USING`
           # statement; each exists only inside a composite. `INPUT` is not in this
           # bucket: bare console `INPUT "x";A$` is real and has no row, which is a
           # hole.
           "kwcomp": "TIER 0 — no BARE statement form; exercised only as a "
                     "composite (see the composite section)",
           # A particle is a token the reference tokenises, never a statement a user
           # can write, so it is counted in the token denominator and marked here.
           "kwpart": "NOT A STATEMENT — a syntax particle of another statement; "
                     "counted in the TOKEN denominator, not the STATEMENT one",
           # Words the reference refuses too (ERR 5 on both) are counted in the
           # statement denominator as well as the token one: with no happy path, the
           # normal failing path is the whole bar. The arithmetic closes the way the
           # code computes it: 167 = 148 + 19, including `ATTR$` and `CALL`.
           "kwrefuse": "NO HAPPY PATH HERE — the reference REFUSES it too (ERR 5 "
                       "on both), so the NORMAL FAILING path is the whole bar; "
                       "counted in BOTH denominators since Joost's 2026-09-17 "
                       "refinement"}
GROUP_ORDER = ["t1", "kwgap", 1, 2, 3, 4, 5, "kw1", "kw1c", "kw3", "kw3c",
               "kwcomp", "kwpart", "kwrefuse", None]

# One word, one meaning: `TIER n` appears only as an item's priority. A keyword
# has a status, and the distinctions the old tier labels encoded live in
# evidence columns, where they cannot contradict each other (a count in a column
# cannot print "no open item" while four stand). The old scale carried three
# jobs at once (an item's priority, a keyword's attainment, and the speed and RAM
# dimensions), so `TIER 2` meant "a defect is filed at the reasonable-time rung"
# on an item and "has reached reasonable time" on a keyword.
# Presentation only: `reached_group` is unchanged and still pinned by selftests,
# so this maps its buckets onto a status without moving any classification.
STATUS = {
    # "No known gap" measures the absence of filed items, not attainment: a green
    # tick on an absence rewards silence, so the PROVEN column beside it carries
    # the evidence.
    "COVERED": ("🟢 NO KNOWN GAP",
                "nothing is FILED against it and the sweep sees nothing: every "
                "authored FORM has an agreeing row and it is knife-proven "
                "CONNECTED. ⚠️ An ABSENCE of findings, NOT an attainment — "
                "read the PROVEN column for what was actually shown"),
    "PARTIAL": ("🟡 PARTIAL",
                "knife-proven CONNECTED, but not every authored FORM has an "
                "agreeing row yet"),
    "GAP": ("🔴 GAP",
            "a TIER 1 item is filed against it, or kwsweep sees a divergence "
            "nobody has filed"),
    "UNPROVEN": ("⚪ UNPROVEN",
                 "cannot be scored: no authored form list, or not knife-proven "
                 "CONNECTED. Agreement is not attainment"),
    "NA": ("⚫ N/A",
           "not a statement of its own — a syntax particle, a composite-only "
           "word, or one both references refuse"),
}
STATUS_ORDER = ["COVERED", "PARTIAL", "GAP", "UNPROVEN", "NA"]
# The buckets whose status does not depend on the keyword's own evidence. The
# `kw1`/`kw1c`/`kw3`/`kw3c` buckets are not here: a flat UNPROVEN printed `VARPTR`
# as UNPROVEN beside evidence reading `knife ✓ · 1/2 forms`, which is PARTIAL. A
# bucket name is not a blocker; ask `tier1_status` what the blocker is.
GROUP_STATUS = {"t1": "COVERED", 1: "GAP", "kwgap": "GAP",
                "kwpart": "NA", "kwcomp": "NA", "kwrefuse": "NA"}


def kw_status(grp, kw, forms_seen, connected, blocked_by_tier1_item):
    """(status, blocker) for a keyword, from the bucket `reached_group` gave it.

    A bucket at tier 2..6 does not decide the status: an item above tier 1 never
    holds a keyword out, so the real blocker is form coverage or connectedness
    and the item is an "also"."""
    if grp in GROUP_STATUS:
        return GROUP_STATUS[grp], ""
    # 1..6 minus 1 (which GROUP_STATUS owns): ask what the real blocker is.
    _ok, why = tier1_status(kw, forms_seen, connected, blocked_by_tier1_item)
    if _ok:
        return "COVERED", ""
    if "forms" in why:
        # `0/n forms` is a different thing from `1/n`: nothing about the word is
        # covered yet, which is a gap rather than a partial reading.
        return ("GAP" if why.lstrip().startswith("0/") else "PARTIAL"), why
    return "UNPROVEN", why


def status_of(kt, kw, t3, conn, t1, nobare, parts, refuses, forms):
    """(status_key, evidence_cell) for one keyword -- the whole per-keyword row.

    One place, so the summary table and the alphabetical table cannot disagree
    about a keyword."""
    g, lines, e = kt[kw]
    grp = reached_group(g, e, kw in t3, kw in conn, kw in t1, kw in nobare,
                        kw in parts, kw in refuses)
    st, _why = kw_status(grp, kw, forms.get(kw, set()), kw in conn,
                         blocks_tier1(kt.get(kw)))
    if grp == "kwpart":
        return st, "syntax particle \u2014 never a statement of its own"
    if grp == "kwcomp":
        return st, "no BARE form \u2014 exercised only inside a composite"
    if grp == "kwrefuse":
        return st, "both references REFUSE it \u2014 the refusal is the whole bar"
    return st, kw_evidence(kw, forms.get(kw, set()), kw in conn, g, lines)


# The rungs, and what ticks one. A rung is proven only by a declared, scored
# row, never by the absence of an open item.
#   T1  every authored form has an agreeing row and the keyword is knife-proven
#       connected (an agreeing row a knife cut cannot disturb proves nothing
#       about our code).
#   T3  a `PROVES-T3:` row (a common error situation scored against the
#       reference) plus the same connectedness requirement.
# T2, T4 and T6 come from the kwtime, kwram and `PROVES-T6:` pins (see
# `proven_rungs`); T5 has no bar and never ticks. A rung with no proof prints
# `—`, so unproven work stays visible.
RUNGS = ("T1", "T2", "T3", "T4", "T5", "T6")

# T3 not applicable, by declaration: these keywords have no error a 1985 listing
# would plausibly hit, so no PROVES-T3 row can be written for them. Each carries
# its reason, and the table renders the tick as `T3∅`, never `T3✓`, so a
# declaration is not mistaken for a measurement. Adding a keyword here is a
# ruling, not a convenience.
T3_NA = {
    "REM":   "cannot raise any error at all",
    "END":   "errors only with junk after the word -- a T6 case, not a common one",
    "STOP":  "errors only with junk after the word -- a T6 case, not a common one",
    "CLS":   "errors only with junk after the word -- a T6 case, not a common one",
    "LLIST": "its real-world error is a printer that is not ready, which no rig can produce",
}


def proven_rungs(kw, forms_seen, connected, t3, t2=frozenset(), t1_blocked=False,
                 t6=frozenset(), t4=frozenset()):
    """{rung: bool} -- what has been positively demonstrated about a keyword.

    T2 comes from `kwtime_rungs`. T5 never ticks: its ratio is shown by
    `proven_cell`, and a tick would need a bar that is not set."""
    import kwforms
    need = kwforms.forms_for(kw)
    # T1 also needs no open tier 1 item, as the status column already applies
    # (`blocks_tier1`); otherwise PAINT read GAP and T1✓ side by side.
    t1 = (bool(need) and connected and all(f in forms_seen for f in need)
          and not t1_blocked)
    # T3 is a subset of T6: T6 proves every error the reference raises, so the
    # common ones are among them and a T6✓ keyword ticks T3 without a separate
    # PROVES-T3 row.
    return {"T1": t1, "T2": kw in t2,
            "T3": bool(connected and (kw in t3 or kw in t6 or kw in T3_NA)),
            # T4 comes from `kwram_rungs`: strict (b), (c) shown, the reference's
            # undocumented cells reported and not ticked
            "T4": bool(connected and kw in t4), "T5": False,
            "T6": bool(connected and kw in t6)}


# A keyword's level is its highest unbroken run of proven rungs from T1: `T1✓ T2—
# T3✓` is level 1, not 3, since a rung proven above a gap is evidence banked, not
# a level reached. T5 (speed) has no bar yet, so it cannot be ticked, and no
# keyword can reach past level 4 until one is set. A measured T5 ratio is shown
# as a ratio, never as a tick.
def ladder_level(p):
    n = 0
    for r in RUNGS:
        if not p[r]:
            break
        n += 1
    return n


def proven_cell(kw, forms_seen, connected, t3, t2=frozenset(), t5=None,
                t1_blocked=False, t6=frozenset(), t4=frozenset(), t4c=None):
    p = proven_rungs(kw, forms_seen, connected, t3, t2, t1_blocked, t6, t4)
    t5 = t5 or {}
    t4c = t4c or {}

    def one(r):
        if r == "T4" and t4c.get(kw):         # (c) economy, shown beside the tick
            val, form = t4c[kw]
            return "T4%s %s×%s" % ("✓" if p[r] else "—", "%.2g" % val,
                                   " " + form if form else "")
        if r == "T5" and kw in t5:          # a ratio, never a tick
            v = t5[kw]
            if v is None:
                return "T5 ~"
            val, form = v if isinstance(v, tuple) else (v, None)
            return "T5 %s×%s" % ("%.2g" % val, " " + form if form else "")
        if r == "T3" and p[r] and kw in T3_NA and kw not in t3 and kw not in t6:
            return "T3∅"                    # declared not applicable, not measured
        return "%s%s" % (r, "✓" if p[r] else "—")
    return "level %d · %s" % (ladder_level(p), " ".join(one(r) for r in RUNGS))


def kw_evidence(kw, forms_seen, connected, gap_tier, lines):
    """The evidence cell: one clause per question, none of them ordinal."""
    import kwforms
    need = kwforms.forms_for(kw)
    bits = ["knife %s" % ("✓" if connected else "✗")]
    bits.append("%d/%d forms" % (len(([f for f in need if f in forms_seen])),
                                 len(need)) if need else "no form list")
    if gap_tier is not None:
        # `gap_tier` is the worst (lowest) tier among the open items and the
        # citations are all of them, so say both: "open TIER 2" above citations
        # spanning tiers 2/2/4/6 would read as four tier 2 items.
        n = len(lines)
        bits.append("%s open, worst TIER %s (%s)"
                    % (n, gap_tier, " ".join(_IDS.get(l) or where(l)
                                             for l in sorted(lines))))
    return " · ".join(bits)


KWSWEEP_PIN = os.path.join(ROOT, "build", "kwsweep-verdicts.json")
KNIFE_PIN = os.path.join(ROOT, "evidence", "kwknife-connected.json")


KNIFE_AGE = {}     # set when the knife pin is from an older build whose scope still matches


def knife_connected(path=KNIFE_PIN):
    """The keywords a knife cut has shown a row notices.

    Connected is not verified: the cut disables the keyword's dispatch entirely,
    so a row that notices is connected to it (a total failure is seen). It says
    nothing about whether a subtle defect would be, or about breadth.

    The reader checks the fingerprint the writer records: `kwknife.record`
    promises that a pin whose fingerprint no longer matches the built ROM
    describes a machine that no longer exists, and the reader says so.
    A degenerate pin is refused, not averaged in: `make kwcover` cleans `build/`,
    so a one-row reading would return a set of size 1 and print a plausible
    ladder. Refuse, say nothing was measured, and name the command that rebuilds
    it.
    """
    import hashlib, json
    # Must equal probes/lib/knife_guard.py IMAGES, in order: the pin's fingerprint
    # is knife_guard.hashes(), and a mismatch refuses a fresh pin as "a machine
    # that no longer exists".
    IMAGES = ("build/zerobas-main-eu.rom", "build/overflow.rom", "build/disk.rom",
              "build/basic-reloc.rom")
    try:
        with open(path, encoding="utf-8") as fh:
            pin = json.load(fh)
    except (OSError, ValueError):
        return set()                        # no measurement, and none claimed
    rows = pin.get("rows", {})
    live = " ".join((hashlib.sha256(open(os.path.join(ROOT, p), "rb").read())
                     .hexdigest()[:8] if os.path.exists(os.path.join(ROOT, p))
                     else "ABSENT") for p in IMAGES)
    if pin.get("rom_fingerprint") not in (None, live):
        # Another build. A verdict is about the row and the cut, so it stands while the knife's scope (the rows,
        # the cut rules, the keyword set, the dispatch shape: knife_guard.scope) is the one it was measured on.
        sys.path.insert(0, os.path.join(ROOT, "probes", "lib"))
        import knife_guard
        if not pin.get("scope_fingerprint") or pin["scope_fingerprint"] != knife_guard.scope(ROOT):
            raise SystemExit(
                f"tier_table: REFUSING the knife pin at {path} — it was measured "
                f"against {pin.get('rom_fingerprint')}, the built ROMs are now {live}, "
                f"and the knife's scope (rows, cut rules, keyword set, dispatch tables) "
                f"{'is not recorded' if not pin.get('scope_fingerprint') else 'has changed since'}. "
                f"Re-run `python3 probes/basic/kwknife.py --all` and `--allfn`.")
        KNIFE_AGE["measured_rev"] = pin.get("measured_rev", "?")
    ROW_FLOOR = 20
    if 0 < len(rows) < ROW_FLOOR:
        raise SystemExit(
            f"tier_table: REFUSING the knife pin at {path} — it holds "
            f"{len(rows)} row(s), below the floor of {ROW_FLOOR}. A full sweep "
            f"covers the whole statement and function keyword sets, so a handful "
            f"of rows is not a thin measurement, it is a DIFFERENT one (an ad-hoc "
            f"debugging run, or a pin that was destroyed and partly rewritten). "
            f"NOTHING IS CLAIMED CONNECTED — re-run `python3 "
            f"probes/basic/kwknife.py --all` and `--allfn`.")
    # A cut proves the statement its row is about load-bearing, not only the
    # keyword that was cut. `ON GOTO` is connected because cutting `ON` made
    # `ongoto` go red; `PRINT USING` can be connected no other way, since `USING`'s
    # token is not in stmt_table to cut. Both names are returned, so a keyword does
    # not lose connectedness by also speaking for a composite.
    out = {kw for kw, r in rows.items() if r.get("connected")}
    out |= {r["subject"] for r in rows.values()
            if r.get("connected") and r.get("subject")}
    # `rows` is keyed by keyword and the last cut wins, so its `subject` field holds
    # only the most recent one. The `subjects` map keeps every statement a keyword
    # speaks for (ON alone speaks for three).
    out |= {st for st, r in pin.get("subjects", {}).items() if r.get("connected")}
    return out


def composite_names():
    """Every authored NON-KEYWORD statement name -- composites plus the ones no
    derivation can reach (`PRINT #`) -- or an empty set without kwforms."""
    try:
        import kwforms
    except ImportError:
        return set()
    return kwforms.subject_names()


def known_subject(name, kwset):
    """True when `name` is something this table can score: a keyword in the table,
    or an authored composite statement name."""
    return name in kwset or name in composite_names()


def stmt_subject(stmt, kwset, declared=None):
    """The statement a crunch body is about: a composite name, else the keyword.

    A declared subject wins, because derivation is wrong on real rows; see
    `basic_probe_kwsweep.row_subject`, which lists the three shapes it cannot see
    (`using`'s body never says PRINT; `#` is punctuation; the exec line is
    apparatus). A declared name this table cannot score is refused out loud and
    the derived subject is used instead: a typo must not silently move a row into
    a bucket nothing counts.

    `stmt_keyword` returns the first keyword token, the wrong granularity for a
    composite: `ON KEY GOSUB` and `ON n GOTO` share only a token, and `LINE INPUT`
    and `LINE (x,y)-(x,y)` are different statements, so tiering the first token
    would let a graphics row vouch for console input. The composite is matched
    over every keyword in the body, not the first two adjacent ones: `ON 2 GOTO
    20,30` has an expression between its two keywords."""
    if declared:
        if known_subject(declared, kwset):
            return declared
        print("\u26a0\ufe0f  tier_table: row declares SUBJECT:%s, which is neither a "
              "keyword in the table nor an authored composite -- IGNORED, the "
              "subject is derived from the crunch body instead" % declared,
              file=sys.stderr)
    try:
        import kwforms
    except ImportError:
        return stmt_keyword(stmt, kwset)
    words = [w for w in WORD.findall(stmt.upper()) if w in kwset]
    return kwforms.composite_name(words) or stmt_keyword(stmt, kwset)


def stmt_keyword(stmt, kwset):
    """The keyword a kwsweep row is about: the first keyword token in its crunch
    statement (`a=abs(-5)` -> ABS, `a$=mid$("hi",1,1)` -> MID$, `A=1` -> None)."""
    for w in WORD.findall(stmt.upper()):
        if w in kwset:
            return w
    return None


def pin_rows(path=KWSWEEP_PIN):
    """(n_rows, why) for the kwsweep pin -- the input every evidence column reads.

    Refuse on a degenerate input rather than answer from it: every `kwsweep_*`
    reader swallows OSError/ValueError and returns {}, so a missing or
    half-written pin would render as "139 keywords have no row" and silently drop
    the tier 1 awards, a plausible table from a misread input."""
    try:
        import json
        with open(path, encoding="utf-8") as fh:
            pin = json.load(fh)
    except OSError as e:
        return 0, f"cannot read {path}: {e}"
    except ValueError as e:
        return 0, f"{path} is not valid JSON (half-written?): {e}"
    n = len(pin.get("rows", {}))
    return n, ("written %s, %d row(s)" % (pin.get("written", "?"), n) if n
               else f"{path} holds NO rows")


def kwsweep_pin(path=KWSWEEP_PIN):
    """The kwsweep pin, or None when there is none -- and refused when degenerate.

    A `make kwsweep ONLY=...` run overwrites this pin with one row, and every
    reader would draw a plausible sheet from it. A full sweep holds ~380 rows; a
    pin under `KWSWEEP_FLOOR` is a partial run, not a measurement (the knife pin
    has `ROW_FLOOR` for the same reason)."""
    import json
    try:
        with open(path, encoding="utf-8") as fh:
            pin = json.load(fh)
    except (OSError, ValueError):
        return None
    return check_kwsweep_pin(pin, path)


def check_kwsweep_pin(pin, path="<pin>"):
    """Refuse a degenerate kwsweep pin (pure -- the selftest drives it in memory)."""
    n = len(pin.get("rows", {}))
    if 0 < n < KWSWEEP_FLOOR:
        raise SystemExit(
            f"tier_table: REFUSING the kwsweep pin at {path} -- it holds {n} "
            f"row(s), below the floor of {KWSWEEP_FLOOR}: a PARTIAL run (an "
            f"`--only`?), not a sweep. Re-run `make kwsweep`.")
    return pin


KWSWEEP_FLOOR = 200


def kwsweep_evidence(kws, path=KWSWEEP_PIN):
    """STATEMENT -> kwsweep verdict from the last battery's pin, or {} if none.
    WEAK rows are excluded, as kwsweep's own tally excludes them.

    Keyed by subject, not by first keyword: the two `PRINT USING` rows are
    evidence for `PRINT USING` and nothing else, not for `USING`, a token that is
    not in `stmt_table` and can never be cut. A keyword whose evidence was really
    a composite's has none of its own; the composite section renders those rows
    separately."""
    pin = kwsweep_pin(path)
    if pin is None:
        return {}
    kwset = set(kws)
    out = {}
    for key, r in pin.get("rows", {}).items():
        if r.get("weak"):
            continue
        kw = stmt_subject(r.get("stmt", ""), kwset, r.get("subject"))
        if kw and kw not in out:
            out[kw] = r["verdict"]
    return out


def kwsweep_forms(kws, path=KWSWEEP_PIN):
    """keyword -> the set of distinct `FORM:` names its SUPPORTED rows declare.

    `kwsweep_evidence` keeps one row per keyword, which is right for a verdict
    but cannot count anything; this keeps every form. Only SUPPORTED rows count:
    a DIVERGENT row exercises the form and fails it, and a WEAK row is excluded
    as kwsweep's own tally excludes it."""
    pin = kwsweep_pin(path)
    if pin is None:
        return {}
    kwset = set(kws)
    out: dict[str, set] = {}
    for key, r in pin.get("rows", {}).items():
        if r.get("weak") or r.get("verdict") != "SUPPORTED" or not r.get("form"):
            continue
        kw = stmt_subject(r.get("stmt", ""), kwset, r.get("subject"))
        if kw:
            out.setdefault(kw, set()).add(r["form"])
    return out


def tier1_status(kw, forms_seen, connected, blocked_by_tier1_item):
    """The TIER 1 rule: CONNECTED + N distinct FORMS + no open item.

    Returns (reached, why); reached is True only when all three hold. A keyword
    with no authored form list is unrated, never satisfied: absence of a bar is
    not a bar of zero."""
    try:
        import kwforms
    except ImportError:
        return False, "no form table"
    need = kwforms.forms_for(kw)
    if not need:
        return False, "UNRATED — no authored form list"
    missing = [f for f in need if f not in forms_seen]
    # The caller must pass `blocks_tier1(entry)`, not `g is not None`: only a
    # tier 1 item blocks tier 1, and any open item would print the sentence below
    # for keywords whose only item is at tier 4 or 5.
    if blocked_by_tier1_item:
        return False, "an open TIER 1 item stands against it"
    if not connected:
        return False, "not knife-proven CONNECTED"
    if missing:
        return False, ("%d/%d forms — missing %s"
                       % (len(need) - len(missing), len(need), " ".join(missing)))
    return True, "CONNECTED, %d/%d forms, no open item" % (len(need), len(need))


def kwsweep_t6_cover(kws, path=KWSWEEP_PIN, pin=None):
    """{keyword: {form: {codes}}} -- what SUPPORTED `PROVES-T6:<code>` rows cover.

    A T6 row is one reference error for one form, matched in code and line (the
    row runs `stored`, so ` in <line>` is compared). A row with no `FORM:` or no
    code covers nothing; kwsweep refuses such a row at startup and this reader
    does not guess one."""
    pin = kwsweep_pin(path) if pin is None else pin
    if pin is None:
        return {}
    kwset = set(kws)
    out = {}
    for _key, r in pin.get("rows", {}).items():
        if (r.get("weak") or r.get("proves") != "T6" or r.get("verdict") != "SUPPORTED"
                or not r.get("form") or not r.get("t6code")):
            continue
        # Use stmt_subject, not stmt_keyword: a scenario row's set-up leads with
        # another keyword (`FOR I=1 TO 2:NEXT J`, `IF ... ELSE RETURN 99`) and
        # declares `SUBJECT:`, so the first keyword would credit FOR and IF instead
        # of NEXT and RETURN.
        kw = stmt_subject(r.get("stmt", ""), kwset, r.get("subject"))
        if kw:
            out.setdefault(kw, {}).setdefault(r["form"], set()).add(r["t6code"])
    return out


def t6_keywords(kws, cover, errsets=None, forms_for=None):
    """The keywords that PROVE T6: every authored form has a MEASURED error set
    (tools/kwerrset.py), the sets hold at least one code, and every (form, code)
    has a covering row. Connectedness is applied in `proven_rungs`."""
    if errsets is None:
        import kwerrset
        errsets = kwerrset.ERRSETS
    if forms_for is None:
        import kwforms
        forms_for = kwforms.forms_for
    out = set()
    for kw in kws:
        es, need = errsets.get(kw), forms_for(kw)
        if not es or not need or any(f not in es for f in need):
            continue                      # unmeasured form -> UNRATED, not satisfied
        if not any(es[f] for f in need):
            continue                      # a zero denominator proves nothing
        cov = cover.get(kw, {})
        if all(set(es[f]) <= cov.get(f, set()) for f in need):
            out.add(kw)
    return out


def kwsweep_t3(kws, path=KWSWEEP_PIN):
    """The keywords a SUPPORTED `PROVES-T3:` row speaks for.

    Tier 3 is "handles the most common error situations", and a `PROVES-T3:` row
    claims to exercise one, which the sweep scores against the reference like any
    other row. It is separate evidence from the row that proves tier 1, not a
    stronger reading of it."""
    pin = kwsweep_pin(path)
    if pin is None:
        return set()
    kwset = set(kws)
    out = set()
    for _key, r in pin.get("rows", {}).items():
        if r.get("weak") or r.get("proves") != "T3" or r.get("verdict") != "SUPPORTED":
            continue
        kw = stmt_keyword(r.get("stmt", ""), kwset)
        if kw:
            out.add(kw)
    return out


KWTIME_PIN = os.path.join(ROOT, "build", "kwtime.json")
# kwtime and kwram run once a day and at every hand-off, not on every ROM change,
# so their pins usually describe an earlier build than kwsweep's. tools/run_gates.py
# keeps a copy here, outside build/, which a knife's `rm -rf build` would take.
SLOW_PIN_KEEP = os.path.join(ROOT, "scratch", "gate_pins")
# Filled by kwtime_rungs / kwram_rungs: one line per pin that describes another
# build. fmt_markdown prints them, so the sheet says its speed and RAM columns are
# older than its keyword columns.
PIN_NOTES = []


def _load_slow_pin(path):
    import json
    for p in (path, os.path.join(SLOW_PIN_KEEP, os.path.basename(path))):
        try:
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            continue
    return None


def _older_build(what, pin, sweep):
    git = [x[4:] for x in (pin.get("rom_fingerprint") or "").split() if x.startswith("git=")]
    PIN_NOTES.append(f"{what} measured on an earlier build"
                     + (f" (commit {git[0]})" if git else "")
                     + ", not this one -- it runs once a day")


def kwtime_rungs(kws, sweep=None, timing=None):
    """(T2 keywords, {keyword: T5 ratio}) from the kwtime pin, joined with kwsweep's.

    T2 = the keyword's test program completes within 10x the VG-8020's time; T5 =
    the ratio, shown and never ticked. Both come from one measurement,
    `probes/basic/basic_probe_kwtime.py`.
    A keyword is T2 when every authored form has a SUPPORTED kwsweep row that
    kwtime timed `OK`: the same breadth T1 demands, so T2 cannot be reached on one
    easy form. A form whose only rows are rigged or UNTIMEABLE leaves T2 unproven.
    T5 is the keyword alone: the worst `alone` reading over the keyword's rows,
    each row minus a same-length twin with the keyword's statements replaced by
    no-ops. `None` means rows were timed but none could isolate the keyword (no
    twin, or a difference inside interrupt noise), shown as `~`. The whole program
    would mislead: `SCREEN2:SCREEN0` is 552 ms on the VG-8020 and 167 ms here, so
    the PAINT row reads 0.47 while PAINT alone is 1.76.
    A pin from a different ROM is used and noted (see `_older_build`); the git
    revision is ignored, since one battery's pins share ROMs across a commit. A
    degenerate timing pin is refused. `sweep`/`timing` are injectable for the
    selftest."""
    import json
    import kwforms
    from_disk = timing is None
    if timing is None:
        timing = _load_slow_pin(KWTIME_PIN)
        if timing is None:
            return set(), {}
    if sweep is None:
        sweep = kwsweep_pin()
        if sweep is None:
            return set(), {}

    def rom(fp):
        return " ".join(p for p in (fp or "").split() if not p.startswith("git="))
    if rom(timing.get("rom_fingerprint")) != rom(sweep.get("rom_fingerprint")):
        # A pin from a different ROM is used and the sheet says so; a row the
        # newer kwsweep added has no timing and stays unproven.
        _older_build("Speed (T2, T5)", timing, sweep)
    trows = timing.get("rows", {})
    if from_disk and 0 < len(trows) < 100:
        raise SystemExit(f"tier_table: REFUSING the kwtime pin -- {len(trows)} "
                         "row(s) is a degenerate run, not a measurement.")
    kwset = set(kws)
    ok_forms: dict = {}
    ratio: dict = {}
    for key, r in sweep.get("rows", {}).items():
        if r.get("weak") or r.get("verdict") != "SUPPORTED" or not r.get("form"):
            continue
        t = trows.get(key)
        if not t:
            continue
        kw = stmt_subject(r.get("stmt", ""), kwset, r.get("subject"))
        if not kw:
            continue
        if t.get("ratio") is not None:
            al = t.get("alone")
            if al is not None and (ratio.get(kw) is None or al > ratio[kw][0]):
                # the cell names the worst form
                ratio[kw] = (al, r.get("form"))
            else:
                ratio.setdefault(kw, None)      # timed, but not isolatable: `~`
        if t.get("status") == "OK":
            ok_forms.setdefault(kw, set()).add(r["form"])
    t2 = {kw for kw, got in ok_forms.items()
          if kwforms.forms_for(kw) and all(f in got for f in kwforms.forms_for(kw))}
    return t2, ratio


KWRAM_PIN = os.path.join(ROOT, "build", "kwram.json")


def kwram_rungs(kws, sweep=None, ram=None):
    """(T4 keywords, {keyword: (worst economy ratio, its form)}) from the kwram pin.

    T4 is derived from the whole-RAM-map comparison against the VG-8020. A keyword
    is T4 when every authored form has a SUPPORTED kwsweep row that
    `probes/basic/basic_probe_kwram.py` rated PASS on (a), FRE(0)/FRE("") move by
    the same amount, and on (b), the same set of documented work-area cells
    written, each ending on the same value. (c), cells written zerobas /
    reference, is shown (the worst form's) and never ticked. An UNRATED row (a
    window that did not close, variables the row wiped) proves nothing.
    As with kwtime, a pin from another build is used and noted, and a degenerate
    kwram pin is refused. `sweep`/`ram` are injectable for the selftest."""
    import json
    import kwforms
    from_disk = ram is None
    if ram is None:
        ram = _load_slow_pin(KWRAM_PIN)
        if ram is None:
            return set(), {}
    if sweep is None:
        sweep = kwsweep_pin()
        if sweep is None:
            return set(), {}

    def rom(fp):
        return " ".join(p for p in (fp or "").split() if not p.startswith("git="))
    if rom(ram.get("rom_fingerprint")) != rom(sweep.get("rom_fingerprint")):
        _older_build("RAM usage (T4)", ram, sweep)     # daily sweep, see kwtime_rungs
    rrows = ram.get("rows", {})
    # the degenerate-run guard is for the pin on disk; an injected selftest pin is
    # one row by design
    if from_disk and 0 < len(rrows) < 100:
        raise SystemExit(f"tier_table: REFUSING the kwram pin -- {len(rrows)} "
                         "row(s) is a degenerate run, not a measurement.")
    kwset = set(kws)
    ok_forms: dict = {}
    econ: dict = {}
    for key, r in sweep.get("rows", {}).items():
        if r.get("weak") or r.get("verdict") != "SUPPORTED" or not r.get("form"):
            continue
        m = rrows.get(key)
        if not m:
            continue
        kw = stmt_subject(r.get("stmt", ""), kwset, r.get("subject"))
        if not kw:
            continue
        c = m.get("c")
        if c is not None and (kw not in econ or c > econ[kw][0]):
            econ[kw] = (c, r.get("form"))
        if m.get("a") == "PASS" and m.get("b") == "PASS":
            ok_forms.setdefault(kw, set()).add(r["form"])
    t4 = {kw for kw, got in ok_forms.items()
          if kwforms.forms_for(kw) and all(f in got for f in kwforms.forms_for(kw))}
    return t4, econ


def keyword_tiers(its, kws, evidence=None):
    """keyword -> (worst open tier 1..5 or None, sorted item lines, evidence).

    `evidence` is the kwsweep verdict for the keyword, if any. It speaks only for
    a keyword with no open item: SUPPORTED there is a reached tier 1 (kwsweep),
    and a DIVERGENT/MISSING verdict is a gap nobody has filed, printed as such."""
    gaps = kw_gaps(its, kws)
    ev = kwsweep_evidence(kws) if evidence is None else evidence
    out = {}
    for kw in kws:
        if kw in gaps:
            worst = min(TIERS.index(t) for t, _ in gaps[kw]) + 1
            out[kw] = (worst, sorted({l for _, l in gaps[kw]}), ev.get(kw))
        else:
            out[kw] = (None, [], ev.get(kw))
    return out


def refuse_only():
    """Words this machine refuses outright -- see kwforms.REFUSE_ONLY. Tokens with
    no happy path."""
    try:
        import kwforms
    except ImportError:
        return frozenset()
    return kwforms.REFUSE_ONLY


def particles():
    """Syntax particles -- see kwforms.PARTICLES. Tokens, never statements."""
    try:
        import kwforms
    except ImportError:
        return frozenset()
    return kwforms.PARTICLES


def operators():
    """Expression operators -- see kwforms.OPERATORS. Never statements either, but
    each has behaviour of its own, so they stay in the statement denominator."""
    try:
        import kwforms
    except ImportError:
        return frozenset()
    return kwforms.OPERATORS


def no_bare_form():
    """Keywords MSX1 has no bare statement form for -- see kwforms.NO_BARE_FORM."""
    try:
        import kwforms
    except ImportError:
        return frozenset()
    return kwforms.NO_BARE_FORM


def reached_group(g, e, t3=False, conn=False, tier1=False, nobare=False,
                  particle=False, refuses=False):
    """The bucket a keyword prints under, from its gap tier and its evidence.

    `tier1` is the TIER 1 rule satisfied (connected + N distinct forms + no open
    item). It is the only way this function returns anything but a TIER 0 bucket,
    and it is passed in so the caller owns the three clauses: the table must never
    award a tier from evidence it inferred on the spot."""
    # Before every other arm: a particle is not a statement, so no tier it might
    # land in means anything, and an agreeing row would otherwise print as "1 row
    # agrees" beside real statements.
    if particle:
        return "kwpart"
    # Tier 1 beats the refuse class. A refuse-on-sight word has a normal path, the
    # refusal, so if its authored form is covered by an agreeing row and nothing is
    # filed against it, it is tier 1. The class still catches a refuse word that
    # has not met that bar, so an agreeing row alone does not print as "1 row
    # agrees" beside statements that do something.
    if tier1:
        return "t1"
    if refuses:
        return "kwrefuse"
    # `and g != 1`: a tier 1 item is still the headline here, since it is a
    # happy-path gap in the composite the keyword exists inside; anything above
    # tier 1 is not what stops a bare form that does not exist.
    if nobare and g != 1:
        return "kwcomp"
    if g is not None:
        return g                                  # 1..5: stuck below that tier
    # This test sits above the row evidence: `MAX` is in NO_BARE_FORM, and its only
    # row, `maxkw`, is ERR 2 on both machines, so two machines agreeing on an error
    # must not count as a reached "one happy-path row". With no bare form, a row of
    # its own cannot exist.
    if nobare:
        return "kwcomp"          # no bare form exists -- a row of its own cannot
    if e == "SUPPORTED":
        # A PROVES-T3 row is the rung above a happy-path row: same keyword, a
        # second row that scored an error situation against the reference.
        if t3:
            return "kw3c" if conn else "kw3"
        return "kw1c" if conn else "kw1"
    if e in ("DIVERGENT", "MISSING", "SILENT-GAP", "EXTRA"):
        return "kwgap"                            # a gap kwsweep sees and nobody filed
    return None                                   # no known gap, no evidence


def _nobare_prose() -> str:
    """kwforms.NO_BARE_FORM as `\u0060A\u0060, \u0060B\u0060 and \u0060C\u0060`, so the sentence cannot
    drift from the set it is explaining."""
    import kwforms                      # imported locally, as everywhere else here
    ws = ["`%s`" % w for w in sorted(kwforms.NO_BARE_FORM)]
    return ", ".join(ws[:-1]) + " and " + ws[-1] if len(ws) > 1 else ws[0]


def fmt_items(its, kws, tiers_only=True, width=70):
    """Keyword first, prose last, so the keyword is prominent."""
    kwset = set(kws)
    keep = [it for it in its if (base_tier(it["tier"]) in TIERS) or not tiers_only]
    order = TIERS + CLASSES + ["UNTAGGED"]
    rows = []
    for it in keep:
        k = item_keywords(it, kwset)
        rows.append((order.index(base_tier(it["tier"])), k[0] if k else "~", it["line"], it, k))
    rows.sort(key=lambda r: r[:3])
    # the keyword column is the point of the view, so it is never truncated: sized
    # to the longest list in this run
    kwcol = max([len(" ".join(k)) for *_, k in rows] + [1])
    out, last = [], None
    for _, _, _, it, k in rows:
        t = base_tier(it["tier"])
        if t != last:
            out.append(f"\n{t}")
            last = t
        kw = " ".join(k) or "—"
        w = what_is_open(it)
        if len(w) > width:
            w = w[:width - 1] + "…"
        out.append(f"  {kw:{kwcol}} {it['marker']} {where(it['line']).rsplit(':', 1)[0]}  {w}")
    return "\n".join(out)


def statements(kws=None):
    """The STATEMENT denominator: everything a user can actually write.

    The keyword table is a token denominator, and `ON ERROR GOTO` is one
    statement made of three tokens, so counting tokens says `ON` is one thing to
    get right when it is eight. Two denominators, each right for its own question:
      * TOKEN (`keywords()`): is every token in the table implemented? Guarded by
        selftest S20, which is not to be weakened to move a count.
      * STATEMENT (this): how much of the language works? The keywords minus those
        with no bare statement form (`no_bare_form()`, e.g. `DEF GET ON PUT
        USING`, which would double-count against their own composites), plus the
        composite and channel statement names.
    Stated imprecision: this set still counts syntax particles (`THEN`, `TO`,
    `STEP`, `ELSE`, `AS`, `OFF`) as statements. They are not; removing them is
    re-tiering the keyword umbrella, which is ruled out, so the count carries the
    flaw openly.

    Refuse-on-sight words are in this denominator: "works correctly in the happy
    path, unless there is no happy path in which case it works correctly in the
    normal failing path". Tier 6 is every error situation, while for these words
    the refusal is the only path there is, so it is the normal one; a word that
    refuses where the reference refuses, with the same code, has its whole
    behaviour right."""
    kws = keywords() if kws is None else kws
    return sorted((set(kws) - set(no_bare_form())
                   - set(particles())) | composite_names())


def tier1_statements(stmts=None, conn=None, forms=None, kws=None):
    """TIER 1 over the STATEMENT denominator -- composites included.

    `forms` and the open-item lookup are still computed over the keyword set,
    because the pin and TODO.md are keyed by it; only the set being awarded over
    changes."""
    kws = keywords() if kws is None else kws
    stmts = statements(kws) if stmts is None else stmts
    conn = knife_connected() if conn is None else conn
    forms = kwsweep_forms(kws) if forms is None else forms
    out = set()
    for st in stmts:
        ok, _ = tier1_status(st, forms.get(st, set()), st in conn, False)
        if ok:
            out.add(st)
    return out


def blocks_tier1(entry):
    """Does this keyword_tiers entry hold an open item that blocks TIER 1?

    Only a tier 1 item does. The ladder is happy path, reasonable time, common
    errors, RAM usage, on-par speed, every error, and an item at tier n says tier
    n is not reached, not that tier n-1 is not. A keyword slower than the
    reference can have a perfect happy path: the speed item on `FOR`/`GOTO` says
    "the interpreter is 2.5-3.8x slower (TIER 2, reasonable time, is met)".
    Measured: reading it as "any open item" held 15 statements out of tier 1 by
    items that are not about the happy path (eleven at tier 6, three at the speed
    tier, one at tier 3).
    The tuple is `(tier, lines, evidence)` and `(None, [], 'SUPPORTED')` is
    truthy, so this reads the first element; selftest S28 pins the trap."""
    return entry is not None and entry[0] == 1


def tier1_keywords(kws, conn=None, forms=None):
    """The keywords the TIER 1 rule awards, computed once for every caller.

    The open-item clause reads `kt[kw][0] is not None`, not `bool(kt[kw])`: the
    entry is a tuple and `(None, [], 'SUPPORTED')` is truthy, so a truthiness test
    marks every keyword as carrying an open item (it reported PSET blocked by an
    item it does not have)."""
    conn = knife_connected() if conn is None else conn
    forms = kwsweep_forms(kws) if forms is None else forms
    out = set()
    for kw in kws:
        ok, _ = tier1_status(kw, forms.get(kw, set()), kw in conn, False)
        if ok:
            out.add(kw)
    return out


def fmt_keywords(its, kws, evidence=None, t3=None, connected=None, forms=None):
    """Injectable like fmt_markdown, so a selftest does not read the live pin (a
    refused partial pin would kill it)."""
    kt = keyword_tiers(its, kws, evidence)
    t3 = kwsweep_t3(kws) if t3 is None else t3
    conn = knife_connected() if connected is None else connected
    forms = kwsweep_forms(kws) if forms is None else forms
    t1 = {kw for kw in tier1_keywords(kws, conn, forms)
          if not blocks_tier1(kt.get(kw))}
    nobare = no_bare_form()
    parts = particles()
    refuses = refuse_only()
    groups = defaultdict(list)
    for kw in kt:
        st, _ = status_of(kt, kw, t3, conn, t1, nobare, parts, refuses, forms)
        groups[st].append(kw)
    out = []
    for st in STATUS_ORDER:
        if not groups[st]:
            continue
        out.append(f"{STATUS[st][0]:14} {len(groups[st]):3}  "
                   + " ".join(sorted(groups[st])))
    out.append("")
    ev_n = sum(1 for _, (_, _, e) in kt.items() if e)
    out.append(f"kwsweep evidence: {ev_n} keyword(s) from {KWSWEEP_PIN if ev_n else 'NO PIN -- run make kwsweep (it runs in every battery)'}")
    out.append(f"{len(kws)} keywords. A keyword with no open item and no kwsweep row has NO KNOWN GAP, "
               "which is not a reached tier: the reached column is measured only when gate rows "
               "declare their keyword (step (c)).")
    return "\n".join(out)


FOOTER = ("**\"No open gap\" is not \"verified\", and a kwsweep verdict is NOT a reached "
          "tier** (Joost, 2026-09-13). `SUPPORTED` "
          "means zerobas and the reference produced the same output *for one input* — one "
          "agreement point. It is not \"the happy path works\", and agreement can be "
          "vacuous: `CSAVE` once scored SUPPORTED on an empty capture, and four of the "
          "five silent-failure modes are ways two machines agree about nothing. "
          "An open TIER n item says a "
          "defect is FILED at n, not that n-1 was reached; a row that agrees is one agreement "
          "point. Establishing a rung needs BREADTH — agreement points covering a verb's real "
          "forms, not one expression — AND NON-VACUITY, a mutation check showing those rows go "
          "red if the keyword breaks. **T1 is exactly that pair** (every authored form, "
          "knife-proven CONNECTED), so a T1 tick is the one place both have been shown; what "
          "the knife does NOT show is that a SUBTLE defect would be seen, and the form list is "
          "this tree's own authoring. (Until 2026-09-24 this paragraph said neither had been "
          "demonstrated for any keyword — true on 2026-09-13, false once T1 was built.)")


def _composite_section(kws, evidence=None, conn=None, forms=None):
    """The statements that are not single keywords: composites and channel statements.

    `ON ERROR GOTO`, `PRINT #` and their siblings are statements in their own
    right with their own N, but they are not in the keyword denominator, so they
    get their own section and the rows that drive them are rendered here rather
    than credited to whichever keyword comes first.
    Connectedness needs no composite-aware cut: `knife_connected()` is keyed by
    the stmt_table entry a cut removes, and a composite has none, but `record()`
    also files the cut under the subject of the row that responded to it, so
    cutting `ON`, `DEF` or `MAX` connects the composite its row is about.
    `USING`'s token $E4 is not in stmt_table and `PRINT USING` is connected anyway.
    What a composite still needs is the ordinary bar: an authored form list and a
    row per form. `ON KEY`, `ON STOP` and `ON STRIG` need a key or a trigger
    pressed, and `INPUT$` needs its console form implemented; none of that is an
    instrument problem."""
    try:
        import kwforms
    except ImportError:
        return []
    names = sorted(kwforms.subject_names())
    if not names:
        return []
    kwset = set(kws)
    ev = kwsweep_evidence(kws) if evidence is None else evidence
    forms = kwsweep_forms(kws) if forms is None else forms
    conn = knife_connected() if conn is None else conn
    awarded = tier1_statements(names, conn, forms, kws)
    out = ["", "## Composite and channel statements", "",
           "**First-class statements, counted in the STATEMENT denominator** "
           "(Joost, 2026-09-14: *\"why not? They should have the same TIER and "
           "tests\"*). Each has its own forms, its own N and its own tier, on the "
           "same bar as a keyword. The earlier exclusion was a PRESENTATION worry "
           "\u2014 that splitting `ON` into eight would inflate the count by "
           "renaming \u2014 and that is not a reason to measure the wrong thing: "
           "`ON ERROR GOTO` is ONE statement made of THREE tokens, so a TOKEN "
           "count says `ON` is one thing to get right when it is eight.", "",
           "\U0001f52a **CONNECTEDNESS COMES FROM THE CUT THE STATEMENT'S OWN ROW "
           "RESPONDS TO**, not from a token of its own. Cutting `ON`'s dispatch "
           "entry makes `ongoto` go red, and that row's subject is `ON GOTO`. "
           "`PRINT USING` can be connected NO OTHER WAY \u2014 `USING`'s token is "
           "not in `stmt_table` to cut.", "",
           "| statement | reached | forms | rows agree | what is missing |",
           "|---|---|---|---|---|"]
    for n in names:
        need = kwforms.forms_for(n)
        seen = sorted(forms.get(n, set()))
        agree = ev.get(n) or "\u2014"
        miss = []
        if not need:
            miss.append("no authored form list (UNRATED)")
        else:
            gap = [f for f in need if f not in seen]
            if gap:
                miss.append("missing " + " ".join(gap))
        if n not in conn:
            miss.append("not knife-proven CONNECTED")
        # a composite gets the same status vocabulary as a keyword
        reached = (STATUS["COVERED"][0] if n in awarded
                   else STATUS["GAP"][0] if need and not seen
                   else STATUS["PARTIAL"][0] if need and n in conn
                   else STATUS["UNPROVEN"][0])
        nf = "%d/%d" % (len(seen), len(need)) if need else "\u2014"
        out.append("| `%s` | %s | %s | %s | %s |"
                   % (n, reached, nf, agree, "; ".join(miss) or "\u2014"))
    return out


def fmt_markdown(its, kws, evidence=None, t3=None, connected=None, forms=None,
                 kwtime=None, t6=None, kwram=None):
    """Injectable (`evidence`, `t3` and the pins) so the selftest does not read the
    live build/kwsweep-verdicts.json."""
    """The same table as a document -- the go-public status page in embryo.

    Joost, 2026-09-10: *"this table will also be very valuable if we eventually
    go public, because if we wait till everything is 100% correct that will be a
    _long_ time."* One source, two renderings; the honesty footer travels with
    both.
    """
    # Bound before the document is built, because the denominator section prints
    # counts derived from them.
    kt = keyword_tiers(its, kws, evidence)
    t3 = kwsweep_t3(kws) if t3 is None else t3
    conn = knife_connected() if connected is None else connected
    # `forms` before `t1`: tier1_keywords would otherwise fetch them live and read
    # the pin the selftest made injectable to avoid.
    forms = kwsweep_forms(kws) if forms is None else forms
    t1 = {kw for kw in tier1_keywords(kws, conn, forms)
          if not blocks_tier1(kt.get(kw))}
    nobare = no_bare_form()
    parts = particles()
    refuses = refuse_only()
    # Injectable for the same reason `evidence`/`t3` are: reading
    # `build/kwsweep-verdicts.json`, which a run of tools/run_gates.py deletes in its build step,
    # made the selftest pass at the prompt and fail in the battery on the same
    # bytes.
    del PIN_NOTES[:]
    t2, t5 = kwtime_rungs(kws) if kwtime is None else kwtime
    t6 = t6_keywords(kws, kwsweep_t6_cover(kws)) if t6 is None else t6
    t4, t4c = kwram_rungs(kws) if kwram is None else kwram

    out = ["# zerobas — priority-tier status", "",
           "Generated by `make tiers-md` from the `🎚️` tag on every open "
           "`TODO.md` item and the keyword table `basic/kwtable.inc` (plus the keywords "
           "filed as missing). Regenerate; never edit.", ""]
    out += [f"> ⏱ {n}." for n in PIN_NOTES] + ([""] if PIN_NOTES else [])
    out += [
           "| tier | meaning | open items |", "|---|---|---|"]
    # The tier 1 bar is "works correctly in the happy path", or, for the words with
    # no happy path on an MSX1 (`SET`, `IPL`, `CMD`, `ATTR$`, `CALL`), in the
    # normal failing path.
    meaning = {"TIER 1": "works correctly in the happy path — or, where there is "
                         "no happy path, in the normal failing path",
               "TIER 2": "works in reasonable time",
               "TIER 3": "handles the most common error situations",
               "TIER 4": "matches the reference's RAM usage",
               "TIER 5": "faster than or on par with the reference",
               "TIER 6": "handles every error situation correctly"}
    counts = dict(summary(its))
    for t in TIERS:
        out.append(f"| {t} | {meaning[t]} | {counts.get(t, 0)} |")
    out += ["", f"{len(its)} open items in all; {sum(counts.get(c, 0) for c in CLASSES)} are "
            "apparatus, ROM budget, standing rulings or other (not keyword work).", "",
            "## Two denominators, and which question each answers", "",
            "**TOKEN \u2014 %d** (`basic/kwtable.inc`): is every token in the table "
            "implemented? That is what the per-keyword sections below count.\n"
            # The exclusion list is generated from kwforms.NO_BARE_FORM, so the prose
            # cannot disagree with the code that computes the number.
            "**STATEMENT \u2014 %d**: how much of the LANGUAGE works? The %d "
            "keywords that have a bare statement form (%s do not, and would "
            "double-count against their own "
            "composites) plus the %d composite and channel statements. "
            "\U0001f39a\ufe0f REFINED BY JOOST 2026-09-17: a word with NO happy path is "
            "counted here and barred on its NORMAL FAILING path instead -- "
            "`SET`, `IPL`, `CMD`, `ATTR$` and `CALL` refuse on sight, and "
            "refusing with the reference's own error IS getting their whole "
            "behaviour right. "
            "**%d of them have reached TIER 1.**\n\n"
            "\u2702\ufe0f SYNTAX PARTICLES ARE OUT (Joost, 2026-09-14: *\"Drop them and "
            "mark them\"*). `THEN`, `ELSE`, `TO`, `STEP` and `OFF` appear only "
            "INSIDE another statement and have nothing of their own to get right, "
            "so they are counted as TOKENS and marked in the table rather than "
            "inflating the statement count with things a user cannot write. "
            "(`AS` is not in this tree's table at all.)\n"
            "\U0001f6ab REFUSE-ON-SIGHT WORDS ARE IN, AND THIS PARAGRAPH USED TO "
            "SAY THEY WERE OUT. `SET`, `IPL`, `CMD`, `ATTR$` and `CALL` answer "
            "ERR 5 on BOTH references \u2014 they are tokenised and then refused. "
            "On 2026-09-14 that removed them, reasoning that a bar reading "
            "\"refuses correctly\" would be a TIER 6 reading wearing a TIER 1 "
            "label; Joost's 2026-09-17 refinement answers exactly that \u2014 TIER "
            "6 (then numbered 5) is EVERY error situation, while for these words the refusal is "
            "the ONLY path there is, so it is the normal one. `SET`, `IPL` and "
            "`CMD` have reached it; `ATTR$` and `CALL` have not, and cannot be "
            "knife-proven CONNECTED at all \u2014 there is no handler to cut.\n"
            "\u26a0\ufe0f THE OPERATORS STAY, MARKED. `AND OR NOT XOR EQV IMP MOD` are "
            "never statements either, but unlike a particle each HAS BEHAVIOUR OF "
            "ITS OWN worth tiering \u2014 `A AND B` has a truth table to get right and "
            "`THEN` has nothing."
            % (len(kws), len(statements(kws)),
               # Must match `statements()`, or the sentence stops adding up: the
               # refuse-only words are in the denominator, so they are not subtracted.
               len(set(kws) - set(no_bare_form()) - set(particles())),
               _nobare_prose(),
               len(composite_names()),
               len(tier1_statements(statements(kws), conn, forms, kws))), "",
            ] + _entry_section(its) + [
            "## Every keyword and its status", "",
            "🚩 **`TIER n` IN THIS DOCUMENT ALWAYS MEANS AN *ITEM\'S* "
            "PRIORITY — never a rung a keyword has climbed.** A keyword has a "
            "STATUS. The two were one ordinal scale until 2026-09-23 (Joost: "
            "*\"I have a feeling this TIER ranking is confusing\"*), and it was: "
            "`TIER 2` on an item means *a defect is filed at the reasonable-time "
            "rung*, while on a keyword it read as *it has reached reasonable "
            "time* — the same token in near-opposite senses. Eleven of the "
            "fifteen buckets were all called `TIER 0`, which is why this section "
            "used to open by declaring that every keyword was TIER 0 anyway, "
            "twelve lines above a row awarding TIER 1 to 139 of them.", "",
            "⚠️ **A STATUS IS NOT AN ATTAINMENT EITHER.** `🟢 COVERED` means "
            "*nothing is known against it*: the forms that were authored have "
            "agreeing rows and no TIER 1 item is filed. It does NOT mean the "
            "keyword is verified — that needs BREADTH (rows covering a verb\'s "
            "real forms) and NON-VACUITY (a mutation check showing those rows go "
            "red if it breaks), and neither has been demonstrated for any "
            "keyword.", "",
            "| status | what it means | n | keywords |", "|---|---|---|---|"]
    groups = defaultdict(list)
    for kw in kt:
        st, _ = status_of(kt, kw, t3, conn, t1, nobare, parts, refuses, forms)
        groups[st].append(kw)
    for st in STATUS_ORDER:
        if not groups[st]:
            continue
        out.append("| %s | %s | %d | %s |"
                   % (STATUS[st][0], STATUS[st][1], len(groups[st]),
                      " ".join(f"`{k}`" for k in sorted(groups[st]))))
    # What is still missing: the ticks per rung show how much of the ladder has
    # been climbed, and the zeroes are work the status column does not show.
    out += ["", "### What has been PROVEN, per rung", ""]
    if KNIFE_AGE:
        out += [f"Knife connectedness was measured on an earlier build ({KNIFE_AGE['measured_rev']}); the knife's "
                "scope (the rows, the cut rules, the keyword set, the dispatch tables) has not changed since.", ""]
    out += ["| rung | what a tick requires | keywords proving it |",
            "|---|---|---|"]
    _req = {"T1": "every authored FORM has an agreeing row, and knife-proven CONNECTED",
            "T2": "every authored FORM has a SUPPORTED row whose test program `make kwtime` timed completing within 10× the VG-8020's time (Joost, 2026-09-24)",
            "T3": "a `PROVES-T3:` row: a COMMON ERROR situation scored against the reference — or T6 ticked, which proves every error the reference raises and so the common ones (Joost, 2026-09-29); `T3∅` = declared NOT APPLICABLE, the keyword has no common error to prove (REM END STOP CLS LLIST, Joost 2026-09-29)",
            "T4": "for EVERY authored form, a SUPPORTED row that `make kwram` rated PASS on (a) FREE MEMORY — FRE(0)/FRE(\"\") move by the same amount — and (b) ADDRESSES — the same set of documented work-area cells ($F380..) written, each ending on the same value; (c) ECONOMY, cells written zerobas ÷ reference, is shown beside it and never ticked (row type ruled by Joost 2026-09-30; the rung, derived from the whole-RAM-map comparison vs the VG-8020, 2026-09-24)",
            "T5": "⚪ NO BAR YET — the KEYWORD ALONE: zerobas ÷ VG-8020 over each row minus a same-length twin without the keyword's statement (worst row; a function's reading includes its carrying statement, and a twin whose line the deletion empties runs one `REM` dispatch in its place on both sides; `~` = not isolatable, or a ratio whose two differences leave it wider than ±25 %), shown in the cell and never ticked (Joost, 2026-09-24)",
            "T6": "for EVERY authored form, one SUPPORTED `PROVES-T6:<code>` row per error the REFERENCE raises for that form (the measured set in `tools/kwerrset.py`), matched in code AND line; knife-proven CONNECTED (Joost, 2026-09-27)"}
    _prov = {r: 0 for r in RUNGS}
    for kw in kws:
        p = proven_rungs(kw, forms.get(kw, set()), kw in conn, t3, t2,
                         blocks_tier1(kt.get(kw)), t6, t4)
        for r in RUNGS:
            _prov[r] += bool(p[r])
    for r in RUNGS:
        extra = (" (the keyword alone is MEASURED for %d, `~` for %d more; "
                 "T5 never ticks)" % (sum(v is not None for v in t5.values()),
                                      sum(v is None for v in t5.values()))
                 if r == "T5" else
                 " (economy measured for %d)" % len(t4c) if r == "T4" else "")
        out.append("| %s | %s | **%d** of %d%s |"
                   % (r, _req[r], _prov[r], len(kws), extra))
    # The ladder, which the per-rung count cannot show: a T3 tick above a missing
    # T2 is counted in the T3 row but reaches nothing here.
    _lvl = {}
    for kw in kws:
        n = ladder_level(proven_rungs(kw, forms.get(kw, set()), kw in conn, t3, t2,
                                      blocks_tier1(kt.get(kw)), t6, t4))
        _lvl[n] = _lvl.get(n, 0) + 1
    out += ["", "### Level reached — the ladder (Joost, 2026-09-24)", "",
            "A keyword's LEVEL is its highest UNBROKEN run of proven rungs from "
            "T1: `T1✓ T2— T3✓` is level 1. A rung proven above a gap is evidence "
            "banked, not a level reached. ⚠️ T5 (speed) has no bar yet, so it "
            "is shown as a measured ratio and never ticked — no keyword can pass "
            "level 4 until one is set.", "",
            "| level | keywords |", "|---|---|"]
    for n in range(len(RUNGS) + 1):
        out.append("| %d | **%d** |" % (n, _lvl.get(n, 0)))
    out += ["", FOOTER, "", "### Alphabetical", "",
            "🎚️ **TWO COLUMNS, TWO QUESTIONS.** *known against* is what is "
            "FILED or what the sweep SEES. *proven* is what has been positively "
            "DEMONSTRATED by a declared, scored row. A keyword can read "
            "`🟢 NO KNOWN GAP` and still have proven almost nothing — which is "
            "the normal case here, and was invisible until 2026-09-23.", "",
            "| keyword | known against | proven | evidence |",
            "|---|---|---|---|"]
    # One call, not a long chain of arms that each printed their own sentence and
    # drifted apart; a status plus evidence columns cannot, since the open-item
    # count is a column.
    for kw in sorted(kws):
        st, ev = status_of(kt, kw, t3, conn, t1, nobare, parts, refuses, forms)
        pr = proven_cell(kw, forms.get(kw, set()), kw in conn, t3, t2, t5,
                         blocks_tier1(kt.get(kw)), t6, t4, t4c)
        out.append(f"| `{kw}` | {STATUS[st][0]} | {pr} | {ev} |")

    out += _composite_section(kws, evidence, conn, forms)
    out += ["",
            "## Open items, keyword first", "",
            "| keyword | tier | who | what is open | TODO.md id |", "|---|---|---|---|---|"]
    kwset = set(kws)

    rows = []
    for it in its:
        if base_tier(it["tier"]) in TIERS:
            k = item_keywords(it, kwset)
            rows.append((TIERS.index(base_tier(it["tier"])), k[0] if k else "~", it["line"], it, k))
    rows.sort(key=lambda r: r[:3])
    for _, _, _, it, k in rows:
        kw = ", ".join(f"`{x}`" for x in k) or "—"
        w = what_is_open(it).replace("|", "\\|")
        bid = it.get("id")
        if bid is None:   # a block boundary the two parsers disagree on: say so loudly
            sys.exit(f"tier_table: no todo_inventory block starts at {where(it['line'])}")
        out.append(f"| {kw} | {base_tier(it['tier'])} | {it['marker']} | {w} | {bid} |")
    return "\n".join(out) + "\n"


def _entry_section(its):
    """The BDOS rows (tools/entry_table.py), ahead of the keyword rows: the entry
    points outrank BASIC."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import entry_table
    return (entry_table.fmt_markdown(its).splitlines() + [""]
            + entry_table.fmt_disk_markdown().splitlines() + [""]
            + entry_table.fmt_bios_markdown().splitlines() + [""])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--keywords", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--markdown", action="store_true",
                    help="the same table as a document (status page)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--allow-no-pin", action="store_true",
                    help="render --markdown even with no kwsweep pin (the "
                         "evidence columns will be empty and WRONG)")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    its = items(todo_items.full_text())
    faults = tag_faults(its)
    if faults:
        print("\U0001f534 tier_table: %d open item(s) cannot be tiered" % len(faults))
        for f in faults:
            print("   ", f)
        return 2
    kws = keywords()
    if a.markdown:
        # Refuse rather than render from a pin that isn't there (see `pin_rows`): the
        # document is mostly evidence columns, and without the pin it is a confident
        # table of nothing that would pass every gate.
        n, why = pin_rows()
        if not n and not a.allow_no_pin:
            print("\U0001f534 tier_table --markdown REFUSES: the kwsweep pin is "
                  "unusable (%s).\n   The evidence columns come from it, so the "
                  "document would claim every keyword has no row.\n   Run `make "
                  "kwsweep` first, or pass --allow-no-pin if you really want the "
                  "item half alone." % why, file=sys.stderr)
            return 2
        sys.stdout.write(fmt_markdown(its, kws))
        return 0
    print("PRIORITY TIERS — open items in TODO.md (recounted now, never quoted)\n")
    for t, n in summary(its):
        print(f"  {t:10} {n:3}")
    nest = nested_open(todo_items.full_text())
    if nest:
        # The message says what `nested_open` checks: every indented `- [ ]` line,
        # because the top-level scans cannot see inside a block, so they are
        # reported, never filtered.
        print(f"  \u26a0\ufe0f {len(nest)} NESTED open checkbox(es) -- the top-level "
              "tier/marker scans cannot see inside a block, so these are reported "
              "in full, never filtered. Read them: a keyword one of them names is "
              "NOT 'no known gap':")
        for ln, head in nest:
            print(f"       {where(ln)}  {head}")
    print(f"  {'open':10} {len(its):3}    keywords: {len(kws)} "
          f"({len(kwtable_keywords())} in kwtable.inc + {len(kws) - len(kwtable_keywords())} filed as missing)")
    if a.keywords:
        print("\nEVERY KEYWORD, by the tier it has reached (from the open gaps):\n")
        print(fmt_keywords(its, kws))
    else:
        print(fmt_items(its, kws, tiers_only=not a.all))
        if not a.all:
            print(f"\n({sum(1 for it in its if base_tier(it['tier']) not in TIERS)} "
                  "APPARATUS/BUDGET/STANDING/OTHER items hidden — `--all` shows them; "
                  "`--keywords` for the per-keyword view)")
    return 0


def selftest():
    fake = """## Open — x
- [ ] 🔴 **`LOF` RETURNS −256 FOR A BIG FILE — and `PUT#1,255`
      extends it.** see also `CLEAR` in passing.
      🎚️ TIER 1 — happy path: `LOF` and `PUT#1,255`
      🤖 AUTONOMOUS — x.
- [ ] ⚠️ **A GATE THING** the word AND and KEY appear here unbackticked.
      🎚️ APPARATUS — gates
      🙋 NEEDS-JOOST — y.
- [ ] 🔴 **NESTED `DEF FN` DEPTH**
      🎚️ TIER 5 — depth
      ~~🙋 NEEDS-JOOST — old~~
      🤖 AUTONOMOUS — z.
- [ ] **UNTAGGED ONE**
      🤖 AUTONOMOUS — q.
## Next
- [ ] **NOT IN OPEN SECTION BUT STILL AN ITEM**
      🎚️ TIER 3 — e
      🤖 AUTONOMOUS — w.
"""
    its = items(fake)
    ok = True
    def arm(name, cond):
        nonlocal ok
        print(f"{'PASS' if cond else 'FAIL'}  {name}")
        ok = ok and cond
    arm("S1 five open items parsed", len(its) == 5)
    arm("S2 tiers read from the 🎚️ line", [it["tier"] for it in its] ==
        ["TIER 1", "APPARATUS", "TIER 5", "UNTAGGED", "TIER 3"])
    arm("S3 a struck marker is not the marker", its[2]["marker"] == "🤖")
    arm("S4 headline spans lines and drops the bold", its[0]["head"].startswith("🔴 `LOF` RETURNS −256"))
    kws = ["LOF", "PUT", "AND", "KEY", "DEF", "FN", "ZZZ", "CLEAR"]
    g = kw_gaps(its, kws)
    arm("S5 backticked keywords map to their item's tier", g.get("LOF") == {("TIER 1", 2)} and g.get("PUT") == {("TIER 1", 2)})
    # The grammar and the names are two places; a renumber that updated only the
    # names left items parsing as untagged.
    arm("S5b TIER 6 parses as a tier (the grammar, not just the name table)",
        TAG.match("      🎚️ TIER 6 — every error situation") is not None)
    arm("S5c NEGATIVE: TIER 7 does NOT parse, so the range is a real bound",
        TAG.match("      🎚️ TIER 7 — invented") is None)
    arm("S5d every name in TIERS is one the grammar accepts",
        all(TAG.match(f"      🎚️ {t} — x") for t in TIERS))
    arm("S6 `DEF FN` yields both keywords", g.get("DEF") == {("TIER 5", 9)} and g.get("FN") == {("TIER 5", 9)})
    arm("S7 unbackticked English words (AND, KEY) do NOT match", "AND" not in g and "KEY" not in g)
    # A keyword with nothing known about it is UNPROVEN, and needs no sentence
    # explaining that the bucket is not a tier.
    _fk = fmt_keywords(its, kws, evidence={}, t3=set(), connected=set(), forms={})
    arm("S8 a keyword with no item is absent from gaps, present in the footer",
        "ZZZ" not in g
        and any(l.startswith(STATUS["UNPROVEN"][0]) and "ZZZ" in l
                for l in _fk.split("\n"))
        and _fk.split("\n")[-1].startswith("8 keywords"))
    # The text emitter must not label anything TIER 0 either; S14 covers the
    # markdown, and without this the two halves could drift apart.
    arm("S8b NEGATIVE: the text summary carries no TIER 0 bucket",
        "TIER 0" not in _fk)
    # A rung is ticked by a declared, scored row and by nothing else, least of all
    # by silence.
    _pr = lambda **kw: proven_rungs(kw.pop("k", "LOCATE"), kw.pop("f", set()),
                                    kw.pop("c", False), kw.pop("t", set()))
    arm("S36 T1 needs its forms AND connectedness",
        proven_rungs("LOF", {"length"}, True, set())["T1"])
    arm("S36b NEGATIVE: an agreeing row that is NOT connected proves no rung",
        not proven_rungs("LOF", {"length"}, False, {"LOF"})["T1"]
        and not proven_rungs("LOF", {"length"}, False, {"LOF"})["T3"])
    arm("S36c NEGATIVE: a MISSING form leaves T1 unproven",
        not proven_rungs("LOF", set(), True, set())["T1"])
    arm("S36d T3 needs a PROVES-T3 row",
        proven_rungs("LOF", {"length"}, True, {"LOF"})["T3"]
        and not proven_rungs("LOF", {"length"}, True, set())["T3"])
    # T6✓ implies T3✓: every reference error covers the common ones. The negative
    # keeps the connectedness rule for it too.
    arm("S36za T6 ticks T3 with no PROVES-T3 row",
        proven_rungs("LOF", {"length"}, True, set(), t6={"LOF"})["T3"])
    arm("S36zb NEGATIVE: a T6 cover that is NOT connected ticks no T3",
        not proven_rungs("LOF", {"length"}, False, set(), t6={"LOF"})["T3"])
    # A declared not-applicable T3 counts for the ladder and renders as T3∅, never
    # as a measured tick.
    arm("S36zc a T3_NA keyword ticks T3 and renders it as T3∅",
        proven_rungs("REM", set(), True, set())["T3"]
        and "T3∅" in proven_cell("REM", set(), True, set()))
    arm("S36zd NEGATIVE: a keyword NOT declared, with no row and no T6, ticks no T3",
        "REM" in T3_NA and "LOF" not in T3_NA
        and not proven_rungs("LOF", {"length"}, True, set())["T3"])
    # A proving row type added for a rung that has none must be a deliberate act
    # with its own definition of what the row proves, not a side effect.
    arm("S36f the ladder stops at the first gap",
        ladder_level({"T1": True, "T2": False, "T3": True, "T4": False, "T5": False, "T6": False}) == 1)
    arm("S36g NEGATIVE: no T1 is level 0 whatever is above it",
        ladder_level({"T1": False, "T2": True, "T3": True, "T4": True, "T5": True, "T6": True}) == 0)
    arm("S36h an unbroken run counts every rung",
        ladder_level({r: True for r in RUNGS}) == len(RUNGS))
    arm("S36e NEGATIVE: T5 cannot be ticked — it has no bar; and T4 ticks ONLY from "
        "a kwram proof (flipped DELIBERATELY 2026-09-24 for T2, `kwtime`, 2026-09-27 "
        "for T6, D-KWT6, and 2026-09-30 for T4, `kwram`)",
        not proven_rungs("LOF", {"length"}, True, {"LOF"}, {"LOF"},
                         t6={"LOF"}, t4={"LOF"})["T5"]
        and not proven_rungs("LOF", {"length"}, True, {"LOF"}, {"LOF"},
                             t6={"LOF"})["T4"])
    # T4: every authored form needs a SUPPORTED row that kwram rated PASS on (a) and
    # (b); (c) is shown, never ticked.
    _rsw = {"rom_fingerprint": "git=a main=1",
            "rows": {"absr": {"stmt": "PRINT ABS(-1)", "form": "magnitude",
                              "verdict": "SUPPORTED"}}}
    _rm = lambda a, b, c=0.8, fp="git=b main=1": {"rom_fingerprint": fp, "rows": {
        "absr": {"a": a, "b": b, "c": c}}}
    _t4, _t4c = kwram_rungs(["ABS"], sweep=_rsw, ram=_rm("PASS", "PASS"))
    arm("S36zf T4 ticks when (a) and (b) pass for every form, and shows (c)",
        _t4 == {"ABS"} and _t4c["ABS"][0] == 0.8
        and "T4✓ 0.8×" in proven_cell("ABS", {"magnitude"}, True, set(), t4=_t4, t4c=_t4c))
    arm("S36zg NEGATIVE: a (b) FAIL is no T4, and the ratio is still shown",
        kwram_rungs(["ABS"], sweep=_rsw, ram=_rm("PASS", "FAIL", 2.1))[0] == set()
        and "T4— 2.1×" in proven_cell("ABS", {"magnitude"}, True, set(),
                                      t4c=kwram_rungs(["ABS"], sweep=_rsw,
                                                      ram=_rm("PASS", "FAIL", 2.1))[1]))
    arm("S36zh NEGATIVE: an UNRATED (a) is no T4 -- silence is not a tick",
        kwram_rungs(["ABS"], sweep=_rsw, ram=_rm("UNRATED", "PASS"))[0] == set())
    # A kwram pin from another build is used and the sheet says so.
    del PIN_NOTES[:]
    try:
        kwram_rungs(["ABS"], sweep=_rsw, ram=_rm("PASS", "PASS", fp="git=b main=2"))
        _refused = False
    except SystemExit:
        _refused = True
    arm("S36zi a kwram pin from another build is USED, with ONE dated note naming "
        "its commit", not _refused and len(PIN_NOTES) == 1 and "commit b" in PIN_NOTES[0])
    del PIN_NOTES[:]
    kwram_rungs(["ABS"], sweep=_rsw, ram=_rm("PASS", "PASS"))
    arm("S36zi NEGATIVE: a pin from the SAME build adds no note", PIN_NOTES == [])
    # T6 ticks only on a full cover of a measured set.
    _es = {"LOF": {"length": frozenset({5, 13})}}
    _ff = lambda kw: ("length",) if kw == "LOF" else ()
    _t6 = lambda cov, es=_es: t6_keywords(["LOF"], cov, es, _ff)
    arm("S36t T6 ticks when every (form, code) of the measured set is covered",
        _t6({"LOF": {"length": {5, 13}}}) == {"LOF"}
        and proven_rungs("LOF", {"length"}, True, set(), t6={"LOF"})["T6"])
    arm("S36u NEGATIVE: one reference error with no row withholds T6",
        _t6({"LOF": {"length": {5}}}) == set())
    arm("S36v NEGATIVE: a keyword with NO measured set is unrated, not satisfied",
        _t6({"LOF": {"length": {5, 13}}}, es={}) == set())
    arm("S36w NEGATIVE: an authored form missing from the set leaves it unrated",
        t6_keywords(["LOF"], {"LOF": {"length": {5}}},
                    {"LOF": {"length": frozenset({5})}},
                    lambda kw: ("length", "other")) == set())
    arm("S36x NEGATIVE: a zero denominator proves nothing",
        _t6({"LOF": {"length": set()}}, es={"LOF": {"length": frozenset()}}) == set())
    _pinr = lambda subj: {"rows": {"r": {"verdict": "SUPPORTED", "weak": False,
                                         "proves": "T6", "t6code": 1, "form": "bare",
                                         "stmt": "for i=1 to 2:next j",
                                         "subject": subj}}}
    arm("S36z a T6 row is attributed by its DECLARED SUBJECT (NEXT behind FOR); "
        "NEGATIVE: undeclared it reads as FOR, never guessed as NEXT",
        kwsweep_t6_cover(["FOR", "NEXT"], pin=_pinr("NEXT")) == {"NEXT": {"bare": {1}}}
        and "NEXT" not in kwsweep_t6_cover(["FOR", "NEXT"], pin=_pinr(None)))
    arm("S36y NEGATIVE: T6 needs the knife (not CONNECTED -> no tick)",
        not proven_rungs("LOF", {"length"}, False, set(), t6={"LOF"})["T6"])
    arm("S36s NEGATIVE: an open TIER 1 item withholds T1 even with every form "
        "and the knife (PAINT's hang, D-T1BLOCK)",
        proven_rungs("LOF", {"length"}, True, set())["T1"]
        and not proven_rungs("LOF", {"length"}, True, set(), t1_blocked=True)["T1"])
    arm("S36i T2 ticks only for a keyword kwtime proved",
        proven_rungs("LOF", {"length"}, True, set(), {"LOF"})["T2"]
        and not proven_rungs("LOF", {"length"}, True, set(), set())["T2"])
    _fp = "git=a main=1"
    _sw = {"rom_fingerprint": "git=b main=1", "rows": {
        "abs": {"verdict": "SUPPORTED", "weak": False, "form": "magnitude",
                "stmt": "a=abs(-5)", "subject": None}}}
    _pad = {f"pad{i}": {"status": "OK", "ratio": 1.0} for i in range(100)}
    def _tm(st, ratio, alone_=None):
        return {"rom_fingerprint": _fp, "rows": dict(
            _pad, abs={"status": st, "ratio": ratio,
                       "alone": ratio if alone_ is None else alone_})}
    _t2, _t5 = kwtime_rungs(["ABS"], sweep=_sw, timing=_tm("OK", 0.98))
    arm("S36j an OK row within 10x proves T2, and its ratio is T5's reading "
        "(the git revision alone does not refuse the join)",
        _t2 == {"ABS"} and abs(_t5["ABS"][0] - 0.98) < 1e-9)
    _t2, _t5 = kwtime_rungs(["ABS"], sweep=_sw, timing=_tm("SLOW", 20.0))
    arm("S36k NEGATIVE: a keyword 20x slower does NOT tick T2 -- and its ratio still shows",
        _t2 == set() and _t5["ABS"][0] == 20.0)
    _t2, _t5 = kwtime_rungs(["ABS"], sweep=_sw, timing=_tm("UNTIMEABLE", None))
    arm("S36l NEGATIVE: an UNTIMEABLE row is silence, not a tick", _t2 == set() and _t5 == {})
    del PIN_NOTES[:]
    try:
        _t2m, _ = kwtime_rungs(["ABS"], sweep=_sw,
                               timing=dict(_tm("OK", 1.0), rom_fingerprint="git=a main=9"))
        _refused = False
    except SystemExit:
        _t2m, _refused = set(), True
    arm("S36m a timing pin from a DIFFERENT build is USED and NOTED (daily sweeps, "
        "Joost 2026-10-13)", not _refused and _t2m == {"ABS"} and len(PIN_NOTES) == 1)
    del PIN_NOTES[:]
    _t2, _t5 = kwtime_rungs(["ABS"], sweep=_sw, timing=_tm("OK", 0.47, 1.76))
    arm("S36o T5 is the KEYWORD ALONE, not the whole row (PAINT's 0.47 vs 1.76)",
        _t2 == {"ABS"} and abs(_t5["ABS"][0] - 1.76) < 1e-9
        and _t5["ABS"][1] == "magnitude")
    arm("S36q the T5 cell NAMES the worst form (WIDTH's two effects, Joost 09-24)",
        "T5 45× text-width" in proven_cell("LOF", {"length"}, True, set(), set(),
                                           {"LOF": (45.0, "text-width")}))
    _tmn = _tm("OK", 0.9)
    _tmn["rows"]["abs"]["alone"] = None
    _t2, _t5 = kwtime_rungs(["ABS"], sweep=_sw, timing=_tmn)
    arm("S36p NEGATIVE: a timed row that cannot isolate the keyword shows `~`, "
        "never the whole-row ratio",
        _t5 == {"ABS": None}
        and "T5 ~" in proven_cell("ABS", {"magnitude"}, True, set(), set(), _t5))
    try:
        check_kwsweep_pin({"rows": {"abs": {}}})
        _partial_refused = False
    except SystemExit:
        _partial_refused = True
    _full = {"rows": {f"r{i}": {} for i in range(KWSWEEP_FLOOR)}}
    arm("S36r NEGATIVE: a PARTIAL kwsweep pin (an --only run) is REFUSED, not drawn "
        "-- and a full-sized one passes", _partial_refused
        and check_kwsweep_pin(_full) is _full)
    arm("S36n T5 shows a RATIO in the cell and never a tick, even at 0.5x",
        "T5 0.5×" in proven_cell("LOF", {"length"}, True, set(), {"LOF"}, {"LOF": 0.5})
        and "T5✓" not in proven_cell("LOF", {"length"}, True, set(), {"LOF"}, {"LOF": 0.5}))
    arm("S9 summary counts UNTAGGED separately", ("UNTAGGED", 1) in summary(its))
    arm("S11 a keyword named only in the BODY does not count", "CLEAR" not in g)
    arm("S10 the real kwtable parses to 150+ keywords", len(kwtable_keywords()) >= 150)
    arm("S23 a nested `- [ ]` is reported with its line, a top-level one is not",
        nested_open("- [ ] top\n      - [ ] **inner** x\n- [x] done\n") == [(2, "**inner** x")])
    landed = [k for k in KNOWN_MISSING if k in kwtable_keywords()]
    arm("S12 no KNOWN_MISSING keyword has landed in kwtable.inc (else delete it from the list)"
        + (f" -- LANDED: {landed}" if landed else ""), not landed)
    arm("S13 the denominator is kwtable + the missing set", len(keywords()) == len(kwtable_keywords()) + len(KNOWN_MISSING))
    its[2]["tag"] = "TIER 5 — depth (no single keyword)"
    arm("S16 a tag that says 'no single keyword' overrides a headline that names one",
        item_keywords(its[2], set(kws)) == [])
    its[2]["tag"] = "TIER 5 — `DIM` depth"
    arm("S17 a tag that declares a keyword wins over the headline's", item_keywords(its[2], set(kws + ["DIM"])) == ["DIM"])
    its[2]["tag"] = "TIER 5 — depth"
    arm("S18 a tag that declares nothing falls back to the headline", item_keywords(its[2], set(kws)) == ["DEF", "FN"])
    arm("S15 an item's keywords are sorted and the tier-kind prefix is stripped from its prose",
        item_keywords(its[0], set(kws)) == ["LOF", "PUT"] and what_is_open(its[0]) == "`LOF` and `PUT#1,255`")
    kt = keyword_tiers(its, kws, evidence={"ZZZ": "SUPPORTED", "AND": "DIVERGENT", "LOF": "SUPPORTED"})
    arm("S19 a keyword's reached tier is one below its worst open gap; no gap is None",
        kt["LOF"][:2] == (1, [2]) and kt["DEF"][:2] == (5, [9]) and kt["ZZZ"][:2] == (None, []))
    arm("S21 kwsweep evidence upgrades a no-gap keyword to reached-1, surfaces an unfiled gap, and never overrides an open item",
        reached_group(*kt["ZZZ"][::2]) == "kw1" and reached_group(*kt["AND"][::2]) == "kwgap"
        and reached_group(*kt["LOF"][::2]) == 1)
    arm("S22 a kwsweep row's keyword is the first keyword token of its statement",
        stmt_keyword("a=abs(-5)", {"ABS", "A"} - {"A"}) == "ABS" and stmt_keyword('a$=mid$("hi",1,1)', {"MID$"}) == "MID$"
        and stmt_keyword("A=1", {"ABS"}) is None)
    arm("S20 the full list names every keyword exactly once", sorted(kt) == sorted(kws))
    # The TIER 1 rule, and the three ways it must refuse.
    _need = set(__import__("kwforms").forms_for("PSET") or ())
    arm("S26 TIER 1 needs CONNECTED, every authored form, and no open item",
        tier1_status("PSET", _need, True, False)[0] is True
        and tier1_status("PSET", _need, False, False)[0] is False       # not connected
        and tier1_status("PSET", _need, True, True)[0] is False         # an open item
        and tier1_status("PSET", set(list(_need)[:-1]), True, False)[0] is False)
    arm("S27 a keyword with NO authored form list is UNRATED, never satisfied",
        tier1_status("ZZQNOSUCH", {"a", "b", "c"}, True, False) == (
            False, "UNRATED — no authored form list"))
    # The truthy-tuple trap: keyword_tiers' entry is `(tier, lines, evidence)` and
    # `(None, [], 'SUPPORTED')` is truthy, so testing `bool(entry)` marks every
    # keyword as carrying an open item.
    arm("S28 the open-item clause reads the tuple's FIRST element, not its truthiness",
        bool((None, [], "SUPPORTED")) is True
        and ((None, [], "SUPPORTED")[0] is not None) is False)
    # A row may declare the statement it is about, because derivation cannot see
    # `#` (punctuation) and `using "##"` never says PRINT. This uses the real
    # table, not the fixture `kws`: `known_subject` asks whether a name is scoreable.
    _kwset = set(kwtable_keywords())
    arm("S29 a DECLARED subject wins over the one derived from the crunch body",
        stmt_subject("input#1,a$", _kwset) == "INPUT"
        and stmt_subject("input#1,a$", _kwset, "INPUT #") == "INPUT #"
        and stmt_subject('using "##"', _kwset, "PRINT USING") == "PRINT USING")
    # A typo must not create a bucket nothing counts: adopting an unknown name would
    # move the row off its keyword and out of every tally. Refuse a degenerate input
    # rather than answer from it.
    arm("S30 a declared subject that names nothing scoreable is REFUSED, not adopted",
        stmt_subject('using "##"', _kwset, "PRINT USNIG") == "USING"
        and known_subject("PRINT USING", _kwset) is True
        and known_subject("PRINT #", _kwset) is True
        and known_subject("PRINT USNIG", _kwset) is False)
    # The statement denominator, and the selftests that keep it from drifting into
    # the token one.
    _st = statements(kws)
    arm("S31 the statement set is the keywords MINUS the bare-formless PLUS the "
        "composites, each exactly once",
        len(_st) == len(set(_st))
        and set(_st) == (set(kws) - set(no_bare_form())) | composite_names()
        and not (set(_st) & set(no_bare_form()))
        and composite_names() <= set(_st))
    # A composite can be awarded: the award must iterate composites, which are not
    # in the keyword table.
    arm("S32 a COMPOSITE can be awarded, and is refused for the same three reasons "
        "a keyword is",
        tier1_status("ON GOTO", {"index-goto"}, True, False)[0] is True
        and tier1_status("ON GOTO", {"index-goto"}, False, False)[0] is False
        and tier1_status("ON GOTO", {"index-goto"}, True, True)[0] is False
        and tier1_status("ON GOTO", set(), True, False)[0] is False)
    # Particles are tokens, never statements. This uses the real table: the fixture
    # holds no particles, so every clause would pass vacuously.
    _real = set(kwtable_keywords())
    arm("S33 every particle is in the TOKEN set and in NO case in the STATEMENT set",
        particles() <= _real
        and not (particles() & set(statements(_real)))
        and operators() <= set(statements(_real)))
    # An item at tier n blocks tier n, not tier n-1: reading "no open item" as "at
    # any tier" held 15 statements out of tier 1 on items that say nothing about the
    # happy path.
    arm("S34 only a TIER 1 item blocks TIER 1",
        blocks_tier1((1, [7], "SUPPORTED")) is True
        and blocks_tier1((3, [7], "SUPPORTED")) is False
        and blocks_tier1((4, [7], "SUPPORTED")) is False
        and blocks_tier1((5, [7], "SUPPORTED")) is False
        and blocks_tier1((None, [], "SUPPORTED")) is False
        and blocks_tier1(None) is False)
    # Asserts the positive: every refuse-only word is a statement and its bar is the
    # refusal, so an edit that quietly drops one out, or gives one another bar,
    # fails here. A guard that contradicts a ruling is the guard working; re-aim it,
    # never weaken it.
    arm("S35 every refuse-only word is in the TOKEN set AND in the "
        "STATEMENT set, barred on its refusal",
        refuse_only() <= _real
        and refuse_only() <= set(statements(_real))
        and not (refuse_only() & particles()))
    # LOF's only authored form is `length`; handing it in makes the rows below depend
    # on this fixture and not on whatever pin is on disk.
    md = fmt_markdown(its, kws, evidence={}, t3=set(), connected=set(),
                      forms={"LOF": {"length"}}, kwtime=(set(), {}), t6=set(), kwram=(set(), {}))
    _s14 = [("summary row",
             "| TIER 1 | works correctly in the happy path \u2014 or, where there "
             "is no happy path, in the normal failing path | 1 |" in md),
            # the LOF row reports its forms and whether it is knife-proven, as well
            # as its open item
            ("LOF row",
             "| `LOF` | \U0001f534 GAP | level 0 \u00b7 T1\u2014 T2\u2014 T3\u2014 T4\u2014 T5\u2014 T6\u2014 | "
             "knife \u2717 \u00b7 1/1 forms \u00b7 1 open, worst TIER 1 (%s) |" % _IDS[2] in md),
            ("ZZZ row",
             "| `ZZZ` | \u26aa UNPROVEN | level 0 \u00b7 T1\u2014 T2\u2014 T3\u2014 T4\u2014 T5\u2014 T6\u2014 | "
             "knife \u2717 \u00b7 no form list |" in md),
            # Negative control: `TIER 0` must not label a keyword or composite. This
            # is about cells, not mentions: the header and the honesty footer
            # legitimately explain the retired token.
            ("NEGATIVE: no row is labelled TIER 0", "| TIER 0 |" not in md),
            # a covered row still carries its open-item count; the count is a column,
            # so it cannot go missing
            ("NEGATIVE: no row claims 'no open item'", "no open item" not in md),
            # the ladder is its own column
            ("proven column header", "| keyword | known against | proven | evidence |" in md),
            ("the rung summary is printed", "### What has been PROVEN, per rung" in md),
            ("honesty footer", "not \"verified\"" in md),
            # the last column is the item's content-derived id, not its line
            ("open-items row", "| `LOF`, `PUT` | TIER 1 | 🤖 | `LOF` and `PUT#1,255` | %s |"
             % _IDS[2] in md),
            ("id, not line", str(_IDS.get(2)).startswith("T-"))]
    for _n, _c in _s14:
        if not _c:
            print("   S14 clause failed:", _n)
    arm("S14 markdown carries the summary, the keyword rows and the honesty footer",
        all(c for _, c in _s14))
    print("selftest:", "GREEN" if ok else "🔴 RED")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
