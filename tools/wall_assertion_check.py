#!/usr/bin/env python3
"""Free-space assertions in open TODO items must be dated.

docs/repricing-page1-2026-08-19.md §4 found four open `TODO.md` items asserting
a current free-space figure in prose, as fact, and all four wrong:

    "THE PAGE-1 WALL IS NOW 14 B"      "main page 1 is now 16 B"
    "Main page 1 is down to 49 B"      "9 B free low / 6 B free page 1"

The measured values that day were 5 B low and 64 B page 1. Three of the four
understated the wall, so each read as less affordable than it was: a slice
trusting the inline figure would decline work it can already fund.

Deciding whether a sentence is stale means parsing English tense and intent, so
this tool asks a mechanical question a human can always satisfy: a free-space
figure must carry a date or a commit, or say it is historical. A dated reading
stands as taken; this never second-guesses one.

Scope: only `- [ ]` items of the roadmap. Each lives in its own file
(todo/open/<id>.md, tools/todo_items.py); this reads `todo_items.full_text()`
(the single-file TODO.md, rebuilt exactly) and reports each finding at its item
file and line (`todo_items.locate`). That is the pickup list, where a stale
figure misleads the next slice. Historical figures in dated slice docs under
docs/ are out of scope.

Known weakness, measured (knife K-WA3): the UNDATED rule exempts a figure if a
date appears within QUAL_RADIUS lines, and that date need not be about the
figure. K-WA3 planted "A second rasteriser against 5 B free low region would
not fit" one line below an unrelated "Filed 2026-08-11" and it was not flagged.

The radius was chosen by measurement:

    radius 0 : 4/4 founding defects, but 6 false positives on the clean tree
    radius 1 : 4/4 founding defects, 0 false positives   <-- chosen
    radius 2 : 4/4 founding defects, 0 false positives

Radius 0 flags every dated record whose date wrapped onto the previous line.
The present-tense rule is not defeated by an adjacent date (K-WA2: a figure
dated on its own line still flags if it says "is now"). A clean run is evidence
about present-tense claims, and only weak evidence about undated ones.
"""
import os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import todo_items  # noqa: E402

TODO = 'the roadmap (todo/open/*.md)'

# "N B" within a few words of a region name: the four real phrasings plus the
# obvious neighbours. Deliberately wide: a false positive costs one date, a
# false negative costs a slice.
REGION = r'(?:main )?page[ -]?1|page[ -]?1|low region|free low|\blow\b'
ASSERT = re.compile(
    r'(\d+)\s*B\b[^.\n]{0,60}?(' + REGION + r')'          #  "64 B ... page 1"
    r'|(' + REGION + r')[^.\n]{0,60}?(\d+)\s*B\b',        #  "page 1 ... 64 B"
    re.I)

# A qualifier must sit within one line of the figure, not merely somewhere in
# the item. Every item names a slice or carries a date somewhere in its history,
# so an item-wide search exempts everything and cannot redden on the founding
# defects. A gate must be calibrated against known positives before it is
# believed. `\bwas\b` and a bare slice name are not qualifiers: both are
# ambient in this file.
DATED = re.compile(
    r'\b20\d\d-\d\d-\d\d\b'          # a date
    r'|`[0-9a-f]{7,40}`'             # a commit, backticked
    r'|\bat\s+`?[0-9a-f]{7}`?'       # "at b51bbbb"
    r'|\bstale\b|\bhistoric'
    r'|\bstands as (taken|written)\b',
    re.I)
# Past-tense prose is not a qualifier: `was`/`then`/`before`/`prior` still missed
# the 14 B, 16 B and 49 B defects (the 14 B item's next line reads "82 B **was**
# itself the post-carve figure", exempting the live assertion above it). `was`
# is exactly how a stale figure reads. Only a date or a commit counts, the one
# thing a reader can check.
QUAL_RADIUS = 1                      # lines either side of the figure

# A date alone is not enough: "RE-PRICED 2026-08-09 by D-EVALCHK ... main page 1
# **is now 16 B**" carries its date on the line above and still reads as current,
# because "is now" claims the present tense. The dating rule catches 3 of the 4
# founding defects; the PRESENT rule catches the 4th, as a separate finding with
# a different remedy: say "was", not "is now".
# A cost or a delta is history, not a claim about the wall now ("It cost 11 B of
# page 1", "page 1 24 -> 13 B free", "= 14 B page 1" record what a slice spent).
# A delta arrow is the cheapest mechanical tell that a line is not a state claim.
LEDGER = re.compile(r'→|->|\bcosts?\b|\btook\b|\bspent\b|\bfreed\b|\bsaves?d?\b'
                    r'|\bestimated\b|\bpriced\b|\bbreakdown\b'
                    r'|=\s*\d+\s*B\b',   # "ERR 59 = 8 B page 1": a price, not a wall
                    re.I)

PRESENT = re.compile(
    r'\bis now\b|\bis down to\b|\bis at\b|\bare now\b'
    r'|\bwall is\b|\bnow (?:only )?(?:down to|at)\b'
    r'|\bhas\b(?=[^.\n]{0,20}\d+\s*B\b)|\bcurrently\b',
    re.I)


def walls():
    """Live free-space figures from `make basic-reloc`; None if unmeasured."""
    try:
        r = subprocess.run(['make', 'basic-reloc'], capture_output=True, text=True)
    except Exception:
        return None
    out = {}
    for m in re.finditer(r'measure:\s+(.+?free)\s*=\s*(\d+) B', r.stdout + r.stderr):
        out[m.group(1).strip()] = int(m.group(2))
    return out or None


def blocks():
    lines = todo_items.full_text().split('\n')
    starts = [i for i, l in enumerate(lines) if l.startswith('- [ ]')]
    bounds = sorted({i for i, l in enumerate(lines)
                     if re.match(r'^- \[[ x]\]', l) or l.startswith('#')})
    for s in starts:
        nxt = [b for b in bounds if b > s]
        e = nxt[0] if nxt else len(lines)
        yield s + 1, '\n'.join(lines[s:e])


def main():
    w = walls()
    print("== live walls ==")
    if w:
        for k, v in w.items():
            print(f"   {k} = {v} B")
    else:
        print("   UNMEASURED (make basic-reloc did not report) — "
              "reporting undated assertions only")

    items = list(blocks())
    flagged = []
    for ln, txt in items:
        rows = txt.split('\n')
        bad = []
        for i, row in enumerate(rows):
            if LEDGER.search(row):
                continue                     # cost/delta record, not a state claim
            for m in ASSERT.finditer(row):
                # a quoted figure is evidence, not an assertion (this tool's own
                # residual quotes the four founding defects verbatim)
                if row.count('"') >= 2 and row.find('"') < m.start() < row.rfind('"'):
                    continue
                fig = f"{m.group(1) or m.group(4)} B"
                lo, hi = max(0, i - QUAL_RADIUS), min(len(rows), i + QUAL_RADIUS + 1)
                near = '\n'.join(rows[lo:hi])
                if PRESENT.search(row):
                    bad.append((ln + i, fig, 'PRESENT-TENSE', row.strip()[:82]))
                elif not DATED.search(near):
                    bad.append((ln + i, fig, 'UNDATED', row.strip()[:82]))
        if bad:
            flagged.append((ln, rows[0][6:96], bad))

    print(f"\n== denominator ==\n   {len(items)} open item(s) in {TODO}; "
          f"{sum(1 for _, t in items if ASSERT.search(t))} mention a free-space figure")

    print("\n== UNDATED FREE-SPACE ASSERTIONS (gating) ==")
    if not flagged:
        print("   none — every open item that quotes a wall says WHEN it was read")
        return 0
    for ln, first, bad in flagged:
        rel, _ = todo_items.locate(ln)
        print(f"   {rel}  {first}")
        for bl, fig, why, row in bad:
            # a block runs to the next item or heading, so a figure can sit in
            # skeleton prose below the item file: then name that file too
            f, n = todo_items.locate(bl)
            at = f":{n}" if f == rel else f"{f}:{n}"
            print(f"       {at}  [{why:13s}] {fig}  |  {row}")
    n = sum(len(b) for _, _, b in flagged)
    print(f"\n   {len(flagged)} item(s), {n} figure(s).")
    print("   UNDATED       -> add the date it was taken (or `at <commit>`);")
    print("                    a dated reading then STANDS AS TAKEN.")
    print("   PRESENT-TENSE -> say \"was N B on <date>\", not \"is now N B\". A date")
    print("                    beside a present-tense claim does not retract it.")
    return 1


if __name__ == '__main__':
    sys.exit(main())
