#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
r"""Gate: every open roadmap item carries exactly one pick-up marker.

The items live in todo/open/<id>.md and todo/done/<id>.md; TODO.md is the skeleton with
one stub line each (tools/todo_items.py). The gate reads `todo_items.full_text()`, the
single-file text rebuilt exactly, and `todo_items.locate()` turns a line of that text
back into the item file a finding is reported against (`todo/open/D-FOO.md:1`).
Fixture runs (--selftest) read the fixture file and report `line N`.

TODO.md's header states the invariant that every open item carries a pick-up marker
saying who has to be in the room. The earlier readout, `evidence/classify_open.py@3934b4f4d
--count`, counted a block as marked when any line starts with a marker emoji. Measured
against the rule below it reported 4 unmarked where there were 8: prose that merely
begins with the emoji counted as marked, and a `... / ...` pair splitting an item's two
halves counted as both buckets at once. Misfiling toward the autonomous bucket is the
expensive direction, and the loose rule scored such items into the tallies it printed.
Its totals also hid the error: two blocks carried a marker emoji twice, so 4 missing
and 2 double-counted netted to a plausible gap of 2.

## The rule

A pick-up marker is `<emoji> <NAME> —` at the start of a line, optionally `**`-bolded,
where the emoji and the NAME are the same bucket. Requiring the name separates a marker
from prose about a bucket; requiring the pairing rejects a scoreboard row such as a
`🙋 BLOCKED ON JOOST`. The separator may be `—` or `:`.

Other lines beginning with a marker emoji are fine: prose may mention a bucket. The gate
reports the gap between the two rules rather than policing it.

## What is a failure

  * an open block with no marker              -- unclassified is not autonomous
  * an open block with more than one bucket   -- ties go to the needs-Joost bucket; the
                                                 file has to say which, not both
  * the two denominators disagreeing          -- this file's block splitter vs
                                                 `tools/todo_inventory.py`; a second,
                                                 uncross-checked membership list drifts
  * one item ID heading more than one block
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import todo_items                                                # noqa: E402

# The vocabulary. STANDING is not a work bucket: it marks a ruling kept open so it
# stays visible. Such items are not pickable and must not be counted as autonomous.
BUCKETS = {
    "\U0001f916": "AUTONOMOUS",
    "\U0001f52d": "SCOUT-THEN-ASK",
    "\U0001f64b": "NEEDS-JOOST",
    "⛔": "BLOCKED",
    "\U0001f501": "STANDING",
}
PICKABLE = ("\U0001f916",)

MARKER = {
    m: re.compile(r"^[ \t]*" + m + r" \*{0,2}" + re.escape(n) + r"\*{0,2}[ ,]*[—:]", re.M)
    for m, n in BUCKETS.items()
}
# The loose rule, kept so the gate can print the gap rather than assert it away.
LOOSE = {m: re.compile(r"^[ \t]*" + m + r" ", re.M) for m in BUCKETS}

BLOCK_SPLIT = re.compile(r"\n(?=- \[[ x]\] )")
ITEM_ID = re.compile(r"\*\*~*(D-[A-Z0-9]+(?:-[A-Z0-9]+)*)\b")   # a suffixed ID is its own ID


def blocks(text):
    """Open top-level blocks, as (line number, text)."""
    out, pos = [], 0
    for b in BLOCK_SPLIT.split(text):
        line = text.count("\n", 0, pos) + 1
        pos += len(b) + 1
        if b.startswith("- [ ] "):
            out.append((line, b))
    return out


def inventory_open_count(text):
    """The other denominator, so the two cannot drift apart unnoticed.

    Real roadmap only: on a fixture todo_inventory.py would answer about the tree.
    Called with `todo_items.full_text()`; its `blocks(text=)` splitter runs in-process
    on the same text so it cannot read the skeleton (whose stub lines are `- [ ]`
    lines too, and would agree for the wrong reason).
    """
    try:
        import todo_inventory
    except Exception:
        return None
    return sum(1 for x in todo_inventory.blocks(text=text)
               if x["depth"] == 0 and x["state"] == "open")


def check(path=None, quiet=False):
    """path=None: the real roadmap (todo_items.full_text()); a path: a fixture."""
    real = path is None
    text = todo_items.full_text() if real else open(path, encoding="utf-8").read()
    # where a finding is: the item file (real) or the fixture's line
    where = ((lambda n: "%s:%d" % todo_items.locate(n)) if real
             else (lambda n: f"line {n:5d}"))
    bs = blocks(text)
    bad, tally, gap = [], {m: 0 for m in BUCKETS}, []

    for line, b in bs:
        head = b.splitlines()[0][6:86]
        hit = sorted(m for m, rx in MARKER.items() if rx.search(b))
        loose = sorted(m for m, rx in LOOSE.items() if rx.search(b))
        if loose != hit:
            gap.append((line, "".join(loose) or "-", "".join(hit) or "-", head))
        if not hit:
            bad.append((line, "NO MARKER", head))
        elif len(hit) > 1:
            bad.append((line, "MULTI " + "".join(hit) + " (ties go to 🙋)", head))
        else:
            tally[hit[0]] += 1

    # One item ID must head one block, open or closed: a duplicated span of well-formed
    # blocks is otherwise invisible to the per-block checks.
    seen = {}
    for m in re.finditer(r"(?m)^- \[[ x]\] .*$", text):
        idm = ITEM_ID.search(m.group(0))
        if idm:
            seen.setdefault(idm.group(1), []).append(text.count("\n", 0, m.start()) + 1)
    for iid, lines in seen.items():
        if len(lines) > 1:
            bad.append((lines[0], f"ITEM ID {iid} HEADS {len(lines)} BLOCKS ("
                                  + ", ".join(map(where, lines)) + ")", ""))

    inv = inventory_open_count(text) if real else None
    if inv is not None and inv != len(bs):
        bad.append((0, f"DENOMINATORS DISAGREE: this splitter {len(bs)}, "
                       f"todo_inventory.py {inv}", ""))
    if real:
        # third count: the item files themselves. A stub/file mismatch is reported in full by
        # todo-items-check; here it must not pass silently.
        n_files = sum(1 for it in todo_items.items() if it.is_open)
        if n_files != len(bs):
            bad.append((0, f"DENOMINATORS DISAGREE: this splitter {len(bs)}, "
                           f"todo/open/ stubs {n_files}", ""))

    if not quiet:
        print(f"{len(bs)} open blocks"
              + (f" (todo_inventory.py agrees: {inv})" if inv is not None else ""))
        for m, n in BUCKETS.items():
            print(f"  {m}  {n:<14s} {tally[m]:4d}"
                  + ("   <- the /loop picks from here" if m in PICKABLE else ""))
        if gap:
            print(f"\n{len(gap)} block(s) where a marker EMOJI appears without being a "
                  f"marker (informational -- prose may name a bucket):")
            for line, lo, ti, head in gap:
                print(f"  {where(line)}  emoji={lo:<10s} marker={ti:<10s} {head}")
    if bad:
        print("\n\U0001f534 UNCLASSIFIED OR AMBIGUOUS OPEN ITEM(S):")
        for line, why, head in bad:
            print(f"  {where(line) if line or not real else 'roadmap'}  {why}" + (f"  {head}" if head else ""))
        return 1
    return 0


# --- selftest ---------------------------------------------------------------
# Every arm is a fixture, never TODO.md: a selftest reading the live file goes green when the file is fixed and can never fail again.
OK_ONE = "- [ ] **X**\n      \U0001f916 AUTONOMOUS — a gate settles it.\n"
ARMS = [
    ("a marker in the disciplined shape passes", OK_ONE, 0),
    ("bolded and colon-separated forms pass",
     "- [ ] **X**\n      \U0001f64b **NEEDS-JOOST** — his call.\n"
     "- [ ] **Y**\n      ⛔ BLOCKED: no fixture.\n", 0),
    ("an unmarked open block fails",
     "- [ ] **X**\n      it says nothing about who.\n", 1),
    # Reverting MARKER to LOOSE makes this arm pass, so it proves the tightening.
    ("prose beginning with a marker emoji is NOT a marker",
     "- [ ] **X**\n      \U0001f52d **ONLY THE DECISION IS LEFT** — spend 7 B?\n", 1),
    ("a mismatched emoji/name pair is not a marker",
     "- [ ] **X**\n      \U0001f64b BLOCKED ON JOOST — 7 rows\n", 1),
    ("two buckets in one block fail",
     "- [ ] **X**\n      \U0001f916 AUTONOMOUS — half of it.\n"
     "      \U0001f64b NEEDS-JOOST — the other half.\n", 1),
    ("a CLOSED block needs no marker",
     "- [x] **X**\n      done, no marker.\n" + OK_ONE, 0),
    ("one item ID heading two blocks fails, open beside closed (D-TODODUP)",
     "- [x] **D-FOO — done**\n      fixed.\n"
     "- [ ] **D-FOO — still open?**\n      \U0001f916 AUTONOMOUS — a gate settles it.\n", 1),
    ("distinct item IDs pass, and a body mentioning another ID is not a header",
     "- [x] **D-FOO — done**\n      see **D-BAR — below**.\n"
     "- [ ] **D-BAR — open**\n      \U0001f916 AUTONOMOUS — a gate settles it.\n", 0),
    ("\U0001f501 STANDING is a marker but not a work bucket",
     "- [ ] **X**\n      \U0001f501 STANDING — a ruling of his, kept visible.\n", 0),
]


def selftest():
    import io
    import contextlib
    fails = 0
    for name, body, want in ARMS:
        p = os.path.join(tempfile.gettempdir(), "todo_markers_arm.md")
        open(p, "w", encoding="utf-8").write(body)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            got = check(p, quiet=True)
        ok = got == want
        fails += not ok
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}  (want rc={want}, got {got})")
        if not ok:
            print("        " + buf.getvalue().replace("\n", "\n        "))
    print(f"{len(ARMS) - fails}/{len(ARMS)} selftest arms pass")
    return 1 if fails else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    raise SystemExit(check())
