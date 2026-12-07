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
(`scratchpad/parennest_probe.py`), and the answer is the tag.

**What this supersedes:** the 2026-09-02 sequencing ruling
([X-STANDING-SEQUENCING-JOOST-2026-09-02](../todo/open/X-STANDING-SEQUENCING-JOOST-2026-09-02.md)), in part — see
its tail. **What it does not change:** the standing ≤20 B budget, style splits
to the VG-8020, diskless as an official target, and every rule about HOW to
measure. **The pick rule for the loop:** lowest tier with an autonomous gap
first; within a tier, the most-used keyword first; TIER 5 and apparatus only
when TIERS 1–4 are clean or blocked on Joost.

## 3. Queue markers and how to read the queue

*(from TODO.md@12f23e9d:135-139)*

🤖🙋 **EVERY OPEN ITEM CARRIES A PICK-UP MARKER, AND THE MARKER SAYS WHO HAS TO
BE IN THE ROOM** — not what the item touches. Derived 2026-08-26 by
[`scratchpad/classify_open.py`](../scratchpad/classify_open.py), which prints the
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
  ([`todo-sweep-2026-08-26.md`](todo-sweep-2026-08-26.md)) settled each block by running,
  inspecting or reading it; its verdicts rot like any other figure, so re-derive, never quote.
- *(from TODO.md@12f23e9d:1951-1968)* **When a slice lands, grep `todo/open/` for what it just shipped.** A residual gets
  closed by a slice aiming at something else, and nothing re-reads the list.
- *(Joost 2026-12-04/05)* **The gate tier is chosen by whoever runs the gate, and the tools run exactly that
  tier.** One SCOPED (or STATIC) gate per slice; FULL only when Joost asks for one. `tools/pick_gates.py` only
  advises (it prints the tier a change touches and why, and `--run` refuses a FULL plan); `tools/gate_wt.py --tier`
  is required and never changes the tier it was given.
- *(Joost 2026-10-09)* **Only Joost reverses a ruling.** When work points at reversing one, put it to him and change
  nothing meanwhile (D-CASTYPE once reversed a 2026-09-27 ruling unasked).
- *(Joost 2026-12-07)* **A byte-identical ROM needs no gate** (*"if we get a byte-identical rom, why run any gate
  at all?"*). When every built ROM matches one a gate passed and the pre-commit bookkeeping is green, no battery
  runs; changed tool or test code runs on its own. `tools/gate_wt.py` applies it, whatever tier it is given.
- *(Joost 2026-12-07)* **Stay on pasmo; build our own placer** (*"yes, go with the recommendation"*, of
  [decision-assembler-linker.md](decision-assembler-linker.md)). No switch to another assembler; topic-ordered source
  comes from a placer that writes `org` addresses (D-SPACETOOL design A). Revisit only if D-SPACETOOL step 2 shows a
  placer over pasmo cannot work. pasmo's silent failures are errors: `make asm-strict-check`.
- *(Joost 2026-12-05)* **No source file over 1,000 lines, comments included** (*"poor form"*). A new file stays
  under; an existing one only shrinks until it is split (D-FILESIZE).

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

### CF-3300 hook denominator (D-NODISKDEN; no item file)

*(from TODO.md@12f23e9d:4177-4223)* **Standing disk rule.**

🎯 **THE RULING** (Joost, 2026-09-15): *"every hook claimed on 3300 we don't
presumably is a sign of a defect or divergence."* **TWO DENOMINATORS THAT SHOULD
AGREE**, and where they do not is where the next `LFILES` hides:

*(The count table that followed, hook cells the CF-3300 claims against names this tree has, is measurement and rots; it is in `todo/history/TODO-prose.md`.)*

⚠️ **SO JOOST'S "PRESUMABLY" IS TEMPERED TWICE OVER, AND BOTH TEMPERINGS ARE
MEASUREMENTS.** `GET`/`PUT` are hooked on the reference and diverge NOT AT ALL;
and of the dozen unasked verbs, the eight that can be asked all agree. **A claimed
hook marks a CANDIDATE, not a defect** — which is exactly why the divergence is
measured before a slot is ever hunted, and why that order kept the last hunt to
two verbs instead of four.

### ROM space (Joost 2026-10-20 / 10-21)

- **Pin pads are free space.** The holes in front of pinned addresses need not be filled every time, but they
  count as free space to use again (*"we do need to consider them free space"*). `make basic-reloc` lists them;
  `make pin-check` fails only on a wrong pin.
- **Free main and shrink the total in turn** (*"Interleave both"*): a slice that moves code out of main alternates
  with one that makes the whole smaller.
- **The fast string collector stays.** Sub-ROM bytes are not the budget, main is (*"as long as we have the sub
  rom, there is no point"*).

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
