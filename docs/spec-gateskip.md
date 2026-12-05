# D-GATESKIP — skip the emulator tier only when it is *provably* inert

*2026-08-28. `tools/run_gates.py`; `make gates-fast`, `make gates`,
`make gates-full`.*

## 1. Where a battery's time actually goes

Split by **what a unit reads**, not by what it is about. A *static* unit reads
tracked files; an *emulator* unit boots a machine and reads the ROM. Measured
over a full battery:

| tier | targets | serial-seconds |
|---|---|---|
| static | 21 | **65** |
| emulator | 23 (31 units after `lineerr` sharding) | **2870** |

Essentially the whole cost of a battery is the emulator tier — and **both of
that day's real reds came out of the static one** (`unit-test`, which asserted a
divergence, and `todo-citation-check`).

## 2. `gates-fast` — the iteration loop

`make gates-fast` runs the static tier in **21s** against a battery's 440s. It
is not a loosening of anything; it is a tier that did not exist. Both of the
day's reds would have surfaced within seconds of the edit that caused them
instead of 450s later.

It **never records a green baseline**, and its report is stamped
`[STATIC TIER ONLY]` with the count of what did not run on the next line.

## 3. The skip, and why it is a proof rather than a judgement

`make gates` skips the emulator tier only when **all** of the following hold:

1. the **four** ROM images are byte-identical to the recorded baseline,
2. every `.py`/`.tcl`/`.sh` under `probes/`, `tests/`, `tools/` is
   byte-identical, and the `Makefile` is too,
3. the baseline was written by a **full battery that was itself fully green**,
   with nothing excluded and nothing skipped.

An emulator unit's only inputs are the ROM it boots and the code that drives it.
If neither moved, the unit *cannot* return a different verdict.

### 3.1 🔴 The proof has a premise, and nothing checked it until 2026-08-29

Condition 2 covers `probes/`, `tests/`, `tools/`. That makes the skip a proof
**only while every script an emulator unit actually runs lives in one of those
trees** — and `scratchpad/` is tracked in this repo on purpose (knives, probes,
characterisations). Wire a `scratchpad/` probe into one acceptance recipe and the
tier can move with the fingerprint unchanged: a **silent false green**, produced
by the machinery built to prevent exactly that.

The premise turns out to **hold** — 0 of the 23 emulator recipes reference a
script outside the fingerprint — but it was true on the day someone looked, which
is not the same as checked. `unfingerprinted_scripts()` now **re-derives it at
every skip**, reading each recipe with `make -n` (~0.03 s per target) and
refusing the skip if any referenced `.py`/`.tcl`/`.sh` that exists on disk lies
outside the fingerprinted trees. An unreadable recipe also refuses: *cannot prove
the premise* is not *the premise holds*.

`python3 tools/run_gates.py --selftest` is the arm, collected automatically by
`selftest-check`. Six checks: a clean recipe passes, **a stray `scratchpad/`
reference in one recipe is caught**, an unreadable recipe refuses, a
non-existent path is not reported, the live premise holds — and a **positive
control that the path matcher matches at all**, because an arm whose expected
answer is "nothing found" cannot otherwise tell a clean tree from a typo'd
pattern (D-NGRAM7). The arm injects a synthetic recipe reader rather than
planting a stray reference in the real `Makefile`: three gates already mutate
shared tracked files mid-battery and that class produces false verdicts under a
parallel run. [[exit-safe-is-not-concurrency-safe]]
[[apparatus-is-part-of-the-measurement]]

🔴 **THE REJECTED ALTERNATIVE IS THE INTERESTING PART.** The tempting version of
this is to skip by judgement — *"this change is in the string engine, it cannot
affect graphics"*. That is precisely the reasoning that failed three times in a
single day on 2026-08-26, each time caught by a gate nobody expected to fire.
D-STRLONG is a case in point: it touched a **dense** `fperr_to_err` table, so a
slip would re-map every error code in the language, and the gates that mattered
were `error-acceptance`, `penderr`, `stmtpend` and `lineerr` — none of which
looks related to "string concatenation".
[[a-mechanical-fix-can-break-a-different-invariant]]

⚠️ **A SKIPPED RUN NEVER WRITES THE BASELINE.** Otherwise a chain of skips would
end up vouching for nothing but its first link, and the proof would decay into a
habit.

## 4. Two defects this found in the existing battery

🔴 **`build/disk.rom` WAS NOT IN `IMAGES`.** The battery hashed three ROMs and
printed them as a footnote; the machine config names **four**. Nobody noticed
while the hashes were decorative. Turning them into the thing a skip is *proved*
against is what made the omission matter — a ROM the machine boots but the
fingerprint does not cover is a hole a regression fits through.

🔴 **THE FIRST `gates-fast` RUN PRINTED `21/21 green` WITH A RED UNIT ON THE
NEXT LINE.** The green tally added `int(lineerr_ok)` unconditionally, and
`lineerr_ok` is *vacuously* true when no shard ran — so excluding the emulator
tier minted a phantom green that exactly covered the real red. A count that
agrees for the wrong reason is worse than no count. Fixed, and the battery now
cross-checks its own arithmetic against its own verdict and says so out loud
when they disagree. [[a-case-that-agrees-can-agree-for-the-wrong-reason]]

## 5. The battery forces the refcache OFF

D-REFCACHE would otherwise let a gate pass by replay — 315 rows served from
disk, nothing booted, `ALL PASS` printed. The battery therefore measures always,
and *this* mechanism is what makes an unchanged tree cheap: loudly, nameably,
and only against a proof. See [`spec-refcache.md`](spec-refcache.md) §6.

## 6. What was deliberately NOT done

Trimming the emulator tier by hand — dropping gates that "look unrelated", or
sampling them. That is the judgement call §3 rejects, and nothing here should be
read as licence for it. `make gates-full` forces the whole battery and remains
the thing a commit is gated on whenever the ROM or the probe sources moved.

## 7. The DOCS tier (D-GATEKNIFESKIP part 2, 2026-12-02)

A STATIC gate (`tools/gate_wt.py --tier static`, ~280 s) runs every static unit for a commit that only edits
prose. Most of those units never open a prose file, so on such a commit their verdict is the one they gave the
base. `--tier docs` (`tools/run_gates.py --docs`) runs only the units that do.

**Which units: measured.** Every STATIC / mutator / post-pool unit was run under a Python audit hook that logged
each file opened and each directory listed. spec-live, latch-check and refcache-check boot openMSX or prune the
shared store, so they were classified from their source instead. The units that opened a `*.md`, a todo item or
TODO.md make up the tier. They are listed in `tools/docs_tier.py`: `basic-reloc` (for its two citation steps),
wall-assertion, ram-map, size, session-path, tracked-inputs, the three TODO checks, filed-pin, the BIOS and
keyword spec indexes, and tiers-md-check. selftest-check runs about 90 selftests; the hook found that only
`check_todo_citations.py --selftest` read prose, and since that tool was retired (2026-12-05: line citations are
refused outright by `tools/check_line_citations.py`) the DOCS tier leaves selftest-check out. unit-test reads no prose and is left out. A unit run_gates gains later is in neither
list, and `tests/test_docs_tier.py` goes red until someone measures what it reads.

**Which paths: the proof.** `docs_tier.refusals()` accepts a range only when every path it touches, counting both
sides of a rename, matches one of these:

- `docs/**/*.md`, except the spec-page trees `docs/{bios,bdos,disk,keywords}/` and any page that carries a
  `<!-- GENERATED by tools/spec_rules.py` table. spec-live (an emulator unit) reads those pages' Differences
  tables, and spec-rules-check regenerates the generated tables.
- `todo/{open,done}/*.md` and `TODO.md`.
- `scratchpad/*.md`.

`scratchpad/*.out` is refused, because spec-live and spec-rules-check judge pages on committed run files. Top-level
`*.md` files, `disk/docs/` and every code, probe, rules or Makefile path are refused too. The generated
docs/tier-status.md and docs/ram-map.md are accepted, because their checks run in the tier. `gate_wt.py --tier
docs` proves the whole unpushed range (base = last pushed commit) before it touches the worktree. A path that
fails the allowlist is named and the run exits 1 (`GATEWT <sha> REFUSED`). `run_gates.py --docs` refuses on its
own when tiers-md-check cannot run (no kwsweep pin). `make gates-plan` offers the tier on a STATIC plan but never
picks it on its own.

**Time.** The prose units take about 55 serial seconds on an M-series checkout (tiers-md-check 34 s, wall-assertion
6 s, basic-reloc's checks 5 s, the rest 0 to 3 s each), plus the run_gates warm-up build. That compares with
about 280 s for STATIC. In the same audit run, unit-test took 91 s and selftest-check 72 s, and neither is in the DOCS tier.
