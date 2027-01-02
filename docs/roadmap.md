<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# zerobas roadmap: tiers, markers, process and standing rules

The project-wide rulings and working rules, lifted out of the prose of
[`TODO.md`](../TODO.md) on 2026-12-05. The open work itself is **one file per item**
(`todo/open/<ID>.md`, indexed by `TODO.md`); the per-tier counts are generated in
[`tier-status.md`](tier-status.md). Each section cites its source as `TODO.md@12f23e9d:<lines>` --
lines of `TODO.md` AT THAT COMMIT (`git show 12f23e9d:TODO.md`), which never change; never cite a line of a live file;
the measurement narrative that sat around these rules is kept in
[`todo/history/TODO-prose.md`](../todo/history/TODO-prose.md).

## 1. Charter and scope

What zerobas is, its two goals and its scope — the disk ROM's goal, what is temporarily
out, and the charter raises past MSX1 — are in [`MISSION.md`](../MISSION.md) (the
legal / provenance firewall: [`README.md`](../README.md)). This page is how the work is done.

## 2. Priority tiers

*(from TODO.md@12f23e9d:183-187)*

🎚️ **PRIORITY TIERS (Joost, 2026-09-10) — WHAT TO PICK, PER KEYWORD, IN THIS
ORDER.** Set after a night whose three commits were all TIER 5 or apparatus:
*"to give this project any chance of ever reaching completion without requiring
100 % correct edge cases, some steering is needed."*

*(from TODO.md@12f23e9d:188-196)*

| tier | per keyword | test |
|---|---|---|
| **TIER 1** | works correctly in the happy path | a MISSING keyword is TIER 1, not "unimplemented" |
| **TIER 2** | works in reasonable time | usable; not yet on par |
| **TIER 3** | handles the most common error situations | *would a 1985 magazine listing plausibly hit this?* — Type mismatch, Syntax error, Illegal function call on a bad argument, File not found, Out of DATA, Subscript out of range, Division by zero, a forgotten disk |
| **TIER 4** | matches the reference's RAM usage | not "exactly" — the references disagree with each other (D-TIER5RAM); per keyword it is DERIVED from the whole-RAM-map comparison |
| **TIER 5** | faster than or on par with the reference | the baseline is NOT 1.0 (D-INTERPSPEED §4); T5 rows RECORD the ratio and set no bar yet (Joost, 2026-09-24) |
| **TIER 6** | handles every error situation correctly | nesting depth 11, `+$$###`, string-temp-stack overflow, which of two errors wins |

**Measuring T2 and T5** (Joost, 2026-09-24). T2: the keyword's test program finishes within 10x the VG-8020's
time (*"use 10x, it will be slow, but it finishes"*). T2 times the whole program; T5 times the keyword alone, as
the difference to a twin program without the keyword's statement, per form (`TIMED:<n>` names the timed form).

*(from TODO.md@12f23e9d:197-206)* The `🎚️` tags on the items are the only live numbering; [`tools/tier_table.py`](../tools/tier_table.py)
reads those, never the prose. (The numbering moved twice in September 2026, so older prose that says
"TIER 5" may mean a different rung; that history is in `todo/history/TODO-prose.md`.)

*(from TODO.md@12f23e9d:1867-1893)* Item tier lines, the architecture-item rule and the loop pick rule (the measurement that followed in the original text is in history):

**Every open item carries a `🎚️` line** naming its tier — or, for items that are
not about a keyword at all, its class: **APPARATUS** (gates, probes, tooling),
**BUDGET** (ROM bytes), **STANDING** (a ruling, not work), **OTHER** (DOS
Tier-2, architecture). Non-keyword classes rank below every keyword tier for the
PRODUCT; an APPARATUS item is picked only when it blocks a keyword tier or when
nothing at TIERS 1–4 is autonomous. **Count the tiers, never quote a count:**
`grep -cE "🎚️ TIER (1)" TODO.md` and so on (the regex form, so this legend does not count itself). 🔴 A tag is a READING of the block's
headline on 2026-09-10 — argue with it by reading the block, and re-tag when an
item's residual changes tier (an item filed at TIER 5 whose fix turns out to
break a happy path is TIER 1).
🏗️ **AN ARCHITECTURE ITEM IS TAGGED AT THE LOWEST TIER ANY SYMPTOM OF IT CAN
PRODUCE — AND WHEN THAT IS UNMEASURED, IT IS SCOUTED, NOT PARKED** (Joost,
2026-09-10, reading the table: *"some of the tier 5 ones seem fundamental/urgent,
like 'THE Z80 STACK IS IN THE WRONG PLACE'"*). The `DEF FN` cap is that item's
only MEASURED symptom, but the same stack carries every expression's recursion;
whether an ordinary nested formula hits the floor is one ramp probe away
(`evidence/parennest_probe.py@75c35e018`), and the answer is the tag.

**What this supersedes:** the 2026-09-02 sequencing ruling
([X-STANDING-SEQUENCING-JOOST-2026-09-02](../todo/done/X-STANDING-SEQUENCING-JOOST-2026-09-02.md)), in part — see
its tail. **What it does not change:** the standing ≤20 B budget, style splits
to the VG-8020, diskless as an official target, and every rule about HOW to
measure. **The pick rule for the loop:** lowest tier with an autonomous gap
first; within a tier, the most-used keyword first; TIER 5 and apparatus only
when TIERS 1–4 are clean or blocked on Joost.

## 3. Queue markers and how to read the queue

*(from TODO.md@12f23e9d:135-139)*

🤖🙋 **EVERY OPEN ITEM CARRIES A PICK-UP MARKER, AND THE MARKER SAYS WHO HAS TO
BE IN THE ROOM** — not what the item touches. Derived 2026-08-26 by
[`evidence/classify_open.py@3934b4f4d`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/classify_open.py), which prints the
signal that decided each one so it can be argued with.

*(from TODO.md@12f23e9d:152-154)* / *(from TODO.md@12f23e9d:165-182)* Marker legend (the dated `n` column is dropped: recount with `make todo-marker-check`, never quote):

| marker | meaning |
|---|---|
| 🤖 **AUTONOMOUS** | the reference or a gate settles it; finishable unattended |
| 🔭 **SCOUT-THEN-ASK** | the decision is Joost's, the measuring and pricing in front of it are not |
| 🙋 **NEEDS-JOOST** | a call that is his: what to evict from a scarce page, a refactor with no oracle, a charter question, a retirement |
| ⛔ **BLOCKED** | neither can start it now — an idle host, a missing fixture, apparatus that must be built first |

➡️ **HOW TO READ THE QUEUE.** Count the markers, but never quote the marker's
REASON without reading the block — and when summarising the queue for Joost,
group by the DECISION, not by the marker. The 45 markers were six actual
decisions.

*(from TODO.md@12f23e9d:1925-1934)*

🔴 **A MISFILED 🤖 IS NOT A STOP CONDITION — WRAP UP AND REFILE.** If an item
marked autonomous turns out to need a decision of his: **finish and commit
whatever was actually measured** (the finding, the probe, the row — nothing is
thrown away), **re-mark the item 🙋 with the reason on its marker line**, and
**pick up the next 🤖**. Never decide on his behalf; never idle waiting for an
answer. That discipline is what makes a generous 🤖 list safe.

⚠️ **TIES GO TO 🙋, AND AN UNMARKED OPEN ITEM IS UNCLASSIFIED, NOT AUTONOMOUS.**
Misfiling toward 🤖 is the expensive direction; misfiling the other way only
costs a question.

## 4. Process rules

- *(from TODO.md@12f23e9d:13-18)* **One item per session**, to keep context lean. How to implement and validate an
  item: [`dev-workflow.md`](dev-workflow.md). Allowed sources only, no disassembly:
  [`../PROVENANCE.md`](../PROVENANCE.md). Charter and legal/provenance firewall:
  [`../README.md`](../README.md).
- *(from TODO.md@12f23e9d:96-114)* **Re-run everything, inherit no claim.** The 2026-08-26 re-sweep of the whole queue
  ([`todo-sweep-2026-08-26.md`](archive/todo-sweep-2026-08-26.md)) settled each block by running,
  inspecting or reading it; its verdicts rot like any other figure, so re-derive, never quote.
- *(from TODO.md@12f23e9d:1951-1968)* **When a slice lands, grep `todo/open/` for what it just shipped.** A residual gets
  closed by a slice aiming at something else, and nothing re-reads the list.
- *(Joost 2026-12-29)* **A new discovery gets an item of its own**, not a paragraph in the item that was open when it was found. An item says
  what is wrong, what is known and what is left, in a few lines. The item of a run (a collection, random programs) closes when the run is done;
  each cause it found is a separate item.
- *(Joost 2026-12-13)* **The test apparatus is three runs.** The pre-commit hook; GitHub CI on every push (build,
  unit tests, citations, the static tier, the recorded suites replayed); and `make local` on the author's Mac
  (`tests/suites.txt` after a push that changes a ROM or a probe; also the knives, the tape corpus, the tier sheet and `kwtime`
  before a hand-over; no fixed time since 2026-12-28). The scoped and full tiers, the planner and the gate worktree are retired. [`spec-gateskip.md`](archive/spec-gateskip.md).
- *(Joost 2026-12-28)* **What GitHub runs isn't run here**, not before a push either: that a mistake sometimes reaches GitHub *"is the
  whole purpose of a CI"*. `tools/ship.py` commits and pushes; the local run has only what GitHub can't run.
- *(Joost 2026-10-09)* **Only Joost reverses a ruling.** When work points at reversing one, put it to him and change
  nothing meanwhile (D-CASTYPE once reversed a 2026-09-27 ruling unasked).
- *(Joost 2026-12-07)* **A byte-identical ROM needs no gate** (*"if we get a byte-identical rom, why run any gate
  at all?"*). The local run applies it to the knives and the tape corpus: they run only when the built ROMs
  differ from the last knifed ones.
- *(Joost 2026-12-07)* **Stay on pasmo; build our own placer** (*"yes, go with the recommendation"*, of
  [decision-assembler-linker.md](archive/decision-assembler-linker.md)). No switch to another assembler; topic-ordered source
  comes from a placer that writes `org` addresses (D-SPACETOOL design A). Revisit only if D-SPACETOOL step 2 shows a
  placer over pasmo cannot work. pasmo's silent failures are errors in zerobas's pasmo fork (`make pasmo-fork`, `--no-overwrite`).
- *(Joost 2026-12-05 / 12-08)* **About 1,000 lines per source file, comments included, as a guide** (*"poor
  form"* above it; *"the 1000 line is not a hard rule"*). Splits follow the file's own topics (*"it should be
  logical splits"*); a cohesive file somewhat over stays whole. A listed long file may not grow (D-FILESIZE).

## 5. Standing technical rulings

### `kwsweep` may sit at DIVERGENT > 0; the 1985-listing test

*(from TODO.md@12f23e9d:1847-1866)*

🎯 **RULED (Joost, 2026-09-13), TWO STANDING ANSWERS:**
1. **`kwsweep` MAY SIT AT `DIVERGENT > 0`.** The number means *unfixed defects
   the sweep can see*, and a filed row is NOT pinned back to zero — pinning
   would hide exactly what the row exists to show. A rising count is a new
   finding; a steady one is the backlog.
2. **"WOULD A 1985 LISTING PLAUSIBLY HIT THIS?" GOVERNS BYTES, not just
   rows.** It was already the TIER 3 legend's test for what to WRITE A ROW
   about; it is now also the test for whether an obscure error case earns
   scarce ROM. An item that fails it is RE-TIERED or RETIRED rather than left
   open forever against a wall it will never be worth crossing.

### A hook the CF-3300 uses and ours does not (Joost 2026-09-15)

*"every hook claimed on 3300 we don't presumably is a sign of a defect or divergence."* It is a candidate, not yet a
fault: `GET` and `PUT` were hooked there and answered the same here. So the difference is measured first.

### ROM space (Joost 2026-10-20 / 10-21)

- **Pin pads are free space.** The holes in front of pinned addresses need not be filled every time, but they
  count as free space to use again (*"we do need to consider them free space"*). `make basic-reloc` lists them;
  `make pin-check` fails only on a wrong pin.

### C-BIOS rebases keep our patches (Joost 2026-11-11)

A rebase onto a newer C-BIOS keeps zerobas's own patches. Upstream's optimisations are ideas to learn from
(BSD-2, ideas only); a fix upstream has and ours lacks is adopted with a gate row; a patch upstream took verbatim
retires. (*"keep ours but learn from the optimizations and or fixes upstream has"*.)

### `PUT` past the last record keeps "Disk full" (Joost 2026-11-05)

`PUT #1,4294967295#` answers `Disk full`. The CF-3300 wraps the record number and reports success; that is not
copied (*"such an rare corner case ... keep the better behavior"*).

### Inputs are read-only (Joost 2026-12-05)

Joost, of the 2026-09-15 fixture ruling: *"isn't that just to avoid leaking test files from one in the other, or to
avoid editing external sample disks, isn't that a more general underlying principle?"* -- yes:

- **A shared fixture is never edited.** A new case adds its OWN file or image rather than changing bytes another
  suite reads -- otherwise one suite's change silently moves another suite's results.
- **External material is never written**: Joost's disk collection, the tape corpus, sample disks, the user's
  openMSX settings.
- **A test that writes works on its own copy**, under the project's temp root.

## 6. Standing rulings moved from the queue (Joost 2026-12-08)

These were open items that could never be "done". The ruling lives here; where work was left, the item stays open
for that work only, and the full history is in the item file named.

### What "proven" means per keyword ([D-KWPROVEN](../todo/done/D-KWPROVEN.md))

- **Tier 0 until proven** (2026-09-13: *"let's call no tier established tier 0"*). An open item at tier n says
  nothing about tier n-1. Tier 1 is CONNECTED (knife-proven) + its distinct FORMS + no open item at that tier.
- **The ladder is contiguous**: a keyword's level is its highest unbroken run of rungs from T1 (2026-09-24). T6
  implies T3 (2026-09-29, *"go with (a)"*); T3 is not applicable to REM, END, STOP, CLS and LLIST, rendered `T3∅`,
  and a keyword joins that list only by ruling (*"go with (A)"*).
- **The rungs** (2026-09-24 / 09-30): T2 is *"use 10x, it will be slow, but it finishes"* -- within 10x of the
  VG-8020's time for the same program. T4 is *"The whole RAM map"*: the documented work area ends the same as on
  the originals. Since 2026-12-30 (his yes) a word has it when `make statesweep-acceptance` runs a statement with it.
  T5 is *"Track the ratio, set no bar yet"*. Disk-only verbs are timed against the CF-3300. A reference measurement
  is cached (*"reference is not going to change behavior all of a sudden"*) unless the test changes.
- **Composites tier on their own** (2026-09-14): ON + a second keyword, PRINT # and PRINT USING are separate
  keywords. THEN, ELSE, TO, STEP, OFF, SET, IPL and CMD leave the statement denominator and stay in the token one;
  the operators stay in.
- **Input devices** (2026-12-05: *"just keep in mind the test device is not plugged in most of the time"*): STICK,
  STRIG and PDL breadth comes from `input-devices-acceptance`; kwsweep's zero rows there are expected.
- Tools: `tools/tier_table.py`, `make kwtime`, `make tiers ARGS=--keywords`.

### RAM usage is tier 4 ([D-TIER5RAM](../todo/done/D-TIER5RAM.md))

Joost 2026-09-24: three goals -- the same free memory (`FRE`, what `CLEAR` leaves), the same addresses (documented
and undocumented work-area cells; *"I do think we can also see what undocumented region gets used and should also
try to match that"*), the same economy. *"if the references diverge, prefer the vg8020"*; a cell that exists only
with a disk ROM follows the CF-3300. A conflict between free memory and addresses goes back to Joost. An observable
RAM divergence that breaks an ordinary program (`PEEK(VARPTR(A$))`) takes the tier its impact earns. A cell inside
reference RAM-resident code is reported as belonging to it, never read. Moves follow
[sysvar-rehoming-decisions.md](archive/sysvar-rehoming-decisions.md).

### Disk keywords go through the hook to the disk ROM ([X-JOOST-RULED-2026-09-17-EVERY](../todo/done/X-JOOST-RULED-2026-09-17-EVERY.md))

Joost 2026-09-17: *"every one of the hook implementable keywords must use its hook obviously"*; *"any keyword
implemented by the disk rom should go via the hook to the disk rom"*. 2026-09-18: *"Lets consider main + sub our
replacement of reference main; the end result should be similar to the reference both for with disk and without
disk."* All of BASIC is in the main ROM since 2026-12-26; one main ROM serves both configurations (no separate diskless ROM
build), and it holds no disk implementation. *"we'd obviously don't
want two FAT12 engines; if needed we need to parametrize where it has its buf"*. Spec:
`docs/archive/spec-diskcode-eviction.md`.

### Filed divergent rows are pinned ([X-SEVEN-FILED-PROBES-PRINT-DIVERGENCES-AND](../todo/done/X-SEVEN-FILED-PROBES-PRINT-DIVERGENCES-AND.md), [X-THE-CORRECTNESS-SCOREBOARD-WHAT-FULL-CORRECTNESS](../todo/done/X-THE-CORRECTNESS-SCOREBOARD-WHAT-FULL-CORRECTNESS.md))

`tools/filed-row-known.txt` pins, per probe, the divergent rows a filed item owns; `probes/basic/filed_row_sweep.py`
calls each row known, UNFILED or NO-LONGER-DIVERGING; it is run by hand. A pin is
not filed until the sweep agrees; re-run the sweep after a session that adds probes, and `--check-orphans` whenever
an item closes. Never speed the triage up with a classifier (two were tried; both failed). A probe that only
measures is declared NO-VERDICT with its reason. The correctness queue counts what a filed item owns: re-derive it,
never decrement it. A row parked NO-ORACLE is unmeasured, not clean; a pin whose reason is a cost is re-priced when
the budget moves.

### When the queue drains: the statement review ([D-STMTREVIEW](../todo/open/D-STMTREVIEW.md))

Review each statement's implementation in full: read every layer, review the mechanism, then write differential
rows and fix against them (worklist [review-tier-worklist.md](archive/review-tier-worklist.md)). Before that, Joost
2026-09-11: *"we still need to get rid of the 'no known gap' items in the table, so we have more known tier-ed
work."* kwsweep rows: prove each readback moves before keeping the row; audit with the consumer's own parser
(`tier_table.kwtable_keywords()`); every fixed defect leaves a row behind; re-verify a filed blocker before
believing it.

### Smaller standing records

- **Up to 20 bytes of the main ROM's page 1 without asking** (Joost 2026-09-09: *"yes, with the cap"*,
  [X-STANDING-BUDGET-JOOST-2026-09-09](../todo/done/X-STANDING-BUDGET-JOOST-2026-09-09.md)): for a difference that was measured against an
  original. More than that, RAM in page 3 or a change of design: ask. Read the free room from `make basic-reloc`, never from a text.
- **Originals that differ only in style: the VG-8020's value** (Joost 2026-09-04: *"when there is stylish differences (color, screen) between the
  oracles, pick the VG8020"*, [X-STANDING-JOOST-2026-09-04-A](../todo/done/X-STANDING-JOOST-2026-09-04-A.md)): on every machine, also those with
  a disk. Not for what comes from Disk BASIC, nor for how numbers are formatted.
- **Speed is part of the charter, correctness first** (Joost 2026-09-02,
  [X-STANDING-SEQUENCING-JOOST-2026-09-02](../todo/done/X-STANDING-SEQUENCING-JOOST-2026-09-02.md)); its order is now
  the tier table above.
- **`PLAY(n)` right after `PLAY` is declined** (Joost 2026-09-27,
  [X-PLAY-N-READ-IMMEDIATELY-AFTER-PLAY](../todo/done/X-PLAY-N-READ-IMMEDIATELY-AFTER-PLAY.md)): the reference marks
  all three voices at every PLAY and clears idle ones in later ticks; zerobas does not copy that start-up transient,
  and the gate rows keep their `SETTLE`. Its rows stay pinned through
  [`playfn_fixture_probe`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/playfn_fixture_probe.py) and
  [`playmusicf_probe`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/playmusicf_probe.py).
- **`s.fldarymix` is structural** ([X-S-FLDARYMIX-IS-A-GATE-ROW](../todo/done/X-S-FLDARYMIX-IS-A-GATE-ROW.md)): no
  knife can redden it; its falsifier is the assembly-time assert K-FA7 in `basic/field.asm`. Do not "fix" the row.
- **Temp paths** ([X-122-HARDCODED-TMP-LITERALS-ARE-OUTSIDE](../todo/done/X-122-HARDCODED-TMP-LITERALS-ARE-OUTSIDE.md)):
  `probes/lib/probe_tmp.py` owns the temp root; `make temp-root-check` is shrink-only. Literals convert when a probe
  is touched for another reason, never in a sweep.
- **Name every outcome** ([X-AN-UNNAMED-OUTCOME-READS-AS-NO](../todo/done/X-AN-UNNAMED-OUTCOME-READS-AS-NO.md)): a
  readout gives an unmodelled result a self-describing sentinel (`<UNREADABLE: …>` with the screen text), never a
  bucket that reads as "nothing". Existing
  sentinels convert when touched, never in a sweep.
