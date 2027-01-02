# TODO.md prose that is no longer live (moved verbatim on 2026-12-05)

Hand-written prose lifted out of `TODO.md`, in source order; each piece is preceded by its
original line range (`<!-- TODO.md:start-end -->`, as `TODO.md` stood on that date). Pieces that
were stale are marked `obsolete:`; pieces that are the measurement narrative around a ruling
that went to [`docs/roadmap.md`](../../docs/roadmap.md) or to an item file say so. Item bodies
that had no item file are in their own `todo/history/<ID>.md`.

<!-- TODO.md@12f23e9d:3-11 (reworded in docs/roadmap.md; original kept here) -->
zerobas is a **clean-room reimplementation of MSX1 system software** — three
components (BASIC interpreter + cassette + disk) combined with an open BIOS (C-BIOS)
only at runtime — with **two co-equal goals**: the clean-room implementations
themselves, and the clean-provenance **documentation** of how these systems work
that the same discipline yields (see [`MISSION.md`](../../MISSION.md)). Scope today
is MSX1; the BASIC half targets **faithful, full MSX1 BASIC** (Phase 1 shipped the
*game-loader-stub* subset — enough to boot disk/tape game loaders — and the charter
has since been raised to full-language faithfulness, pursued in Phase 3), while tape
and disk are device-complete (read **and** write).

<!-- TODO.md@12f23e9d:13-17 (reworded in docs/roadmap.md; original kept here) -->
See [`README.md`](../../README.md) for the charter and the legal/provenance firewall,
[`PROVENANCE.md`](../../PROVENANCE.md) for the traceability rules every item below must
honour (allowed sources only; no disassembly), and
[`docs/dev-workflow.md`](../../docs/dev-workflow.md) for how to implement + validate one
item — do **one item per session** to keep context lean.

<!-- TODO.md@12f23e9d:21-26 -->
| Phase | Scope | State |
|---|---|---|
| **1 — loader-stub BASIC + transports + standardization** | just enough MSX-BASIC to run `.BAS`/binary loader stubs; tape + disk read/write; standard DSKIO/`HPHYD` interfaces | **✅ closed** |
| **2 — full disk (Disk BASIC integration)** | the full file-channel verb surface (sequential + random-access + dir mgmt + `CALL FORMAT`), all oracle-validated | **✅ verb surface complete** — only the Tier-2 provider oracle (a distinct DOS-boot sub-track) + a few Phase-3-gated verbs remain |
| **3+ — full MSX1 BASIC** | floating point, full string engine, arrays, graphics, sound, … | **active charter** (raised from loader-stub) — landed: string engine, float pack, math pack, **arrays/DIM arc CONCLUDED** (through slice-4c string-scalar unification — the faithful unified variable area; no fixed variable pool remains) |

<!-- TODO.md@12f23e9d:96-113 (reworded in docs/roadmap.md; original kept here) -->
🔬 **RE-SWEEP DONE 2026-08-26 (D-TODOSWEEP), 65 TRANCHES** —
[`docs/archive/todo-sweep-2026-08-26.md`](../../docs/archive/todo-sweep-2026-08-26.md), verdicts in
`evidence/sweep_verdicts.json`, denominator `tools/todo_inventory.py`.
**Rule: re-run everything, inherit no claim.** ✅ **COMPLETE 2026-08-26 —
178 of 178 subject blocks carry a verdict** (`tools/todo_inventory.py --audit
evidence/sweep_verdicts.json` reports `subject with NO verdict: 0`).
📏 **HOW THEY WERE SETTLED: 68 RAN** (emulator, probe or gate), **53 INSPECTED**
(source, tree, git), **57 READ** from the block's own text. **32 carry an
explicit `read-not-run` caveat** — a read is a verdict about the WRITING, not
about the machine, and this file says which is which rather than averaging them.
🔴 **THE SUBJECT SET GREW WHILE BEING SWEPT, 177 → 178**: the last tranche
measured `NAME "old" AS <non-string>`, found two divergences, and REOPENED the
item that had closed that question at six verbs. A sweep that files nothing has
not thereby been thorough.
⚠️ **THE VERDICTS ROT LIKE ANY OTHER FIGURE.** The 2026-08-09 staleness sweep
covered 17 items and nothing gated it; this one is 178 and nothing gates it
either. Re-derive from `evidence/sweep_verdicts.json` and the audit, never
from this paragraph.

<!-- TODO.md@12f23e9d:115-134 -->
📦 **AND THEN THE CLOSED WORK WAS SPLIT OUT — 2026-08-26.** 233 blocks and three
whole done-record sections moved to [`docs/archive/TODO-done.md`](../../docs/archive/TODO-done.md),
**12577 → 3722 lines**, leaving **111 open items and 4 closed blocks whose
verdict is LIVE**.
📦 **SECOND PASS 2026-08-30**: 54 more blocks and three whole done-record
sections moved, **6145 → 4676 lines**; the archive grew to ~10400. **Count the
markers, do not quote these** — `python3 tools/todo_inventory.py --count`.
🟢 **THE TWO DEFECTS THAT SECOND PASS FOUND ARE FIXED (D-SPLITFIX, 2026-08-30)**
— the archive is APPENDED to and refuses to shrink, and the citation repointer no
longer backtracks into a shorter line number. Seven arms, collected by
`make selftest-check`. 🔴 **THE SPLIT RULE IS THE VERDICT, NOT THE CHECKBOX** —
`- [x]` was not evidence of finished work until the sweep said so, which is the
whole reason this section exists. Regenerate with
[`tools/split_todo_archive.py`](../../tools/split_todo_archive.py) (it refuses unless
the two files reconstruct the original byte for byte).
🟢 **AND THE CITATIONS INTO THIS FILE NO LONGER ROT SILENTLY.** All 42 now carry
the block's content-derived id beside the line — the line is for a human's
click, the **id** is what [`make todo-citation-check`](../../Makefile) trusts, with
`--fix` to repair a drifted line and `--annotate` to attach a missing id.

<!-- TODO.md@12f23e9d:140-151 -->
> obsolete: generated index recounts; rule self-enforcing

⚠️ **THE `n` COLUMN ROTS — RECOUNT IT, DO NOT QUOTE IT:**
**`make todo-marker-check`** (D-MARKGATE, 2026-09-05; `evidence/classify_open.py@3934b4f4d --count` is now a
wrapper over the same rule, because it used to carry a DIFFERENT and wrong one).
It reads the markers actually in this file and FAILS if an open item carries none,
or carries two buckets, or if its block splitter and `todo_inventory.py` disagree. The figures below are **as
measured 2026-08-27** and stand as taken; on that day the previous set was wrong
by **12** in the 🤖 bucket, and three items were `- [ ]`, unmarked, and ended
"✅ DONE" — so the loop would have re-picked finished work. (`classify_open.py`'s
own headline re-DERIVES a classification from signals and may differ by an item
or two; the MARKERS in this file are what the loop reads, and `--count` counts
those.)

<!-- TODO.md@12f23e9d:155-161 -->
🔴 **AND THE MARKER'S *REASON* IS LARGELY BOILERPLATE — MEASURED 2026-09-09,
WHEN JOOST ASKED FOR HIS OPEN QUESTIONS ONE BY ONE.** 45 open items carry a
🙋/🔃 marker, and **20 of them carry one of seven canned phrases**, all applied by
the same bulk commit `c93edf74` (*"mark every open item with who has to be
there"*) — the same commit whose `--annotate` pass laundered two citations onto
the wrong block:

<!-- TODO.md@12f23e9d:162-164 -->
    6  ...(charter / scope)          4  ...(page-1 budget)
    5  ...(retire / delete)          2  ...(refactor, no oracle)

<!-- TODO.md@12f23e9d:165-170 (not carried into docs/roadmap.md) -->
🎯 **SO A MARKER'S CATEGORY IS A GUESS ABOUT THE ITEM, NOT A STATEMENT FROM IT.**
Three consequences seen the same hour: `int_h_body`, a clean-room paper-trail
JUDGEMENT, is filed under *"(retire / delete)"*; two blocks of **218 and 213
lines** carry the same trailing *"(retire / delete)"* that a 17-line block does,
so the phrase cannot be describing either; and the emulated-time-budget item
carries *"(user-visible product text)"*, which is not what it is about.

<!-- TODO.md@12f23e9d:175-177 (not carried into docs/roadmap.md) -->
⚠️ Not fixed here: re-deriving 20 reasons by hand is a bigger job than the
queue it serves, and a wrong reason is visible the moment anyone reads the
block. Recorded so the count is never presented as 45 open questions again.

<!-- TODO.md@12f23e9d:197-206 -->
> obsolete: Joost 2026-12-05: stale (tier-numbering history)

🔢 **THE NUMBERING HAS MOVED TWICE, SO PROSE USES THE NUMBERING OF ITS DATE.**
**2026-09-10:** five tiers, TIER 4 = speed, TIER 5 = every error.
**2026-09-22:** RAM usage inserted as TIER 5, every error bumped to TIER 6.
**2026-09-24 (D-TIERSWAP):** RAM and speed swapped — TIER 4 = RAM usage,
TIER 5 = speed. So a "TIER 5" dated before 09-22 means every error, one dated
09-22/23 means RAM, and one from 09-24 on means speed. ⚠️ **The `🎚️` tags
are the only live numbering; `tools/tier_table.py` reads those, never the
prose.** The 🔁 PARKED notes quoting *"every TIER 5 item waits until TIERS 1–4
are clean"* are 09-10 prose: that parking is of the EVERY-ERROR tier, now 6.

<!-- TODO.md@12f23e9d:213-262 (rest of a block whose ruling went to todo/open/D-KWPROVEN.md) -->
only what is KNOWN AGAINST the keyword.
🌱 **BREADTH BEGINS (D-KWBREADTH batch 1, 2026-09-13) — the OTHER half of what
establishing a tier needs, and the half no keyword has.**
| row | reading | the form it adds |
|---|---|---|
| `sgn_b` | `[-1 0 1]` | all THREE sign branches — a row taking only `SGN(5)` passes on an implementation that never returns −1 |
| `fix_b` | `[-2 2]` | truncation toward zero on BOTH signs, where `FIX` and `INT` differ |
| `cos_b` | `[ 1 ]` | the exact point of the cosine |
| `vpoke_b` | `[ 7 ]` | the **LAST** byte of a 16 KB VRAM, where the existing row uses address 0 — an off-by-one in the address path shows here and nowhere else |
| `vpoke_b2` | `[ 255 ]` | the maximum byte VALUE, where the existing row writes 9 |
🎯 **EVERY READING IS A VALUE, NOT AN ERROR** (mode 6, learned from `PAD` the
same day), and none is 0 on both sides, which would merely trade mode 6 for
mode 2. **`vpoke_b` is KNIFE-PROVEN CONNECTED** — breadth that would notice a
break, not another agreement point.
⚠️ **AND THE LIMIT, SO FIVE ROWS DO NOT READ AS FIVE EQUAL PIECES OF
EVIDENCE**: `SGN`, `FIX` and `COS` are among the **30 keywords the knife
REFUSES** — the math and string groups dispatch through a third shape it
cannot reach — so their connectedness is UNMEASURABLE until that cut exists.
Their rows are breadth; they are not yet breadth that is known to bite.
🔬 **AND A REUSABLE LESSON: THE 38-COLUMN GUARD MEASURES THE TYPED LINE, BUT
WHAT WRAPS IS THE LINE PLUS WHATEVER THE SCREEN ALREADY HOLDS.** `vpoke_b2`
cleared the guard at 37 characters, PASSED when run alone, and lost its echo
anchor entirely once other rows had run before it — `UNREADABLE`, with the
reference showing a wrap pipe (`|[ 255 ]`). **A row that passes in isolation
and fails in company is precisely why the whole sweep summary gets read**, and
why `ONLY=` is a debugging aid rather than a verdict. Both `VPOKE` rows are
stored-mode now and the reason is recorded ON THE ROW, where the next author
meets it.
🌱 **BREADTH BATCH 2 (D-KWBREADTH, 2026-09-13) — AND THIS TIME THE TARGETS
WERE MEASURED, NOT GUESSED.** Batch 1 was aimed by intuition and landed on the
WELL-covered end: `make kwcover` over a full **83-suite / 46 969-line** capture
(0 of 159 keywords UNEXERCISED) puts `STR$` at 18 suites, `MID$` 14, `STRING$`
13, `HEX$` 10, `OCT$` 7, `INSTR` 6, `RND` 5. The planned batch-2 list was every
one of those. 🎯 **THE THIN END IS EIGHT KEYWORDS TYPED BY `kwsweep` PLUS
EXACTLY ONE OTHER SUITE — `ATTR$ BSAVE CALL CMD CVD DELETE IPL SET` — AND THAT
ONE SUITE IS `lnblank-acceptance` FOR ALL EIGHT, WHICH TYPES THEM AS TOKENISER
SUBJECTS (`20 CALL X`, `20 CALLX5`, `20 CALL X+5`) AND NEVER EXECUTES ONE.** So
those eight have ONE scoring row each; the MK/CV family sits just above at 3-4
suites with the same shape, and its existing rows have a visible reach limit:
`CVI(MKI$(7))` uses a value whose high byte is 0 and whose sign bit is clear,
so neither a byte swap nor a sign error can show; `CVS(MKS$(1))` and
`CVD(MKD$(1))` use a value that survives almost any mantissa packing; and
`LEN(MKI$(1))=2`, `LEN(MKS$(1))=4`, `LEN(MKD$(1))=8` **are all passed by a stub
that returns the right number of ZERO bytes.**
| row | reading | the form it adds |
|---|---|---|
| `cvi_b` | `[-1  32767 ]` | the SIGN and the 16-bit EXTREME, neither reachable through 7 |
| `cvs_b` | `[ 1.5 ]` | a FRACTION, on the 4-byte single pack |
| `cvd_b` | `[ .1 ]` | a fraction with NO exact binary form, on the 8-byte double pack |
| `mki_b` | `[ 2 ]` | MKI$'s **CONTENT** where its own row scores only LENGTH; 258 is `$0102`, so both bytes are non-zero and the reading confirms the little-endian order `basic/sysvars.inc:252` documents |

<!-- TODO.md@12f23e9d:263-302 -->
🔪 **THREE OF THE FOUR ARE KNIFE-PROVEN LOAD-BEARING** (`CVI`, `CVS`, `CVD` all
went MISSING with the selector cut) — a real improvement on batch 1, where
`SGN`/`FIX`/`COS` were all unmeasurable. Sweep: `DIVERGENT=2 SUPPORTED=188`,
the two divergences still the expected `swap_t3`/`dskf_t3` pair.
🔬 **AND `MKI$`'s REFUSAL IS THE FIRST CONCRETE LEAD ON THE 30**: the knife
reports *0 `cp $AE` sites with an `ev_*` target, 0 occurrences in
`ev_ff_argtab`*, and `basic/sysvars.inc:250` says why in prose written long
before the knife existed — **MKI$ is evaluated in `basic/strvar.asm` because it
returns a STRING**. The third cut shape is not one mystery, it is the
STRING-RETURNING function path, and that is a searchable target rather than a
tally.
📏 **THE PER-KEYWORD COST, WHICH IS THE NUMBER THAT DECIDES WHETHER THIS SCALES
TO 159**: one full sweep and one knife invocation covered the WHOLE batch, so
machine time is per-BATCH, not per-keyword, and amortises away. The irreducible
cost is DESIGN — read the existing row, then find a form it cannot reach — and
that is minutes per keyword and does not parallelise onto the machine. **So
breadth scales, and the binding constraint is authorship, not wall time.**
🌾 **BREADTH BATCH 3 (D-KWBREADTH, 2026-09-14) — A NEGATIVE RESULT, AND IT CLOSES
THE THIN-EIGHT LINE WITH A MEASURED REASON.** 🔴 **THIN COVERAGE AND *BROADENABLE*
COVERAGE ARE NOT THE SAME THING.** `kwcover` ranks by EXERCISE, and a keyword can
be thin **because there is nothing to exercise** — so the screening step is
reading each candidate's EXISTING row, and it is the cheap step that saves the
expensive one.
| of the thin eight | why breadth cannot help |
|---|---|
| `SET` `IPL` `CMD` | refuse ON SIGHT — ERR 5 on **every** reference; no working behaviour exists to broaden |
| `CALL` | its row tests that the word is RESERVED, which exercises the TOKENISER, not a handler |
| `ATTR$` | its exec line is `None` (MSX-DOS2-era, measured for the record) |
| `BSAVE` | **already** breadth-quality: a round trip, POKE 99 → BSAVE → overwrite with 7 → BLOAD → read 99 back |
| `CVD` | done in batch 2 |
| `DELETE` | the one real candidate — and it was MEASURED, not assumed |
🔬 **`DELETE` OF AN EXISTING LINE SILENTLY TERMINATES THE PROGRAM** — no error, no
output — and **all three machines agree**, both references included
([`deleterange_probe.py`](https://github.com/andete/zerobas/blob/8525679eaf65/scratchpad/deleterange_probe.py), VG-8020 · CF-3300 · zerobas). The no-delete
CONTROL prints `[C9]` on all three, so the harness and the program shape are sound
and the silence is `DELETE`'s own doing; `DELETE 30-40` over existing lines behaves
the same. 🎯 **So its success path CANNOT CARRY A VALUE READING: a row for it
would read NOTHING ON BOTH SIDES, which is mode 2** — trading one blind spot for
another, which is the trade `PAD` already taught. **The thin eight yield ZERO
broadenable rows, and that is now a measurement rather than an omission.**

<!-- TODO.md@12f23e9d:303-342 -->
✅ **AND ONE USEFUL BY-PRODUCT, because the `AUTO` hazard was the reason to check:
`DELETE` RETURNS CLEANLY TO THE `Ok` PROMPT** — the `color auto goto list run`
function-key line is intact in every capture — so unlike `AUTO` (which left the
machine in LINE-ENTRY MODE and swallowed the input of 21 following rows) it would
NOT have poisoned its neighbours. The hazard was real in kind, absent in this case.
🔴 **AND THE PROBE'S OWN FIRST RUN IS THE LESSON WORTH KEEPING: REUSE THE EXISTING
TABLE, DO NOT INVENT YOUR OWN.** It supplied its own boot/reset values instead of
`basic_probe_kwsweep`'s `MACH_BOOT`/`MACH_RESET_PRE`, so the CF-3300 booted into
SCREEN 1 and every capture was the **PATTERN GENERATOR TABLE read as text** —
byte-identical for all four cases, **which is exactly what a broken leg looks like
when you want a result**. `omsx_repl` REFUSED TO CACHE IT AND SAID WHY rather than
handing back a plausible string. `basic_probe_kwsweep.py:1872` already records that
these two tables disagreeing "is what let this sit"; this probe reproduced that
exact failure by not reusing the one that exists.
🌾 **BREADTH BATCH 4 (D-KWBREADTH, 2026-09-14) — AND THE SCREEN THAT FOUND IT IS
THE REUSABLE PART.** Two row shapes predict an untouched behaviour far better than
any coverage RANK: **(a) a row that scores an ERROR leaves the SUCCESS path
untouched; (b) a row that scores a LENGTH or an EXISTENCE leaves the CONTENT
untouched** — which is exactly what `MKI$` turned out to be in batch 2.
⚠️ **AND THE SCREEN ITSELF OVER-FLAGGED, THE SAME WAY THE KNIFE DID.** A regex
looking for `LEN(` named `inkey` a candidate; the row is
`PRINT"[";A$;LEN(A$);"]"` → `[A 1 ]` and prints the CONTENT as well. **Every
candidate was then confirmed by READING its row, not by trusting the filter** —
the third time in one night that my own instrument drew a line I nearly reported
as a property of the tree.
| row | reading | what the old row could not reach |
|---|---|---|
| `using_b` | `[3.15]` | `##` needs no fraction, no point placement and no rounding; `#.##` needs all three, and 3.146 must ROUND to 3.15, not truncate to 3.14 |
| `mks_b` | `[ 65 ]` | MKS$'s CONTENT — `LEN(MKS$(1))=4` is passed by a stub returning four ZERO bytes; 1.5 packs as `65 21 0 0`, measured on the CF-3300 |
| `mkd_b` | `[ 65 ]` | the same reading on the 8-byte DOUBLE pack |
| `input_b` | `[Hello]` | the BYTES, not the COUNT — `LEN(A$)=24` is passed by a read returning 24 BLANKS; `HI.TXT` is `"Hello from zerobas-disk!"` (`tools/make_test_dsk.py`) |
🔪 **THREE OF THE FOUR ARE KNIFE-PROVEN LOAD-BEARING** (`MKS$`, `MKD$`, `INPUT`).
⚠️ **`USING` IS UNMEASURABLE, AND FOR A STRUCTURAL REASON WORTH RECORDING: token
`$E4` IS NOT IN `stmt_table` AT ALL** — `USING` is a MODIFIER of `PRINT`, not a
dispatched statement, so the statement cut cannot reach it by construction, the
way `ELSE` and `TO` cannot. That is a THIRD unconnectable-by-construction shape
beside `CALL`/`MAX` (reservedness) and it is a property of the language, not a
gap in the knife.
📏 Sweep `DIVERGENT=2 SUPPORTED=192`, the two divergences still the expected
`swap_t3`/`dskf_t3` pair, no `UNREADABLE`.

<!-- TODO.md@12f23e9d:343-384 -->
🌾 **BREADTH BATCH 5 (D-KWBREADTH, 2026-09-14) — THE CONSTANT-MARKER SHAPE, AND A
THIRD DIVERGENCE THAT WAS NOT A DEFECT.** Screening every row (not just
single-row keywords) found **twenty that print only a CONSTANT MARKER**: they
score that the word RAN and nothing about what it DID. Some are legitimate — for
`IF`/`THEN`/`ELSE` the marker's IDENTITY is which branch was taken — but where the
effect is separately readable, the marker is the whole of the evidence.
| row | reading | the effect its marker could not see |
|---|---|---|
| `clear_b` | `[ 1 ]` | `CLEAR` really RESETS variables — `A=5:CLEAR:A=A+1` reads 1, where a CLEAR that did nothing leaves 6. `clearkw` prints `[5]` |
| `locate_b` | `[N 5 ]` | the **ROW** argument, read back through `CSRLIN`. `locate` sets only a COLUMN and scores the marker's INDENTATION |
🔪 Both **knife-proven LOAD-BEARING**. Sweep back to `DIVERGENT=2 SUPPORTED=194`.
🔴 **AND `locate_b` WALKED INTO A WARNING SITTING TWO ROWS AWAY FROM IT.** Written
plainly it came back **DIVERGENT — and the VALUES AGREED**: ref `|||[ 5 ]` vs zb
`||||[ 5 ]`, three wrap pipes against four. `LOCATE` MOVES THE CURSOR, so the blank
lines ahead of the output depend on ambient screen state and **the row was
measuring SCREEN GEOMETRY rather than the keyword.** The `csrlin` row below it
already carries both the diagnosis (*"the VALUE is ambient scroll state"*) and the
remedy (*"Anchored with CLS all three agree everywhere"*). 🎯 **A THIRD DIVERGENCE
IS A NEW FINDING — AND THE FINDING WAS ABOUT MY ROW, NOT THE INTERPRETER.
INVESTIGATE BEFORE FILING, ALWAYS: the values matching while the verdict says
DIVERGENT is the signature of an APPARATUS difference.**
⚠️ **AND THE `CLS` THEN COST THE ECHO — THE NEXT TRAP IN THE SAME CORNER.**
Anchored but untagged, the row read `UNREADABLE ?noecho` on BOTH sides, because
`CLS` erases the echoed command the capture keys on. `NOECHO:` exists for exactly
that; the row is now captured by its own marker `[N` (the free one — `C D G L O Q
R S T W Z` were taken). **Two fixes, each of which created the next problem, and
both were already documented in this file by somebody who had met them.**
🌾 **BREADTH BATCH 6 (D-KWBREADTH, 2026-09-14) — ONE READBACK PATH TURNED TWO
CONSTANT MARKERS INTO VALUES.** `sound` writes PSG register 7 and prints `[7]`;
`outkw` writes the PSG ADDRESS LATCH and prints `[8]`. Neither observes what
landed — and I had written the PSG off as having no readback. **It has one:
`OUT &HA0,<reg>` selects a register and `INP(&HA2)` reads it**, so both effects
are observable and one mechanism served both rows.
| row | reading | the effect its marker could not see |
|---|---|---|
| `sound_b` | `[ 123 ]` | the byte `SOUND` actually DELIVERED, read back out of the PSG |
| `out_b` | `[ 77 ]` | the whole `OUT` → `INP` round trip through the DATA port; `outkw` writes only the ADDRESS latch and never reads it back |
🔪 **Both knife-proven LOAD-BEARING.** Sweep `DIVERGENT=2 SUPPORTED=196`.
⚠️ Register 0 (channel A fine tune) is used rather than 7 because it is a plain
8-bit cell **and because the MIXER is left exactly as it was — nothing is made
audible, and nothing is left changed for the rows that follow** (the `AUTO`
lesson: a row that mutates machine state is a row that can poison its neighbours).

<!-- TODO.md@12f23e9d:385-426 -->
🌾 **BREADTH BATCH 7 (D-KWBREADTH, 2026-09-14) — `BEEP` IS OBSERVABLE TOO, AND
THE CONSTANT-MARKER SCREEN IS NOW COMPLETE.** `beep_b` reads `[ 184 ]`,
**knife-proven LOAD-BEARING**; sweep `DIVERGENT=2 SUPPORTED=197`.
| case (`evidence/beepobs_probe.py@a5bdd1314`, all three machines) | PSG reg 7 |
|---|---|
| at rest — no `SOUND`, no `BEEP` | **184** |
| `SOUND 7,255`, no `BEEP` | **191** (`$BF`, the write masked) |
| `SOUND 7,255` **then** `BEEP` | **184** — BEEP put the mixer back |
🔴 **AND THE FIRST RUN OF THAT PROBE COULD NOT SEE IT: ITS CONTROL READ REGISTER 8
WHILE THE CHANGE WAS IN REGISTER 7.** `184` would have been read as *"nothing
happened"*, and the only thing separating that from the truth was a no-BEEP
reading OF THE SAME CELL. **A CONTROL AIMED AT THE WRONG CELL EXCLUDES NOTHING** —
the `a-case-that-agrees-can-agree-for-the-wrong-reason` rule, applied to the
CONTROL rather than to the case.
📋 **THE CONSTANT-MARKER CLASSIFICATION, FINISHED — so the next author does not
re-derive it.** Four rows gained an EFFECT reading (`clearkw`→`clear_b`,
`locate`→`locate_b`, `sound`→`sound_b`, `outkw`→`out_b`, plus `beep`→`beep_b`);
the rest are blocked, **and every reason was already written in this file**:
| row | why the marker is the honest limit |
|---|---|
| `renum` | its own note: *"RENUM stops the program, so nothing after it runs in the same case"* |
| `waitkw` | its own note: the first attempt BLOCKED FOR EVER BY DEFINITION (mask 0 can never satisfy `((INP(port) XOR xor) AND mask) <> 0`), and zerobas's silence was CORRECT. The one satisfiable port (VDP status bit 7) is READ-TO-CLEAR and would disturb the BIOS interrupt handler |
| `newkw` `deletekw` | program mutators; `DELETE` was MEASURED to terminate the program silently |
| `listkw` | `LIST` prints the PROGRAM while the row's own typed source is already on screen — ambiguous BY CONSTRUCTION |
| `stopkw` `files` `merge` `csave` | the marker sits before a halt or an I/O side effect with no readback in this harness |
🎯 **THIRTEEN BREADTH ROWS ACROSS SEVEN BATCHES, AND THE SCREEN THAT FOUND THEM IS
THE DELIVERABLE**: a row scoring an **ERROR** leaves the SUCCESS path untouched; a
row scoring a **LENGTH or EXISTENCE** leaves the CONTENT untouched; a row scoring a
**CONSTANT MARKER** leaves the EFFECT untouched. ⚠️ **And every screen over-flags,
so each candidate is confirmed by READING its row** — a `LEN(` regex nominated
`inkey`, whose row prints `A$` as well.
🌾 **BREADTH BATCH 8 (D-KWBREADTH, 2026-09-14) — THE FOURTH SCREENING AXIS: A
BOOLEAN READING SCORES A HALF-PLANE, NEVER THE VALUE.** Six rows read `>0`,
`>1000`, `<1` or `>=`, and `VDP(1)>0` is `-1` for ANY non-zero register read — the
note beside it already said the number is **240**, so the value was known and
simply not scored.
| row | reading | what the half-plane hid |
|---|---|---|
| `vdp_b` | `[ 240 ]` | the register's VALUE; `>0` passes on any wrong non-zero read |
| `varptr_b` | `[ 8 ]` | the array element STRIDE (MSX defaults to DOUBLE) |
| `fre_b` | `[ 99 ]` | what `DIM Z(9)` COSTS |
| `rnd_b` | `[ 438 ]` | the PRNG **SEQUENCE** |

<!-- TODO.md@12f23e9d:427-467 -->
🎯 **AND `rnd_b` ANSWERS THE QUESTION THE `rnd` ROW EXPLICITLY DECLINES.** That
note says whether zerobas's PRNG sequence matches the reference's is *"a separate
question this row does not ask"*. **It is now measured: `RND(negative)` reseeds
deterministically, and `INT(RND(-1)*10000)` is 438 on the VG-8020, the CF-3300 AND
zerobas** — the generator itself agrees, not merely its range.
⚠️ `VARPTR`, `FRE` and `RND`'s ABSOLUTE values are machine-dependent (RAM layouts
differ; the CF-3300's disk ROM steals RAM the diskless VG-8020 keeps), so each row
reads a **DELTA** and all four were measured in `evidence/boolaxis_probe.py@a5bdd1314`
BEFORE any row was written. `VARPTR` and `FRE` are knife-proven LOAD-BEARING;
**`RND` is among the 18 the knife refuses**, so its connectedness is unmeasurable.
Sweep `DIVERGENT=2 SUPPORTED=201`.
🔴 **AND `varptr_b` SHIPPED A FALSE JUSTIFICATION FOR ONE SWEEP, CAUGHT ONLY BY
READING THE VALUE.** It read `[-3 ]`, not `[ 8 ]` — **and was scored SUPPORTED,
because both machines agreed on −3.** The cause was MY OWN line-length split: MSX
stores SIMPLE variables BEFORE arrays, so creating `B` after taking
`A=VARPTR(Z(1))` **MOVED THE ARRAY between the two reads.** The 34-char body limit
forced the split, and the split changed the thing being measured
[[apparatus-is-part-of-the-measurement]]. `A=0:B=0` up front pins the array.
**A row can agree across machines, pass its gate, and still contradict the note
that justifies it — which is why the standing rule is READ WHAT THE ROW SAW, NOT
THE VERDICT IT PRINTED.**
🌾 **BREADTH BATCH 9 (D-KWBREADTH, 2026-09-14) — THE FIFTH AXIS: A ROW THAT
EXERCISES ONE ARGUMENT COUNT OF A VERB THAT TAKES SEVERAL.**
| row | reading | the form the old row could not reach |
|---|---|---|
| `instr_b` | `[ 3 ]` | the 3-argument START form. `instr` uses TWO args, and the only 3-arg coverage is `instr_t3`, which passes an **INVALID** start of 0 — so a start that is parsed and then DISCARDED finds the first `A` and reads 1 |
| `linekw_b` | `[P 15 ]` | the `,B` **BOX** form. (9,1) is the rectangle's TOP-RIGHT CORNER and **not** a point on the diagonal a `,B`-ignoring `LINE` would draw between the same two endpoints, so a discarded `,B` reads 4 |
🔪 Both **knife-proven LOAD-BEARING**. Sweep `DIVERGENT=2 SUPPORTED=203`.
🎯 **NINETEEN BREADTH ROWS ACROSS NINE BATCHES, AND THE FIVE SCREENING AXES ARE
THE DURABLE PART** — each names a SHAPE of row whose reading cannot see a whole
class of defect: an **ERROR** reading leaves the SUCCESS path untouched; a
**LENGTH or EXISTENCE** reading leaves the CONTENT untouched; a **CONSTANT
MARKER** leaves the EFFECT untouched; a **BOOLEAN** leaves the VALUE untouched;
and **ONE ARGUMENT COUNT** leaves every other form untouched. ⚠️ Every one of them
over-flags, so a candidate is confirmed by READING its row, never by the filter.
🌾 **BREADTH BATCH 10 (D-KWBREADTH, 2026-09-14) — AXIS (e) ON THE GRAPHICS
VERBS.** Both **knife-proven LOAD-BEARING**; sweep `DIVERGENT=2 SUPPORTED=205`.
| row | reading | the form the old row could not reach |
|---|---|---|
| `drawkw_b` | `[E 15 ]` | a DIFFERENT direction command. `drawkw` drives only `R`, which a `DRAW` implementing just that one — or ignoring the letter and moving right — passes. `D` draws DOWN, so the pixel read is BELOW the start |
| `circlekw_b` | `[F 15  4 ]` | the START/END **ARC** arguments. `circlekw` draws a FULL circle |

<!-- TODO.md@12f23e9d:468-518 -->
🎯 **AND `circlekw_b` READS TWO PIXELS ON PURPOSE, WHICH IS WHAT MAKES IT
DISCRIMINATING.** A full circle gives `15 15`, a correct arc `15 4`, an absent
`CIRCLE` `4 4`. **Reading only the OFF-arc pixel would have been blank on both
sides — mode 2 — because a `CIRCLE` that drew nothing leaves it blank too.** The
on-arc pixel is what separates "the arc arguments were honoured" from "nothing was
drawn at all", and without it the row would have agreed for the wrong reason.
🌾 **BREADTH BATCH 11 (D-KWBREADTH, 2026-09-14) — `psetkw_b` reads `[H 7 ]`,
knife-proven LOAD-BEARING; sweep `DIVERGENT=2 SUPPORTED=206`.** The `psetkw` row
draws in colour **15, the default foreground**, which is also exactly what a `PSET`
that PARSED AND DISCARDED its colour argument would leave. 7 is neither the
foreground nor the blank 4, so the row reads the COLOUR ARGUMENT rather than
"something was drawn".
🔭 **AND A NAMED GAP FOR THE NEXT SLICE, WITH THE REASON IT IS NOT A QUICK ROW:
`ON` HAS THREE FORMS AND ONLY `ON ERROR GOTO` IS COVERED.** There is no
`ON n GOTO` and no `ON n GOSUB` row anywhere in the sweep — the INDEX-SELECTED
jump, which is the form a 1985 listing actually uses, is unexercised. Writing it
needs SEPARATE numbered lines as jump targets, and **`as_stored` packs statements
GREEDILY into ≤34-char bodies**, so the targets merge into one line unless the
statement lengths are chosen to prevent it. `runkw` is the precedent and its note
says so out loud — *"`RUN 20` NAMES A LINE `as_stored` CHOSE … the packing was
printed before the row was written"*. **A deliberate packing, not a quick row.**
✅ **BREADTH BATCH 12 (D-KWBREADTH, 2026-09-14) — THE `ON` GAP IS CLOSED.**
`ongoto` reads `[J99]`, **knife-proven LOAD-BEARING**; sweep
`DIVERGENT=2 SUPPORTED=207`. The packing was PRINTED BEFORE THE ROW WAS WRITTEN,
as `runkw`'s note prescribes:
```
10 ON 2 GOTO 20,30:PRINT"[J00]":END
20 REM ZQ:PRINT"[J77]":END
30 PRINT"[J99]":END
```
🎯 **THREE DISTINCT READINGS, WHICH IS WHAT MAKES IT DISCRIMINATING**: `[J99]` if
the INDEX is honoured, `[J77]` if the `ON` jumps to the FIRST target whatever the
index, `[J00]` if it never jumps at all. A two-way reading could not have
separated "wrong target" from "no jump".
⚠️ **The `REM ZQ` is LOAD-BEARING PACKING, not decoration** — without it the two
handlers merge into one body and line 30 does not exist. And the targets read
`20,30` rather than `30,40` **because that substitution preserves every statement
LENGTH, so the packing is unchanged**; a longer target number would have re-packed
the program underneath the row.
✅ **BREADTH BATCH 13 (D-KWBREADTH, 2026-09-14) — `ON n GOSUB`, AND A KNIFE
VERDICT THAT WAS ABOUT THE PAIRING.** `ongosub` reads `[K 99 ]`; the pin now holds
**108 knifed, 105 CONNECTED, 3 not** (`CALL`, `MAX`, `PAD`). Sweep
`DIVERGENT=2 SUPPORTED=208`. The packing was **SEARCHED FOR, not guessed** — the
greedy packer merges the handlers unless the padding before each fills its body to
the 34-char limit, and **no padding below 22 characters does it**:
```
10 ON 2 GOSUB 30,40:PRINT"[K";A;"]"
20 END:REM ZZZZZZZZZZZZZZZZZZZZZZ
30 A=77:RETURN:REM QQQQQQQQQQQQQQ
40 A=99:RETURN
```

<!-- TODO.md@12f23e9d:519-560 -->
🔴 **AND `GOSUB:ongosub` CAME BACK 🔴 BLIND — WHICH WAS TRUE OF THE PAIRING, NOT OF
THE ROW.** Cutting `ON` breaks it (LOAD-BEARING); cutting `GOSUB` changes nothing,
because **`ON n GOSUB` IS DISPATCHED ENTIRELY BY `ON`'s HANDLER, WHICH CONSUMES THE
`GOSUB` TOKEN INLINE** rather than going through `stmt_table`'s GOSUB entry. That
is a fact about the interpreter, and a lesson about the instrument: **A BLIND
VERDICT CAN MEAN "YOU CUT THE WRONG KEYWORD FOR THIS ROW".**
🔴 **AND THE WRONG PAIR SILENTLY OVERWROTE A GOOD READING.** The pin is merged BY
KEYWORD, so `GOSUB:ongosub` recorded GOSUB as `connected: False, row: 'ongosub'`,
replacing the full sweep's correct `gosubkw` result — **a keyword flipped from
connected to unconnected by a run that was never about it.** Repaired by re-knifing
each keyword with its OWN row, and `kwknife.py` now **WARNS when a CLI pair names a
row whose subject (`tier_table.stmt_keyword`) is a different keyword**, verified by
running it on the pairing that caused it.
🌾 **BREADTH BATCH 14 (D-KWBREADTH, 2026-09-14) — `presetkw_b` reads `[M 9 ]`,
knife-proven LOAD-BEARING; sweep `DIVERGENT=2 SUPPORTED=209`.** `presetkw` gives
`PRESET` NO colour, so it can only see that PRESET ERASES; `PRESET(x,y),9` draws in
9, which is neither the background 4 nor the foreground 15.
🔭 **AND AXIS (f) IS LIVE, WITH FOUR KEYWORDS INVISIBLE TO BOTH INSTRUMENTS AT
ONCE: `OPEN`, `PAINT`, `PUT` and `FIELD` HAVE NO ROW AS SUBJECT ANYWHERE IN THE
SWEEP.** They appear only inside OTHER rows' setup lines — `OPEN` carries
`inputkw`, `lof` and `save` — so:
* **`kwcover` counts them EXERCISED**, because a collected suite types them;
* **the tier table credits the row's SUBJECT**, which is the other keyword;
* **the knife cannot reach them at all** — it re-runs a keyword's OWN row, and they
  have none. Confirmed: none of the four is in `evidence/kwknife-connected.json`.
🎯 **So they are exercised, load-bearing in practice, and unattributed by every
instrument the tree has.** That is a denominator gap, not a coverage gap, and it is
the sharpest thing axis (f) has turned up.
⚠️ **`OPEN`'s own row is NOT a quick write**: the untested forms are `FOR OUTPUT`
and `FOR APPEND`, which CREATE OR EXTEND A FILE on the shared fixture — and this
file's own rule is that **every row which READS the fixture is placed ahead of
every row that CHANGES it, so both sides walk the identical sequence**
[[apparatus-is-part-of-the-measurement]]. A write row has to be PLACED, not just
written.
✅ **BREADTH BATCH 15 (D-KWBREADTH, 2026-09-14) — TWO OF THE FOUR UNATTRIBUTED
KEYWORDS NOW HAVE ROWS THEY ARE THE SUBJECT OF.** Both **knife-proven
LOAD-BEARING**, and both now appear in the pin where neither could before; sweep
`DIVERGENT=2 SUPPORTED=211`.
| row | reading | why it is the keyword's own |
|---|---|---|
| `paintkw` | `[U 15 ]` | a box drawn with `LINE ,B` bounds the flood and (15,15) is INTERIOR — a pixel **nothing but a FILL sets**, so 15 filled against 4 blank |
| `putsprite` | `[V 50 ]` | the SCREEN 2 sprite ATTRIBUTE table at `$1B00` (6912), whose first byte is the sprite's Y — read straight back out of VRAM. `spritekw` round-trips `SPRITE$`, which is the **PATTERN** table and a different store |

<!-- TODO.md@12f23e9d:561-604 -->
🎯 **Both readings match their notes exactly** — `[V 50 ]` confirms `$1B00` really
is the attribute base and its first byte really is Y, so neither row repeats
`varptr_b`'s false justification. `OPEN` and `FIELD` remain, and both need the disk
fixture and a PLACEMENT decision rather than just a row.
✅ **BREADTH BATCH 16 (D-KWBREADTH, 2026-09-14) — `OPEN` HAS A ROW OF ITS OWN AND
IS IN THE PIN.** `openkw` is **knife-proven LOAD-BEARING**; sweep
`DIVERGENT=2 SUPPORTED=212`. Every other use of `OPEN` in this file is `FOR INPUT`
apparatus, so the `FOR OUTPUT` form was untested: create, write, close, reopen and
read `LOF`.
🔴 **PLACEMENT WAS THE HARD PART, NOT THE ROW.** It CREATES a file, and `files`
and `lfiles` LIST the directory while `dskf` reads FREE SPACE — a new file moves
all three readings. So it sits after `loc`, the LAST disk row, rather than beside
the other writers, which is the D-KWDISK rule applied rather than rediscovered.
🔴 **AND IT READ 5 WHERE MY NOTE CLAIMED 4 — `varptr_b`'s failure shape, caught
this time before the commit.** `"AB"` plus CRLF is four bytes and the file measures
**five on both machines**. The note now states 5 as MEASURED and names the likely
fifth byte (the `$1A` EOF marker Disk BASIC appends on CLOSE) **as a cause that has
NOT been read back** — because a green verdict says nothing about whether the
justification beside it is true.
🔭 **`FIELD` remains**, and needs the fixture plus the same placement care.
✅ **BREADTH BATCH 17 (D-KWBREADTH, 2026-09-14) — `FIELD` CLOSES AXIS (f). ALL
FOUR UNATTRIBUTED KEYWORDS NOW HAVE ROWS THEY ARE THE SUBJECT OF, AND ALL FOUR ARE
IN THE PIN.** `fieldkw` reads `[WXYZ]`, **knife-proven LOAD-BEARING**; pin **112
knifed, 109 CONNECTED, 3 not** (`CALL`, `MAX`, `PAD`), no junk keys; sweep
`DIVERGENT=2 SUPPORTED=213`.
The row is the RANDOM-access round trip: `OPEN … AS#1` with **no `FOR` clause**,
`FIELD` binds a buffer slice, `LSET` fills it, `PUT` writes record 1 and `GET`
reads it back. **The four verbs are load-bearing TOGETHER** — the reading fails if
any one of them does — and it is placed after `loc` and `openkw` because it CREATES
a file and `files`/`lfiles`/`dskf` must read the fixture first.
🎯 **AND THE NOTE WAS WRITTEN FROM THE MEASUREMENT, NOT BEFORE IT.** The row
shipped its first sweep with *"reading pending measurement"* in place of a number,
and `[WXYZ]` was written in only once both machines had printed it. That is the
direct answer to `openkw` claiming 4 where the file measured 5, and to `varptr_b`
claiming a stride of 8 while reading −3: **a note that predicts is a note that can
be wrong while every gate stays green.**
🌾 **BREADTH BATCH 18 (D-KWBREADTH, 2026-09-14) — AXIS (g): A READING THAT SAMPLES
ONE POINT OF A RANGE.** Measured across the whole row set rather than guessed: the
graphics rows use SCREEN 0, 1 and 2 and **never SCREEN 3**, and **every one of the
17 file rows opens channel #1** — the channel NUMBER was a constant in all of them.
| row | reading | the range it widens |
|---|---|---|
| `psetkw_c` | `[X 15 ]` | the same verb in SCREEN **3**, multicolour with its own VRAM layout, so plot and read-back both take a different address calculation. Knife-proven LOAD-BEARING |
| `openkw_b` | `[He]` | channel **#2**, needing `MAXFILES` raised. `OPEN` was already proven connected by `openkw`, so this widens the ROW SET rather than the pin |

<!-- TODO.md@12f23e9d:605-648 -->
🔴 **AND `openkw_b` COST SIX SWEEPS, EVERY ONE OF THEM MY OWN DOING.** (1) Written
with HI.TXT on both channels it went DIVERGENT — **not a new finding**: that is
`e.same2`, an already-filed TIER 5 item (same file on two channels: refused on the
CF-3300, accepted here), so the first version earns its minute only as
CORROBORATION that the filed defect is live. (2) With TEST.BIN as the second file it
read `File not found`, because it sat after `dsko` — *"rewrites the first byte of
the root directory"* — and TEST.BIN is the FIRST entry. (3) Moved among the readers
it read `[ 0 ]`, zero on both sides, which is mode 2. **🎯 THE ORDERING RULE CUTS
BOTH WAYS: a writer must go last, and a READER MUST GO BEFORE THE WRITERS OR IT
READS A FIXTURE THAT HAS MOVED** — I had filed it with the writers by reflex, though
`MAXFILES` is MACHINE state and both opens are `FOR INPUT`, so it creates nothing.
(4) 🔴 **AND THE LAST IS THE BEST: THE `MAXFILES=1` RESTORE HAD TO MOVE AFTER THE
`PRINT`.** Assigning `MAXFILES` performs an implicit CLEAR, so restoring it before
the readout WIPED `A$` and the row read `[]` — **the tidy-up that keeps the machine
as it was found destroying the measurement it was there to protect.**
🔬 Two behaviours measured along the way, identical on both machines and therefore
faithful rather than defects: with a second channel open `LOF(1)` reads 0 where
`lof` reads 26 with one, and a read from #1 while #2 is open returns nothing.
🌾 **BREADTH BATCH 19 (D-KWBREADTH, 2026-09-14) — AXIS (g) CONTINUED, AND THE
RANGES WERE MEASURED, NOT GUESSED.** Counting across the whole file: **every
`SPRITE$` and `PUT SPRITE` uses SPRITE 0**, and **every `ERROR` raised is 7** — two
ranges sampled at exactly one point. `spritekw_b` reads `[Y 222 ]`, **knife-proven
LOAD-BEARING**; sweep `DIVERGENT=2 SUPPORTED=216`.
🎯 **THE WRITE ORDER IS THE DISCRIMINATOR, AND GETTING IT BACKWARDS WOULD HAVE MADE
THE ROW USELESS.** Sprite 3 is written FIRST and sprite 0 SECOND, then 3 is read
back: indexed correctly that returns 3's own byte (222); if the index were
discarded both writes would land in one place and the read would return 0's (111).
**Writing 0 first would have made both answers identical** — the row would have
agreed whether or not the pattern-table index worked at all.
🔭 **`ERROR` is the remaining one-point range**: six rows raise code 7 and nothing
raises any other, so every error code's own path is unexercised. Its rows use the
`ON ERROR GOTO` + line-number shape, so a second code needs the packing printed
first, as `ongoto` and `ongosub` did.
✅ **BREADTH BATCH 20 (D-KWBREADTH, 2026-09-14) — THE `ERROR` CODE RANGE IS OPEN.**
`errorkw_b` reads `[I 53  10 ]`, **knife-proven LOAD-BEARING**; sweep
`DIVERGENT=2 SUPPORTED=217`. All six existing rows raise code **7**, so an
implementation that IGNORED the operand and always raised 7 would pass every one of
them. `ERR` returns **53**, so the operand is honoured; `ERL` returns **10**, the
line that raised it.
🎯 **BOTH `ERR` AND `ERL` ARE READ ON PURPOSE**, so the row separates *"the right
error"* from *"an error at the right line"* — either alone would agree for the
wrong reason, the same design point as `circlekw_b`'s second pixel and
`spritekw_b`'s write order. The packing was PRINTED before the row was written and
matches the existing shape (line 10 raises, line 20 handles).

<!-- TODO.md@12f23e9d:654-689 (rest of a block whose ruling went to todo/open/D-KWPROVEN.md) -->
none asserted.
🔴 **THREE THINGS WERE MISSING AND ONLY ONE WAS THE NUMBER.**
* **`tier_table` could not COUNT.** `kwsweep_evidence` does `if kw not in out` — it
  keeps the FIRST row per keyword and discards every other one, so all 33 breadth
  rows were invisible to it beyond the first. `kwsweep_forms()` now counts distinct
  forms from SUPPORTED rows only; a DIVERGENT row exercises a form and FAILS it.
* **Rows could not SAY which form they exercise.** A new `FORM:<name>` tag, parsed
  over the WHOLE note and deliberately NOT through `_row_prefix_tags` — `NOECHO:`
  is matched with `startswith` and must be a note's first token, so widening the
  prefix run would have changed where `PROVES-T3:` is seen on every row that has
  both.
* **N had to be AUTHORED, not derived.** `tools/kwforms.py` holds it as data with
  its reason. Deriving N by counting our own handler's argument branches would be
  **CIRCULAR** — a keyword we implemented too simply would get a lower bar and pass
  more easily, grading the test against the thing under test. A keyword with no
  entry is **UNRATED, never satisfied**: absence of a bar is not a bar of zero.
🎯 **AND THE FORM TAG IMMEDIATELY EARNED ITSELF: `psetkw` AND `psetkw_b` ARE THE
SAME FORM.** Both drive `PSET(x,y),c` and differ only in WHICH colour, so counting
ROWS would have called PSET two-thirds done on one form. PSET's four are
`colour-explicit`, `colour-default` (`[A 11 ]` — the CURRENT foreground, so a
hard-coded 15 fails), `step-relative` (`[B 15 ]` — five right of the last point, so
an absolute reading leaves the pixel blank) and `mode-screen3`.
🔴 **TWO BUGS FOUND BY CROSS-CHECKING RATHER THAN BY THE GATES.** (1) `psetkw_c`'s
crunch body was `'screen 3'`, so **`stmt_keyword` credited the row to SCREEN** — a
row named `psetkw_c`, testing PSET, scored for a different keyword and vanished
when PSET's forms were counted. **The CRUNCH BODY decides the subject, not the row
key.** (2) The open-item clause: `keyword_tiers`' entry is a TUPLE
`(tier, lines, evidence)`, and `(None, [], 'SUPPORTED')` is **TRUTHY** — testing
`bool(entry)` marked every keyword as carrying an open item and reported PSET
blocked by one it does not have. Only comparing against `PAINT`, which really does
carry a TIER 4 item, exposed it. Both are now selftests (S26–S28).
🎚️ **AND `CLEAR` IS THE SECOND, AT 3/3 FORMS** — `bare`, `string-space`, `himem`.
Its N is **3 where PSET's is 4**, which is the rule working as ruled: `CLEAR` has no
coordinate or mode dimension, so its whole surface is
`CLEAR [<string space>[,<himem>]]`. Both new rows are knife-proven LOAD-BEARING;
sweep `DIVERGENT=2 SUPPORTED=220`.

<!-- TODO.md@12f23e9d:690-729 -->
🔬 **`clear_c` WAS MEASURED IN ISOLATION FIRST** (`evidence/clearhimem_probe.py@3934b4f4d`),
because it carries TWO hazards at once: it lowers a GLOBAL ceiling, so every later
row would run with less memory unless the original is restored (the `AUTO` hazard),
and **`CLEAR` WIPES VARIABLES, so the original cannot be held in one** (the
`MAXFILES` trap). The original is parked in RAM at `$E003/$E004` — **above the
lowered ceiling, where BASIC will not touch it** — and the restore runs AFTER the
readout.
🎯 **AND THE ROW READS THE *SET* CEILING, NOT THE RESTING ONE.** At rest `HIMEM` is
**62336** on the VG-8020 and here but **56951** on the CF-3300, whose disk ROM
steals RAM — so a row reading the resting value would have DIVERGED for a reason
that is not a defect. `53248` (`$D000`) is what all three read once it is SET.
⚠️ The restore is `CLEAR 100,B` and not the 39-character expression: **a single
statement over 34 chars fits NEITHER mode**, and the split form was MEASURED to
still see `B` — the argument is evaluated before the clear takes effect.
🎚️ **AND `PRESET` IS THE THIRD, AT 4/4** — `colour-default`, `colour-explicit`,
`step-relative`, `mode-screen3`. Its syntax mirrors PSET's, so its N mirrors it
too, which is the first evidence the rule TRANSFERS rather than having been fitted
to the keyword it was built on. Both new rows knife-proven LOAD-BEARING; sweep
`DIVERGENT=2 SUPPORTED=222`.
🎯 **BOTH READ TWO PIXELS, ONE THE VERB MUST CHANGE AND ONE IT MUST LEAVE** —
`[1 4  15 ]` and `[2 4  15 ]`. A lone `4` cannot tell *"PRESET erased it"* from
*"PSET never drew it"*, and the erase verbs are exactly where that confusion is
free to happen.
⚠️ **DIGIT MARKERS, BECAUSE EVERY SINGLE-LETTER `NOECHO` MARKER A–Z IS TAKEN** —
and a letter marker would be a PREFIX of any two-letter one, since `marker_tail`
matches by SUBSTRING: `[A` would happily find a row printing `[AA`. `[1` and `[2`
cannot collide with the `[T1]`/`[R1]`/`[C1]` style already in use, because those
put a letter after the bracket.
🎚️ **AND `COLOR` IS THE FOURTH, AT 3/3 — AND IT IS THE ONE THAT TESTS TRANSFER,
BECAUSE ITS SHAPE IS NOT PSET'S.** `COLOR [fg][,bg][,border]` is three POSITIONS,
so the form that matters is the **OMISSION**: a parser that shifted `COLOR ,5` left
would write the background value into the foreground. `colorkw_b` reads `[3 5  7 ]`
and `colorkw_c` `[4 3  7 ]` — the changed cell, **and FORCLR still 7**, so the
omitted position was SKIPPED and not shifted. Both knife-proven LOAD-BEARING;
sweep `DIVERGENT=2 SUPPORTED=224`.
📊 **FOUR KEYWORDS AT TIER 1, AND THE N VALUES ARE DOING REAL WORK IN BOTH
DIRECTIONS**: `PSET` and `PRESET` at 4 (an optional trailing argument, a STEP
coordinate and a screen mode), `CLEAR` and `COLOR` at 3 (no coordinate and no mode;
`COLOR`'s three are positional). A fixed N would have been wrong for two of the
four — which is the ruling itself, demonstrated rather than argued.

<!-- TODO.md@12f23e9d:738-754 (rest of a block whose ruling went to todo/open/D-KWPROVEN.md) -->
🎯 **THE ERROR NAMED: I COUNTED THE KEYWORD THAT *BEGINS* THE STATEMENT, NOT THE
STATEMENT.** `stmt_keyword` returns the FIRST keyword token, which is the wrong
granularity here — and it is not only `ON`: **`LINE INPUT` and `LINE (x,y)-(x,y)`
share a token and are entirely different statements, so a GRAPHICS row would have
vouched for CONSOLE INPUT.** Thirteen composites are implemented in this tree
(`LINE INPUT` 35 mentions in `basic/`, `DEF FN` 79, `PRINT USING` 75, `PUT #` 44,
`PRINT #` 40, `DEF USR` 19, `PUT SPRITE` 16, the five ON-traps 4–12 each), and the
old model collapsed them into six parents. ⚠️ **`ON` REACHING TIER 1 "FOR FREE" WAS
A SYMPTOM, NOT A BONUS — THE CHEAPNESS SHOULD HAVE BEEN THE TELL.**
✅ **WITHDRAWN AND SPLIT.** The `ON` entry is gone from `tools/kwforms.py`, so it is
UNRATED again; `stmt_subject()` matches an AUTHORED composite list MOST SPECIFIC
FIRST (`ON ERROR GOTO` wins over `ON GOTO`, which never matches an `ON ERROR GOTO`
body) over EVERY keyword in the body, since `ON 2 GOTO 20,30` has an expression
between its two keywords. ON's three rows now attribute to **three different
statements**, each holding ONE form and each correctly UNRATED. **Four keywords
remain at TIER 1: `CLEAR`, `COLOR`, `PRESET`, `PSET`** — none of them composite,
none affected.

<!-- TODO.md@12f23e9d:768-775 (rest of a block whose ruling went to todo/open/D-KWPROVEN.md) -->
🔬 **D-KWSUBJECT — A ROW NOW DECLARES THE STATEMENT IT IS ABOUT, BECAUSE
DERIVATION IS WRONG ON REAL ROWS (2026-09-14).** Three shapes defeat it, all
measured, none hypothetical: `using`'s crunch body is `using "##"` and **NEVER
MENTIONS PRINT**, so it scored for `USING`, a token that is not in `stmt_table` and
can never be cut; `inputkw`'s subject is `INPUT #1` but **`#` is punctuation and
invisible to keyword matching**, so it is indistinguishable from bare `INPUT`; and
the exec line cannot stand in for the body because it is apparatus-dominated
(`inputkw`'s opens a file, reads it, closes it and prints a length).

<!-- TODO.md@12f23e9d:776-819 -->
✅ **THE TAG.** `SUBJECT:PRINT_USING` in a row's note (`_` becomes a space, since a
note token cannot hold one), parsed exactly like `FORM:` — whole note, never the
prefix run, no effect on rig or flag parsing. Stored in the pin; `stmt_subject()`
prefers it over the derived value. **Five rows carry one**: `using`/`using_b` →
`PRINT USING`, `inputkw`/`input_b` → `INPUT #`, `getkw` → `GET #`.
🔴 **AND A DECLARED SUBJECT IS VALIDATED, NOT TRUSTED.** `known_subject()` accepts
only a keyword in the table or an authored statement name; anything else is
REFUSED OUT LOUD and the derived subject used instead. A typo would otherwise move
a row off its keyword and into a bucket nothing ever counts — silently, which is
the `kwcover` lesson applied to a tag. Selftests **S29** (a declared subject wins)
and **S30** (an unscoreable one is refused, not adopted).
📉 **THE HONEST CONSEQUENCE: FIVE KEYWORDS LOST EVIDENCE THEY NEVER HAD.** With
`kwsweep_evidence` keyed by SUBJECT, `GET`, `INPUT`, `ON`, `PUT` and `USING` no
longer show a row of their own — the rows did not vanish, they moved to the
statement they actually drive. **The table now reads worse and that is the point.**
🎯 **AND SEPARATING THE FOUR FALSE HOLES FROM THE ONE REAL ONE IS WHAT THE
DISTINCTION IS FOR.** MSX1 has **no bare `ON`, `DEF`, `GET`, `PUT` or `USING`
statement** — each exists only inside a composite, so "no row of its own" is the
truth about the language (`kwforms.NO_BARE_FORM`, rendered as its own bucket).
🔭 **`INPUT` IS DELIBERATELY NOT IN THAT SET, AND IT IS THE FINDING: BARE CONSOLE
`INPUT "x";A$` IS A REAL STATEMENT THIS TREE IMPLEMENTS AND HAS NEVER HAD A KWSWEEP
ROW.** Both of its rows drive the FILE form. Without the bare/composite
distinction this hole reads identically to the four that are not holes, which is
exactly how it stayed invisible. ⚠️ `input-acceptance` does exercise console INPUT
— the claim is scoped to the kwsweep denominator, not to the battery.
🚧 **D-TIERDOC — `docs/tier-status.md` IS GENERATED AND NOTHING NOTICED WHEN IT
DRIFTED (Joost, 2026-09-14: *"maybe generate the updated tier markdown after each
iteration before you run the suite?"*).** 128 green gates said nothing while the
doc's own header advertised `make tiers ARGS=--markdown` — a command that prints to
stdout and therefore writes nothing at all. Same class as a fix that falsifies the
paragraph beside it: **no gate reads prose.**
✅ **`make tiers-md-check`** regenerates to `build/tier-status.check.md` and diffs.
🔴 **AND THE PLACEMENT WAS WRONG TWICE BEFORE IT WAS RIGHT — THE INSTRUMENT
CAUGHT ITS OWN AUTHOR.** The first version put the check in `run_gates.MUTATORS`,
reasoning that it READS `build/kwsweep-verdicts.json` while the pool's own
`kwsweep` REWRITES it, so it had to run before the pool — the D-SELFMUT race,
applied by analogy. **It went RED on every run**, and the diff blamed the doc:
139 keywords with no row, the four TIER 1 awards silently gone.
🎯 **THE PIN WAS NOT STALE, IT WAS ABSENT — `run_gates.main()` OPENS WITH
`rm -rf {OUT} build`.** There is no "before the pool" in which that pin exists at
all; the pool's own `kwsweep` is what creates it. ✅ **`POSTCHECKS`, a new serial
phase AFTER the pool**, which is the STRONGER invariant anyway: the committed doc
is compared against the pin THIS battery just measured, not against whatever was
on disk when it started.

<!-- TODO.md@12f23e9d:820-863 -->
🔬 **AND THE REAL DEFECT WAS NOT THE PLACEMENT — IT WAS THAT THE GENERATOR
ANSWERED FROM A MISSING INPUT.** `tier_table.py --markdown` read an absent pin,
every `kwsweep_*` reader swallowed the `OSError` and returned `{}`, and it emitted
a confident, complete, WRONG document. ✅ **`pin_rows()` + a REFUSAL**: `--markdown`
now exits 2 naming the path and what it found, unless `--allow-no-pin` is passed.
**The refusal is what named the cause** — the MUTATORS diff alone said only "the
doc differs", and I would have gone on suspecting `selftest-check`, which I had
already measured innocent twice. [[an-instrument-can-fail-the-way-the-thing-it-replaced-failed]]
📉 **TWO MORE OF THE SAME SHAPE, IN THE GATE RUNNER, BOTH FOUND BY READING A
SUMMARY LINE THAT COULD NOT BE TRUE.** `GATES: 41/40 green` — a post-pool unit
counted in the numerator and missing from the denominator (`GATES` is what the
POOL runs; the denominator now adds `POSTCHECKS` separately). And
`wall 0s (7s build + -7s gates)` — my new phase reused the name `t0`, which holds
the battery's START. ⚠️ **BOTH PRINTED UNDER AN ALL-GREEN RUN.**
🔴 **`battery-membership-check` THEN CALLED THE NEW GATE A SUITE NOBODY RUNS** —
correctly, by its own rule: it parses the `STATIC`/`EMULATOR` triple-quoted blobs
and `POSTCHECKS` is a list literal. Widened to parse it, with `MUTATORS`
deliberately left out (every name in it is already in `STATIC`, so it is a
scheduling hint, not a membership list). Its six selftests GREEN.
🔴 **IT PROVES THE DOC MATCHES THE GENERATOR, NOT THAT THE PIN IS CURRENT.** A doc
built from a month-old pin passes. Making the pin current is the WORKFLOW step —
**`make kwsweep && make tiers-md` BEFORE staging, never after a battery** — and
that is deliberately not a gate, because a gate that ran `kwsweep` would spend 120 s
of every battery re-deriving what the battery already writes.
⚡ **D-KWBATCH1 — THE BATCHED FLOW, AND THREE MORE KEYWORDS AT TIER 1 FOR ONE
BATTERY INSTEAD OF THREE** (Joost, 2026-09-14: *"if possible switch to a more
efficient flow doing a few keywords together, avoiding too many lengthy test
runs"*). ⚠️ **WHY ONE-PER-KEYWORD WAS SO EXPENSIVE, AND WHY THE OBVIOUS SHORTCUT
IS WRONG:** `source_fingerprint()` hashes the WHOLE `probes/`+`tests/`+`tools/`
trees into ONE value, so any edit to `basic_probe_kwsweep.py` forbids D-GATESKIP
from skipping the emulator tier — 88 targets re-run for a change that can only
affect one. **That is deliberate (a proof, not a judgement about blast radius),
so the answer is BATCHING, never weakening the skip.**
📏 **MEASURED 2026-09-14:** full battery 920–952 s · `make kwsweep` ~120 s ·
`make gates-fast` ~63 s · `make kwsweep ONLY=a,b,c` for three rows, once. The loop
is now: several keywords in one edit pass → `ONLY=` for the new rows → one
`make kwsweep` → knife each row → citations `--fix` → `make kwsweep && make
tiers-md` → stage → **ONE** battery → **ONE** commit naming every keyword.
🟢 **`BEEP` AND `CLS` AT N=1, AND THAT IS THE HONEST BAR, NOT A LOW ONE.** Both
take NO arguments, so one form is the whole surface. What keeps the evidence from
being vacuous is not a second form but WHAT THE ROW READS: `beep_b` scores the PSG
mixer register BEEP restores (184 against 191 without it), and `clskw` reads
CSRLIN back — a bare marker would have been printed just as happily by a CLS that
parsed and did nothing.

<!-- TODO.md@12f23e9d:864-906 -->
🟢 **`WIDTH` AT N=2, WHERE THE SECOND FORM IS A DIFFERENT CELL, NOT A DIFFERENT
NUMBER.** MSX keeps the width PER MODE — `LINL40` ($F3AE) for SCREEN 0, `LINL32`
($F3AF) for SCREEN 1, both DECLARED — and `WIDTH` writes whichever belongs to the
current mode. `widthkw_b` reads `[0a 29  37 ]`: **the cell WIDTH must change AND
the one it must leave alone**, so a handler that always wrote LINL40 passes
`widthkw` and fails here. 🎯 **BOTH CELLS ARE SET BY THE ROW ITSELF**, because the
VG-8020 and this repack do not agree about which mode they boot into and a row
reading an untouched cell would be measuring the BOOT and reporting it as WIDTH.
🔭 ~~**`LOCATE` STOPS AT 3/4 AND THE MISSING FORM IS A RECORDED DEVIATION, NOT A
MISSING ROW.** `basic/missing.asm` O-3: the third argument is parsed,
domain-checked and then **IGNORED** — "nothing in this tree reads CSRSW ... storing
it would be a write nobody reads".~~
✅ **4/4 AND TIER 1 SINCE 2026-09-16 (D-LOCCSR); O-3 IS WITHDRAWN.** The struck
sentence is a claim about THIS TREE, and the question a form has to answer is what
the REFERENCE leaves readable. It writes **`CSRSW $FCA9`**. Measured on both
references against a POKEd sentinel of 99
([`evidence/csrsw_probe.py@3934b4f4d`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/csrsw_probe.py)):
`LOCATE ,,0` → 0, `,,1` → 1, `,,2` → **1**; zerobas left the sentinel standing on
all three. "Nobody reads it" described a gap on OUR side — never a reason not to
write what the reference writes. **10 B**, STATEMENT 148 → 149.
🎯 **THE VALUE IS FOLDED, AND ITS NEIGHBOUR'S IS NOT.** `LOCATE ,,2` stores **1**
where `SCREEN ,,2` stores **2** (D-SCRCLICK). Two adjacent work-area switches, two
opposite rules — so `,,2` was asked BEFORE either was implemented, and an
implementation generalised from one would have passed every 0-and-1 row and been
wrong for the other.
📊 **Fourteen blockers re-verified on this project, fourteen stale.** The bar comes from the REFERENCE's syntax, so
`LOCATE [X][,Y][,switch]` is four forms whatever we chose to implement.
⚠️ **A FORM WE DECLINED LEAVES THE KEYWORD SHORT OF TIER 1, AND THAT IS THE
MEASUREMENT WORKING.** New row `locate_c` covers the third of the four: `[0b 7  9 ]`
— `LOCATE ,7` after `LOCATE 9,3` moves the ROW and LEAVES the COLUMN, which is the
`COLOR` shape again. Neither `locate` nor `locate_b` could see a left-shifting
parser, because each supplies its axis in the position the shift would read anyway.
🔭 ~~**`SCREEN` STOPS AT 2/3** — `mode` and `sprite-size` covered, `key-click` has no
cell any row here can read.~~
✅ **3/3 AND TIER 1 SINCE 2026-09-16 (D-SCRCLICK), AND THE STRUCK CLAIM IS WHY THE
RULE EXISTS.** "No cell any row here can read" was an INSTRUMENT assumption, not a
fact about the machine: **`CLIKSW $F3DB`** is a published MSX work-area cell and
BOTH references move it. Against a POKEd sentinel of 99 — which is what makes a
reading of 0 a WATCHED write rather than a cell that was always 0 —
`SCREEN ,,0` → 0, `SCREEN ,,1` → 1, `SCREEN ,,2` → **2**
([`evidence/clicksw_probe.py@3934b4f4d`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/clicksw_probe.py)). zerobas left the
sentinel standing on every one: `spr_extra_arg` dispatched slot 1 and slot 3 and
let slot 2 fall through to `ret nz`. **9 B** fixes it.

<!-- TODO.md@12f23e9d:907-948 -->
🎯 **`,,2` WAS ASKED BEFORE ANY CODE WAS WRITTEN AND IT CHANGED THE CODE.** Both
references store the byte **RAW** — no fold to 0/1 — so an `and 1` would have
looked right on the first two values and been wrong on the first one anyone
varies. Row `screenkw_d` carries all three for that reason.
📊 **Thirteen blockers re-verified on this project, thirteen stale.** New row `screenkw_c` reads RG1SAV ($F3E0, DECLARED),
whose bits 1..0 ARE the sprite size: `[0c 227  224 ]`, differing by exactly 3 and
identical in every other bit. 🔴 **AND THE HISTORY SAYS WHY IT WAS WORTH A ROW:**
`SCREEN 1,,99` once applied **99 as the sprite size** (`basic/screen.asm:121`) and
NO row could see it — the old `and $03` turned it into size 3, and a wrong sprite
size does not show up in `SCRMOD`, the only cell `screenkw` reads.
🔪 **ALL THREE NEW ROWS KNIFE-PROVEN LOAD-BEARING** (`widthkw_b` → MISSING,
`locate_c` → UNREADABLE, `screenkw_c` → MISSING with the handler cut).
⚠️ **AND THE COST OF BATCHING, STATED BECAUSE IT IS THE REAL ONE:** reviewing
several keywords' rows at once is exactly where I have mis-read before (`varptr_b`
scored SUPPORTED on `[-3 ]` while its note claimed 8; `openkw_b` took six sweeps).
Each reading above was read ON ITS OWN, never off the batch's summary line.
🟢 **THE PROBE REFUSED ONCE, CORRECTLY, AND SAVED A SWEEP:** `locate_c` was written
`direct` at 61 chars and the sweep answered *"probe defect — direct-mode exec lines
exceed one screen row (38 cols)"* and measured NOTHING rather than scoring a
wrapped echo.
⚡ **D-KWBATCH2 — SIX MORE KEYWORDS FOR TWO NEW ROWS, WHICH IS WHAT THE BATCHED
FLOW IS FOR.** `POKE`, `VPOKE`, `OUT`, `SOUND`, `VDP` and `TIME` all reach TIER 1;
the first four needed only their form lists authored and their existing rows
tagged, because the evidence was already there and nothing had ever counted it.
🎚️ **FOUR OF THEM ARE N=1, AND THE DOCTRINE IS WHAT KEEPS THAT HONEST.** `POKE
a,v`, `VPOKE a,v`, `OUT p,v` and `SOUND r,v` each take two REQUIRED arguments with
no optional part, no mode and no coordinate — one behaviour, so one form. What
makes N=1 a bar rather than a formality is WHAT THE ROW READS: every one of them
reads the written byte back (PEEK, VPEEK, the PSG's own readback port), so a verb
that parsed and wrote nothing fails.
⚠️ **AND `vpoke_b` / `vpoke_b2` ARE TAGGED WITH THE *SAME* FORM NAME ON PURPOSE.**
The last byte of VRAM and the maximum byte value are SAMPLES of one behaviour.
Tagging them separately would have let three readings of one form satisfy an N of
three — which is exactly the mistake `FORM:` was introduced to stop, committed
against the very rows that motivated it.
🟢 **`VDP` AND `TIME` AT N=2, AND THE SECOND FORM IS A DIFFERENT HANDLER.**
`VDP(n)` is both an expression and an assignment TARGET (`ex_vdp_assign`,
`basic/interp.asm`), and `TIME` has a read selector (`$CB`) and a separate
`ex_time_assign` (`basic/time.asm`). **Every existing row read.** New rows
`vdp_c` → `[0d 5  4 ]` and `time_c` → `[0e 300  100 ]`, both writing TWO DIFFERENT
values so a handler that stored a constant, or ignored the assignment and left the
old value, is visible on the second reading. Both knife-proven LOAD-BEARING.

<!-- TODO.md@12f23e9d:949-992 -->
🔴 **WHAT `vdp_c` CANNOT PROVE, SAID IN THE ROW RATHER THAN LEFT TO BE ASSUMED
AWAY: MSX VDP REGISTERS ARE WRITE-ONLY AT THE CHIP.** Every reader sees the RGnSAV
mirror, so no row anywhere can witness what the VDP got. The bar is the two ACCESS
PATHS, and the row scores the assignment path — parse, evaluate, store the value
written.
🎯 **AND `timetick` IS A BOOLEAN BECAUSE IT HAS TO BE — THE SPEED ITEM REACHES
INTO THE TIER BAR.** `TIME>T` across a delay loop is all a read row can ask:
zerobas is 2.5–3.8× slower than the reference (the open TIER 4 item), so a delay
loop's TIME **value** would diverge on INTERPRETER SPEED and be reported as a TIME
defect. `time_c` is where TIME's value gets scored, because writing a known value
and reading it back has no speed dependence. ⚠️ `INT(TIME/100)` and not `TIME`:
the clock ticks between the write and the read, so the raw value is not
reproducible; divided by 100 both readings sit exactly on a multiple and are
stable for ~100 ticks.
📊 **THIRTEEN KEYWORDS AT TIER 1** — `BEEP CLEAR CLS COLOR OUT POKE PRESET PSET
SOUND TIME VDP VPOKE WIDTH`. Two batteries got the last nine of them; one battery
each would have cost seven more.
⚡ **D-KWBATCH3 — FIVE MORE, AND JOOST'S SUGGESTION CLOSES THE LIMIT `vdp_c`
STATED.** `INP`, `TRON`, `TROFF`, `CIRCLE` and a strengthened `VDP` — **seventeen
keywords at TIER 1**.
🔴 **JOOST, 2026-09-14: *"if you choose a clever write, you can see the effects in
the visual appearance of the screen"*.** He is right that the effect is reachable,
and `vdp_c`'s stated limit — *no reader can see the chip* — was too pessimistic.
⚠️ **IT IS NOT REACHABLE THROUGH THIS CAPTURE, THOUGH, AND THAT IS WORTH WRITING
DOWN: `omsx_repl` SCRAPES VRAM `$0000` DIRECTLY**, so it reads the NAME TABLE and
not the display. A blanked screen, a changed backdrop and even a moved name-table
base all look identical to it. So the witness has to be something a **PROGRAM** can
measure.
🟢 **VDP REGISTER 1 BIT 5 IS THE FRAME-INTERRUPT ENABLE.** Clear it and the
50/60 Hz interrupt stops, so JIFFY stops and **TIME FREEZES** — and nothing but the
real chip can produce that. `vdp_d` reads `[0l 0 ]` on both machines: **zerobas's
`VDP(n)=v` does reach the port**, not merely the RGnSAV mirror.
🔴 **AND THE FIRST CUT OF THAT ROW REPORTED INTERPRETER SPEED AS A VDP
DIVERGENCE.** It timed the loop TWICE — once with the interrupt off and once with
it restored — as a guard against a loop too short to tick. That doubled the run,
and zerobas is 2.5–3.8× slower (the open TIER 4 item), so the pair **outran the
capture window**: the reference answered `[0l 0 -1 ]` and zerobas printed NOTHING
AT ALL. 🎯 **THE APPARATUS WAS THE MEASUREMENT AGAIN.** Separated in
`evidence/vdpie_probe.py@a5bdd1314` with five cases, each its own boot: the CONTROL shape
answers on both, the MIRROR write lands on both (`[M 208 240 ]`), the machine
SURVIVES the write and restores the register on both (`[S 240 ]`), and the
SINGLE-loop shape reads `[1 0 ]` on both. ✅ **The guard now comes from another row
— `timetick` runs the SAME 400 iterations with the interrupt ON and requires
`TIME>T` — so "long enough to tick" is established there and not paid for here.**

<!-- TODO.md@12f23e9d:993-1032 -->
🔬 **TWO OF MY OWN ROWS WERE WRONG IN WAYS `SUPPORTED` CONCEALED, AND ONLY READING
EACH READING ON ITS OWN CAUGHT THEM.**
⚠️ **`tron_b` READ `[0k]` WITH NO TRACE — the same reading a DEAD TRON gives.**
`as_stored` packed the whole exec onto ONE numbered line, and TRON switches the
trace on *during* line 10, whose number has already been passed; with no line 20
there was nothing left to trace. **The row could never have discriminated, and it
scored SUPPORTED on both machines.** Fixed with a `REM` that forces a second line:
`[20][30][0k]`. The REM is not padding for length, it is the line the trace has to
reach.
⚠️ **`troff_b`'s NOTE CLAIMED `[10][20][30][0g]` AND THE MEASUREMENT IS
`[20][30][0g]`** — same cause for the missing `[10]`. The row IS discriminating
(line 30 is traced because the number prints BEFORE the TROFF on it runs, and 40–50
are not), but the note has been corrected to what was measured.
🎚️ **`INP` HAD ONLY A BOOLEAN, THE FOURTH SCREENING AXIS.** `INP(&HA8)>0` passes on
any wrong non-zero read — the same defect `vdp_b` fixed for `VDP`. `inp_b` drives a
known byte out to PSG register 0 and reads it back: `[ 66 ]`. ⚠️ **Its CRUNCH BODY
is `a=inp(&ha2)` so the reading is scored for INP** — `out_b` drives the same path
but its subject is OUT.
🎚️ **`TRON`/`TROFF` BOTH PRINTED A CONSTANT `[ok]`, THE THIRD SCREENING AXIS.** The
effect is scrapeable: MSX TRON prints each line number in brackets as it executes,
the way `listkw` scores the listing itself.
🟢 **`CIRCLE` AT N=5** — `CIRCLE [STEP](x,y),r[,[c][,[start][,[end][,aspect]]]]`.
Three new rows, each reading a pixel it must draw **and** one it must not:
`circlekw_c` STEP `[0h 15  4 ]` (an ignored STEP centres on (20,20), which draws
through (30,20) and leaves (60,50) blank — **both** readings move), `circlekw_d`
aspect `[0i 15  4 ]` ((50,70) is exactly on the rim of the circle an ignored aspect
would draw), `circlekw_e` default colour `[0j 11  4 ]` (the rim takes FORCLR and not
a hardcoded 15, and the centre reading keeps a FILLED circle from passing).
🔪 **ALL SEVEN NEW ROWS KNIFE-PROVEN LOAD-BEARING** — and `INP` needed
`kwknife.py --fn`, because it is a FUNCTION: the statement-mode pair cut a
`stmt_table` entry INP does not have and reported 🔴 BLIND. ⚠️ **A BLIND VERDICT CAN
MEAN THE WRONG CUT SHAPE, NOT A BLIND ROW.**
⚡ **D-KWBATCH4 — `LINE` AT N=6, THE WIDEST BAR IN THE TABLE, PLUS FIVE CHEAP
ONES. TWENTY-THREE KEYWORDS AT TIER 1.**
🟢 **`LINE [[STEP](x1,y1)] - [STEP](x2,y2) [,[c][,B|BF]]`** (`basic/graphics.asm`)
— six behaviours, and the three suffix forms really are three: a segment, an
OUTLINED box and a FILLED box are different drawings between the same two points.
The first coordinate is OPTIONAL and continues from the last point (GRPAC), a form
no other graphics verb here has. **N=6 is the widest in the table and it should
be** — LINE has more distinct shapes than any other MSX1 graphics statement.

<!-- TODO.md@12f23e9d:1033-1078 -->
🎯 **EVERY NEW ROW READS A PIXEL IT MUST DRAW *AND* ONE WHERE THE WRONG READING
WOULD HAVE DRAWN** — not merely somewhere blank, which only proves the screen is
not all 15. `linekw_d` STEP `[0o 15  4 ]`: an ignored STEP draws `(0,0)-(5,0)`, so
(3,0) lights up and (13,10) goes dark — **both** readings move. `linekw_e`
omitted start `[0p 15  4 ]`: a start defaulting to (0,0) draws the diagonal
`(0,0)-(20,10)`, which passes through **(15,7)** and misses (15,10) — so the
second reading is that diagonal, not empty space. `linekw_f` default colour
`[0q 11  4 ]` from FORCLR.
⚠️ **AND `linekw_c` USES (7,3), NOT (5,5), BECAUSE THE FIRST CHOICE WOULD HAVE
SEPARATED `BF` FROM `,B` AND FROM NOTHING ELSE.** (5,5) is inside the rectangle but
it is also ON THE DIAGONAL, so a bare segment reads 15 there too. (7,3) is inside,
off the edges and off the diagonal: 15 for a fill, 4 for a `,B` outline **and** 4
for a bare segment, so one reading separates BF from both.
🎚️ **`POINT` NEEDED A SECOND READING TO EARN N=1.** `pointkw` reads back the pixel
it had just drawn, which a POINT returning a constant — or the last colour written
— passes. `pointkw_b` reads that pixel **and one nothing ever drew**:
`[0m 15  4 ]`.
🟢 **`VPEEK`, `CSRLIN`, `POS`, `LPOS` AT N=1 WITH NO NEW ROWS** — one argument (or
none), one behaviour, and in each case the existing row already reads a VALUE that
a stub cannot fake: VPEEK reads back a byte VPOKE just wrote; `csrlind` reads the
DELTA across a PRINT rather than the absolute row (the absolute value is ambient
scroll state, which once measured the boot banner instead of the keyword); POS
prints four spaces first so the answer is a known non-zero column and not the 0 an
auto-dimmed array gives; and **LPOS's row IS the `LPRINT`** — a bare `LPOS(0)`
reads 0, exactly what a stub reads, and that left the word unattributed once
already.
🔪 **ALL FIVE NEW ROWS KNIFE-PROVEN LOAD-BEARING**, and `POINT`/`CSRLIN` needed
`kwknife.py --fn` — both were showing `connected=False` for no better reason than
never having been cut in FUNCTION mode.
⚡ **D-KWBATCH5 — SEVENTEEN KEYWORDS FOR FOUR NEW ROWS, AND A TIER 1 AWARD THAT
TURNED OUT TO REST ON A RACE. FORTY KEYWORDS AT TIER 1.**
🟢 **FOURTEEN NEEDED NO NEW ROW AT ALL** — `CHR$ HEX$ OCT$ BIN$ STR$ LEFT$ RIGHT$
CVI CVS CVD LET REM STOP END`, each one argument (or none) and one behaviour, each
with an existing row that already reads a VALUE a stub cannot fake. `endkw` puts
statements AFTER the END that would change the answer if it did not stop; `stopkw`'s
discriminator is the `Break in 10` message and not the marker before it; `rem`'s is
that `REM z` raises NO error.
🎚️ **THREE MORE NEEDED A ROW BECAUSE THE EXISTING ONE COULD NOT SEE WHAT IT
CLAIMED** — all three of the same screening axes. `space` reads `LEN(SPACE$(3))`
and **a LENGTH cannot see CONTENT**; `space_b` reads the first byte and the last,
`[ 32  32 ]`. `mki` reads `LEN(MKI$(1))`, which any two bytes pass; `mki_c` reads
both bytes of 258 = `$0102`, so the VALUE **and the byte order** are seen — a
big-endian store reads `[ 1  2 ]`. `erase` prints a constant `[ok]`, and **a
CONSTANT MARKER cannot see the EFFECT**; `erase_b` reads `[ 0 ]`, the array erased,
re-dimmed and back cleared, where an ERASE that did nothing makes the second DIM a
`Redimensioned array` error.

<!-- TODO.md@12f23e9d:1079-1123 -->
🔴 **A DUPLICATE ROW KEY IS SILENT AND DESTRUCTIVE, AND NOTHING CHECKED FOR ONE.**
My `mki_b` landed beside an existing `mki_b` and **the sweep ran BOTH**: two rows
with one name, and the pin is a dict keyed by row, so whichever finished last would
have SILENTLY REPLACED the other's verdict. Same shape as `GOSUB:ongosub`
overwriting GOSUB's reading — merged by key with no witness. ✅ **A module-level
guard now refuses to import a SWEEP with a duplicate key**, and the older row
(crunch `a=asc(mki$(258))`, which derives to **ASC**) carries `SUBJECT:MKI$`, since
its own note always said it was about MKI$.
🔴 **AND `mki_c` CAUGHT THAT MKI$ IS DISK BASIC.** Written without a rig tag it ran
against the diskless VG-8020 and came back EXTRA — reference `Illegal function
call`, zerobas `[ 2  1 ]`. `NEEDS-DISK:` fixes it. A missing rig tag reads exactly
like a divergence.
🔴 **BEEP'S TIER 1 AWARD RESTED ON A ROW THAT READS A TRANSIENT — CAUGHT ONLY
BECAUSE THIS BATCH MOVED IT.** `beep_b` scores the PSG mixer BEEP restores, 184
sounding against 191 finished — **a race between the beep ending and the `OUT`/`INP`
two statements later.** ALONE both machines read 184; in the full sweep the
reference reads 191 and zerobas 184, **deterministically over two runs**, because
zerobas is 2.5–3.8× slower (the open TIER 4 item) and is still sounding when the
reference has stopped. **The row was SUPPORTED only for as long as batching happened
to put the same neighbours before it**, and adding three rows elsewhere in the file
changed that.
✅ **DEMOTED TO `WEAK:` AND REPLACED, NOT PAPERED OVER.** `beep_c` reads a register
BEEP does **not** put back — channel A's tone-period low byte, zeroed first, which
BEEP leaves at **85** — so there is no race: `[ 85 ]` on both machines, in company,
knife-proven LOAD-BEARING. BEEP keeps TIER 1 on evidence that does not depend on
who finishes first. ⚠️ **THE ORIGINAL NOTE'S CLAIM IS STILL TRUE; IT JUST IS NOT
SCOREABLE** — that is what `WEAK:` is for.
🎯 **THIRD TIME TODAY THAT INTERPRETER SPEED LEAKED INTO A READING** (after `vdp_d`'s
two loops and `timetick`'s forced boolean). **A row that measures a TRANSIENT is
measuring the speed difference, not the keyword.**
⚡ **D-KWBATCH6 — SEVEN MORE FOR SEVEN ROWS, AND `VARPTR` MEASURES SHORT FOR A
REASON THAT IS ON RECORD. FORTY-SEVEN KEYWORDS AT TIER 1.**
🟢 **`MID$` AT N=3, AND THE THIRD FORM IS A STATEMENT.** `MID$(A$,n,m)=s` has
its OWN handler (`ex_mid_stmt`, `basic/str-engine.asm`), which no read row reaches
— the same shape as `VDP(n)=` and `TIME=`. `mid_c` reads the WHOLE string,
`aXYZef`: the replaced span AND that the bytes either side are untouched, where a
handler that rebuilt the string would pass a substring-only check. `mid_b` covers
the TWO-argument read, which runs to the end of the string — a different length
computation, not a different input.
🔴 **AND `mid_c` COULD NOT BE KNIFE-PROVEN, WHICH IS A LIMIT OF THE INSTRUMENT
AND IS SAID SO HERE RATHER THAN LEFT AS A GAP.** `MID$` is a two-byte function
selector (`$FF $83`), so in STATEMENT position it is not in `stmt_table` and the
statement cut reports 🔴 BLIND — the wrong-cut-shape verdict again. MID$ IS
knife-connected, through `mid_b` in `--fn` mode; what is unproven is that
`mid_c` specifically goes red when the assignment handler dies.

<!-- TODO.md@12f23e9d:1124-1163 -->
🟢 **`DIM` AT N=2: THE MULTI-DIMENSIONAL FORM HAS TO COMBINE SUBSCRIPTS INTO ONE
OFFSET**, which a single-subscript row cannot exercise at all. `dimkw_b` reads
`[ 7  0 ]` — the written cell **and the cell with the subscripts SWAPPED**, which is
where a row-major/column-major mix-up lights up instead.
🟢 **`DEFINT`/`DEFSNG`/`DEFDBL`/`DEFSTR` AT N=2 EACH.** `ex_deftype`
(`basic/usr.asm`) parses `letter` **or** `letter-letter` RANGE items and rejects a
reversed one, so the range is a second behaviour; the comma LIST is repetition of
those two, not a third form.
⚠️ **TWO OF THE FOUR RANGE ROWS NEEDED A SETUP TO BE ABLE TO FAIL.**
`DEFSNG A-C` alone proves nothing — single precision is already the default — so
the row runs `DEFINT A-C` first and measures that DEFSNG undid it. And **`1/3` is
DEFDBL's discriminator while `1.5` is not**: 1.5 is exact in single precision too,
so only a value needing the extra digits shows the letter really became double
(measured `.33333333333333`, fourteen digits).
🟢 **`INSTR` AT N=2 WITH NO NEW ROW** — `instr_b` searches `ABA` for `A` from
position 2, so a start that is parsed and IGNORED finds the FIRST `A` and reads 1
instead of 3.
🔭 **`VARPTR` STANDS AT 1/2, AND THE MISSING FORM IS DEFERRED WORK, NOT A
MISSING ROW.** `VARPTR(#n)` is recorded as DEFERRED in `docs/archive/TODO-done.md`. Same
shape as `LOCATE` at 3/4: **the bar comes from the reference's syntax, not from
what we chose to build.**
🔴 **AND AS OF 2026-09-16 THE DEFERRAL HAS A MEASURED REASON, WHERE `TODO-done.md`
GAVE NONE — 🙋 IT IS NOW A RULING QUESTION FOR JOOST, NOT A TODO ITEM.**
[`evidence/varptrn_probe.py`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/varptrn_probe.py), three sides:
| | `VARPTR(#1)` | `VARPTR(#2)`, default MAXFILES | stride after `MAXFILES=2` |
|---|---|---|---|
| VG-8020 | -3465 | ERR 52 | **265** |
| CF-3300 | -8850 | ERR 52 | **265** |
| zerobas | **ERR 2** | **ERR 2** | — |
🎯 **THE FORM IS GENUINELY MISSING** — `Syntax error` where both references answer
an address — and implementing it is CHEAP: `fch_ctx_addr` (basic/files.asm)
already turns a channel number into its block address.
🔴 **BUT THE ONLY AXIS THAT CAN AGREE IS THE STRIDE, AND OURS CANNOT MATCH IT.**
The ADDRESS is machine-specific, so a row must read a DELTA — exactly what
`varptr_b` does for the variable form, where "the machine-dependent base
cancels". The references stride at **265**: the MSX-standard FCB, 256-byte record
plus 9 header bytes. Ours would be `FCH_CTXSZ` = `FCH_STATESZ` 50 + `FCH_RECMAX`
256 = **306**. So `VARPTR(#n)` EXPOSES THE INTERNAL LAYOUT OF THE CHANNEL TABLE,
and matching it means adopting MSX's FCB shape — a change to the channel
implementation, not to `VARPTR`.

<!-- TODO.md@12f23e9d:1171-1182 (rest of a block whose ruling went to todo/open/D-FCBSHAPE.md) -->
🔬 **PRICED 2026-09-17 (D-FATPAGE1), because Joost proposed it as the carve that
would fund `PLAY`'s `X<var>;` — and THE PREMISE NEEDS CORRECTING FIRST.**
🔴 **THE FAT ENGINE IS ALREADY OUT OF MAIN PAGE 1.** It is `fatprim_tenant`
(`sub/fatprim.asm`, which includes `basic/fat-prim-body.inc`); main's `fat_mount`
is a FOUR-BYTE SHIM — `ld a,DISKOP_SEL_FAT_MOUNT` / `jr fatprim_bounce`. Of
`fat-prim-body.inc`'s **86** labels only **8** exist in the main image. (My own
answer of 2026-09-16 said "the FAT is still in main page 1": true of the shims,
misleading about the engine.)
📏 **WHAT IS ACTUALLY THERE IS 394 B**, `$6427`–`$65B0`, measured as the span from
`fat.asm`'s first label to `bload.asm`'s (so it covers everything `fat.asm`
includes). ⚠️ An earlier reading of *"4012 B"* was WRONG: `fat_rand_get` /
`fat_rand_put` at `$73CE` are defined in `files.asm`, not here.

<!-- TODO.md@12f23e9d:1184-1190 -->
| part | ~size | |
|---|---|---|
| the selector shims (`fat_mount`/`fat_find`/…) | ~52 B | 4 B each; the engine is sub-side |
| `fatprim_bounce` | ~13 B | the one marshaller they all share |
| `fatio-body.inc` + `fatiocreate` + `fat_io_append`/`fia_*` | ~240 B | the READ path |
| `fatiow-body.inc` | ~77 B | the WRITE path |

<!-- TODO.md@12f23e9d:1191-1208 (rest of a block whose ruling went to todo/open/D-FCBSHAPE.md) -->
💰 **SO THE CARVE ON OFFER IS THE ~317 B OF BYTE-LEVEL I/O**, and 10 call sites
outside the FAT's own bodies would need marshalling (`files.asm` 3, `field.asm` 3,
`cload.asm` 2, `expr.asm` 1, `bload-body.inc` 1) at 7 B each — **net ~250 B**,
which would fund `X` eight times over.
🔴 **AND IT CANNOT BE TAKEN THE OBVIOUS WAY, WHICH IS WHY THAT CODE IS IN MAIN.**
`fat_io_getbyte` is a PER-BYTE routine reached through a VECTOR: `cload.asm`
swaps `ARL_GETBYTE` between `cal_getbyte` (cassette) and `fat_io_getbyte` (disk)
and the shared line reader calls it once per byte. An inter-slot call is
**0.156 ms** (D-XSLOTPRICE), so a 4 KB `LOAD` would gain **~640 ms** of pure
overhead on a machine already ~3× slower than the reference. That is a TIER 2
question — reasonable time — not a free 250 B.
🎯 **THE CARVE IS REAL BUT IT NEEDS THE *LOOP* TO MOVE, NOT THE BYTE ROUTINE** —
i.e. the sub side runs the whole read/write, and main bounces once per
OPERATION. That is a redesign of the channel I/O layer, which is **the same layer
Joost's MSX-FCB-shape ruling already touches**, so the two should be priced
together rather than separately.
⛔ **THEREFORE IT IS NOT THE FUNDING FOR `PLAY X`** — that needs ~30 B and this is
a slice with a speed risk attached.

<!-- TODO.md@12f23e9d:1211-1230 (rest of a block whose ruling went to todo/open/D-FCBSHAPE.md) -->
🔬 **MEASURED 2026-09-17 (D-FCBSTRIDE,
[`evidence/fcbstride_probe.py`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/fcbstride_probe.py)) — 265 AND 267
ARE BOTH RIGHT, AND THE LAYOUT I GUESSED IS WRONG.**
| | VG-8020 | zerobas |
|---|---|---|
| `VARPTR(#1)` at `MAXFILES` 1 / 2 / 3 | −3465, −3730, −3995 | ERR 2 |
| shift per added channel | **−265** | — |
| stride #1→#2, #1→#3 | **265**, **530** | — |
| `FRE(0)` charge per channel, three steps | **267, 267, 267** | **306, 306, 306** |
✅ **THE SUBSTANCE OF THE HYPOTHESIS HOLDS**: 265 is the FCB proper (9 + 256) and
there are **2 MORE BYTES A CHANNEL** charged to `FRE(0)` that are not part of it.
Both numbers were re-measured here rather than inherited, and the FRE charge is
linear over three steps on both machines.
🔴 **BUT THE DECIDING ROW CAME BACK THE OTHER WAY, AND THAT IS THE USEFUL PART.**
I predicted `VARPTR(#1)` would shift by **267** per channel if a `FILTAB` sat
ABOVE the FCBs. It shifts by **265**, and the three readings agree on one
implied constant: **the FCB area's TOP IS PINNED AT `$F380` AND THE ARRAY GROWS
DOWNWARD, with #1 LOWEST** (`VARPTR(#1) + 265n = −3200 = $F380` for n = 1, 2 and
3). So the extra 2 a channel lives **BELOW** the FCB array, not above it — a
guess that fitted the arithmetic and still had the geometry backwards.

<!-- TODO.md@12f23e9d:1231-1246 (rest of a block whose ruling went to todo/open/D-FCBSHAPE.md) -->
🎯 **WHAT THAT PINS FOR THE REBUILD**: match the reference exactly and a channel
costs **265 of FCB + 2 elsewhere**, the array hangs downward off `$F380`, and
`VARPTR(#n) = $F380 − 265·(MAXFILES − n + 1)` falls out for free instead of being
made to agree.
📏 **AND OUR OVERCHARGE IS NOW EXACT**: we charge **306** a channel
(`[state:50][record:256]`) against the reference's 267 — **39 B a channel more
than the reference charges**, of which **41 B** is the per-channel engine state
that has to leave the block (306 − 265). At `MAXFILES=15` the difference is
**585 B** of pool.
⚠️ **ONE PROBE FAULT WORTH NAMING**: zerobas's `VARPTR` cells printed
`'<E";ERR;"'` — the fence matched the SOURCE of the error line rather than its
output, because the handler's own text contains the marker. The reading is still
unambiguously an error, but a fence that appears in the source it echoes is the
hazard this tree has hit before and the cell is ugly proof of it.
 So `VARPTR(#n)` is not the work; the CHANNEL BLOCK is, and
`VARPTR(#n)` then falls out of it agreeing rather than being made to agree.

<!-- TODO.md@12f23e9d:1250-1279 (rest of a block whose ruling went to todo/open/D-FCBSHAPE.md) -->
🔴 **AND SCOPING IT FOUND THAT OUR TWO NUMBERS FOR THE REFERENCE'S PER-CHANNEL
BLOCK DISAGREE BY 2, WITH NOTHING RECONCILING THEM**:
| measurement | value | source |
|---|---|---|
| what `MAXFILES=n` costs `FRE(0)` per channel | **267** | D-MAXFRE, `docs/archive/chancost-cf3300-characterization.md` §2 — exactly linear, BOTH references, ceiling 15 |
| the `VARPTR(#n)` stride | **265** | D-VARPTRN, BOTH references (the table above) |
Build to 265 and `VARPTR` agrees while `FRE(0)` is off by 2 a channel; build to 267
and the reverse. 🔬 **THE HYPOTHESIS TO TEST FIRST — AND IT IS ONLY A HYPOTHESIS:**
they measure different things, 265 being the FCB proper (9 header + 256 record) and
the other 2 a per-channel POINTER ENTRY in a separate table, which is how MSX's
`FILTAB` is publicly documented to work. 265 + 2 = 267 fits exactly, **and an
arithmetic coincidence is not a measurement** — read it on the machines before any
stride is laid down. [[two-rules-that-coincide-on-every-row-you-have]]
💰 **THE STRIDE IS THE SMALL HALF. THE 41 BYTES ARE THE WORK.** Our block is
`[state:FCH_STATESZ 50][record:256]` = **306**; the MSX FCB header is **9**. So the
change is finding a home for 41 B of per-channel ENGINE state that MSX keeps
elsewhere — the cluster iterator (`FAT_CURCLUS`/`FAT_CLUSSEC`), the file meta
`LOF` reads (`FAT_FIRSTCLUS`/`FAT_FILESIZE`), the read stream
(`FREAD_OFF`/`FREAD_LEFT`) and the whole `FWR_*` write state
(`basic/sysvars.inc` FCH_STATE0). MSX keeps it in the DISK ROM's work area —
which, after the hook re-architecture, is a place this tree now has.
📐 Blast radius: `basic/files.asm` (the ctx save/restore memcpys), `basic/field.asm`
(D-FIELDFIX made the record travel with the channel — that half already matches),
the FAT primitives, and `sub/strheap.asm`'s pool arithmetic
(`strheap_varceil`, `-FCH_CTXSZ`). 🟢 It RETURNS pool: 306 -> 265 gives back 41 B a
channel, up to **615 B** at `MAXFILES=15`.
🎚️ TIER 1 — happy path: a form both references answer and this tree refuses.
🤖 AUTONOMOUS — ruled 2026-09-16; measure 265-vs-267 first, write the shape to the
spec before moving code, then build. ⚠️ Its variable form is scored by `varptr_b` and NOT by
`varptr`, which reads `VARPTR(B)>0` — a BOOLEAN, which cannot see the address.

<!-- TODO.md@12f23e9d:1280-1320 -->
⚡ **D-KWBATCH7 — FIVE MORE FOR FOUR ROWS, AND THE DUPLICATE-KEY GUARD CAUGHT ME
ONE BATCH AFTER I WROTE IT. FIFTY-TWO KEYWORDS AT TIER 1.**
🔴 **I WROTE `mks_b` AND `mkd_b` AND THE IMPORT REFUSED — BOTH ALREADY EXISTED.**
The guard added in D-KWBATCH5, for exactly this, fired on its author's next batch.
🎯 **AND THE ROWS THAT EXISTED WERE THE ONES I WAS ABOUT TO DUPLICATE**: content
readings of MKS$ and MKD$, mis-attributed to **ASC** because their crunch bodies
are `a=asc(mks$(1.5))`. They now carry `SUBJECT:MKS$` / `SUBJECT:MKD$`, so both
keywords reach TIER 1 **with no new row at all** — the third time the SUBJECT tag
has recovered evidence that was already measured and scored for nobody (after
`PRINT USING` and `MKI$`).
⚠️ **THE LESSON IS NOT "CHECK THE KEY IS FREE", IT IS "CHECK WHETHER THE READING
ALREADY EXISTS UNDER THE WRONG SUBJECT".** A duplicate key is the visible symptom;
the invisible one is a row measuring the right thing and being counted for the
wrong keyword.
🟢 **`NEXT` AT N=3, AND THE SPLIT IS IN THE SOURCE.** `ex_next` parks 0 for a
bare NEXT (take the TOP frame) and `nx_comma` parks 1 (`basic/program.asm`), so the
named and comma-list forms take a DIFFERENT path through the frame search — a bare
NEXT cannot exercise the matching at all. `nextkw_c` closes TWO frames with one
`NEXT J,I` and reads `[ 3  3 ]`, where a list that closed only the first leaves the
outer loop open and I at 1.
🟢 **`BASE` AT N=2 — `BASE(n)` IS AN ASSIGNMENT TARGET TOO** (`ex_base_assign`,
`basic/interp.asm`), exactly like `VDP(n)`, and every existing row read.
⚠️ **THE WRITE ROW USES INDEX 5, NOT 2.** `BASE(2)` is the SCREEN 0 name table,
and writing it **MOVES THE TEXT PLANE THE CAPTURE SCRAPES**; `BASE(5)` belongs to
SCREEN 1, which is not on screen here, so the write is observable and harmless.
The original value is put back either way. `[0r 6144 ]`.
🟢 **`PEEK` HAD ONLY `PEEK(0)>=0`, A BOOLEAN TRUE OF EVERY POSSIBLE BYTE.** The
byte PEEK reads back was already scored — by `pokekw`, whose SUBJECT is POKE.
`peek_b`'s crunch body is `a=peek(-8192)`, so the reading is PEEK's: `[ 66 ]`.
⚡ **D-KWBATCH8 — TEN KEYWORDS AND NOT ONE NEW ROW. SIXTY-TWO AT TIER 1.**
`LOF EOF LOC KILL COPY LSET RSET DSKO$ GOSUB READ` — every one already had a row
that reads a VALUE a stub cannot fake; nothing had ever authored the bar those
readings were meeting.
🎯 **AND THE ROWS EARN N=1 BECAUSE OF WHAT THEIR AUTHORS PUT IN FRONT OF THE
READING, WHICH IS THE PART WORTH RECORDING**: `eof` **reads the file to its end
first**, so the answer is -1 against the 0 a stub gives — asking EOF of a freshly
opened file would have been 0 either way. `loc` consumes a known number of bytes
first. `kill` reads DSKF **before and after** and scores the DIFFERENCE, so it sees
the space the file gave back. `copy` opens the DESTINATION and reads its length.
`readkw` reads, RESTOREs and reads again, scoring the SUM, so a READ that always
returned the first item is still visible.

<!-- TODO.md@12f23e9d:1421-1461 -->
> obsolete: Joost 2026-12-05: the testing device exists (built a while ago)

🎯 **RULED (Joost, 2026-09-16): *"we should come up with a way to test, if needed
create a testing pluggable device."*** So the filed blocker — no joystick pluggable
in this openMSX, injection being the MSX key matrix only, `joystickports` refusing a
write — is NOT the end of the question. ⚠️ **NOTED, NOT STARTED.**
🔬 **AND THE BLOCKER'S PREMISE IS ALREADY DOUBTFUL.** openMSX **21.0** here names
`msxjoystick1` / `msxjoystick2` and the connectors `joyporta` / `joyportb`, plus
`arkanoidpad`, `touchpad`, `trackball`, `mouse`, `joytap`, `ninjatap` and
`magickey` (read out of the shipped binary, 2026-09-16). **That is the NAMES
existing, not a plug working and not a way to DRIVE one** — the filed finding may
simply have looked for a pluggable under an older name. First step is therefore a
RE-VERIFICATION, not a build: plug `msxjoystick1` into `joyporta` from Tcl and see
whether `STICK(1)` moves.
🪜 Three rungs, cheapest first: (1) an existing pluggable driven by whatever host
event openMSX binds it to; (2) openMSX's Tcl surface poking the port directly;
(3) only if both fail, **an own testing pluggable device** — which for `PAD` may be
required anyway, since a paddle is an analogue axis no key matrix can express.
⚠️ **THE ROW IS THE POINT, NOT THE DEVICE.** What must come out of this is a
reading that CAN FAIL: today's 0 is correct-with-nothing-plugged-in and is also
what a stub returns, so the rig has to produce a NON-ZERO the stub cannot fake,
with the nothing-plugged 0 kept as the control.
🎚️ TIER 1 — happy path: three keywords stuck at 1/2, 1/2 and 2/3 forms for want of
an instrument, not for want of an implementation.
🤖 AUTONOMOUS — ruled 2026-09-16; re-verify the pluggable first.
⚡ **D-KWSTMTDEN — COMPOSITES BECOME FIRST-CLASS, AND THE DENOMINATOR MOVES**
(Joost, 2026-09-14, of the tier doc's *"Not keywords, and deliberately not in the
159-keyword denominator"*: **"why not? They should have the same TIER and
tests"**).
✅ **HE IS RIGHT, AND MY REASON WAS A PRESENTATION WORRY WEARING CORRECTNESS
CLOTHES.** I excluded them because splitting `ON` into eight "would inflate the
count by renaming" — which is a worry about how the sheet READS, not about what is
true. If `PRINT USING` is a different function from `PRINT`, it is a separate thing
that must work, with its own forms and its own tier.
🎯 **THE 159 IS A *TOKEN* DENOMINATOR** (`basic/kwtable.inc`), and `ON ERROR
GOTO` is ONE STATEMENT made of THREE tokens. Counting tokens is a proxy for "how
much of MSX BASIC works" and it breaks down exactly where composites exist: **it
says `ON` is one thing to get right when it is eight.**
✅ **SO THERE ARE TWO DENOMINATORS, EACH RIGHT FOR ITS OWN QUESTION, AND NEITHER
REPLACES THE OTHER.** TOKEN = **159**, guarded by selftest **S20** — *unchanged,
and not weakened to move a count*. STATEMENT = **171** = the 154 keywords with a
bare statement form (`DEF GET ON PUT USING` have none and would double-count
against their own composites) plus the 17 composite and channel statements.

<!-- TODO.md@12f23e9d:1462-1503 -->
🔪 **AND CONNECTEDNESS NOW COMES FROM THE CUT THE STATEMENT'S OWN ROW RESPONDS
TO.** `knife_connected()` was keyed by KEYWORD, so a composite could never be
connected. But the knife already proves the right thing per ROW: cutting `ON`'s
dispatch entry makes `ongoto` go red, and that row's SUBJECT is `ON GOTO`.
🔴 **`PRINT USING` IS WHY THIS HAD TO EXIST AT ALL** — `USING`'s token `$E4` is
not in `stmt_table`, so it can be connected NO OTHER WAY than through the cut its
own row responds to (`PRINT:using` → MISSING, LOAD-BEARING).
🔴 **AND THE PIN COULD NOT HOLD THE ANSWER: `rows` IS KEYED BY KEYWORD AND THE
LAST CUT WINS.** Measured: `ON:ongoto`, `ON:ongosub` and `ON:onkw` all write the key
`ON`, so two of three composites vanished — and **`PRINT:using` OVERWROTE PRINT's
own reading**, which is precisely the hazard `_warn_row_subject` exists to shout
about, happening by design instead of by mistake. ✅ A `subjects` map beside
`rows`, never overwritten by a DIFFERENT subject, so one keyword speaks for several
statements and each keeps its verdict. PRINT's own row (`tab`) re-cut afterwards.
🎯 **AND THE WARNING ITSELF WAS WRONG**: it used `stmt_keyword`, so it fired on
`PRINT:using` — a CORRECT pairing — and training the eye to ignore a warning is
worse than not having it. It speaks in SUBJECTS now.
🟢 **FOUR COMPOSITES AWARDED ON THE SAME BAR AS A KEYWORD**: `ON GOTO`,
`ON GOSUB`, `INPUT #`, `GET #`. **`ON ERROR GOTO` stands at 1/2** (missing the
`ON ERROR GOTO 0` disable, which is the form a program uses to hand an error back
to BASIC) and **`PRINT USING` at 2/5** — its format string is a small language and
its field types are the forms: integer, fraction, sign, string, exponential.
📊 **66 of 171 statements at TIER 1.** The count dropped against a bigger, truer
denominator, the same way keying evidence by SUBJECT made the table read worse
this morning. ⚠️ **A STATED IMPRECISION RATHER THAN A HIDDEN ONE:** the statement
set still counts SYNTAX PARTICLES (`THEN TO STEP ELSE AS OFF`) as statements. They
are not — but removing them is re-tiering the keyword umbrella, which is ⛔ ruled
out, so the count carries the flaw openly instead of being quietly adjusted.
✅ Selftests **S31** (the statement set is exactly keywords − bare-formless ∪
composites, each once) and **S32** (a composite CAN be awarded, and is refused for
the same three reasons a keyword is).
⚡ **D-KWSTMTDEN2 — SIX COMPOSITES AWARDED, AND THE SUBJECT SCAN FOUND THREE MORE
READINGS SCORED FOR THE WRONG THING. 68 of 171.**
🟢 **`PUT #` AND `PRINT #` GET ROWS OF THEIR OWN AND REACH TIER 1**, joining
`GET #`, `INPUT #`, `ON GOTO` and `ON GOSUB`.
🎯 **`getkw` COULD NOT SPEAK FOR `PUT #`, AND THE REASON IS WORTH THE ROW:** it
round-trips record 1 only, so **a PUT # that ignored the record number entirely
would pass it**. `puthash` writes TWO records with DIFFERENT values and reads BOTH
back — `[ 75  90 ]`, K from record 1 and Z from record 2 — so the record number is
part of the reading rather than an assumption. `printhash` reads the bytes back
through a SECOND OPEN: `[ABC]`, where a PRINT # that wrote nothing leaves an empty
file and the read fails instead.

<!-- TODO.md@12f23e9d:1504-1549 (reworded in docs/roadmap.md; original kept here) -->
🔍 **AND THE SUBJECT SCAN PAID AGAIN — THREE MORE MIS-ATTRIBUTIONS.** `deffn`'s
crunch body is `def fna(x)=x+1`, and **`FNA` is not the keyword `FN`**, so
derivation stopped at `DEF` and the row scored for a token with no bare form at
all. It now declares `SUBJECT:DEF_FN`, and `DEF FN` stands at **1/2** — the
string-valued FN is the missing form, and it is not a detail: it needs a GC root
the numeric one does not (Joost ruled that root takes the control-frame pool), so
the two are different machinery.
🔴 **BARE `PRINT` DROPS TO 2/5, AND THAT IS THE FINDING.** Its only two rows are
the PRINT ITEMS (`TAB(`, `SPC(`); the SEPARATORS have never been scored — `;`
concatenates, `,` advances to the next 14-column zone, and a TRAILING separator
suppresses the newline. ⚠️ **PRINT IS THE APPARATUS OF ALMOST EVERY ROW IN THIS
SWEEP AND IS THEREFORE CONSTANTLY EXERCISED AND ALMOST NEVER THE SUBJECT. BEING
USED IS NOT BEING MEASURED** — the same confusion that let `LEN(MKI$(1))` stand in
for MKI$'s content.
🔭 **`PUT SPRITE` AT 1/2.** The attribute entry carries a POSITION and a
colour/pattern pair in different bytes, and the existing row reads ONE byte of the
attribute table — so it sees the position and nothing else. N=2 says so rather
than letting one reading stand for the whole entry.
📋 **STILL UNRATED, AND EACH FOR A NAMED REASON:** `DEF USR` and `LINE INPUT`
have no row (LINE INPUT needs typed input, the same block as bare console
`INPUT`), and the four remaining ON-traps (`ON KEY/STOP/SPRITE/STRIG GOSUB`) have
dedicated acceptance suites but no kwsweep row — firing a trap inside a sweep row
is apparatus this sweep does not have.
⚡ **D-KWPARTIAL — EVERY NAMED PARTIAL CLOSED THAT WAS NOT A DELIBERATE
DEVIATION. 73 of 171.** `PRINT` 5/5, `PRINT USING` 5/5, `DEF FN` 2/2,
`PUT SPRITE` 2/2, `ON ERROR GOTO` 2/2 — all now TIER 1.
🟢 **BARE `PRINT`'S SEPARATORS, AT LAST.** Each row reads a POSITION back
rather than looking at the text, so the reading is a number both machines must
agree on: the COMMA advances to the next 14-column zone (`[0t 15 ]`, where a comma
treated as a plain separator leaves 2), the SEMICOLON concatenates with no gap
(`[0u 4 ]`), and a TRAILING separator suppresses the newline (`[0v 0 ]`, still on
row 0).
🟢 **`PRINT USING`'s FORMAT STRING IS A SMALL LANGUAGE AND ITS FIELD TYPES ARE
THE FORMS**: the explicit sign (`[ +7]`), the string field `!` which takes only
the FIRST character (`ABC` prints as `A` — a numeric-only format handler cannot do
it at all), and the exponential `^^^^` (`[ 1.23E+02]`; the exact spacing is not
predicted, what makes it a reading is that both machines produce the same one).
🟢 **`ON ERROR GOTO 0`** — with it working `ERROR 7` is untrapped and the
program stops with `Out of memory in 20`; with it ignored the handler runs.
🔴 **AND THAT ROW'S FIRST CUT PROVED NOTHING WHILE SCORING SUPPORTED, BECAUSE
**REM SWALLOWS THE REST OF THE LINE**.** I padded with `REM ZZZ...:ERROR 7` to
force the handler target onto line 40 — which COMMENTED THE ERROR OUT. No error
was ever raised, execution fell through to the handler line, and the row read
`[0w1]` on BOTH machines: agreement about nothing. ⚠️ `troff_b` gets away with REM
padding ONLY because its REMs are the LAST statement on their lines. The padding
is `A=n` now.

<!-- TODO.md@12f23e9d:1550-1589 -->
🎯 **AND THE ROW CARRIES NO `NOECHO:` MARKER ON PURPOSE.** When the disable
WORKS the program stops before printing, so a marker-anchored capture would read
`?nomarker` — a refusal, not a reading. Echo-anchored, the capture holds the ERROR
MESSAGE, and the failing case holds `[0w1]` instead.
🟢 **`PUT SPRITE` 2/2** — the attribute entry is four bytes (y, x, PATTERN,
COLOUR) and the old row read only the first. `putsprite_b` reads bytes 2 and 3 of
plane 0's entry: `[0x 1  13 ]`.
🟢 **`DEF FN` 2/2** — the string-valued definition, whose result lives in the
string pool where the numeric one is a float.
⛔ **NOT CHASED, AND FOR GOOD REASON: `LOCATE` 3/4, `SCREEN` 2/3 and `VARPTR`
1/2 ARE BLOCKED BY DELIBERATE DEVIATIONS AND DEFERRALS**, not by missing rows.
Writing a row for a form the tree does not implement would measure nothing.
🔪 **D-KWSTRCUT — THE THIRD CUT SHAPE, AND A FIRST VERSION OF IT THAT WAS WORSE
THAN THE GAP IT CLOSED (2026-09-13).** `basic/sysvars.inc:250` named the shape in
prose written long before the knife existed: **MKI$ is evaluated in
`basic/strvar.asm` because it RETURNS A STRING.** The site at
`basic/strvar.asm:284` was always there. Two assumptions in `plant_fn` hid it: it
matched only opcode `$CA` (`jp z,nn`) and never the RELATIVE `jr z,d` (`$28`) the
short string chain uses, and it accepted only `ev_*` targets, never the `str_*`
evaluators.
🔴 **THE UNGUARDED WIDENING THEN REPORTED `INT` AND `PEEK` AS BLIND, AND BOTH
WERE FINE.** An MSX token byte lives in **TWO NAMESPACES** — `$xx` as a statement
token, `$FF $xx` as a function selector — and the same byte names DIFFERENT
keywords in each. The tree says so twice, in lines nobody had to discover:
`INPUT_TOKEN equ $85` sits beside `INT_TOKEN equ $85`, and `sysvars.inc:2361`
reads *"`DEF_TOKEN equ $97` ; PEEK's $97 is the 2nd byte after `$FF`"*. A raw
`cp <tok>` BYTE search cannot tell them apart, so the widened rule handed `INT`
the site belonging to `INPUT$` **in the string chain**. 🎯 **THAT IS NOT A MISS.
A FALSE `BLIND` SAYS THE ROW IS DEFECTIVE ABOUT A ROW THAT IS FINE, SO AN HONEST
REFUSAL IS STRICTLY BETTER THAN A CONFIDENT WRONG VERDICT** — the instrument
failing the way the thing it replaced failed, one turn after being built.
✅ **THE NARROWED RULE**, admitting the new shape on the tightest terms that still
reach `MKI$`: `jp z` + `ev_*` is **UNCHANGED BYTE FOR BYTE**, so no prior reading
moves; `jr z` + `str_*` is accepted ONLY for the **12 string-returning selectors**
(`BIN$ CHR$ HEX$ LEFT$ MID$ MKD$ MKI$ MKS$ OCT$ RIGHT$ SPACE$ STR$`). ⚠️ And
string-ness is **DERIVED FROM `basic/kwtable.inc`'s two-byte crunch form, NOT
from how the caller spelled the keyword** — the CLI takes the equate stem (`MKI`,
because the equate is `MKI_TOKEN`) while the table holds `MKI$`, so testing the
argument would have made the guard depend on the ENTRY POINT: green from
`--allfn`, refused from the command line, same keyword and same ROM.

<!-- TODO.md@12f23e9d:1590-1633 -->
🔴 **D-KWPINLOSS — THE KNIFE PIN WAS DESTROYED AND NOTHING NOTICED.** It lived in
gitignored `build/`, and a `make kwcover` run (which forces `gates-full`, and
cleans) wiped it; the pin came back holding **ONE** row, from which
`tier_table.knife_connected()` would have returned a set of size 1 and printed a
perfectly plausible ladder. **TWO holes at once, and the first is the sharper
one**: `kwknife.record`'s own docstring PROMISED that *"a pin whose fingerprint no
longer matches the built ROM describes a machine that no longer exists, and the
reader says so"* — **and the reader never read the field at all.** The writer's
guarantee and the reader's behaviour were two halves of one mechanism disagreeing
on the load-bearing rule, with the docstring carrying the half nobody had
implemented. The second: no floor, so a DESTROYED pin is indistinguishable from a
thin one.
✅ **FIXED, AND THE FIX WAS VERIFIED BY RUNNING IT, NOT ASSUMED.** The pin moved
to **TRACKED `evidence/kwknife-connected.json`** — `build/kwsweep-verdicts.json`
may live in `build/` because EVERY battery regenerates it; **nothing regenerates
the knife pin, and that asymmetry is what decides where a pin belongs.**
`knife_connected()` now verifies the recorded fingerprint against the live ROMs
and REFUSES below a 20-row floor, naming the command that rebuilds it — the same
answer `kwcover`'s `SUITE_FLOOR` gives for the same failure.
📏 **THE DENOMINATOR, RE-MEASURED FROM A DELETED PIN SO NOTHING CONTAMINATED
SURVIVED THE OR-MERGE: 99 KNIFED, 96 CONNECTED, 3 NOT** — `CALL` and `MAX`
UNCONNECTABLE BY CONSTRUCTION (their rows test that the word is RESERVED, which
exercises the tokeniser, not a handler) and `PAD` BLIND (it needs simulated touch
input). ⚠️ **The remembered "94 knifed, 91 connected, 30 refused" DID NOT SURVIVE
to be compared against — which is precisely the weakness D-KWPINLOSS fixes.** The
string cut is worth **five** keywords: `CHR$ MKD$ MKI$ MKS$ STR$`. ⚠️ `BASE`,
`TIME` and `VDP` need EXPLICIT CLI runs: they are function-dispatched but carry
ONE-byte tokens, and `--allfn` enumerates only the two-byte `kwtable` form.
🔭 **AND THE NEXT LEAD IS NAMED RATHER THAN COUNTED.** 25 keywords still refuse:
the math group, and **seven string functions — `BIN$ HEX$ LEFT$ MID$ OCT$ RIGHT$
SPACE$` — that HAVE `str_fn_*` symbols and yet present ZERO `cp`/`jr z` sites.**
Only the `MKI$`/`MKS$`/`MKD$` trio uses the explicit comparison chain
(`str_eval_maybe_mki`); the rest are reached from inside `str_func_ff` by a shape
that is neither of the three. ~~That is a FOURTH shape~~ — **RETRACTED THE SAME
NIGHT, see D-KWSTRCUT2: there is no fourth shape. MY OWN GUARD DREW THAT LINE.**
🔧 **D-KWSTRCUT2 — THREE ITERATIONS ON ONE RULE, AND EVERY SYMMETRIC-LOOKING
WIDENING BROKE SOMETHING (2026-09-13).** Only the narrowest rule the ACTUAL CODE
justifies survived, and each wrong version was caught by MEASURING, never by
reasoning about the change — which is the only reason none of them shipped.
| attempt | what it did | what it broke |
|---|---|---|
| widen `ev_`+`str_` across both opcodes | reached MKI$ | reported `INT` and `PEEK` **BLIND** when both are fine |
| tie `str_` to `jr z` only | fixed INT/PEEK | falsely REFUSED seven string functions — and I read that as a FOURTH dispatch shape |
| untie both | fixed the seven | reintroduced the false BLIND for `PEEK` |

<!-- TODO.md@12f23e9d:1634-1677 -->
🔴 **(i) AN MSX TOKEN BYTE LIVES IN TWO NAMESPACES** — `$xx` as a statement token,
`$FF $xx` as a function selector — **and the same byte names DIFFERENT keywords in
each.** `INPUT_TOKEN equ $85` sits beside `INT_TOKEN equ $85`; `sysvars.inc:2361`
reads *"`DEF_TOKEN equ $97` ; PEEK's $97 is the 2nd byte after `$FF`"*. A raw `cp`
byte search cannot tell them apart.
🔴 **(ii) WHEN A SET SPLITS SUSPICIOUSLY CLEANLY, CHECK WHETHER YOUR OWN
INSTRUMENT DREW THE LINE.** `str_func_ff` (`basic/str-engine.asm:991`) tests every
selector with the SAME `cp <TOK>` chain; it reaches `CHR$`/`STR$` by `jr z` and
`LEFT$`/`RIGHT$`/`MID$`/`HEX$`/`OCT$`/`BIN$`/`SPACE$` by `jp z`, purely a matter of
which targets sit inside a RELATIVE jump's reach. The five that passed were exactly
the `jr z` ones and the seven that refused were exactly the `jp z` ones. **That
split was my filter, and I filed it as a property of the interpreter.**
🔴 **(iii) AND THE ASYMMETRY IS REAL, SO THE RULE IS ASYMMETRIC.** `PEEK` (`$97`)
has exactly ONE `cp`-site: a `jr z` to **`ev_ff_ckaddr`, a SHARED ADDRESS-CHECK
HELPER, not PEEK's evaluator.** Rejected, `plant_fn` declines and PEEK falls
through to the `ev_ff_argtab` cpir cut — which IS its dispatch, and cuts
correctly. Accepted, the knife cuts the shared helper, PEEK keeps working, and the
row is called BLIND. [[a-shared-tail-is-not-a-decision]] in a new place. So:
**`ev_*` via `jp z` ONLY** (expr.asm's chain is a `jp z` chain by construction —
`plant_fn`'s own opening note says a `jr` to the error tail would usually be out of
range, so an `ev_` symbol reached by `jr z` is a HELPER, not a selector), and
**`str_*` via EITHER opcode but only for the 12 string-returning selectors.**
Verified simultaneously: PEEK load-bearing via argtab, `LEFT$`/`MID$`/`SPACE$` via
`jp z`+`str_`, `MKI$` via `jr z`+`str_`, `INT` refusing honestly.
🔧 **AND THE CLI WAS POISONING THE PIN WITH KEYS NOTHING READS.** It takes the
EQUATE STEM (`LEFTD`, because the equate is `LEFTD_TOKEN`) while `tier_table`
matches pin keys against KWTABLE words (`LEFT$`) — so a run left
`BIND HEXD LEFTD MIDD OCTD RIGHTD SPACED` in the pin: **entries contributing NO
evidence for the keyword they were measured for, while still inflating the row
count `knife_connected`'s own floor reads.** Normalised at the source
(`_kwtable_name`), and the new sweep is checked for stem-named keys rather than
trusted.
📏 **THE DENOMINATOR, from the pin alone, every key a kwtable word, fingerprint
matching the live ROMs: 106 KNIFED, 103 CONNECTED, 3 NOT** — `CALL` and `MAX`
unconnectable by construction, `PAD` blind. **18 refuse**, and they are now ONE
coherent family rather than a mixed bag: `ABS ASC ATN CDBL CINT COS CSNG ELSE EXP
FIX INT LEN LOG RND SGN SIN SQR TAN`. Against the remembered `94/91/30` that
**+12 connected, −12 refused** is the whole string group arriving at once.
🔴 **`PAD` IS THE FIRST GENUINELY BLIND ROW, AND THE REASON GENERALISES: ITS
OBSERVATION IS AN ERROR (2026-09-13).** The row is `PRINT PAD(9)` —
deliberately out of range, so a real `PAD` raises `Illegal function call`
while an absent one auto-dims an array and prints 0. That discriminates
**TOKENISED from NOT**. Cut `PAD`'s dispatch and the word is still tokenised,
the fallback still errors, and **the row sees no difference**.

<!-- TODO.md@12f23e9d:1678-1717 -->
➡️ **A ROW WHOSE READING IS AN ERROR CANNOT TELL A WORKING FEATURE FROM A
DIFFERENTLY-FAILING ONE**, because the failure mode it is blind to produces
the same error it is looking for. That is a sixth silent-failure shape and it
is not in the list of five: the others are ways two machines agree about
NOTHING, this is a way they agree about the WRONG THING.
🔬 **AND THE OBVIOUS FIX IS MEASURED SHUT.** Reading a VALUE instead of an
error would be immune — a cut turns a number into an error — but every
in-range `PAD(0..7)` answers **0 on BOTH machines**, and an absent `PAD`
answers 0 too ([readings](https://github.com/andete/zerobas/blob/5da5ddf260a5/scratchpad/kwknife_padchk.out)). That is
silent-failure mode 2 exactly, so a value row would be blind for the classic
reason instead of this one.
⚠️ **PLUGGING THE DEVICE IS NOT ENOUGH EITHER, ALSO MEASURED**: openMSX has a
touchpad (`plug joyporta touchpad`, already used by
`basic_probe_input_devices.py`) and with it plugged every `PAD(n)` still reads
0 — an UNTOUCHED pad reports nothing, which is correct behaviour. A connected
row therefore needs **SIMULATED TOUCH INPUT**, not merely a present device,
and that is the apparatus this keyword is actually blocked on.
🎯 **TWO INSTRUMENTS REACHED THIS INDEPENDENTLY**, which is why it is worth
trusting: `make kwcover` had already shown `PAD` appearing only inside a
blank-sweep line — coverage existing solely as someone else's setup — and the
knife then found its row unmoved by cutting the dispatch. Neither knew of the
other's finding.
📏 **94 KEYWORDS MEASURED, 91 CONNECTED — and the earlier function numbers are
RETRACTED, because they were taken on a corrupted ROM (2026-09-13).**
| | n | |
|---|---|---|
| **connected** | **91** | a cut makes the row notice |
| cannot be, by construction | 2 | `CALL`, `MAX` — their rows test that the word is RESERVED, which exercises the TOKENISER, not a handler |
| 🔴 **genuinely BLIND** | **1** | **`PAD`** — the cut landed and the row still did not notice |
| refused, not measured | 30 | the math and string groups dispatch through neither shape |
🔴 **FOUR FAULTS, EVERY ONE IN THE KNIFE'S BOOKKEEPING RATHER THAN ITS CUT.**
That is the pattern worth keeping: an instrument that modifies BUILD ARTEFACTS
has a far larger blast radius than its logic suggests, and each of these
reported success while it happened.
| fault | how it showed |
|---|---|
| it ate the kwsweep pin it depends on | each cut's single-row sweep overwrites `build/kwsweep-verdicts.json`; the pin came back holding ONE row |
| its write hid a knifed machine from `make` | a knifed artefact is NEWER than its sources, so `make repack-machine` does nothing — the installed ROM was `63721706` where a clean build gives `e3dbed36` |
| its restore hard-coded a 2-byte width | statement cuts save two bytes, function cuts ONE, so the slice **shortened the ROM**; every keyword after `EOF` was measured against a shifted image, which is why `PEEK` read as missing from `ev_ff_argtab` — that table's FIRST byte |
| its merge took the LAST cut, not the OR | `BASE` `TIME` `VDP` were marked unconnected after a later statement sweep overwrote a function cut that had already proved them connected |

<!-- TODO.md@12f23e9d:1718-1758 -->
⚠️ **AND A TAXONOMY ERROR OF MINE: TOKEN WIDTH DOES NOT DETERMINE DISPATCH.**
`BASE`, `VDP` and `TIME` carry SINGLE-byte tokens and are nonetheless
function-dispatched, so an enumeration that selected two-byte tokens skipped
them silently. The 1-byte/2-byte split in `kwtable.inc` is about TOKENISATION,
not about which chain executes the word.
🎯 **`PAD` IS THE FIRST GENUINELY BLIND ROW THE TREE HAS FOUND**, and it was
already suspected from the other direction: `make kwcover` showed `PAD`
appearing only inside a blank-sweep line, i.e. as someone else's setup. Now the
knife says its row does not notice when `PAD`'s dispatch is removed. **Two
independent instruments, one conclusion — the row needs rewriting.**
⚠️ **THE 30 REFUSALS ARE A THIRD DISPATCH SHAPE, not a failure**: `LEN` `LEFT$`
`ASC` `ABS` `SQR` `SIN` `CHR$` and the rest of the math/string groups reach
neither a `cp`-with-`ev_*`-target nor `ev_ff_argtab`. The knife REPORTS them
rather than guessing, which is the behaviour that makes the other 94 readings
worth anything.
🟢 **THE FUNCTION CUT CLOSES THE GAP: 75 OF 77 CONNECTED, 2 BY DESIGN, ZERO
VACUOUS (2026-09-13).** The five that the statement sweep could not move split
cleanly once the right path was cut.
| | n | |
|---|---|---|
| connected by the **statement** cut | 72 | the dispatch entry |
| connected by the **function** cut | 3 | `VDP` MISSING, `BASE` and `TIME` UNREADABLE |
| **reservedness rows**, which never dispatch | 2 | `CALL`, `MAX` |
| vacuous | **0** | |
🔬 **THE FUNCTION CUT PATCHES THE COMPARISON OPERAND, not the jump target.**
`$FF` selectors dispatch through a `cp <TOK>` / `jp z,<handler>` chain in
`expr.asm`, so changing the operand to a byte no keyword uses ($FE) makes the
selector never match and the chain fall through to its own error path. It
works for `jp z` and `jr z` alike, where repointing a `jr` would usually be
out of range.
⚠️ **AND IT REFUSES AMBIGUITY RATHER THAN GUESSING.** Matching `cp <tok>`
followed by any conditional jump found **2-3 sites per keyword** — the token
byte recurs in the tokeniser, the detokeniser, and by coincidence inside other
operands. Requiring the jump's target to resolve to a known `ev_*` symbol cuts
each to exactly one; a keyword with no such site is REPORTED, not guessed at.
🎯 **`CALL` AND `MAX` CANNOT BE CONNECTED TO A DISPATCH ENTRY, BY DESIGN**, and
both rows say so in their own notes: `MAX` is *"the 1st half of MAXFILES"* and
its row asserts *"bare MAX is a Syntax error on a real machine; a stub prints
0"*, while `CALL`'s tests reservedness — `CALL=1` must be a Syntax error. A row
that deliberately tests that a word is RESERVED is testing the tokeniser, not
the handler, and no handler cut can move it.

<!-- TODO.md@12f23e9d:1759-1800 -->
🔴 **AND `TIME` IS CONNECTED BUT STILL WEAK — the two are different properties.**
It notices the function cut, yet its `WEAK:` tag stands for an unrelated
reason: absent `TIME` reads as the variable `TI` = 0 and `0>=0` is still true,
which no dispatch cut can simulate. **Connectedness is not strength**, and this
is the cleanest example of a row having one without the other.
📏 **THE FULL STATEMENT SWEEP IS IN: 77 keywords, and NO ROW IS VACUOUS
(D-KWKNIFE, 2026-09-13, [readings](https://github.com/andete/zerobas/blob/90ba5bb3e855/scratchpad/kwknife_all.out)).** Every
statement keyword in `stmt_table` that has a kwsweep row was knifed — its
dispatch entry cut in the built ROM, the machine re-installed, its row re-run.
| | n | |
|---|---|---|
| **CONNECTED** — the row noticed | **72** | MISSING, UNREADABLE or DIVERGENT |
| did not notice | 5 | and every one has a reason its own row already states |
🎯 **THE FIVE ARE NOT FIVE BAD ROWS**, which is the whole point of reading what
the row saw instead of the verdict it printed:
| keyword | why the cut changed nothing |
|---|---|
| `VDP` `BASE` `MAX` | the row exercises the **FUNCTION** form (`VDP(1)`, `BASE(2)`, `MAX` as a value) while the knife cut the **STATEMENT** entry — the wrong path was cut, and the function cut is the next slice |
| `CALL` | the row tests **RESERVEDNESS** by design — `CALL=1` must be a Syntax error — and never dispatches |
| `TIME` | **already tagged `WEAK:`** by the sweep and excluded from its own tally |
🟢 **AND THE `TIME` ROW IS THE BEST VALIDATION THIS INSTRUMENT COULD HAVE GOT.**
Its note, written long before the knife existed, says: *"absent => variable TI,
always 0, and `0>=0` is STILL true, so this row passes on a machine with no
TIME."* The knife rediscovered that weakness by cutting the ROM, with no
knowledge of the note — a human judgement and a mechanical one agreeing by
completely different routes. The knife now reads the `WEAK:` tag and reports
such a row as *already excluded* rather than as a discovery, because
double-counting a known weakness would inflate its own findings.
⚠️ **WHAT THIS DOES AND DOES NOT SAY.** It says 72 rows are CONNECTED to their
keyword: a total failure of the handler is noticed. It does **not** say any
keyword is correct, and it does not touch BREADTH — one connected row is still
one expression. Both halves are needed and only one is now measured.
🔬 **TWO SELF-INFLICTED FAULTS ON THE WAY, both caught by the `--list` dry run
or by counting the output**: token bytes COLLIDE between statement tokens and
the `$FF` function selectors, so reading `sysvars.inc` equates listed `EXP`
`SIN` `ATN` `ASC` as statements (`kwtable.inc` is authoritative: `db len,
"NAME",1,TOK` is a statement, `…,2,PEEK_PREFIX,TOK` a function); and the first
full run **stopped at keyword 27 of 77** because a second token lookup by NAME
cannot spell `DSKO$`, and it exited rather than skipping. **Its 26-line tally
looked exactly like a finished measurement** — a partial sweep and a complete
one differ by nothing visible in the summary, so the count of result lines is
now checked against the dry run's total.

<!-- TODO.md@12f23e9d:1801-1846 -->
🔪 **THE NON-VACUITY HALF IS BUILT AND HAS ITS FIRST READING (D-KWKNIFE,
2026-09-13, [`probes/basic/kwknife.py`](../../probes/basic/kwknife.py),
[readings](https://github.com/andete/zerobas/blob/47447bb9b523/scratchpad/kwknife.out)).** Cut a statement's dispatch entry in the
BUILT ROM, re-install, re-run only that keyword's kwsweep row: a row still
`SUPPORTED` with the handler dead is **BLIND**.
| keyword | row | knifed verdict | |
|---|---|---|---|
| `POKE` `VPOKE` `SOUND` `RESTORE` `ERASE` `SWAP` | their happy rows | all **MISSING** | ✅ connected, 6 of 6 |
🎯 **AND THE CLAIM IS DELIBERATELY SMALL, because D-TIER0's lesson is one day
old**: the knife cuts the DISPATCH ENTRY, so the keyword becomes
undispatchable — a TOTAL failure. A row that notices a total failure is
**CONNECTED** to its keyword. It is NOT thereby shown to notice a SUBTLE one,
and `docs/archive/spec-basic-kwcover.md` §2 says exactly that: *"Not claimed: that a
green sweep means the keyword is CORRECT. It means a total failure of its
handler is noticed."* So this closes the **vacuity** question and leaves the
**breadth** question untouched — both are needed to establish a tier.
🔬 **WHY THE TABLE ENTRY AND NOT THE HANDLER**: handlers are shared (a shared
tail is a label, not a decision — `ev_f_err` had eight jumps and only one was
the subject), so cutting a handler can disable keywords the run never names.
A `db token / dw handler` entry belongs to exactly one keyword.
⚠️ **THE PLANT IS READ BACK BEFORE EVERY RUN.** An unplanted knife and a
keyword with nothing to find report identically, which is how thirteen runners
shipped inert [[a-knife-can-be-inert-because-the-build-did-not-happen]]. The
ROM bytes are verified after writing and the run REFUSES if they are not what
was written.
📏 **THE SCALING NUMBER, which is what decides whether this reaches 159**: about
a minute per keyword — one ROM patch, one re-install, one single-row sweep, no
rebuild. ⚠️ **STATEMENT keywords only**: the `$FF` FUNCTION selectors dispatch
through a `cp`/`jr` chain in `expr.asm`, not a table, so they need a different
cut and are not covered by this reading.
📏 **WHAT WOULD ESTABLISH A TIER, so this is a state with an exit and not a
permanent disclaimer**: (a) **BREADTH** — agreement points covering a verb's
real FORMS (argument shapes, optional clauses, modes, direct vs stored), not
one expression; and (b) **NON-VACUITY** — a mutation spot-check showing those
rows go RED if the keyword breaks. Both, together. (b) is the knife, demoted
from primary attribution (it finds no defects) but exactly right for vacuity
and cheap on a SAMPLE.
🔴 **HOW THE WRONG READING GOT IN, because it is a class and not a typo.** The
tool inferred "reached" from the ABSENCE of a filed defect — a fair
bookkeeping device, and its own source said so: *"the 'reached' column becomes
a measurement only when gate rows declare their keyword; until then this is
the honest ceiling on what is known."* Then the drain filled the unattributed
column and the group was labelled **`"1 — happy path reached, scored by
kwsweep"`**. That single label merged absence-of-evidence with
presence-of-evidence, and the caveat two hundred lines above it was never read
against it. `kw3` was then added BY SYMMETRY, inheriting the flaw.

<!-- TODO.md@12f23e9d:1847-1855 (not carried into docs/roadmap.md) -->
⚠️ **AND THE RULE THAT WOULD HAVE CAUGHT IT WAS ALREADY IN THIS FILE, APPLIED
ONE LEVEL TOO LOW**: *a case that agrees can agree for the wrong reason* was
checked on every new ROW all session — `CSAVE` agreeing on an EMPTY capture,
four wrong readings before one right one — while the COLUMN that aggregates
those rows quietly promoted agreement to attainment. **An instrument can be
careful per-measurement and still overclaim in aggregate, and the aggregate
label is the one people read.**
🎚️ **AND A COUNTABLE GOAL MADE IT FEEL LIKE PROGRESS**: the drain's 114 → 0 was
a real number that really went down. What was wrong was never the count.

<!-- TODO.md@12f23e9d:1884-1886 (not carried into docs/roadmap.md) -->
**Answered the same hour: TIER 1.** Depth 16 parentheses wrecks the machine,
16 nested `ABS` is a bogus ERR 50, 12 nested string functions crash; both
references are fine to 32. The rule paid for itself on its first use.

<!-- TODO.md@12f23e9d:1894-1900 -->
> obsolete: Joost 2026-12-05: stale (overruled 11-05: speed pause lifted, tier 5 above tier 6)

🎯 **RULED 2026-09-10 (Joost, item by item — the rulings are on the blocks).**
Every TIER 1 item is now 🤖; every TIER 5 item is PARKED until TIERS 1–4 are
clean and its order is a joint pass; the ROM-budget items carve freely under the
20 B rule and the three stale wall items are closed; apparatus stays as classed.
**THE TIER 1 PICK ORDER, most-used first** (a proposal from the rule, not a
ruling — argue with it by reading the blocks; recount with the `🎚️` tags):

<!-- TODO.md@12f23e9d:1901-1908 -->
  0. the per-keyword table — the instrument that generates the rest of this list
  1. the line / screen editor (Joost: *"should also be in the list"*)
  2. the missing keywords: the eight the reference tokenises, the
     keyword-completeness remainder, `KEY n,"str"` / `KEY LIST`, the editor
     keywords, `DSKI$` / `DSKO$`
  3. `LOF` −256 / `PUT` past record 255 — the u32 → float shape
  4. the string-`FN` GC-root scout (🔭)

<!-- TODO.md@12f23e9d:1909-1924 -->
**RE-CHECKED 2026-09-01: 116 open blocks, 116 markers, 0 unmarked.** 🔴 **AND THAT SENTENCE
IS THE PROBLEM, NOT THE PROOF — IT WAS TRUE ONLY OF THE RULE THAT WROTE IT.**
Re-run 2026-09-05 by [`tools/check_todo_markers.py`](../../tools/check_todo_markers.py):
**8** open blocks carried no marker, and `--count` — the instrument that produced
the line above — reported **4**. See the D-MARKGATE record below; this paragraph
stands as taken, and it is now GATED rather than re-asserted. It was
**118 blocks / 115 markers** when this session opened — 🔴 **THREE OPEN ITEMS HAD
NO MARKER, WHICH IS THE FAILURE THIS INVARIANT EXISTS TO CATCH, AND IT HAD BEEN
FAILING SILENTLY**: nothing runs `--count`, so the line below said "checked"
about a day in August. Two of the three (`subrom-closure-check`'s `equ` alias;
the truncated tokenised load) were **finished work still spelled `- [ ]`** — both
re-verified by RUNNING, not reading, then closed — and the third (D-NGRAM) is the
arc this loop has shipped nineteen slices of, invisible to the pick-up rule for
want of one emoji. The figures in the table above are **2026-08-27** and stand as
taken; these are today's. Recount, never quote.

<!-- TODO.md@12f23e9d:1935-1939 (not carried into docs/roadmap.md) -->
⚠️ **THE MARKERS ARE A HEURISTIC OVER THE BLOCK TEXT PLUS THREE HAND
CORRECTIONS**, not a reading of all 111. Three were re-marked by hand because
the signal that caught them was not their reason — the override list is in the
classifier, because tuning the pattern until it agrees is fitting an answer you
already hold.

<!-- TODO.md@12f23e9d:1951-1967 (reworded in docs/roadmap.md; original kept here) -->
📏 **DATED 2026-08-09 BY A STALENESS SWEEP**,
[`docs/archive/todo-staleness-sweep-2026-08.md`](../../docs/archive/todo-staleness-sweep-2026-08.md).
All **56** open items were enumerated mechanically and classified; the **17** that
assert a concrete, checkable behavioural divergence were re-run on both references
and on zerobas from a clean build (164 case-runs, 48 s). **6 were STALE** and are
closed below with the measurement that closed them; **11 are LIVE** and carry a
`RE-MEASURED 2026-08-09` line; **3** more are behavioural but not reachable by this
instrument and say so; the remaining 36 are apparatus, carve prices, doc debt or
scope and were excluded **by kind**, listed by line in §6 of that document —
and the partition is **machine-checked complete and disjoint** against this
file's own `- [ ]` lines (§1.1), so no open item was skipped without leaving a
trace.
🔴 **Two of the eleven live items no longer read as filed** — see the `ON ERROR
GOTO 0` and `DEFINT` entries. 🔴 **And five of the six stale ones were closable
from evidence already in this file or in a gate that runs on every build**: a
residual gets closed by a slice aiming at something else, and nothing re-reads the
list. **When a slice lands, grep this list for what it just shipped.**

<!-- TODO.md@12f23e9d:2471-2471 (heading of the block whose ruling went to todo/done/X-TWO-TYPE-CODE-NAMESPACES-SHARE-THE.md) -->
**Apparatus / gate limits (each is a stated limit, not a filed defect)**

<!-- TODO.md@12f23e9d:2487-2490 -->
The charter (README) is deliberate: *just enough MSX-BASIC to run the `.BAS` /
binary loader stubs that boot disk and tape games — **not** full-language
compatibility.* That loader-stub target is **complete**:

<!-- TODO.md@12f23e9d:2491-2505 -->
1. **Loader-stub BASIC** — ✅ done.
2. **Tape transport** (read + write) — ✅ done. `BLOAD"CAS:",R`/`CLOAD`/`LOAD"CAS:"`
   load and `CSAVE`/`SAVE"CAS:"`/`BSAVE"CAS:"` save on-device (tokenised-only SAVE;
   `,A`/ASCII save is a Phase-3 language item).
3. **Disk transport** (read + write) — ✅ done (`disk.rom`; see [`disk/TODO.md`](../../disk/TODO.md)).
4. **Disk interface standardization ("Phase 1.5")** — ✅ done. `zerobas-BASIC` reaches
   disk files through the **standard `$4010` DSKIO sector interface** (owning the
   FAT12/dir logic loader-side); `zerobas-disk` installs the standard **`HPHYD`→DSKIO**
   hook + a real `GETDPB`, so any standard disk ROM works under zerobas-BASIC **and** a
   real BIOS can drive zerobas-disk. Host + provider + the host-side and Tier-1 provider
   oracles all pass. *(Spike note: the drive-letter loader path is pure PHYDIO/DSKIO —
   the BASIC DEVICE/expansion mechanism is never called — so the basic-side FAT is the
   necessary price of the universal sector interface, not avoidable duplication. See
   [`docs/archive/disk/expansion-protocol.md`](../../docs/archive/disk/expansion-protocol.md).)*

<!-- TODO.md@12f23e9d:2506-2510 -->
The one open checkbox under Phase 1.5 — the **Tier-2** provider oracle (a real
DOS/Disk-BASIC *filesystem* host, the only organic `GETDPB` consumer) — is the seam
into the next phase and is carried into **Phase 2** below. Phase 1 is otherwise
closed; the per-item done-record follows further down.

<!-- TODO.md@12f23e9d:2513-2516 -->
zerobas is three separately-built artifacts, combined only at runtime: `basic/` →
`basic.rom` (cartridge, slot 0 page 1); `tape/` → the zerobas-tape IPS patch
(C-BIOS page 0 cassette signal layer); `disk/` → `disk.rom` (slot 3-1).

<!-- TODO.md@12f23e9d:2517-2521 -->
| | Device / transport layer | Interpreter statements (basic.rom) |
|---|---|---|
| **Tape** | ✅ read **and** write signal layer (MSX1/2/2+) | ✅ `BLOAD"CAS:",R`, `CLOAD`, `LOAD"CAS:"` load on-device; `CSAVE`, `SAVE"CAS:"`, `BSAVE"CAS:"` write on-device — full read+write parity (tokenised-only SAVE, `,A`/ASCII is Phase 3) |
| **Disk** | ✅ DSKIO + FAT12 + BDOS, read **and** write (differential vs CF-3300 & MSX-DOS 1) | ✅ `BLOAD`/`LOAD`/`RUN`/`SAVE`/`BSAVE` for `"A:"` † |

<!-- TODO.md@12f23e9d:2528-2537 -->
Language (Phase 1, done): byte-identical tokeniser (keywords, integer / `&H` /
`&O` constants, `= + - * / \ < >`, `MOD`/`AND`/`OR`/`XOR`/`NOT`), stored
numbered-line programs (`NEW`/`RUN`/edit), control flow (`GOTO`, `GOSUB`/`RETURN`,
`FOR`/`NEXT`, `IF`/`THEN`/`ELSE`, `ON … GOTO`/`GOSUB`, `END`/`STOP`, `CONT` +
Ctrl-STOP), `DATA`/`READ`/`RESTORE`, `POKE`/`PEEK`, `PRINT`, `CLEAR`,
`DEF USR`/`USR`, screen-setup verbs (`SCREEN`/`COLOR`/`CLS`/`WIDTH`/`KEY`),
`LIST`, the memory/I-O primitives (`VPOKE`/`VPEEK`, `OUT`/`INP`, `VARPTR`),
multi-character 16-bit integer vars, minimal string vars for `PRINT`, and the
storage statements above.

<!-- TODO.md@12f23e9d:2540-2542 -->
> obsolete: Pointer: Phase 1 record moved to docs/archive/TODO-done.md on 2026-08-26; heading kept only for citations.

➡️ **Moved to [`docs/archive/TODO-done.md`](../../docs/archive/TODO-done.md) on 2026-08-26** — its preamble says so: 'nothing here is outstanding'.
The record is unchanged there; this heading is kept only so the citations and
the phase narrative above still have somewhere to land.

<!-- TODO.md@12f23e9d:2545-2555 -->
**Close-out (2026-06-22).** The Disk BASIC verb surface zerobas's current
capabilities can faithfully support is **done and oracle-validated** — sequential
file I/O (`OPEN`/`CLOSE`/`PRINT#`/`INPUT#`/`LINE INPUT#`/`INPUT$`, `MAXFILES`,
`APPEND`), `PRINT USING` (+`PRINT# USING`), file/dir management
(`FILES`/`KILL`/`NAME`/`MERGE`), position/info (`EOF`/`LOF`/`DSKF`), random-access
records (`FIELD`/`GET`/`PUT`/`LSET`/`RSET` + `MKI$`/`CVI`), and `CALL FORMAT` (both
geometries + menu). The whole stack was also proven **host-BIOS-independent** on a
real Philips VG-8020. The in-RAM halves of these verbs now also carry a fast
emulator-free regression (`make unit-test`: `test_tokenise`/`test_field`/
`test_printusing`); the sector-moving halves stay in the openMSX probes.

<!-- TODO.md@12f23e9d:2556-2556 (rest of a block whose ruling went to todo/done/X-2-TIER2-A-DOS-BOOT-STEPS.md) -->
**Explicitly carried / deferred (not part of "complete"):**

<!-- TODO.md@12f23e9d:2566-2571 (rest of a block whose ruling went to todo/done/X-2-TIER2-A-DOS-BOOT-STEPS.md) -->
- **`DSKI$` / `DSKO$`** — investigated, **deferred to Phase 3** (obscure CF-3300
  semantics + needs the Phase-3 string heap; see the item below).
- **`MKS$`/`MKD$`/`CVS`/`CVD`** (random-access float conversions) and the float-only
  `PRINT USING` specs — gated on **Phase-3 floating point**.
- **`LOC(#n)`** (unclear sequential semantics) and **`LFILES`** (printer-bound) —
  deferred; observed + documented in PROVENANCE.

<!-- TODO.md@12f23e9d:2573-2579 -->
A deliberate **charter raise** from loader-stub toward a faithful disk experience.
Chosen as the next phase because it *completes the storage story* the
basic/tape/disk split is built around — a self-contained, oracle-validatable slice
— rather than boiling the ocean on the full language (that stays Phase 3+). The
disk *ROM* (`disk/`) is already complete (FDC + FAT12 + BDOS, read+write,
oracle-confirmed); this phase is the **interpreter-side Disk BASIC integration**.

<!-- TODO.md@12f23e9d:2580-2583 -->
**Approach — spike first, then decide, then build.** Unlike Phase-1 items the
protocol isn't pinned, so step 0 is a research spike; only after it do we pick the
architecture and write code. Each step is independently oracle-validatable.

<!-- TODO.md@12f23e9d:2584-2715 -->
### Step 0 — file-channel protocol spike (the gate) — ✅ DONE
      - [x] **read path: `OPEN…FOR INPUT` + `INPUT#` + `LINE INPUT#` + `CLOSE`** —
            DONE (basic/files.asm). EXTEND over the fat.asm sequential reader
            (`fat_io_open`/`fat_io_getbyte`); single channel; string vars only.
            Tokens OPEN=$B0/INPUT=$85/LINE=$AF/CLOSE=$B4 oracle-locked to the
            VG-8020 crunch; `OPEN"HI.TXT"…:LINE INPUT#1,A$:CLOSE#1:PRINT A$` prints
            the file's line byte-for-byte and the **real CF-3300 prints it
            identically** (`disk_probe_fileread.py` differential). See
            basic/PROVENANCE.md §file channel — sequential read.
      - [x] **write path: `OPEN…FOR OUTPUT` + `PRINT#` + `CLOSE`** — DONE
            (basic/files.asm + the PRDEST/`pchar` redirect in basic/print.asm).
            `PRINT#` reuses the screen-PRINT item loop redirected to the channel;
            CLOSE appends the `Ctrl-Z` ($1A) text-EOF marker. Tokens oracle-locked
            (`OUTPUT`→`OUT $9C`+`PUT $B3`, `PRINT#`→$91); write→read-back round-trips
            and the on-disk `OUT.TXT` is **byte-identical to the real CF-3300**
            (`b"hello world\r\n\x1a"`, `disk_probe_filewrite.py` differential). See
            basic/PROVENANCE.md §file channel — sequential write.
      - [x] 🔴 **`MAXFILES` + the multi-channel table** ➡️ *the two-disk-channel residual was a top-level TIER 1 item from 2026-09-10 (D-NESTED) and CLOSED BY MEASUREMENT 2026-09-11 (D-OPEN2: 17 of 18 rows SAME; the one left, `e.same2`, is its own TIER 5 item) — so this record is done too* — **DONE EXCEPT FOR TWO
            OPEN DISK CHANNELS** (measured 2026-08-30, D-OPEN2,
            [`docs/archive/spec-basic-open2.md`](../../docs/archive/spec-basic-open2.md), 9 DIFF of 13):
            a second concurrent DISK `OPEN` is `Syntax error`. Device+device,
            device+disk and disk+device all WORK, so the table and the ceiling
            are real — it is two open DISK channels that fail, which is what
            fat.asm's single global streaming state predicts. Was marked DONE (basic/files.asm channel
            manager + basic/sysvars.inc FCH_CTX). Retires the single-channel limit:
            up to `FCH_CEIL`(=2) channels open at once, via a **write-back context
            cache** over the UNCHANGED fat.asm (each channel owns a saved
            [state][512-buf] block; the globals hold the active channel; switching
            saves+loads). `MAXFILES` = MAX($CD)+FILES($B7) oracle-locked; default 1;
            bare CLOSE closes all. Two OUTPUT files written **interleaved** produce
            on-disk images **byte-identical to the real CF-3300**
            (`disk_probe_maxfiles.py`). RAM-bounded ceiling (real MSX=15) documented.
            See basic/PROVENANCE.md §MAXFILES.
      - [x] **`OPEN…FOR APPEND`** — DONE (basic/fat.asm `fat_io_append` +
            basic/files.asm OPEN mode parse). Opens an existing file positioned at
            EOF; "APPEND" = APP(ascii)+END($81), already byte-identical (no new
            token). Walks the chain reusing the read primitives, primes the write
            iterator at EOF, and overwrites a trailing Ctrl-Z (CP/M text append).
            On-disk result **byte-identical to the real CF-3300**
            (`disk_probe_append.py`: create "first" + append "second" ->
            `first\r\nsecond\r\n\x1a`). See basic/PROVENANCE.md §OPEN … FOR APPEND.
      - [x] **`INPUT$(n,#f)`** — DONE (basic/strvar.asm `str_eval` INPUT$ branch).
            Reads exactly n raw bytes from channel f as a string (no delimiters;
            cursor advances by n). zerobas's first string-returning function;
            "INPUT$" = INPUT($85)+'$' (no new token). `A$=INPUT$(5,#1)` then
            `INPUT$(6,#1)` on HI.TXT yield "Hello" then " from " **byte-identical to
            the CF-3300** (`disk_probe_inputdollar.py`). STRMAX clamp + keyboard form
            (no `#`) deferred. See basic/PROVENANCE.md §INPUT$.
      - [x] **`PRINT USING`** — DONE (basic/printusing.asm). Formatted output:
            numeric `#` fields (right-justified, `%` overflow, negative sign),
            string fields (`\ \` fixed width, `!` first char, `&` whole), literal
            passthrough, and format reuse when values outrun the template. USING token
            $E4 (oracle-locked). 7 cases incl. `PRINT USING "## ";1;2;3` →
            ` 1  2  3 ` **byte-identical to the real VG-8020** (`basic_probe_printusing.py`).
            This is the COMPLETE feature for zerobas's integer domain; the float-only
            specs (`.` decimal, `^^^^`, `+`/`,`/`**`/`$$`) arrive with Phase-3 floats.
            See PROVENANCE §PRINT USING.
      - [x] **`PRINT# USING`** — DONE (basic/print.asm). The file form: after
            `PRINT #n[,]` the USING token routes into the same ex_print_using formatter
            with PRDEST=1, so the formatted bytes stream to the channel via pchar. On-
            disk round-trip byte-identical to the CF-3300 (disk_probe_printusing_file.py).
            Oracle finding: the CF-3300 (National ROM) supports only `#`/`!` PRINT USING
            fields, not `\..\`/`&` (which the VG-8020 — and zerobas — do); see PROVENANCE.
      - [x] **`MERGE "name"`** — DONE (basic/files.asm `ex_merge`). Reads an ASCII
            (SAVE",A") line-numbered program file and feeds each line through the
            same `dispatch_line` (tokenise + `store_line`) path as a typed line, so
            lines insert/replace into the CURRENT program (kept, unlike LOAD). Token
            $B6 oracle-locked. Build-source-via-PRINT# + MERGE + RUN computes 123
            **identical to the CF-3300** (`disk_probe_merge.py`). ASCII-only (no
            tokenised MERGE). See basic/PROVENANCE.md §MERGE.
      - [x] **`NAME "old" AS "new"`** — DONE (basic/files.asm). Rewrites the dir
            entry's 8.3 name (no FAT change); token $D3 oracle-locked; post-rename
            disk image **byte-identical to the real CF-3300** (`disk_probe_name.py`).
            See PROVENANCE §NAME.
      - [x] **`KILL "name"`** — DONE (basic/files.asm + fat.asm `fat_delete`). Frees
            the FAT chain + marks the dir entry `$E5`; token $D4 oracle-locked; the
            post-KILL disk image is **byte-identical to the real CF-3300**
            (`disk_probe_kill.py`). Single file (no wildcard). See PROVENANCE §KILL.
      - [x] **`FILES`** — DONE (basic/files.asm). Lists the root directory by
            EXTEND over the fat.asm engine (`fat_mount` + directory walk + 8.3 field
            render); width-driven wrap via `CSRX`/`LINLEN`. Token `$B7` oracle-locked
            to the VG-8020 crunch (`basic_probe_crunch.py` case `files`); listing
            **byte-identical to the real CF-3300** at WIDTH 29 and correct at native
            width (`disk_probe_files.py` / `diskbasic_probe_files.py`); LIST detok +
            the host unit-test suite still pass. Divergence: optional `<filespec>`
            pattern parsed-past + ignored (full-dir listing only). See
            basic/PROVENANCE.md §FILES.
      - [x] **`EOF(#n)` + `LOF(#n)`** — DONE (basic/expr.asm `ev_f_ff`). $FF-prefixed
            function tokens ($FF$AB / $FF$AD), oracle-locked; `PRINT LOF(1);EOF(1)`
            after OPEN = `26 0` byte-for-byte vs the real CF-3300, and EOF→-1 once
            the file is exhausted (`disk_probe_eof.py`). See PROVENANCE §EOF / LOF.
      - [x] **`DSKF(d)`** — DONE (basic/expr.asm + fat.asm `fat_count_free`). Free-
            cluster count via a sector-cached FAT scan; $FF$A6 oracle-locked;
            `PRINT DSKF(0)`=707 matches a direct FAT12 count AND the real CF-3300
            (`disk_probe_dskf.py`). See PROVENANCE §DSKF.
      - [x] **`LOC(#n)`** ➡️ *promoted to a top-level TIER 1 item 2026-09-10 (D-NESTED) and SHIPPED 2026-09-11 (D-LOC, `loc-acceptance`, all four rows incl. `t.two` gated); this text stays as its record* — ~~deferred: CF-3300 `LOC(1)` returns 26 (file size) both
            before and after a read; sequential-file semantics unclear, so not
            cargo-culted.~~ **`LFILES`** — printer-bound (LPT), no device in zerobas.
            Both observed + documented in PROVENANCE §LOC / LFILES.
            🟢 **THE SEMANTICS ARE NOT UNCLEAR — MEASURED 2026-09-07 (D-LOCSEM),
            [`evidence/loc_probe.py`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/loc_probe.py).** The filed
            observation was taken on a SEQUENTIAL file, which is the one case
            where MSX's `LOC` is least legible. On a RANDOM file — where it is
            defined — the CF-3300 is exact:
            | row | case | CF-3300 | zerobas |
            |---|---|---|---|
            | `s.seq` | sequential, LOC before / after 5 B / after 10 B | `26,26,26` | `0,0,0` |
            | `r.get` | random, `GET #1,3` then `GET #1,7` | **`0,3,7`** | `0,0,0` |
            | `w.put` | random, `PUT #1,4` | **`0,4,0`** | `0,0,0` |
            `r.get` reads the RECORD NUMBER exactly, and `w.put` shows the write
            side does too. The sequential column reproduces the filed `26` and
            extends it: it is CONSTANT at the file size across two reads, which
            is a stable rule and not an ambiguity. zerobas reads `0,0,0`
            throughout because it has no `LOC` — `LOC(1)` parses as an array
            reference and auto-dims, which is what the gap looks like from BASIC.
            🎯 **SO THE COST DRIVER IS NOT THE SEMANTICS, IT IS PER-CHANNEL
            STATE.** `ev_ff_lof` ([`basic/expr.asm:1257`](../../basic/expr.asm:1257)) is
            ~13 B and `LOC` mirrors it — except that the record number lives in
            **`GP_RECNO`, a SINGLE GLOBAL** written once in
            [`basic/field.asm:795`](../../basic/field.asm:795). A `LOC` built on it is
            right for one open random file and wrong the moment there are two.
            A faithful one needs a per-channel word array plus writes at GET/PUT.
            ⚠️ **ONE ORACLE ONLY.** The VG-8020 is diskless, so no row here can be
            cross-checked between two references.
            ⚠️ **THIS IS A CALL FOR JOOST, AND IT IS NOW A PRICED TRADE RATHER
            THAN AN UNCERTAINTY**: the cheap `LOC` (~15–20 B, correct for one
            open random file) or the faithful one (per-channel state), against
            23 B free in main page 1 (2026-09-07, and it rots). Written as prose
            rather than as a `NEEDS-JOOST` marker on purpose — this is a nested
            sub-item inside a block that already carries its own marker, and a
            second one there reads as an ambiguous item to
            `make todo-marker-check` rather than as a scoped question.

<!-- TODO.md@12f23e9d:2719-2721 (not carried into docs/roadmap.md) -->
      🎯 **RULED (Joost, 2026-09-10): *"DSKI$ DSKO$ should also be implemented"* — no longer
      deferred. TIER 1 (missing keywords).
      🤖 AUTONOMOUS — shipped 2026-09-11 (D-DSKIO); the CF-3300 was the oracle, the VG-8020 the diskless one.

<!-- TODO.md@12f23e9d:2735-2739 -->
**Charter note.** This raises the README's loader-stub charter toward "real MSX
BASIC" on the disk axis. That is the intended scope of Phase 2 — a conscious step
up, kept narrow to the disk/file story so it stays validatable.
      🎚️ OTHER — DOS Tier-2

<!-- TODO.md@12f23e9d:2740-2741 -->
> obsolete: Orphan heading "Phase 1 close-out - owed oracles" with a stray NEEDS-JOOST marker and no items left.

### Phase 1 close-out — owed oracles (polish, non-blocking)
      🙋 NEEDS-JOOST — a call that is yours to make (charter / scope).

<!-- TODO.md@12f23e9d:2744-2746 -->
> obsolete: Pointer: Phase 1 done-record moved to docs/archive/TODO-done.md on 2026-08-26.

➡️ **Moved to [`docs/archive/TODO-done.md`](../../docs/archive/TODO-done.md) on 2026-08-26** — 'Complete and oracle-validated; kept below as the provenance record'.
The record is unchanged there; this heading is kept only so the citations and
the phase narrative above still have somewhere to land.

<!-- TODO.md@12f23e9d:2749-2760 -->
**Precondition solved — BASIC ROM space (the C-BIOS repack arc, ✅ 2026-07-10).** The
page-1 `basic.rom` was byte-full at 16 KB, so any Phase-3 feature would have hit a hard
wall. The repack arc ([`docs/spec-cbios-repack-tooling.md`](../../docs/archive/spec-cbios-repack-tooling.md))
broke it: dropping C-BIOS's dead ROM-BASIC placeholder frees `$2812–$3FFF` in page 0,
contiguous below page 1, so the relocated BASIC grows to a **`$2812–$7FFF` ≈ 21.5 KB**
window (+37 %). Ships as one merged 32 KB main ROM
([`dist/zerobas-main-eu.ips`](https://github.com/andete/zerobas/blob/37279b7396b0/dist/zerobas-main-eu.ips)/`.bps`, boots end to end via `make
repack-boot`) with the firewall proven in
[`docs/cbios-provenance.md`](../../docs/cbios-provenance.md). Shipping `basic.rom`
+ the page-1/tape patches are untouched (`ROM_BASE` defaults to `$4000`); the grown image
is the reloc build. Non-EU variants (br/jp) are a documented later add.

<!-- TODO.md@12f23e9d:2761-2769 (reworded in docs/roadmap.md; original kept here) -->
Beyond Phase 2's disk axis — the rest of "real MSX BASIC." **Charter raised
2026-07-17 from loader-stub to faithful, full MSX1 BASIC** (see the banner in
[`README.md`](../../README.md) and [`MISSION.md`](../../MISSION.md)); this section is the
**active work-face**, no longer aspirational. Several arcs have **concluded on
main** — floating point (F1+F2+F3), the string engine, arrays/`DIM`, math pack,
console `INPUT`, error handling, `SOUND`/`PLAY`/`BEEP`, D-F2-2 int-arg coercion —
each with a standing acceptance gate. The remaining unchecked items below are the
open work; the disk/file story (`OPEN`/`CLOSE`/`PRINT#`/…) already landed in
**Phase 2** above.

<!-- TODO.md@12f23e9d:3032-3059 (rest of a block whose ruling went to todo/open/D-KWPROVEN.md) -->
🔴 **`AS` IS NOT IN THIS TREE'S TABLE AT ALL** — it is part of `OPEN ... AS #n`
and `FIELD ... AS` but `basic/kwtable.inc` does not tokenise it separately.
MEASURED, not assumed, and the reason the list is five and not six.
✅ Selftest **S33**: every particle is in the TOKEN set and in NO case in the
STATEMENT set, and every operator IS in the statement set.
🔴 **AND S33 FAILED ITS FIRST RUN FOR THE REASON S29/S30 ALREADY RECORD**: it
asked its question of the selftest's FIXTURE `kws`, which holds three invented
keywords and no particles at all, so **every clause would have passed vacuously**.
It reads `kwtable_keywords()` now. *A selftest that cannot see its subject agrees
with everything.*
🔬 **D-KWOVERLAP — MEASURED: THE SUITES AND THE SWEEP ARE ORTHOGONAL, NOT
REDUNDANT** (Joost, 2026-09-14, inverting my evidence question: *"maybe some of the
kwsweep tests can replace tests in the suites?"*).
📊 **47559 TYPED LINES FROM 83 SUITES** (`make kwcover`, [`kwoverlap.py`](https://github.com/andete/zerobas/blob/5b4a1b64269e/scratchpad/kwoverlap.py)).
🎯 **THE DISTRIBUTION IS BIMODAL AND THERE IS NO MIDDLE BAND.** A suite types a
statement either **hundreds** of times, because it IS that suite's subject
(`width-acceptance` types `WIDTH` 981× and `SCREEN` 1087×, against kwsweep's two
rows each; `math-acceptance` types `PRINT` 1350×), or **once or twice**, because it
is APPARATUS inside a test of something else. **There is nothing in between for a
sweep row to substitute for.**
🔴 **AND THE 528 LOW-COUNT PAIRS ARE NOT THIN TESTS — THEY ARE NOT TESTS AT ALL.**
Checked by READING THE LINES rather than the counts: `deffn-acceptance` types `ABS`
once, in `DEF FNA(X)=ABS(0)+X`, where ABS is the BODY of the DEF FN under test;
`ramfree-acceptance` types `LINE` to CONSUME VRAM before measuring free RAM;
`gicini-acceptance` types `SCREEN 1:SCREEN 0` as setup; `array-acceptance` types
`POKE` to PLANT the bytes it then reads as an array; `banner-acceptance` types
`PRINT` as its READOUT. **Deleting any of those does not remove a test of that
keyword — it breaks the test of a different one.**

<!-- TODO.md@12f23e9d:3060-3065 (rest of a block whose ruling went to todo/open/D-KWPROVEN.md) -->
🎚️ **kwsweep IS 1488 OF THE 47559 LINES, ABOUT 3%**, and the two are different
KINDS of instrument: the sweep is BREADTH (every statement, once or twice, each row
designed to fail if that statement breaks) and the suites are DEPTH (one statement,
hundreds of times, mostly error and geometry cases). **The battery is not carrying
duplicate work that could be cut**, and my prior that "the overlap is thin" was
right for the wrong reason — it is not that the numbers are small, it is that the

<!-- TODO.md@12f23e9d:3072-3103 (rest of a block whose ruling went to todo/open/D-KWPROVEN.md) -->
⌨️ **D-KWRESPOND — THE TYPED-INPUT CHANNEL, AND IT FOUND A MISSING FORM ON ITS
FIRST USE** (Joost, 2026-09-14: **"Build it"**). **75 of 167 statements at TIER 1.**
🔴 **AND THE UNBLOCK I PROPOSED TO HIM WAS UNNECESSARY.** I offered to stuff
`KEYBUF` ($FBF0) with `GETPNT`/`PUTPNT` from inside the stored program — apparatus
INSIDE the program under test, which is exactly where this session kept getting
bitten. **Reading `probes/basic/basic_probe_input.py` first showed it does nothing
of the kind:** it types the response as a TRAILING RAW LINE AFTER `RUN`, the line
editor consumes it in order, and by the time it is injected RUN is executing and
the read is blocked — so the CR-terminated line lands in KEYBUF by itself and CHGET
hands it over. **No POKEs, and a mechanism `input-acceptance` has been proving for
months.** ⚠️ *Read the probe that already solved it before building the thing you
proposed.*
✅ **A `RESPOND:` TAG**, parsed like `FORM:`/`SUBJECT:` (`_` is a space, `|`
separates responses). A row carrying it is built as a **DIRECT** case with its own
numbered lines, `RUN`, then the responses — because `run_cases` appends `RUN`
itself in stored mode and has no hook for anything after it. **Nothing in
`omsx_repl` changed.**
🔬 **THE CONTROL ROW RAN FIRST AND WAS THE WRONG SHAPE, WHICH IS WHY IT RAN
FIRST.** Written with `INKEY$` it read `[0y]` on the reference and
`[0y]|ZBZ|Syntax error` on zerobas: **INKEY$ DOES NOT BLOCK**, so the program
finished before the response was typed and BASIC then tried to EXECUTE the response
as a command. **The channel works only while a read is WAITING** — which is the
whole mechanism, and the thing the control existed to pin. 🎯 And it also showed
the channel's failure mode is LOUD (a stray command and a syntax error), not a
silently wrong value.
🔴 **REBUILT AROUND `INPUT$(1)`, A BLOCKING READ THAT IS NOT `INPUT` — AND THAT
FOUND A GAP.** Reference `[0yZ]`, zerobas `Syntax error`: `str_inputd`
(`basic/strvar.asm`) requires `,#f` — its own comment says *"file form requires
'#f'"* — and falls to `str_eval_no` without it. **The CONSOLE form of `INPUT$` is
not implemented here**, and `inputdol` had been CRUNCH-ONLY (exec `None`, note
*"BLOCKS waiting for a keypress"*) since the day it was written, so it had never
been executed at all.

<!-- TODO.md@12f23e9d:3104-3143 -->
⚠️ **AND THE READING WAS SCORED FOR NOBODY UNTIL `INPUT$` BECAME A SUBJECT.**
`basic/kwtable.inc` says it outright — for MKI$, *"the '$' is PART of the keyword,
UNLIKE INPUT$"* — MSX tokenises `INPUT` and the `$` separately, so the table
rightly holds only `INPUT`. But `INPUT$(n)` is a FUNCTION with its own evaluator
and nothing to do with the INPUT STATEMENT, so crediting its gap to INPUT would
attribute a function's defect to a statement. It is an UNDERIVABLE subject now,
authored at N=2 (console, channel), standing at **0/2 with the console form
MISSING**.
🟢 **`INPUT` AT 3/3 AND `LINE INPUT` AT 2/2, BOTH AWARDED.** Bare console INPUT had
NEVER had a row — both of INPUT's rows drove the FILE form and belong to `INPUT #`
— so the console statement a 1985 listing uses most had never been measured.
`[0zHELLO]` promptless, `[1a 42 ]` with a prompt, `[1b 3  4 ]` splitting ONE typed
line on the comma into TWO variables. 🎯 **`LINE INPUT`'s reading is the
discriminator:** `[1c A,B C]` keeps the comma AND the leading space, where `INPUT`
would have split at the comma and eaten the space.
⚡ **D-KWBATCH9 — FIVE MORE AWARDED WITH NO NEW ROWS, AND FOUR BARS AUTHORED THAT
NAME WHAT IS MISSING. 80 of 167.**
🟢 **`ERROR`, `NEW`, `LLIST`, `LPRINT`, `LFILES` AT N=1**, each already holding a
row whose reading can FAIL: `ERROR`'s two rows raise 7 and 53 and read ERR **and**
ERL back, so a handler raising a constant or losing the line number shows; `NEW`'s
discriminator is that the statement after it is never reached AND no error is
raised (before D-NEWSTMT that row carried `Syntax error in 10`); the three printer
verbs read off the PRINTER LOG or through `LPOS`, because their output never
reaches the screen at all.
🔭 **AND FOUR BARS AUTHORED THAT AWARD NOTHING, WHICH IS THE POINT OF HAVING A
BAR.** `LIST` 1/3 — selecting WHICH lines to print is the part a bare LIST cannot
exercise. `FILES` 1/2 — the row is the PATTERN form, so a FILES that IGNORED its
pattern would pass the only row it has. `WAIT` 1/2 — the optional third operand
INVERTS the sense of the test, so a WAIT that dropped it would spin forever on
exactly the inputs the two-argument form returns on. `RESUME` 1/3 — three different
places to continue, and **re-running the failing statement is the form most likely
to loop forever if it is wrong**, which is the one with no row.
⛔ **`SET`, `IPL` and `CMD` ARE DELIBERATELY NOT AUTHORED.** All three are
refuse-on-sight words here — `ERR 5` on both references — so they have no HAPPY
PATH on this machine at all, and an N=1 meaning "refuses correctly" would be a
TIER 5 reading wearing a TIER 1 label. ⛔ `MOTOR` likewise waits: its row prints a
constant `[ok]`, which is the third screening axis.
🔴 **D-KWT1ITEM — I READ "NO OPEN ITEM" AS "NO OPEN ITEM AT ANY TIER", AND THAT
WAS WRONG** (found 2026-09-14 while measuring what "all items at TIER 1" would
actually take, after Joost said it *"should be within reach"*).

<!-- TODO.md@12f23e9d:3150-3171 (rest of a block whose ruling went to todo/open/D-KWPROVEN.md) -->
📊 **MEASURED COST: FIFTEEN STATEMENTS HELD OUT OF TIER 1 BY ITEMS THAT ARE NOT
ABOUT THE HAPPY PATH** — eleven at TIER 5 (an exhaustive error case), three at
TIER 4 (speed) and one at TIER 3 (a common error).
✅ `blocks_tier1()` now reads the entry's FIRST element and compares it to **1**,
and selftest **S34** pins that items at 3, 4 and 5 do NOT block. ⚠️ It reads
`entry[0]`, not `bool(entry)` — the truthy-tuple trap S28 already records.
⚠️ **THE CORRECTION AWARDS NOTHING BY ITSELF**, and that is worth saying: all
fifteen ALSO have no authored bar, so they move from "blocked" to "unrated" and
join the ordinary queue. **What it removes is a FALSE blocker**, which would have
sent me implementing TIER 5 error cases to unlock TIER 1.
📋 **AND THE HONEST ANSWER TO "ALL ITEMS AT TIER 1 SHOULD BE WITHIN REACH": 157 of
167 ARE. TEN ARE NOT, AND NOT FOR WANT OF ROWS** — `LOCATE` (the cursor switch is
parsed, domain-checked and then IGNORED, deviation O-3), `SCREEN` (the key click
has no cell any row here can read), `VARPTR` (`VARPTR(#n)` is DEFERRED), `INPUT$`
(the console form is MISSING — `str_inputd` requires `,#f`), `SET`/`IPL`/`CMD`
(refuse-on-sight words with no happy path on this machine at all), and
`STICK`/`STRIG`/`PDL` (their rows read 0, which is correct with nothing plugged in
AND exactly what a stub returns — waiting on Joost's ruling about whether a
dedicated suite may supply the breadth). **Four of those need CODE, three need a
ruling, and three are not TIER 1 shaped at all.**
📈 **OF THE 87 REMAINING, 63 ALREADY HAVE AN AGREEING ROW AND NEED ONLY A BAR** —
the batch-8 shape, which awarded ten with no new rows. 14 need a row as well.

<!-- TODO.md@12f23e9d:3181-3188 (rest of a block whose ruling went to todo/open/D-KWPROVEN.md) -->
🔪 **D-KWMATHCUT — THE FOURTH CUT SHAPE, AND IT WAS ONE PREFIX.** Hunting Joost's
goal showed the bottleneck is not bars: of the 63 statements holding an agreeing
row, **34 were NOT knife-connected**, so a bar would award them nothing.
🎯 `ev_ff_mathconv` (`basic/expr.asm:1698`) dispatches the arithmetic conversions
with **exactly the same `cp <TOK>` / `jp z,<target>` chain** as every other
selector — but its targets are named **`evmc_*`**, and `plant_fn` accepted only
`ev_*`. `evmc_abs` does not start with `ev_`. **Ten keywords had no cut at all for
the want of one prefix.**

<!-- TODO.md@12f23e9d:3189-3229 -->
🔴 **AND THE NAMESPACE GUARD IS WHY THIS WAS SAFE TO WIDEN.** `$86` really is in
both namespaces — `ABS_TOKEN equ $86` and `DIM_TOKEN equ $86` sit 53 lines apart
in `sysvars.inc` — but DIM dispatches through `stmt_table`'s `db token / dw
handler` entry, never through a `cp $86` followed by a `jp z` to an `evmc_*`
symbol, and the 23 `evmc_*` symbols exist ONLY in the math chain. The `jp z`
restriction is kept for the reason it was kept for `ev_`: the chain is a `jp z`
chain by construction, so an `evmc_` reached by `jr z` would be a HELPER, not a
selector [[a-shared-tail-is-not-a-decision]].
🔴 **AND THE FIRST SUCCESSFUL CUT WAS FILED UNDER THE WRONG KEYWORD — `ELSE`.**
`_kwtable_name` mapped a token back to a name by the TOKEN ALONE, and a two-byte
kwtable entry is `<prefix>,<token>`: `db 4,"ELSE",2,COLON,ELSE_TOKEN` and
`db 3,"FIX",2,PEEK_PREFIX,FIX_TOKEN` **share `$A1`**. So `--fn FIX:fix` recorded
its reading under ELSE — a keyword it has nothing to do with, and a PARTICLE,
therefore scored for nobody. ⚠️ **THE BYTE IS NOT THE KEYWORD; THE PREFIX IS PART
OF THE IDENTITY.** Same shape as every mis-attribution this sweep has turned up,
one level down. Fixed, and the stale `ELSE` entry removed from the pin by hand.
🟢 **TWELVE AWARDED: `ABS SGN INT FIX CINT CSNG CDBL SQR EXP LOG ERL ERR`** — all
N=1, one argument (or none) and one behaviour, each with a row already reading a
value a stub cannot fake. ⚠️ `INT` and `FIX` are separate keywords and NOT one form
sampled twice: INT FLOORS toward minus infinity where FIX TRUNCATES toward zero.
🔭 **`USR` STANDS AT 1/2** — MSX has TEN user-routine vectors and `USR<n>` selects
which, so the numbered form reaches a DIFFERENT ADDRESS and is not a second input
to the same behaviour. **92 of 164 at TIER 1.**
🔬 **AND THE REMAINING TWENTY NAME AT LEAST THREE MORE DISPATCH SHAPES**, each
refusing with its own count: the OPERATORS (`AND OR NOT XOR EQV IMP MOD` — the
expression parser's precedence walk, not a `cp` chain), the TRANSCENDENTALS (`ATN
SIN COS TAN RND` — `ev_ff_mathconv`'s own comment says they *"have no arm of their
own: they fall into the table scan below"*), and the string/number pair
(`ASC LEN` via `ev_ff_strnum`) plus `ATTR$ DSKI$ INKEY$ STRING$ CALL MAX`. **That
is the next apparatus slice, and it gates twenty statements.**
🔪 **D-KWOPCUT — THREE MORE CUT SHAPES, AND THE TWENTY ARE DOWN TO SIX.
106 of 164 at TIER 1.**
🔪 **FIFTH: the TRANSCENDENTAL TOKEN TABLE.** `ATN/SIN/COS/TAN/RND` have no `cp`
arm of their own — `ev_ff_mathconv`'s own comment says so — and `evmc_total_scan`
walks `evmc_total_tab`, five rows of `<selector token>, <entry low byte>`. The cut
is the row's TOKEN, the same *patch what the comparison reads* idea as every other
shape, and a miss falls through the function's own error path.
🔪 **SIXTH: the OPERATOR PRECEDENCE TABLE.** `IMP EQV XOR OR AND` are not reached
by a `cp` chain at all — the parser WALKS `logtab` (`db token, dw leaf`,
`$00`-terminated, loosest first). Stride 3, and DEADTOK `$FE` is a safe poison
there: it terminates nothing and matches nothing.

<!-- TODO.md@12f23e9d:3230-3272 -->
🔪 **SEVENTH: a `cp` SITE WHOSE ENCLOSING ROUTINE IS NAMED FOR THE KEYWORD.** The
standing rule is *"a conditional jump must follow, and its target must resolve to a
named evaluator"*, and three real shapes satisfy NEITHER half: `MOD` is
`cp MOD_TOKEN` / **`ret nz`** — no jump at all; `NOT` is `jr z,ev_not_do`, a `jr`,
which the `ev_*` arm deliberately refuses after the PEEK lesson; `ASC`/`LEN` are
`jr z,ev_ff_asc` / `jr z,ev_ff_len`. 🎯 **SO THE SITE IS IDENTIFIED BY WHERE IT
LIVES INSTEAD OF WHERE IT GOES.**
🔴 **AND THIS IS EXACTLY THE GUARD THE PEEK CASE NEEDED.** PEEK's lone `jr z` goes
to `ev_ff_ckaddr`, a SHARED ADDRESS-CHECK HELPER inside `ev_ff_arg` — neither name
contains "peek", so the shape declines and PEEK still falls through to the
`ev_ff_argtab` cut that IS its dispatch. **Re-measured: PEEK still cuts correctly.**
[[a-shared-tail-is-not-a-decision]]
🔴 **`LEN` THEN REFUSED WITH *TWO* SITES NAMED FOR IT, AND REFUSING WAS RIGHT.**
`$92`'s candidates were the real `jr z,ev_ff_len` and a byte coincidence beside
**`ev_ff_argtab_len`** — a LENGTH EQUATE, not a routine, whose name ends in "len"
by pure English. ✅ Ranked: **a jump TARGET naming the keyword outranks an
enclosing symbol that merely contains it**, because only one of them is something
the code JUMPS TO.
🟢 **FOURTEEN AWARDED: `ASC LEN ATN COS SIN TAN RND MOD AND OR XOR EQV IMP NOT`.**
⚠️ **THREE OF THEM NEEDED A ROW FIRST, ON THE OLDEST AXIS IN THE FILE: `SIN(0)` IS
0 AND SO IS A STUB**, and `TAN(0)` likewise; `COS(0)` is 1 and escapes it. New rows
read `SIN(1)*1000 -> 841` and `TAN(1)*1000 -> 1557`, scaled and truncated so the
reading is an INTEGER both machines must agree on rather than a float rendering.
🔴 **AND `RND` NEEDED ONLY A TAG — THE DUPLICATE-KEY GUARD CAUGHT THE ROW I WAS
ABOUT TO ADD, FOR THE SECOND TIME TODAY.** `rnd_b` already reads the RESEEDED draw
(438 on both references, since a negative argument reseeds and makes the sequence
reproducible); `rnd`'s `RND(1)<1` is a BOOLEAN true of any conforming
implementation. **Check whether the reading already exists before writing one.**
🔭 **SIX STILL REFUSE ALL SEVEN SHAPES: `ATTR$ DSKI$ INKEY$ STRING$ CALL MAX`** —
the next apparatus question, and a much smaller one than the twenty it started as.
🔬 **D-KWSIX — THE SIX ANSWERED, AND FOUR OF THEM WERE NOT CUT PROBLEMS AT ALL.**
**109 of 163 at TIER 1.**
🟢 **`DSKI$`, `STRING$` and `INKEY$` NEEDED NOTHING NEW.** The SEVENTH shape added
an hour earlier — *a `cp` site whose enclosing routine or jump target is named for
the keyword* — already reaches them: their `cp <TOK>` sites sit in
`basic/strvar.asm` inside routines named after them. ⚠️ **I WROTE A WIDENING FOR
THEM AND IT ASSERTED OUT, AND THE RUN SUCCEEDED ANYWAY** — the edit never applied,
which is how I learned it was not needed. *An edit script that refuses is cheaper
than one that silently works.*
🚫 **`ATTR$` IS A REFUSE-ON-SIGHT WORD AND THE EQUATE SAYS SO OUT LOUD**:
`ATTR_TOKEN equ $E9 ; ATTR$ — tokenised, then ERR 5 (no function)`, and the row's
own note agrees — *"bare ATTR$ raises Illegal function call"*. It joins
`SET`/`IPL`/`CMD` in `REFUSE_ONLY` and leaves the STATEMENT denominator.

<!-- TODO.md@12f23e9d:3273-3302 (rest of a block whose ruling went to todo/open/D-KWPROVEN.md) -->
🎯 **`MAX` HAS NO BARE FORM — IT IS `ON`'s SHAPE EXACTLY.** `MAX_TOKEN equ $CD ;
MAX — 1st half of MAXFILES`, and `kwtable.inc` holds `MAX` and `FILES` as SEPARATE
one-byte words. The row's note: *"bare MAX is a Syntax error on a real machine"*.
So `MAX` joins `NO_BARE_FORM` and **`MAX FILES` becomes a composite statement**
(UNRATED until it has a row of its own). **STATEMENT 164 → 163.**
🔴 **AND `CALL` AND `MAX` BOTH SCORE *RESERVEDNESS*, NOT BEHAVIOUR** — which is why
both came back 🔴 BLIND from a cut that WORKED. `callkw`'s exec is `CALL=1:...` and
`maxkw`'s is `PRINT"[";MAX;"]"`, and **both are a Syntax error on all three
machines**: cutting the handler cannot change a syntax error. ⚠️ **A BLIND VERDICT
ON A ROW THAT SCORES RESERVEDNESS IS NOT A BLIND ROW — IT IS A ROW MEASURING THE
TOKENISER.** `CALL <name>` needs an extension ROM the harness has no cartridge for,
so its happy path is not reachable here at all; that is a named block, not a
missing cut.
🔭 **`ATTR$`'s CUT SITE IS STILL UNEXPLAINED AND DOES NOT MATTER YET.**
`basic/expr.asm:547` is `cp ATTR_TOKEN` / `jp z,ev_f_attr` — a `jp z` to an `ev_*`
symbol, which the FIRST shape should match — and the knife reports **ZERO** sites,
not two. Left unchased because ATTR$ is refuse-only: it has no happy path to
connect to. ⚠️ **Worth returning to if another `ev_*`-targeted keyword ever reports
zero sites**, because the same cause would then be hiding a real cut.
⚡ **D-KWBARS — FIVE AWARDED AND THIRTEEN BARS AUTHORED THAT AWARD NOTHING.
114 of 163.**
🟢 **`SWAP` `DSKF` `MERGE` `FIELD` `CSAVE` AT N=1**, each with a row whose reading
can FAIL: `SWAP` reads BOTH variables back (` 2  1 `), so a swap that copied one
way shows; `DSKF` reads 707 free KB against a stub's 0; `FIELD` is a full
round trip — bind, LSET, PUT record 1, GET it back; `CSAVE` **reads the TAPE, not
the screen**, which is why it needs a blank-tape rig at all.
🎯 **`MERGE`'s READING IS AN ABSENCE, AND THAT IS THE POINT:** MERGE **returns to
command level**, so the row reads the marker BEFORE it and NOT the one after. The
marker before proves the program got that far, so the absence is a reading rather
than a silence.

<!-- TODO.md@12f23e9d:3309-3314 (rest of a block whose ruling went to todo/open/D-KWPROVEN.md) -->
🔭 **THIRTEEN MORE BARS AUTHORED THAT AWARD NOTHING, WHICH IS WHAT A BAR IS FOR:**
`PAINT` 1/3 (a fill that ignored its BORDER leaks), `FRE` 1/2 (`FRE(0)` and
`FRE("")` are two different POOLS, not two inputs), `CLOAD` 1/2, `AUTO` 1/3,
`RESTORE` 1/2, `RETURN` 1/2, `RUN` 1/3, `IF` 1/3, `CLOSE` 1/2, `SAVE` 1/2
(tokenised against ASCII — two FILE FORMATS), `BSAVE` 1/2 (the optional ENTRY
address is what makes the image runnable), `BLOAD` 1/3.

<!-- TODO.md@12f23e9d:3315-3365 -->
🔴 **AND ONE OF THEM IS A REAL HOLE: `GOTO` HAS NO HAPPY-PATH ROW AT ALL.** Its
only row is the `PROVES-T3` `GOTO 9999` error case. **GOTO is the apparatus of
dozens of rows and the subject of none** — the same confusion as bare `PRINT`,
and the same answer: *being used is not being measured.*
⚠️ **`FRE`'s N=1 IS NOT MET BY `fre`**, which asks `FRE(0)>1000` — a BOOLEAN.
`fre_b` reads the DELTA across a `DIM`, which is what makes the reading
machine-independent; the absolute figure is not comparable between machines.
⚡ **D-KWGOTOROW — `GOTO`, `CLOSE` AND `FRE` CLOSE THEIR PARTIALS. 117 of 163.**
🔴 **`GOTO` HAD NO HAPPY-PATH ROW AT ALL** and now has one: `A=7` sits AFTER the
`GOTO 40` on line 10 and must be SKIPPED, so `[1e 0 ]` where a GOTO that parsed
and fell through reads `[1e 7 ]`. ⚠️ The padding is two long ASSIGNMENTS and not
`REM` — REM would swallow the rest of its line, the trap `onkw_b` already cost —
and it exists only to force the PRINT onto line 40 so the jump has a target.
Packing verified with `omsx_repl.as_stored` BEFORE the row ran.
🎯 **AND `GOTO` IS THE THIRD AWARD TO EXERCISE THE CORRECTED OPEN-ITEM RULE** — it
carries an open TIER 4 (speed) item, which says nothing about whether the jump
lands.
🟢 **`FRE` 2/2** — `FRE("")` reports the STRING pool, a different pool from
`FRE(0)`'s free RAM. Read as a DELTA across a 50-character allocation (`[ 50 ]`)
for the same reason `fre_b` is a delta: the absolute figure is machine-dependent.
🔴 **`CLOSE`'s BARE ROW TOOK THREE CUTS, AND THE FIRST TWO MEASURED THE APPARATUS.**
With two channels it read `Bad file number in 20` — **the default MAXFILES is
ONE**. With `MAXFILES=2` prepended it went DIVERGENT: zerobas `[ 5 ]`, the
reference a scrolled empty screen, because **MAXFILES performs an implicit CLEAR**
and the row was by then measuring five things at once. ✅ **ONE CHANNEL PROVES THE
SAME POINT** — bare `CLOSE` closes a channel it was NOT TOLD ABOUT, which is
exactly what `CLOSE #n` cannot exercise — with none of the apparatus.
⚠️ *Same lesson as `openkw_b`, which cost six sweeps: when a row needs a rig to
stand up, ask first whether a smaller row proves the same thing.*
⚡ **D-KWLISTSEL — `LIST` AND `FILES` CLOSE THEIR PARTIALS. 119 of 163.**
🟢 **`LIST` 3/3** — `LIST 20` reads `[A]|20 Z$="XXX..."` and `LIST 20-30` reads
both lines, so SELECTING is measured and not just printing. ⚠️ **THE FIRST CUT OF
BOTH LISTED NOTHING**, and the reason is the row: `PRINT"[A]":LIST 20` packs onto
ONE numbered line, so **line 20 did not exist**. Padded to three lines, verified
with `as_stored` first.
🟢 **`FILES` 2/2** — the BARE catalogue, whose whole listing is inside the compared
text. The existing row passes a PATTERN, so a FILES that IGNORED its argument
would pass it; this one has no argument to ignore.
🔭 **AND TWO ROWS WERE DROPPED RATHER THAN GUESSED AT A FOURTH TIME.**
**`PAINT` stays 1/3.** `PAINT(15,15),11,15` inside a drawn box read `?nomarker` on
BOTH machines; reduced to `SCREEN2:PAINT(15,15),11,15` with no box it read
`?nomarker` again — **but with nothing to stop it that floods the WHOLE screen**,
which is slow, so the second reading cannot separate *"the 3-argument form
faults"* from *"the flood outran the capture"*. 🔴 **THE BAR STAYS AT N=3**: the
spec is explicit that the border IS supported here (`docs/archive/spec-basic-graphics-g5.md` —
the FOURTH argument is the ERR 2, and the border is parsed and range-checked), so
this is a missing ROW, not a missing form.
**`SAVE` stays 1/2.** Its `,A` row read `[ 49 ]` on zerobas — the first byte of the
listing, exactly as designed — and NOTHING on the reference, which is a divergence
about the APPARATUS as easily as about SAVE: writing then reopening a file inside
one sweep row is the shape `openkw_b` needed six sweeps to get right.

<!-- TODO.md@12f23e9d:3366-3409 -->
⚠️ **BOTH NEED AN ISOLATED `scratchpad/` PROBE WITH ITS OWN TIMING**, the way
`clearhimem_probe.py` and `vdpie_probe.py` settled their questions. *Three
guesses is where guessing stops.*
🔴 **AND THE ISOLATED PROBE FAILED ITS OWN CONTROL — `evidence/paintarg_probe.py@a5bdd1314`
MEASURES NOTHING YET, AND SAYS SO.** `bounded2`, the known-good TWO-argument shape
the sweep scores successfully every run, reads EMPTY inside the probe. So the
capture shape is wrong, not PAINT — **the fourth apparatus fault in a row about
apparatus.** Three causes ruled out and recorded so the next attempt does not
repeat them: not the echo anchor alone (`capture="screen"` changed nothing), not
the refcache (`ZEROBAS_REFCACHE=0` changed nothing — though the FIRST run had been
served **3 cached readings**, which is the *a gate measures, it never replays*
hazard arriving in a scratchpad probe), and not slowness (`cap_gap=25.0`,
`timeout=420.0`, far beyond the sweep's).
🎯 **THE NEXT STEP IS TO MIRROR `basic_probe_kwsweep`'s NOECHO CAPTURE**
(`marker_tail` plus the `capture="screen"` contract) rather than assume
`run_cases`' defaults resemble it. ⚠️ **A PROBE WHOSE CONTROL FAILS MEASURES
NOTHING, AND SAYING SO IS THE WHOLE VALUE OF HAVING HAD A CONTROL** — without it
I would now be reporting that PAINT's 3-argument form faults on both machines.
✅ **AND THE PROBE NOW WORKS — THE FAULT WAS THE *REPORTING*, NOT THE CAPTURE.**
I was slicing `raw[-76:]`, the BOTTOM of a 24×40 screen dump, and **`SCREEN 0`
HOMES THE CURSOR**, so these cases print at the TOP and the tail holds nothing but
the function-key line. `clearhimem_probe.py` gets away with a tail slice only
because its cases never change SCREEN. ⚠️ **AND I ONLY FOUND IT BY DUMPING THE RAW
CAPTURE** — every earlier attempt reasoned about what the capture contained
without looking at it.
📊 **MEASURED, AND IT IS NEITHER OF THE TWO THINGS I SET OUT TO SEPARATE.** On
**BOTH** machines, identically:
| case | reading |
|---|---|
| `PAINT(15,15),15` — fill colour EQUAL to the box | `[P 15  4 ]` |
| `PAINT(15,15),11` — a DIFFERENT fill colour | never reaches the PRINT |
| `PAINT(15,15),11,15` — 3-argument, border = the box colour (CORRECT usage) | never reaches the PRINT |
| the same under `ON ERROR GOTO` | **the handler NEVER FIRES** |
🎯 **SO THE SWEEP'S `paintkw` ROW PASSES ONLY BECAUSE ITS FILL COLOUR EQUALS THE
BOX COLOUR** — the fill stops on its first cell. Every row with a different fill
colour, with or without an explicit border, outruns the capture. **And it is NOT
raising an error**: the trap never fires, so it has simply not finished 30 seconds
of capture gap later.
🔴 **WHAT THIS DOES NOT SAY: THAT THE 3-ARGUMENT FORM IS BROKEN.** No error is
raised, both machines behave identically, and `docs/archive/spec-basic-graphics-g5.md` is
explicit that the border is parsed and RANGE-CHECKED here. **PAINT stays at 1/3
for want of a ROW, not a form**, and the next question — *"the border is not
honoured so it floods"* versus *"PAINT is simply this slow in SCREEN 2"* — wants a
measurement below.

<!-- TODO.md@12f23e9d:3410-3449 -->
🔴 **AND IT IS NOT SPEED — MEASURED, NOT ASSUMED.** A TINY box,
`LINE(10,10)-(14,14),15,B` (an interior of about FOUR PIXELS), with an explicit
border EQUAL to the box colour, **does not complete either, on either machine**.
A four-pixel bounded fill cannot be a timing problem.
🛑 **SO THE STATE OF THE QUESTION IS:** `PAINT(x,y),C` with C different from
what it is filling over does not complete through this harness — bounded or
unbounded, with or without an explicit border, raising NO error — and **BOTH
MACHINES DO IT IDENTICALLY**. That last part is what matters: **it cannot be a
faithfulness defect, because the VG-8020 reference behaves the same.** It is a
property of PAINT under emulation, or of the harness, and it is NOT a divergence.
⚠️ **PAINT STAYS AT 1/3 AND ITS OTHER TWO FORMS ARE NOT MEASURABLE THROUGH THIS
INSTRUMENT.** The one question the probe has NOT yet asked, and the place to
start: **is the emulated machine still ALIVE after the PAINT?** Type a direct-mode
command after `RUN` and see whether it answers — that separates *"the interpreter
is stuck inside PAINT"* from *"the capture is looking in the wrong place"*.
⚡ **D-KWIF2 — `IF` AND `USR` CLOSE THEIR PARTIALS. 121 of 163.**
🟢 **`IF` 3/3.** `ifkw` takes the THEN branch, so it could see neither an ELSE
parsed and dropped nor `IF <expr> GOTO <line>`, which is a DIFFERENT GRAMMAR and
not a THEN with a GOTO after it. `ifkw_b` reads `[1h]` (the ELSE branch, taken
because the condition is FALSE) and `ifkw_c` reads `[1j 0 ]` (`A=7` sits AFTER the
jump and must be skipped).
🔴 **AND `ifkw_b` IS STORED THOUGH IT FITS DIRECT.** At **exactly 38 characters**
it clears the `MAX_DIRECT` guard and still came back `?noecho` on BOTH machines:
**the ceiling is reachable but the echo is not usable there.** Same lesson
`vpoke_b2`'s note already records at 37 — *"it passed alone and failed in
company"*. Stored with its own marker instead.
🟢 **`USR` 2/2.** MSX has TEN user-routine vectors and `USR<n>` selects which, so
the numbered form reaches a DIFFERENT ADDRESS — not a second input to one
behaviour. `DEFUSR1` points at a bare `ret` and `USR1(7)` returns its argument:
`[ 7 ]`. **A USR that ignored the digit would read vector 0, which this row never
sets.**
⚡ **D-KWRETRES — `RESTORE`, `RETURN`, `WAIT` AND `RESUME` CLOSE THEIR
PARTIALS, AND `MAX FILES` GETS ITS FIRST ROW. 125 of 163.**
🟢 **`RESTORE` 2/2 and `RETURN` 2/2 — both LINE forms.** `restorekw_b`
reads `[1k 7  11 ]`: the first `READ` takes line 30's `DATA 7`, `RESTORE 50` moves
the pointer to line 50 and the second takes 11. **A bare `RESTORE` would read 7
again and no `RESTORE` at all would read 9**, so 11 is reachable only by honouring
the LINE. `returnkw_b` reads `[1l 5 ]`: `GOSUB 50` lands on `A=5:RETURN 40` and
line 40 is the `PRINT`, while a bare `RETURN` would resume after the `GOSUB` and
run line 30's `A=A+1` — 6, not 5.

<!-- TODO.md@12f23e9d:3450-3490 -->
🟢 **`WAIT` 2/2 — the third operand, which INVERTS the test.** The same
port the existing row uses carries it: `INP(&HA8)` is 240 on both machines, so its
LOW NIBBLE is zero. `WAIT &HA8,&H0F` alone would spin **for ever**;
`WAIT &HA8,&H0F,&H0F` returns at once because the xor turns those four zero bits
into ones. **A `WAIT` that PARSED the xor and dropped it does not come back**, so
the `[1m]` is the operand being APPLIED and not merely accepted.
🟢 **`RESUME` 3/3 — the other two destinations.** `resumekw_b` (bare)
repairs the cause in the handler (`B=9`) and reads `[1n 3 ]`: `SQR(B)` **ran a
second time**. `RESUME NEXT` would skip it and print 0 — the value an unassigned
`A` already has, which is exactly why the repaired value had to be non-zero.
`resumekw_c` reads `[1o 7 ]`: the handler names line 40, and line 30's `A=8` sits
between the failure and that `PRINT`, so `RESUME NEXT` reads 8 and only an
honoured line number reads 7.
🌱 **`MAX FILES` now has a bar (N=1, `MAXFILES=<n>` is the whole syntax) and
a row.** `maxfiles` is disk-free and scores the part a parse-and-ignore cannot
fake: the assignment **re-allocates the file-control blocks and performs an
implicit CLEAR**, so the 7 assigned one statement earlier is gone — `[1p 0 ]`,
where a `MAXFILES` that only parsed reads `[1p 7 ]`. That the second channel then
really exists is shown independently by `openkw_b`'s `AS#2`.
🔴 **AND IT IS STILL NOT AT TIER 1, FOR A REASON THAT IS NOW THE BIGGEST
SINGLE BLOCKER LEFT: `knife_connected()` IS KEYED BY A `stmt_table` ENTRY AND A
COMPOSITE HAS NONE TO CUT.** All **19** composite and channel statements sit
behind that one missing instrument — nineteen of the 38 statements still short
of TIER 1. It is a missing cut shape, not a missing behaviour.
⚠️ **All five rows need EXACT NUMBERED LINES or an exact port value, and every
packing was verified with `omsx_repl.as_stored` BEFORE the row ran** — the
padding is long ASSIGNMENTS, never `REM`.
⚡ **D-KWONTRAP — THE COMPOSITES WERE NEVER BLOCKED ON AN INSTRUMENT. 129 of
163, and 15 of the 19 composite statements are at TIER 1.**
🔴 **THE BLOCKER I FILED YESTERDAY WAS A SENTENCE IN A DOCSTRING, NOT A
FACT.** `_composite_section` said *"none of them can reach TIER 1 today"* because
`knife_connected()` is keyed by the `stmt_table` entry a cut removes and a
composite has none of its own. **The instrument already existed**: `record()` also
files a cut under the SUBJECT of the row that responded to it, so cutting `ON`,
`DEF` or `MAX` connects the composite its row is about. `PRINT USING` — whose
`USING` token is not in `stmt_table` **at all** — was already TIER 1, which is the
proof the keying was the only thing in the way. ⚠️ **RE-VERIFY A BLOCKER BEFORE
BUILDING ON IT** cost nothing here only because I read the rendered table instead
of the docstring.
🟢 **`MAX FILES` 1/1** — the row from D-KWRETRES, now CONNECTED by cutting
`MAX`'s entry.

<!-- TODO.md@12f23e9d:3491-3531 -->
🔴 **AND ITS `SUBJECT:` TAG IS LOAD-BEARING FOR A REASON WORTH KEEPING:**
the crunch word is `maxfiles=2`, ONE word, and `stmt_keyword` reads WORDS — so the
row scored for NOBODY until the tag named the composite the tokeniser splits it
into.
🟢 **`ON INTERVAL GOSUB` 2/2 and `ON SPRITE GOSUB` 2/2** — the two of `ON`'s
six trap composites reachable from BASIC alone (a timer fires itself; a collision
is caused by putting two sprites on top of each other). Each has an ARM row and a
DISARM row, because the BARE form clears the handler slot while leaving the trap
enabled — measured in both specs (`R_bare_disarms`). The sprite pair is the sprite
-trap probe's own `HIT`: one solid 8x8 pattern at (100,100) and (104,100).
🔴 **`INTERVAL` IS NOT A KEYWORD-TABLE ENTRY** — it is a compound reserved
word (`iv_seq` = `INT` + `"ER"` + `VAL`), so `stmt_subject` could not see it and
derived **`ON GOSUB`**, crediting the INTERVAL trap's readings to a statement that
already had its own row. Measured, not feared: the first knife run recorded them
there, and the pin had to be repaired by hand. Both rows now declare
`SUBJECT:ON_INTERVAL_GOSUB`.
🟢 **`DEF USR` 2/2.** `usrkw`/`usrkw_b` are `USR`'s rows — their subject is
the FUNCTION that reads the vector, so cutting `DEF`'s entry is a cut neither can
speak for. The two new rows carry the same bodies under their own subject for
exactly that reason: what the reading proves here is that **the `DEF USR`
STATEMENT is what put the address in the cell**.
🔭 **FOUR COMPOSITES LEFT, AND NONE IS AN INSTRUMENT PROBLEM**: `ON KEY
GOSUB`, `ON STOP GOSUB` and `ON STRIG GOSUB` need a KEY OR A TRIGGER PRESSED (the
injection rig), and `INPUT$` needs its console form implemented. All three ON-trap
bars are still UNAUTHORED — author them from the specs in the same slice that
gives them rows, not before.
🚧 **The `IF` in a wait loop must END ITS LINE.** A FALSE condition skips
the REST OF THE LINE, not just the `THEN`, so `IF C=0 THEN 50:SCREEN0` never runs
`SCREEN0`. Every wait loop here is padded out to its own line.
⚠️ **And the loops count FRAMES, never ITERATIONS** — `IF C=0 THEN <own
line>` and `IF TIME-T<30`, never a `FOR`: the two machines differ in interpreter
speed by 2.5–3.8x, so a counted loop measures the INTERPRETER. For the same reason
the arm rows read `C>0` and not `C`.
⚡ **D-KWHOLD — THE INJECTION RIG (Joost: *“build the injection rig”*), AND IT
LANDS TWO COMPOSITES. 131 of 163, 17 of the 19 composite statements.**
🟢 **`NEEDS-HOLD:<row>,<mask>` IS THE SIXTH RIG, AND THE ONLY ONE THAT TAKES
AN ARGUMENT.** It holds one KEY-MATRIX bit down for the whole of a case's `RUN`.
`omsx_repl.run_cases` has carried the `holds=` seam since the input-devices arc;
this only routes it per row, and the argument is part of the capture GROUP KEY, so
two rows holding different keys are captured in different batches — one `holds`
value per batch is all the timeline can express.

<!-- TODO.md@12f23e9d:3532-3571 -->
🔬 **THE CONTROL CAME FIRST AND IS IN THE SWEEP FOR GOOD.** `strig_hold` holds
the SPACE BAR (row 8, bit 0) and waits up to 120 FRAMES for `STRIG(0)` to answer
−1. It reads `[1w-1 ]` on BOTH machines. It carries **no `FORM:` tag and awards
nothing**: if it ever reads `[1w 0 ]` the rig is not reaching the matrix and nothing
that depends on it may be believed. Every STICK/STRIG/PDL row in the file reads the
IDLE value, which is 0 — exactly what a stub returns.
🟢 **`ON STRIG GOSUB` 3/3 and `ON KEY GOSUB` 3/3**, authored from the two trap
specs: ARM from a single-entry list, the POSITIONAL list, and a listed-EMPTY slot
clearing that handler (`spec-traps-t2-strig.md` Q1/R5/S3, `docs/archive/spec-traps-t3-key.md`
K1/K8/T5). **Trigger 0 IS the space bar**, which is why all three STRIG forms are
reachable with a key matrix and no joystick; the KEY rows hold F1 (`6,$20`) and F2
(`6,$40`).
🎯 **ONE PRESS IS ENOUGH FOR THE POSITIONAL FORM**: the reference fires slot
*n* for trigger/key *n*, so `60,80` reads `[1y 1 ]` where a list that armed its LAST
entry would read 2 from the same press — and the KEY row reads `[2b 2 ]` because
only `KEY(2)` is enabled.
🔴 **AND THE FIRST CUT OF THE `ON KEY` ROWS WAS `?noecho` ON THE REFERENCE AND
A CLEAN READING ON ZEROBAS — AN APPARATUS FAILURE THAT READS EXACTLY LIKE A
DIVERGENCE.** The hold lasts ~12 emulated seconds and the program finishes in ~2.4,
so the key AUTO-REPEATS at ~17 Hz into the BASIC prompt for the rest of it and each
repeat types the function key's EXPANSION — `color ` × ~160, which scrolled the
marker off the screen. **The reference is 2.5–3.8× faster, so it got far more
repeats than zerobas did**: interpreter speed leaking into a reading for the sixth
time this arc. Fixed with `KEY n,""` as each row's FIRST statement — an empty
expansion still fires the trap (the event is upstream of string expansion,
`docs/archive/spec-traps-t3-key.md` §1.1 R8/R9) and types nothing.
🔭 **TWO COMPOSITES LEFT.** `ON STOP GOSUB` needs **Ctrl-STOP, which is TWO
keys on different matrix rows** (CTRL row 6 bit 1 + STOP row 7 bit 4) and `holds`
takes ONE `(row, mask)` per case — a real extension, not a row. `INPUT$` needs its
console form implemented (item D).
📏 **AND THE REAL SHAPE OF WHAT IS LEFT, COUNTED RATHER THAN GUESSED:** of the
32 statements still short of TIER 1, **~20 are UNRATED — they have rows and a knife
cut and no AUTHORED FORM LIST at all** (`CALL` `CONT` `DATA` `DELETE` `DRAW` `FN`
`FOR` `KEY` `LOAD` `MOTOR` `NAME` `OPEN` `PAD` `PDL` `PLAY` `RENUM` `SPRITE` `STICK`
`STRIG` `VAL`). The open TIER 4/5 items on several of them are **not** what holds
them back — `blocks_tier1()` reads tier 1 only. **Authoring those bars from the
reference's syntax is the next line of work**, and it is bookkeeping only where the
existing rows already cover the bar.
⚡ **D-KWBARS — FOUR UNRATED KEYWORDS GET A BAR, AND ONE OF THEM HANDS BACK A
SHIPPED DEFECT. 135 of 163.**

<!-- TODO.md@12f23e9d:3572-3612 -->
🟢 **`VAL` 5/5**, authored from `docs/archive/spec-basic-val.md`, which measured the
reference across 40 shapes: a signed INTEGER, a FRACTION, an EXPONENT, a RADIX
PREFIX (`&H`/`&O`/`&B`) and a PARTIAL PARSE that stops at the first byte it cannot
use. **VAL never raises on junk — it returns 0** — so every one of these is a
SILENT wrong answer when it is missing. All five agree today; the 20 divergences
that doc recorded in August are closed.
🟢 **`FOR` 3/3.** Every `FOR` in the sweep was a `NEXT` row's apparatus, and a
loop that runs is not the same claim as a loop whose TERMINATION was decided
correctly. The implied step of 1 (`[ 6 ]`), an explicit `STEP 4` (`[ 15 ]`, where a
STEP parsed and dropped reads 45) and a NEGATIVE step (`[ 321 ]`, where the
ascending comparison runs the body once and reads 3).
🟢 **`FN` 2/2**, the CALL side of `DEF FN`. 🔴 **`fnkw` IS STORED THOUGH IT
FITS DIRECT, and the first cut says why: `DEF FN` IS ILLEGAL DIRECT, so the direct
form scored SUPPORTED on `Illegal direct` from BOTH machines** — an agreement about
nothing [[a-case-that-agrees-can-agree-for-the-wrong-reason]].
🔴 **`DATA` 4/4 — AND IT TOOK A CODE FIX, FOUND BY THE KNIFE REPORTING BLIND.**
Cutting `DATA`'s `stmt_table` entry moved nothing, because with the `DATA` after the
`END` the statement is NEVER EXECUTED: READ finds the text by SCANNING the program.
Putting the `DATA` FIRST — `DATA 42:READ A:PRINT A` — put the handler on the path,
and the row came back **`Syntax error in 10` on zerobas where both references read
42**.
🔬 **ISOLATED IN [`datacolon2_probe.py`](https://github.com/andete/zerobas/blob/04fa2987df04/scratchpad/datacolon2_probe.py), WITH A CONTROL, 6 rows:** the
DATA-after-END shape agrees (the control), `DATA 5:PRINT` agrees (nothing READS),
and every shape that READS an item out of a `DATA` with a statement after it fails
— `DATA AB:READ A$` read **the whole rest of the line, TOKENS and all**, into `A$`.
🎯 **THE PREMISE WAS RIGHT AND THE CONCLUSION WAS BACKWARDS.** The numeric arm
of `read_one_value` carried *"the tokeniser ends a DATA body AT a ':' (tk_data_rest),
so a stored body never contains one and this needs no ':' arm"*. The first half is
true and is exactly **why** the arm is needed: the body ends at the `:`, so the byte
the scan stops ON is that `:` — neither `,` nor NUL — and it fell into the TRAILING
JUNK path. **D-DATACOLON fixed the tokeniser and the runtime SKIP and left the
CONSUMER**; nothing had ever read an item out of such a DATA
[[a-fix-falsifies-the-justification-beside-it]].
💰 **+8 B, and they are SUB-ROM PAGE-0 bytes, not main page 1**: `readdata_tenant`
lives there. `make basic-reloc` from a clean tree, 2026-09-15: **sub page 0 free
513 B → 505 B**; page-1 free 8 B and the low region 0 B, both UNCHANGED. Two arms of
four bytes each: `cp COLON / jr z,rov_seek` in the numeric path and
`cp COLON / jr z,rovs_done` in the UNQUOTED string loop. ⚠️ **The QUOTED loop must
NOT have it** — a `:` inside quotes is content (D-DATACOLON `d.qcolon`).
🌱 **All four `DATA` rows now put the `DATA` FIRST**, so every one of them
exercises the colon terminator and the execution path at once.

<!-- TODO.md@12f23e9d:3613-3657 -->
⚡ **D-KWPLUG — THE SEVENTH RIG, AND FOUR INPUT-DEVICE BARS THAT SAY WHAT IS
REALLY MISSING. 136 of 163.**
🟢 **`NEEDS-PLUG:<port>,<device>` becomes openMSX's `plug joyport<port>
<device>`**, run once before the timeline. It exists because a device that is
merely PLUGGED already changes what the reference reports, and nothing else here
can drive one: openMSX offers no host paddle to TURN.
🔴 **AND THAT IS WHY `pdlkw` AND `padkw` PROVED LESS THAN THEY LOOKED.** They
read the IDLE line of an EMPTY port — **255 is as much a constant as 0 is**, so a
`PDL` that answered 255 to everything passed. With a paddle in port A the value is
**128**; with an arkanoidpad `PAD(0)` is **−1** (touch sense) and `PAD(1)` is
**255** (the X coordinate, a different quantity). Every figure is
`basic_probe_input_devices.py`'s own measured table, not a guess.
🟢 **`PDL` 1/1 → TIER 1.** One behaviour: read paddle *n*. Which port an index
falls in is addressing, not a second behaviour.
📏 **`PAD` 2/3, `STICK` 1/2, `STRIG` 1/2 — AND THE MISSING FORMS ARE NAMED
RATHER THAN LEFT AS A BLANK.** `PAD`'s SWITCH cannot get a row with this
instrument (openMSX offers no host button, and an unpressed switch reads 0 — what
a stub reads). `STICK(0)` reads the CURSOR KEYS off the matrix and `STICK(1)/(2)`
read a JOYSTICK PORT's direction lines — different hardware, different code inside
GTSTCK — and openMSX's joystick is driven from the HOST, which the emulated key
matrix cannot reach. `STRIG` splits the same way: the SPACE BAR off the matrix, the
triggers off the PSG.
🌱 **`stick_hold` reads `[2d 1 ]` with CURSOR-UP held** (matrix row 8, bit $20)
where `stick` reads the idle 0, and the direction CODE separates it from any
non-zero constant.
🔴 **`strig_hold` NOW CARRIES `FORM:space-bar` AS WELL AS BEING THE RIG'S
CONTROL, and that is not a conflict**: if it ever reads `[1w 0 ]` the matrix is not
being reached and STRIG loses the form in the same breath. One row, both jobs, and
the failure is loud either way.
⚡ **D-KWOSK — `OPEN` AND `SPRITE` REACH TIER 1, AND `KEY`'s TWO DISPLAY FORMS
ARE REFUSED A ROW ON PURPOSE. 138 of 163.**
🟢 **`OPEN` 4/4.** `openkw` is FOR OUTPUT and `openkw_b` FOR INPUT; APPEND and
the FOR-LESS RANDOM mode had no row of their own — the random-access rows USE the
FOR-less form, but their subject is `FIELD` / `GET #` / `PUT #`. `open_c` reads
**9 bytes, measured**: `AB`+CRLF twice is 8 and the sequential `CLOSE` adds the
`$1A` end marker, so an APPEND that TRUNCATED (what FOR OUTPUT does to an existing
file) reads 5. `open_d` reads `PQRS` back through `FIELD`/`PUT`/`GET`, which a
sequential channel refuses.
🟢 **`SPRITE` 3/3.** The existing rows write a PATTERN; the trap STATE is the
other half, and the only way to see it is the collision trap D-KWHOLD already
built. 🔴 **`SPRITE STOP` IS NOT A THIRD BEHAVIOUR** —
`docs/archive/spec-traps-t4-sprite.md` §1.3 `G_stop_latch` measured it identical to
`SPRITE OFF`, no latch — so `sprite_stop` is the DISABLE form sampled twice. It is
there anyway: a tree that made STOP a no-op would leave the trap enabled and no OFF
row could see it.

<!-- TODO.md@12f23e9d:3658-3703 -->
🔴 **AND BOTH DISABLE ROWS CAME BACK `?nomarker` ON BOTH MACHINES AT FIRST —
THE PROGRAM WAS STILL WAITING WHEN THE CAPTURE WAS TAKEN.** They waited 120 frames
(2.4 s) for something that must NOT happen, which is the whole capture window; the
ENABLE row exits early on the first fire and so never showed it. **A trap that
fires once per COLLIDING FRAME needs no long window** — 30 frames.
🚫 **`KEY ON` / `KEY OFF` HAVE NO ROW, AND THE REASON IS MEASURED.** The obvious
instrument is the FUNCTION-KEY LINE in VRAM, which `KEY OFF` blanks — but its
layout is **not the same on the two machines**: `PEEK(&HF3B0)` (LINLEN) reads **37
on the VG-8020 and 39 on zerobas**, and the reference's assigned string lands at
name-table offset 922 where a fixed offset reads a space on the other side. The
first cut of those rows scored **SUPPORTED on `32` from BOTH machines — an
agreement about a blank cell**. `evidence/keyline_probe.py@3934b4f4d` is the scan that said
why; the display forms stay UNCOVERED rather than measured wrongly, and `KEY` is
1/4 with the gap NAMED.
⚡ **D-KWMOTOR — `MOTOR` AND `NAME` REACH TIER 1, AND THE SCOUT THAT GOT THEM
THERE ALSO CLOSED `DELETE` AND `RENUM`. 140 of 163.**
🟢 **`MOTOR` 3/3, and the row that was there PRINTED A CONSTANT.**
`MOTOR OFF:PRINT"[ok]"` scored ABSENCE and nothing else — a MOTOR that parsed and
did nothing passed it. **Bit 4 of PPI port C IS the motor line**: `INP(&HAA)AND16`
is 16 with the motor off and 0 with it on, so all three forms are readable, the
BARE one included — it TOGGLES, and started from OFF it reads 0.
🔴 **THE MASK IS LOAD-BEARING, NOT TIDINESS.** The WHOLE port reads **90/74 on
the VG-8020 and 87/71 on zerobas** (`evidence/mdr_probe.py@a5bdd1314`): the other bits
differ between the machines, and a raw `INP(&HAA)` row would report a DIVERGENCE
THAT IS NOT ONE. Masked to bit 4 both machines agree exactly.
🟢 **`NAME` 1/1**, which had no row at all. The reading is that the NEW name
carries the OLD file's bytes — create `NM.TXT` with `AB`, rename, reopen under the
new name, read `LOF`: **5**. That the statement did not raise is not the same
claim.
🚫 **AND THE SAME SCOUT CLOSED `DELETE` AND `RENUM` FOR THIS INSTRUMENT.**
`DELETE 20` inside a running program **stops it cleanly on both machines** — the
statement after it is never reached — so every range form of DELETE has the SAME
observable as every other and the bar cannot be separated. `RENUM 100` at line 20
answers **`Undefined line 100 in 20` on both**: the renumbering breaks the
execution pointer, so its only reading is an ERROR, which is a TIER 5 reading
wearing a TIER 1 label. Both stay UNRATED on purpose rather than carrying a bar
their rows could never satisfy.
🔴 **WITHDRAWN 2026-09-16 (D-KWEDIT) — THAT CLOSURE WAS ABOUT THE MODE, NOT THE
VERBS, AND BOTH ARE NOW AT TIER 1.** Joost: *"It seems easy to fix Renum and
delete tests. Just validate the program in ram or llist it."* He is right, and the
paragraph above measured two DIRECT-MODE EDITOR COMMANDS from inside a RUNNING
PROGRAM. That is what produced both symptoms: run mid-program, `DELETE` stops the
run (so every range form has the same observable — nothing) and `RENUM` breaks the
execution pointer (so its only reading is an error). Typed at the prompt there is
no run to stop and no pointer to break, and **the program text afterwards
separates every form exactly**.

<!-- TODO.md@12f23e9d:3704-3745 -->
🔬 **NEITHER READOUT HAD TO BE BUILT.** `NEEDS-LOG:` (D-KWLOG) already puts a
listing in a HOST FILE — not bounded by 40 columns, which is the trap a screen
scrape would have walked into — and `capture=("stored_line", TXTTAB)` already
reads program text out of RAM. What was missing was a row that could put a
MULTI-LINE program in place to be edited: the `PROGRAM:` tag, eight lines in
`basic_probe_kwsweep.py`, stating COMPLETE numbered lines.
⚠️ **NOT `as_stored`** — it PACKS statements greedily into ≤34-char bodies, so
`REM Z1:REM Z2:REM Z3` becomes ONE line; `DELETE 20` would then have deleted the
whole program **on both machines, agreeing, with nothing to see**. Padding the
REMs to defeat the packer would have made the rows' validity depend on a length
constant nobody would think to re-check.
📏 **MEASURED, EIGHT ROWS, `SUPPORTED` 362 → 370:**
| row | reference reading |
|---|---|
| `DELETE 20` | `10 REM Z1` / `30 REM Z3` |
| `DELETE 20-30` | `10 REM Z1` |
| `DELETE -20` | `30 REM Z3` |
| `DELETE 20-` | **`Illegal function call`** |
| `RENUM` on 5/7/9 | `10` / `20` / `30` |
| `RENUM 100` | `100` / `110` / `120` |
| `RENUM 100,7` | `5` / `100` / `110` |
| `RENUM 100,,20` | `100` / `120` / `140` |
🔴 **AND ONE OF THEM IS NOT A FORM.** `DELETE <from>-` is REFUSED where
`DELETE -<to>` is accepted, so MSX1 DELETE has **three** selections and not the
symmetrical four. Its row is kept without a `FORM:` tag: its reading is the same
`Illegal function call` the `deletekw` row already gets for a line that does not
exist, and a second row agreeing on the SAME ERROR would inflate the bar while
testing nothing new.
⚠️ **THE RENUM ROWS START AT 5/7/9 ON PURPOSE** — bare `RENUM` renumbers from 10
by 10, so on an already-10/20/30 program it is a no-op and the row would be
agreeing on a constant.
🎯 **`DELETE` 3/3 and `RENUM` 4/4, both CONNECTED, both TIER 1.**
⚡ **D-KWSTOP — THE RIG LEARNS A TWO-KEY COMBO, `ON STOP GOSUB` REACHES TIER 1,
AND THE PROBE THAT GOT IT THERE FOUND A DIVERGENCE. 141 of 163, and 18 of the 19
composite statements.**
🟢 **`holds` NOW TAKES A SEQUENCE OF `(row, mask)` PAIRS**, pressed at one
emulated instant in the order given and released in REVERSE — the modifier first,
released last, which is what `basic_probe_stop_trap.py` and `key_trap`'s
`shift_tap` already did by hand. Ctrl-STOP is CTRL row 6 bit `$02` plus STOP row 7
bit `$10`, two keys on DIFFERENT ROWS, and that is the whole reason `ON STOP
GOSUB` had no row while its five siblings got theirs. Backward compatible by
SHAPE, not by a flag.

<!-- TODO.md@12f23e9d:3746-3788 -->
🔴 **AND THE DEFAULT TIMING BLANKS THE REFERENCE'S SCREEN — BOTH HALVES OF IT.**
Measured one variable at a time (`evidence/ctrlstop_probe.py@3934b4f4d`): a **2 s**
Ctrl-STOP reads a clean `Break in 20`, while **5 s and the 12 s default leave the
VG-8020's screen COMPLETELY BLANK** — no program, no `RUN`, nothing; and pressing
at the default RUN+0.3 blanks it too, where RUN+step+0.5 (the program already
looping) is clean. CTRL alone and STOP alone at 12 s both leave the program running
to completion, so it is **the COMBO and it is the DURATION**, and it is the
reference's own behaviour rather than an injection fault. zerobas does not do it,
so its side of the same run read normally — **an apparatus asymmetry that reads
exactly like a divergence**, and it was found by DUMPING THE RAW CAPTURE.
🌱 The tag carries both: `NEEDS-HOLD:6,0x02+7,0x10@0.5/2.0` is keys, then
`@<lead>/<secs>`, and the whole tag is part of the capture GROUP KEY.
🟢 **`ON STOP GOSUB` 2/2.** `onstop` reads `[2q-1 ]` — Ctrl-STOP reached the
HANDLER instead of breaking the program, which is what the statement is FOR.
`onstop_b` reads `Break in 30`: the bare form CLEARS the slot, and 🔴 **unlike
SPRITE and KEY a cleared slot with the entry still ON does NOT swallow the event —
both machines BREAK**, which is exactly what makes the two forms separable. (It
also re-verifies `spec-traps-t4-sprite.md` §1.5: T1 shipped ERR 2 for the bare
form, and both machines accept it today.)
🔴 **THE ARM ROW DOES NOT `STOP OFF` BEFORE IT PRINTS, AND THAT IS THE FINDING**
— the shape that does diverges, and is now a TIER 3 item of its own.
⚡ **D-KWSAVE — `BSAVE` REACHES TIER 1, AND THE WRITER-ORDERING RULE IS PAID FOR
A SECOND TIME. 142 of 163.**
🟢 **`BSAVE` 2/2 — the optional ENTRY ADDRESS, read straight out of the file
HEADER rather than by running anything.** A BSAVE image is
`$FE,start:2,end:2,entry:2` little-endian, so byte 7 is the entry's HIGH byte:
`[2t 201 ]` = `$C9`. 🔴 **THE ENTRY IS `&HC900` AND THE RANGE IS `&HC800`, AND
THAT GAP IS THE WHOLE ROW**: the three-argument form writes an entry too — it
DEFAULTS to the start — so an entry equal to `&HC800` would read 200 either way
and separate nothing.
🔴 **AND IT HAD TO MOVE TO THE END OF THE DISK ROWS.** Placed beside `bsave` it
sat UPSTREAM of every reader, and `open_c` — green on its own and green in the
batch before this row existed — came back with a **BLANK REFERENCE SCREEN, echo
and all**. A writer goes LAST; `openkw_b`'s note already carries that rule, and
this is the second time it has been paid for.
🌱 **`open_c` is now TWO opens instead of three**: `LOF` on the APPEND channel
sees the `AB`+CRLF+`$1A` that is already there — 5, where an APPEND that TRUNCATED
reads 0 — and the three-open version was slow enough on the CF-3300 to be worth
losing anyway.
🔴 **`SAVE` STAYS 1/2 AND ITS SECOND FORM IS A FILED DEFECT, NOT A MISSING
ROW** — see the `SAVE"x",A` item above: it ends the run on the reference and
continues here, the fix is one tail instruction, and it costs 3 of the 8 bytes
left in main page 1, so it is priced and reported rather than spent.

<!-- TODO.md@12f23e9d:3789-3831 -->
⚡ **D-KWTAPE4 — `CLOAD` AND `BLOAD` BOTH CLOSE, AND THE OLD `CLOAD` ROW PROVED
LESS THAN IT LOOKED. 144 of 163.**
🔴 **WITH ONE FILE ON THE TAPE, `CLOAD"ZQ"` AND A BARE `CLOAD` READ THE SAME
FILE AND PRINTED THE SAME `Found:ZQ`** — two forms, one reading, and **a CLOAD
that ignored its name argument passed both.** The fixture now carries a SECOND
program, `ZR`, and the two logical `.cas` images concatenate with no encoder
change (each is `sync+header+sync+data`, which is exactly how a multi-program tape
is laid out).
🟢 **`CLOAD` 2/2.** The named row now reaches the SECOND file and reads
**`Skip :ZQ`** — the machine's own witness that it PASSED OVER a non-matching
file, which only a name can make it do. The bare row reads `Found:ZQ`, the NEXT
file from a rewound tape.
🔴 **AND THE TAPE RIG IS NOW BOOT-PER-CASE**, the moment there was a second
row: the capture waits `cap_gap` (90 s) but the next case is typed after `step`
(5 s), and a tape read is still running then — the same shape that blanked
`open_c`'s reference screen, structural here rather than marginal. A fresh boot
also REWINDS the tape, which the bare form depends on.
🟢 **`BLOAD` 3/3.** `,R` LOADS AND EXECUTES: six bytes of Z80 are POKEd,
BSAVEd with `&HC800` as the entry, and the landmark cleared before the load —
`3E 2A` = `LD A,42`, `32 06 C8` = `LD (&HC806),A`, `C9` = `RET` — so a plain
BLOAD reads 0 and only `,R` reads **42**. `,S` loads into **VRAM**: `&HC800` =
51200 wraps into a 16 KB VRAM at **2048**, the start of SCREEN 0's pattern
generator table, and the cell is cleared with `VPOKE` first so the **77** can only
come from the file — read back with `VPEEK`, not `PEEK`.
⚠️ Both BLOAD rows and `bsave_b` sit LAST in the disk group, because they WRITE.
🔴 **AND THE BATTERY WENT RED ON A LOG NAME I DID NOT CHECK.** The battery's own
output was redirected into the repo scratchpad under the slice name — and a slice
of that name landed on 2026-09-13, so **a file of exactly that name is already
TRACKED**. All 129 gates were green and the run still failed — correctly — on the
pool-write guard: *never write a tracked file while a battery is running*. The
rule the tree already carries for heredocs (`test -e <path> && exit 1`) is the
same rule, and it applies to a REDIRECT just as much. This slice is D-KWTAPE**4**
because 3 was taken, and the battery log now goes to the SESSION scratchpad,
outside the repo, where it cannot collide with anything.
⚡ **D-KWROADMAP — `RUN`'s BARE FORM, TWO HONEST BARS, AND A COUNTED ANSWER TO
"WHAT IS LEFT". 144 of 163.**
🟢 **`RUN` 2/3 — the BARE form RESTARTS, and seeing that needed state that
SURVIVES a RUN.** Variables do not — clearing them is half of what the statement
IS — but VRAM does, and `VPEEK(4096)` reads **0 on BOTH machines at boot**
(measured; 4096 is outside every table SCREEN 0 uses, and 8192 reads 244 on both,
so that zero is a real read and not an unset one). Pass 1 finds 0, writes 99 and
RUNs; pass 2 finds 99 and prints. **A `RUN` that did nothing prints nothing at
all**, so the marker is the RESTART and not merely that the word parsed.

<!-- TODO.md@12f23e9d:3832-3873 -->
📏 **`DRAW` 1/10 AND `PLAY` 0/11 — AUTHORED FROM THE TREE'S OWN SPECS AND
DELIBERATELY UNSATISFIABLE TODAY.** `spec-basic-graphics-g6.md` §1 enumerates
DRAW's whole MSX1 surface and `spec-basic-audio-play.md` §2.2 lists PLAY's MML
subset from published sources; both become bars, the same way `PRINT USING` was
authored at five knowing the tree met two. ⚠️ `drawkw`/`drawkw_b` both pass `C15`,
which is the DEFAULT FOREGROUND, so neither says anything about `C` — they are
one form, not two. And the sweep has **no PLAY row at all**: `make
play-acceptance` is where PLAY is measured, and the bar now says how much a row
set would have to cover.
🎯 **AND THE NINETEEN THAT ARE LEFT ARE ALL BLOCKED ON SOMETHING NAMED.** Not
one of them is "nobody looked":
| blocked on | statements |
|---|---|
| **CODE, priced, Joost's call** | `SAVE` (the ASCII tail, +3 B), `LOCATE` (cursor switch), `SCREEN` (key click), `VARPTR` (`#n`), `INPUT$` (console form) |
| **THE INSTRUMENT, measured** | `KEY` (the key line's layout differs — LINLEN 37 vs 39), `PAD` (no host button), `STICK`/`STRIG` (openMSX drives a joystick from the HOST, which the emulated matrix cannot reach), `RUN`/`LOAD` (the loaded program REPLACES ours, so nothing can print afterwards), `AUTO` (the increment needs a multi-line direct interaction this harness has no shape for), `CONT` (two-phase delivery), `DELETE`/`RENUM` (measured shut — every form has the same observable) |
| **A BAR THE TREE IS GENUINELY FAR FROM** | `DRAW` 1/10, `PLAY` 0/11 |
| **NO HAPPY PATH REACHABLE HERE** | `CALL`, `MAX` (both score RESERVEDNESS only) |
🔴 **`RUN"file"` AND `LOAD` SHARE ONE BLOCKER AND IT IS THE FIXTURE.** Both
load a program that REPLACES the running one, so the row cannot print afterwards —
and `PROG.BAS` on the test disk POKEs a landmark rather than PRINTING one. A
fixture whose program printed a marker would close both at once; changing
`disk/test720.dsk` touches `ramfree`, `diskbasic` and every other suite that
mounts it, so it is a decision rather than a tweak.
⚡ **D-KWDRAW9 — `DRAW` GOES 1/10 TO 8/10, AND THE TWO IT DOES NOT GET ARE
REFUSED ON A MEASUREMENT.**
🟢 **Seven new forms, every one read back with `POINT`** the way the two rows
that were there already are — SCREEN 2's background is 4 and its drawn colour 15,
so those two numbers are what every reading is built out of:
`M50,50` → 15 at the midpoint (**move-absolute**); `M+20,+0` → 15 at (25,10),
where an ABSOLUTE reading would go to (20,0) and leave it 4 (**move-relative**);
`BM50,50R5` → **`4 15`** — nothing on the way, something at the new place, and
reading only the first would be satisfied by a DRAW that did nothing at all
(**blank-prefix**); `NR5D3` → **`15 15`**, the `D3` starting from (10,10) again
because the cursor went back (**no-update-prefix**); `C7R5` → **7**
(**colour** — and the two old rows pass `C15`, which IS the default foreground, so
they said nothing about `C`); `S8R2` → 15 at (13,10), because `S` is in QUARTERS
and the default is 4, so the step doubles (**scale**); `A1R5` → **`15 4`**, which
says it turned UP rather than only that it turned (**angle**).
⛔ **`X<var>;` AND `=<var>;` HAVE NO ROW, AND THAT IS A MEASUREMENT RATHER THAN AN
OMISSION.** Written the way `spec-basic-graphics-g6.md` §1 names them —
`DRAW"XA$;"` with `A$="R5"`, and `DRAW"R=A;"` with `A=5` — **BOTH MACHINES DREW
NOTHING AND NEITHER RAISED**: the reading was `4` on each side, the background.

<!-- TODO.md@12f23e9d:3874-3972 -->
> obsolete: Joost 2026-12-05: stale (the five decisions carried out)

🔴 **A row agreeing on an ABSENCE both sides produce says nothing about either of
them**, so the rows are gone rather than banked. The spec's own error table has
`=var`/`X var` WITHOUT the `;` raising ERR 5, so the `;` form is reaching
something, and the MSX1 `X` command is documented elsewhere as taking a string
DESCRIPTOR ADDRESS rather than a name. **Two guesses is where guessing stops:**
that needs an isolated probe with a control, not a third row shape.
⚡ **D-KWDRAWX — AND THE ANSWER WAS THAT THEY WERE NEVER MISSING. `DRAW` CLOSES
AT 10/10. 145 of 163.**
🔴 **THE PARAGRAPH ABOVE IS REFUTED, AND IT IS KEPT RATHER THAN DELETED.** The
isolated probe it asked for (`evidence/drawsubst_probe.py@a5bdd1314`, eight cases with a
control) says every one of those spellings WORKS on both machines: `XA$;` draws,
`XAB$;` draws with a two-letter name, `R=L;` draws, `C=A;R5` reads **7** — the
substitution supplying a COLOUR — and both spellings WITHOUT the `;` raise ERR 5
exactly as `spec-basic-graphics-g6.md` §147 says. The control drew 15, so the
apparatus was sound.
🎯 **THE CAUSE IS A STATE LEAK BETWEEN BATCHED CASES, AND IT IS FAITHFUL MSX:
`DRAW`'s ANGLE AND SCALE PERSIST ACROSS PROGRAMS.** `drawkw_i` sets `A1`, and
every later row in that batch then drew ROTATED — measured directly
(`evidence/drawleak_probe.py@a5bdd1314`: `A1R5`, then a plain `R5` reads **4**, then the
same `R5` behind an `A0S4` reads **15**). The two rows were correct; their
NEIGHBOUR was the defect, and running them alone would have said so — which is
exactly what the isolated probe did.
🌱 **EVERY DRAW ROW NOW OPENS WITH `A0S4`** (and `C15` unless it is the colour
row). 🔴 **AND THAT MEANS `drawkw`/`drawkw_b` WERE ONLY EVER RIGHT BECAUSE
NOTHING BEFORE THEM HAD SET AN ANGLE** — they carried no reset and never needed
one until this slice put a row that sets `A1` in front of them.
📏 **A tenth entry for the row-failure list, and it is a new KIND:** a row can
be poisoned by a neighbour's leftover MACHINE STATE, not just by delivery timing
or a mutated fixture. The two earlier batch hazards were a WRITER upstream of a
reader and a case slower than the batch `step`; this one is neither, and none of
the three is visible from the row itself.
🏗️ **JOOST RULED, 2026-09-15 — FIVE DECISIONS, AND FOUR OF THEM CHANGE THE
NEXT SLICES. Do not re-ask.**
1. 🟢 **`SAVE"x",A`: SPEND THE 3 B NOW.** The ASCII save must END the run the
   way the reference does. Main page 1 goes 8 B → 5 B. ✅ **DONE, and the figure
   held exactly: 8 B → 5 B, low region 0 unchanged.** `SAVE` 2/2, TIER 1.
2. 🚧 **The four code forms — LOCATE's cursor switch, SCREEN's key click,
   `VARPTR(#n)`, `INPUT$`'s console form — CARVE FIRST, THEN IMPLEMENT ALL FOUR.**
   A carve slice is now the PREREQUISITE; they land together once there is room,
   not piecemeal into 5 B.
   🟢 **THE CARVE IS DELIVERED, AND BY RULING 5's OWN LEVER.** Moving the four
   FAT-light disk verbs into `disk.rom` (D-DISKVERB..4, 2026-09-15) took main
   page 1 from **3 B to 153 B** and the low region from **0 B to 36 B** — "disk
   code belongs in the disk ROM", pulled first, exactly as ruling 5 said. The
   first customer was `FIELD`/`LSET`/`RSET`'s diskless gate (D-FLDGATE, 20 B).
   ✅ **`LOCATE`'s CURSOR SWITCH IS THE FOURTH, SHIPPED 2026-09-16 (D-LOCCSR),
   10 B** — filed as a DECLINED deviation (O-3) rather than as missing code, and
   the decline rested on a false premise. `LOCATE` is **4/4, TIER 1**; STATEMENT
   **148 → 149**. 🎯 **Only `VARPTR(#n)` remains of ruling 2's four.**
   ✅ **`SCREEN`'s KEY CLICK IS THE THIRD, SHIPPED 2026-09-16 (D-SCRCLICK),
   9 B** — and it was filed as unmeasurable rather than as code: see the struck
   "no cell any row here can read" above. `SCREEN` is **3/3, TIER 1**, and the
   STATEMENT count moved **147 → 148**. Two of ruling 2's four remain:
   `LOCATE`'s cursor switch and `VARPTR(#n)`.
   ✅ **`INPUT$`'s CONSOLE FORM IS THE SECOND, SHIPPED 2026-09-16 (D-INPDCON),
   21 B.** `A$=INPUT$(1)` answered `Syntax error` where both references read a
   key — **the last MISSING keyword in the whole sweep, so `kwsweep` now reads
   `DIVERGENT=2 SUPPORTED=358` with no MISSING line at all.** It reuses the file
   form's loop rather than copying it: `str_inputd_read` already consumes
   `INDLR_N` bytes into `STRSCR` through the `ARL_GETBYTE` vector, so the console
   form is a FOURTH SOURCE (7 B of `CHGET`) plus the branch that points the
   vector at it. No channel, so no `fch_check` and no `fch_select`.
   🎯 **AND THE CHANNEL FORM HAD NO ROW OF ITS OWN**, which is why `INPUT$` read
   `0/2` while half of it worked: `INPUT$(n,#f)` was exercised only INSIDE the
   `printhash` row, as the INSTRUMENT that reads `PRINT #`'s bytes back, so it
   scored `PRINT_#`. **A form measured only as another verb's instrument is a
   form with no row** — the same class as `COPY` and `LFILES` having no row in
   the suite that appears to gate them. It has one now; `INPUT$` is **2/2**.
   🔴 **IT IS STILL TIER 0, AND THE REASON IS AN INSTRUMENT LIMIT WORTH ITS OWN
   ITEM: `INPUT$` CANNOT BE KNIFE-CUT.** `tools/tier_table.py` reads *"not
   knife-proven CONNECTED"*, and that is structural rather than a blind row:
   `kwknife.py`'s `plant_fn` cuts a `cp <TOKEN>` / conditional-jump chain, and
   **`INPUT$` HAS NO TOKEN** — MSX tokenises `INPUT` and `$` separately, which
   `tools/kwforms.py` says out loud. It is reached by a SUFFIX test
   (`str_eval_maybe_inputd`: `ld a,(hl) / cp '$' / jr z,str_inputd`), a shape the
   knife has no cut for. Same class as `MAX`, which "is not dispatched this way
   at all" — NOT the same as a row that fails to notice a cut.
   ⚠️ **A FOURTH CUT SHAPE IS THE FIX AND IT IS NOT A FREEBIE**: cutting on
   `cp '$'` by operand is ambiguous (a `$` compare is everywhere in a BASIC that
   has string suffixes), so it would have to anchor on the SYMBOL
   `str_eval_maybe_inputd` and patch the `cp` inside it. A wrong cut shape
   produces FALSE `CONNECTED` readings, which is worse than none — so it is filed
   here rather than improvised alongside the feature it would score.
3. 💾 **The disk fixture: ADD A SECOND `.BAS`, LEAVE `PROG.BAS` ALONE.** Nothing
   existing changes its bytes, so `ramfree`, `diskbasic` and every other suite
   that mounts `disk/test720.dsk` keeps reading what it read. The new file PRINTs
   a marker, which is what `RUN"<file>"` and `LOAD` need to be observable at all.
4. 🔧 **The unreachable forms: BUILD A RIG THAT CAN REACH THEM** — not an
   exemption. `KEY`'s display forms, `PAD`'s switch and `STICK`/`STRIG`'s joystick
   halves stay counting against us until a rig drives openMSX's HOST-side joystick
   and reads the key line where it actually sits.
5. 📍 **PLACEMENT (Joost, same message): DISK CODE BELONGS IN THE DISK ROM as
   much as possible, and TAPE CODE IS A GOOD CANDIDATE FOR THE SUB ROM.** That is
   the lever the carve should pull first: `make basic-reloc` on 2026-09-15 reads
   **8 B free in main page 1 and 0 in the low region**, against **~8820 B free in
   `disk.rom` across 32 runs, largest usable hole 3182 B**, and 505 B in sub
   page 0. 🔴 **`ascii_save` IS ITSELF DISK CODE SITTING IN THE MAIN IMAGE** —
   the `SAVE",A"` tail this arc is about — so it is a migration candidate, not
   only a +3 B edit. Instruction-level shaving is the LAST resort, not the first.

<!-- TODO.md@12f23e9d:3973-4013 -->
⚡ **D-KWSAVEEND — THE FIRST OF THE FIVE RULINGS, SHIPPED. `SAVE` 2/2. 146 of
163.**
🟢 **`ascii_save` now ends `call disk_write_end / jp end_line_end`** — the same
tail `ex_list` has, which is the whole point: this path DRIVES the LIST walk, and
`LIST` inside a program ends the run on both machines, so `ex_list` was right and
this tail simply did not inherit it.
⚠️ **`call` + `jp`, not the old `jp`:** `disk_write_end` ends in a `ret` whose own
comment says *"back to the prompt"*, so the tail jump unwound one frame further
than a handler body does. Calling it leaves the stack exactly where `ex_list` has
it when IT reaches `end_line_end`.
💰 **+3 B EXACTLY AS PRICED.** `make basic-reloc` from a clean tree,
2026-09-15: **main page 1 free 8 B → 5 B**, low region **0**, unchanged. All four
probe cases now read the SAME on both machines — the tokenised save still
continues (`< 72 >`), and after an ASCII one neither a readback nor a bare `PRINT`
nor a `FILES` is reached.
🎯 **AND THE ROW'S PLACEMENT IS THE ROW.** `save_b` is the LAST disk row: an
ASCII save ends the run MID-LINE, and a case that ends mid-line leaves the machine
somewhere the NEXT case cannot be typed into — an earlier cut of exactly this row
read cleanly on both sides and blanked `namekw` and `open_c` behind it. At the end
of the group there is no successor to poison.
🔴 **THE KNIFE PIN REFUSED, CORRECTLY, AND WAS RE-STAMPED BY ONE RUN.** A ROM
change moves the fingerprint, and `tier_table` will not render against a pin
measured on a machine that no longer exists. `SAVE`'s own cut was re-measured on
the new ROM (LOAD-BEARING); **the other rows' verdicts still date from the
pre-fix ROM**, and that is defensible here only because a 3-byte tail shifts
addresses without changing whether any row NOTICED its cut. A change that moved
code between regions would need the full `--all` / `--allfn` re-measure.
⚡ **D-KWRUNFILE — RULING 3 SHIPPED. `RUN` CLOSES AT 3/3. 147 of 163.**
🟢 **`PROG3.BAS` is `10 PRINT"[3h]"`, appended LAST to `disk/test720.dsk`.**
`RUN"<file>"` and `LOAD"<f>",R` REPLACE the running program, so the row that
typed them has nothing left to print with — **the only witness is output from the
LOADED program, and `PROG.BAS`/`PROG2.BAS` both only POKE.** That was the whole
blocker: not a missing behaviour, a fixture that says nothing out loud.
🎯 **`add_file` allocates clusters sequentially, so nothing before it moves** —
`TEST.BIN` keeps cluster 2, its mid-file chain hop and its chain EOF, and every
FAT row that pins them still reads what it read. That is what "leave `PROG.BAS`
alone" buys.
🟢 **`RUN` 3/3 → TIER 1** (`[3h]` from the loaded program), and `LOAD` gets a
bar of 2 with the `,R` form covered. ⛔ **`LOAD`'s PLAIN form cannot get a row
with this instrument** — it replaces the program and runs nothing, so its reading
would be an ABSENCE both machines produce. `LOAD` stays 1/2 on purpose.

<!-- TODO.md@12f23e9d:4014-4059 -->
🔴 **AND THE DISK GROUP'S `step` WENT 5.0 → 8.0, BECAUSE `open_c` BLANKED FOR
THE SECOND TIME.** A case SLOWER THAN `step` has its SUCCESSOR typed into a
still-running program, and on the CF-3300 a row with two open/write/close cycles
sits right at the 5 s edge: `open_c` read cleanly alone and came back with a BLANK
REFERENCE SCREEN as the group grew — once when `bsave_b` joined it, and again when
these two rows did. **Shrinking the row fixed it the first time and did not the
second: the fix belongs to the GROUP, not to whichever row happens to be at the
edge.**
🔴 **AND THE FIXTURE GATE'S OWN SELFTEST WENT RED WHILE THE GATE WAS RIGHT.**
`check_fixture_integrity.py`'s S4 asserted a LITERAL **6** — five generated files
plus the one it plants — so the moment the generator grew a sixth, the selftest
failed and the check itself still passed. **A count that must be edited every time
the fixture legitimately changes is a pin masquerading as a check**; S4 now derives
it (one MORE than a fresh generation), which is the property it actually means.
🔴 **AND THE BATTERY CAUGHT TWO MORE FIXTURE-COUPLED PINS — WHICH IS THE
GATES WORKING, NOT THE FIXTURE BEING WRONG.** `namspc-acceptance`'s POSITIVE
CONTROL `f.filesbare` pinned `5 entries + OK` (its own comment says *"change that
image and this goes red on a REFERENCE, which is the correct loud failure"* — and
it did, refusing to score all 138 rows rather than reporting a regression), and
`diskbasic-acceptance` pinned the five-name directory in two probes.
🎯 **THE CF-3300's WRAP WAS RE-MEASURED, NOT PREDICTED.** `disk_probe_files.py`
carries the reference listing at WIDTH 29 as a FROZEN CONSTANT, and its own
comment records that the second such constant *"froze from the polluted fixture"*
once already. Its `run()` does not answer the CF-3300's date prompt, so the
constant cannot be refreshed through the probe itself —
`evidence/cf3300_files_probe.py@a5bdd1314` does it with the reset the kwsweep already
uses for that machine. The real machine now reads
`PROG2   .BAS PROG3   .BAS` on the third line, byte-identical to what this tree
produces.
🔎 **D-REGIONSCOUT — THE CARVE'S FIRST MEASUREMENT, AND IT RUNS INTO A
DOCUMENTED CHARTER PROPERTY.** `evidence/regionscout.py@75c35e018` maps every main-image
symbol back to its source file and splits the bytes by region. It cross-checks
exactly against `basic-reloc` on 2026-09-15 (page 1: 12443 + 3936 = 16379,
leaving the 5 B free it reported that day; low region 6126 B, its string-engine
figure).
| file | kind | page 1 |
|---|---|---|
| `files.asm` | disk | 1600 |
| `cload.asm` | tape | 864 |
| `field.asm` | disk | 600 |
| `save.asm` | disk+tape | 533 |
| `fat.asm` | disk | 124 |
| `format.asm` | disk | 115 |
| `bload.asm` | disk | 100 |
| **disk-only** | | **2539** |
| **tape-only** | | **864** |

<!-- TODO.md@12f23e9d:4060-4119 -->
🎯 **3936 B OF DISK/TAPE CODE SAT IN MAIN PAGE 1 ON 2026-09-15, WHERE 5 B WERE
FREE.** The lever is real and it is enormous.
🔴 **THE PARAGRAPH BELOW IS CORRECTED (2026-09-19): THE SPIKE IS PROVEN, THE
DECISION IT IS USED TO DEFEND IS NOT.** "No standard open-by-name entry exists" is
measured and still true. "Therefore the BASIC-side FAT is the NECESSARY PRICE"
only follows if the universal sector interface is a REQUIREMENT, and Joost retired
that on 2026-09-15 (`spec-diskbasic-hook-rearchitecture.md` §Phase 4): a foreign
cartridge brings its own Disk BASIC, so DSKIO-only interop describes hardware that
does not exist. The analysis is kept; its conclusion is inverted. See
`spec-diskcode-eviction.md` §6.7.
🔴 ~~**AND THE DISK HALF OF THE PLACEMENT RULE CONTRADICTS A MEASURED,
ORACLE-PROVEN DECISION THIS TREE ALREADY MADE.**~~ `basic/fat.asm:11` states it and
`docs/archive/TODO-done.md` records the spike behind it: a disk ROM's **only**
interchangeable interface is SECTORS — there is no standard "open file by name"
entry to delegate to, because a disk ROM's filename logic is locked inside its own
Disk BASIC. So *"the basic-side FAT is the NECESSARY PRICE of the universal sector
interface, not avoidable duplication"*, and the property is PROVEN, not asserted:
every disk verb passes under zerobas-BASIC with **our own `disk.rom` AND with the
foreign National CF-3300 disk ROM in slot 3-1**. Moving `files.asm`/`fat.asm` into
our disk ROM would spend that property. (True delegation — hosting the disk ROM's
own Disk BASIC extension — is already filed as the charter-raising Phase-2 item.)
🔴 **AND THE SUB ROM, WHICH IS WHERE THIS TREE ACTUALLY EVICTS, IS FULL.**
`fatprim_tenant`, `dirverb_tenant`, `save_tenant` and `bload_tenant` all live
there already — and `make basic-reloc` on 2026-09-15 reads **505 B free in sub
page 0 and 50 B in sub page 1**. Even `cload.asm`'s 864 B does not fit, so the
TAPE half of the rule needs its own carve first.
📍 **SO NEITHER HALF IS EXECUTABLE AT TODAY'S FREE SPACE**, and the disk half
costs a proven property on top. Put to Joost rather than resolved here.
🏗️ **JOOST RULED AGAIN, 2026-09-15, AFTER THE PRIOR DECISION WAS PUT IN FRONT
OF HIM: RE-DECIDE AFTER THE SEAM IS MEASURED, AND WRITE THE SPEC, NO CODE.**
🔴 **I ASKED A QUESTION THAT WAS ALREADY DECIDED.**
`docs/archive/disk/spec-diskbasic-relocation.md` is headed *"Status: DIRECTION DECIDED
(user, 2026-07-09)"* and its decision is the ROLE-SPLIT — keep the loader path and
the FAT it needs in `basic.rom` for interop, move the disk-MANAGEMENT verbs to
`disk.rom` via the `$4004` STATEMENT expansion — with the alternative *"move all
disk-BASIC incl. `fat.asm`, drop the interop"* **considered and REJECTED**. My
first question framed the choice without that in view and got the rejected option
back. RE-VERIFY A FILED DECISION BEFORE ASKING ABOUT ITS SUBJECT, not only before
building on it.
📏 **THE SEAM IS MEASURED AND IT REFUTES THE ESTIMATE THE PARENT SPEC RESTS ON.**
Full write-up: [`docs/archive/disk/spec-diskbasic-relocation-seam.md`](../../docs/archive/disk/spec-diskbasic-relocation-seam.md).
* `files.asm → fat.asm` is **3** edges and `field.asm → fat.asm` **3**, not the
  *"~15"* and *"~13"* the parent spec estimates — **6, not 28.** The
  primitive/sector layer was evicted to the sub-ROM tenants after that estimate
  was written, and what was left of `basic/fat.asm` in main page 1 on 2026-09-15
  was **124 B**.
  The *"~28 cross-slot CALLSLTs"* it treats as the central obstacle **does not
  exist**, and options 1 and 2 die with it: both are capped at 124 B.
* **The seam that DOES exist is the INTERPRETER.** `files.asm` has **99**
  outbound edges to the rest of BASIC (53 to `interp.asm`) and **26** inbound;
  `field.asm` 41 and 4. Plus **19 `dw` dispatches** from `stmt_table` that the
  edge scan cannot see and that `$4004` would replace.
* **Option 4 (move `files`+`field`+`format`) was worth 2315 B** of page-1 relief
  on 2026-09-15, for 140 outbound calls turned cross-slot and 30 inbound entry
  points.
* **Option 3 is UNPRICED, and that is the next measurement.** A branch-reachability
  closure reaches 16 labels / 194 B against `files.asm`'s 1600, because control
  reaches most of these bodies by **FALLTHROUGH** — the blind spot `dupspan`
  already has. `seamscout.py@75c35e018` keeps the closure WITH that warning, because the
  negative result is the finding.

<!-- TODO.md@12f23e9d:4120-4149 -->
📌 **AND THE INTEROP IS UNGATED**, which cuts both ways: `expansion-protocol.md`
lists the host-direction test as an acknowledged *"Gap (small)"*, so nothing would
go red if it broke — the property is documented and spike-proven, not asserted by
any suite.
💰 **OPTION 3 IS PRICED: 256 B, MEASURED 2026-09-15.**
[`evidence/verbpartition.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/verbpartition.py) sorts `files.asm`'s
symbols by address, cuts at each VERB ENTRY and attributes each span to the verb
that opens it — **and it sums to 1600 B, the same figure `regionscout.py@75c35e018` and
`basic-reloc` give.**
| group | verbs | bytes |
|---|---|---|
| **FAT-light** | `COPY`, `FILES`/`LFILES`, `KILL`, `NAME` | **256** |
| channel | `OPEN`, `LINE INPUT`/`INPUT#`, `CLOSE`, `MAX FILES`, `MERGE` | 975 |
| infra | `chan_gate`, `disk_error`, the `fch_*` channel manager | 369 |
🎯 **AND THE SHAPE OF `files.asm` IS THE FINDING: the bulk is the CHANNEL
MACHINERY (975 B), not the directory verbs (256 B)** — and the channel machinery
is exactly the entangled part, with `init_filechan`, `fch_select`, `fch_check` and
`fch_ctx_addr` called from `expr.asm`, `str-engine.asm`, `input.asm`, `strvar.asm`
and `print.asm`. The parent spec hoped for ~3 KB from a "minimal move"; the
minimal move is 256 B, and that difference is the whole value of measuring.
📏 **THE LADDER, CHEAPEST COUPLING FIRST: 3 (256 B) → 3b (1231 B) → 4
(2315 B)** — each step buys bytes by taking on more INTERPRETER entanglement, not
more FAT. Main page 1 had **5 B** free on 2026-09-15, so even option 3 is fifty
times today's entire headroom.
⚠️ **What the partition cannot say** is recorded with it: a span belongs to the
verb that opens it only if no other verb jumps in, so the labels called from
OUTSIDE `files`/`field` are listed separately — **15 labels, 164 B** in
`files.asm` and **3 labels, 39 B** in `field.asm`. Those do not travel with a
verb.

<!-- TODO.md@12f23e9d:4150-4176 -->
> obsolete: Joost approved option 3 (D-VERBPART) on 2026-09-15 for 256 B, then RULED "Park it - carve somewhere else" (block 4316-4369); the interop warning it cites was retired 2026-09-19.

🟢 **JOOST APPROVED OPTION 3 ON 2026-09-15, VERBATIM: *"D-VERBPART — option 3
is priced -> approved"*.** `COPY`, `FILES`/`LFILES`, `KILL`, `NAME` move to
`disk.rom`; **256 B** of main page 1, which had **5 B** free on 2026-09-15.
⚠️ **THE APPROVAL IS FOR RUNG 3 AND NOTHING ELSE** — 3b (1231 B), option 4
(2315 B), `field.asm` and the 975 B channel machinery stay parked, and widening
the move is a NEW decision rather than an implementation detail. §5's interop
warning is attached to option 4, so `basic/fat.asm:11` and `expansion-protocol.md`
§251 are **not** to be touched on this rung: the BASIC-side FAT stays.
⚠️ **THAT SCOPING WAS CORRECT FOR RUNG 3 AND ITS REASON HAS SINCE BEEN WITHDRAWN
(2026-09-19).** The interop warning it defers to was retired by Joost on
2026-09-15; `basic/fat.asm` and the relocation specs were corrected on 2026-09-19.
The rung-3 scope is unaffected — nothing widened — but a later rung must NOT cite
this line as evidence that the BASIC-side FAT has a live justification.
🔴 **AND THE FIRST STEP IS NOT A MOVE.** Measured 2026-09-15:
`disk/init.asm:18` is `dw 0` — the `"AB"` header's `$4004` STATEMENT vector is a
STUB — and the CONSUMER slot-walk does not exist at all; an unknown statement falls
to `stmt_error`. That walk is **INTERPRETER code in `basic/interp.asm`**, it is the
step that can go wrong quietly, and §8's "one slice per step" puts it on its own.
📏 **Siting is not the constraint**: `disk.rom` has a **3182 B hole at `$6937`**
bounded by the pin at `$75A5` (`tools/check_disk_walls.py`, 2026-09-15), against
256 B of verb bodies.
🔪 **And the slice after the move is a FULL `kwknife.py --all` AND `--allfn`
re-measure** — §8 is explicit that a relocation moves code between REGIONS, so the
one-run re-stamp that sufficed for D-KWSAVEEND's 3-byte tail does not.
🎯 **This is ruling 2's prerequisite carve**: the four code forms (LOCATE cursor
switch, SCREEN key click, `VARPTR(#n)`, `INPUT$` console) land together after it.

<!-- TODO.md@12f23e9d:4177-4178 (not carried into docs/roadmap.md) -->
⚡ **D-NODISKDEN (2026-09-15) — JOOST'S DENOMINATOR, AND THE ANSWER IS A CLEAN
NEGATIVE THAT IS WORTH AS MUCH AS A DEFECT WOULD HAVE BEEN.**

<!-- TODO.md@12f23e9d:4182-4197 (not carried into docs/roadmap.md) -->
| denominator | count |
|---|---|
| hook cells the CF-3300 claims | **27** |
| equates `basic/sysvars.inc` names | 14 |
| …of those, also claimed by the CF-3300 | 13 |
| **claimed cells with NO name here** | **14** |
| …now identified (`H_LSET` `H_RSET` `H_FIELD`) | 3 |
| **still unidentified** | **11** |
| words `basic_probe_nodisk.py` asked about (before) | 17 |
| Disk-BASIC surface in `basic/kwtable.inc` | ~37 |
🟢 **EIGHT OF THE UNASKED VERBS ARE NOW MEASURED ON THREE SIDES AND ALL EIGHT
AGREE WITH THE DISKLESS ORACLE** — `CLOSE`, `CLOSE#1`, `LOC`, `MAXFILES`, `CVD`,
`INPUT#`, `LINE INPUT#`, `PRINT#`. Rows added for every one of them, because a
verb that AGREES still earns its row: that is the whole `LFILES` lesson, which
ran wrong for as long as it existed while `FILES` beside it was green. The set is
21 rows → **29**.

<!-- TODO.md@12f23e9d:4204-4222 (not carried into docs/roadmap.md) -->
🔴 **SIX VERBS CANNOT BE ASKED IN THIS SHAPE AT ALL, AND THE PROBE SAYS SO RATHER
THAN LEAVING A GAP.** `SAVE`/`BLOAD`/`BSAVE`: with no disk ROM a bare `SAVE"X"` is
a **CASSETTE** save and waits on the tape motor. `LOAD`/`RUN"<file>"`/`MERGE`:
they replace or merge into the running program and destroy the probe asking the
question. Both classes need the tape rig or boot-per-case.
🔴 **AND THE FIRST CUT OF THE SCOUT REPORTED NINE DIVERGENCES THAT WERE ONE
POISONED BATCH.** `SAVE` blocked on the VG-8020, every case after it read
`? color auto goto list run` — no fence — and the flag logic compared a FAILED
CAPTURE against a real one. An empty capture on one side is not a verdict; the
scout now prints **NO READING — apparatus, not a verdict** instead of inventing
one.
🔴 **THREE OF THE NEW ROWS WERE VACUOUS ON THEIR FIRST CUT, IN A WAY THAT LOOKED
LIKE COVERAGE.** `run()` appends `;` to the statement — harmless after a `PRINT`,
a **Syntax error** after a bare verb — so `CLOSE;`, `CLOSE#1;` and `MAXFILES=2;`
read ERR 2 on all three sides and scored as agreement **on an error the probe
itself caused**. The existing rows only escape that because their gate fires
BEFORE the syntax check. Fixed with a `:PRINT"K"` tail so the verb decides the
reading — and `K` rather than `""`, because an empty cell is an unnamed outcome
and reads exactly like a capture failure.

<!-- TODO.md@12f23e9d:4224-4265 -->
🔴 **D-DISKDISP (2026-09-15) — AND THE VERY FIRST STEP OF THE APPROVED PLAN IS
THE WRONG STEP. THE `$4004` SLOT-WALK IS NOT HOW THESE FIVE VERBS ARE REACHED.**
🎯 **TWO OF THIS TREE'S OWN DOCUMENTS DISAGREE ON THE LOAD-BEARING RULE, AND THE
SPEC CARRIED THE WRONG HALF.** `spec-diskbasic-relocation.md`'s Mechanism section
(restated verbatim as the seam spec's §7) says the dispatch is **`$4004` STATEMENT
expansion**. `docs/archive/disk/expansion-protocol.md` §1's own header table says `+0004
STATEMENT` is the **`CALL`-statement expansion handler** — the route for
`CALL <name>` / `_<name>`, not for a tokenised keyword like `FILES`.
🔬 **MEASURED, WITH CONTROLS FIRST**
([`evidence/tokscout2.py`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/tokscout2.py) — every word run as a bare
statement under `ON ERROR`, on three machines):
| word | VG-8020 (diskless) | zerobas NODISK | zerobas DISK |
|---|---|---|---|
| `FROG`, `ZQ` (controls) | **ERR 2** | ERR 2 | ERR 2 |
| `BEEP`, `CLS` (controls) | ran | ran | ran |
| `FILES` `KILL` `NAME` `COPY` | **ERR 5** | ERR 5 | 70 / 24 / 24 / 24 |
| `FIELD` | ERR 5 | ERR 24 | ERR 24 |
| `LFILES` | ERR 5 | **ran** | ERR 70 |
| `MERGE` | ERR 24 | ERR 24 | ERR 24 |
🎯 **ERR 5, NOT ERR 2, IS THE WHOLE READING.** A word BASIC does not know answers
**Syntax error** — that is what the two controls establish, and without them ERR 5
would mean nothing. The disk verbs answer **Illegal function call** on a machine
with NO DISK ROM AT ALL, so on a real MSX the **TOKEN AND ITS DISPATCH LIVE IN THE
MAIN BASIC ROM** and the disk ROM supplies only the implementation behind them.
🔴 **SO THE TOKENS AND THEIR `stmt_table` ENTRIES CANNOT MOVE — ONLY THE
BODIES CAN.** `FILES` must stay a keyword on the diskless target too, or a
`Syntax error` appears where an `Illegal function call` belongs and
`nodisk-acceptance` is right to go red. What moves is the HANDLER, reached by a
cross-slot thunk (`RST 30h` + slot + address + `RET`, the idiom
`expansion-protocol.md` §2 records from the hooks).
📏 **WHICH RE-PRICES THE RUNG: ~5 B of thunk per verb STAYS BEHIND**, so the
relief is nearer **~226 B than 256 B**. Not yet measured exactly — the slot byte
is discovered at boot, not a constant, so the thunk may be longer.
🟢 **THE GOOD NEWS IS THAT THE RISKIEST STEP IS DELETED.** "Write a consumer
slot-walk in `basic/interp.asm`" was the one interpreter change in the plan and
the one that could go wrong quietly; it is not needed for this rung at all.
❌ **I THEN CLAIMED OPTION 3 SPENDS THE FOREIGN-DISK-ROM INTEROP. THAT WAS
WRONG, AND JOOST ASKED THE QUESTION THAT KILLED IT: *"aren't those supposed to
work via hooks?"*** They are, and **this tree already does it**:
`basic/sysvars.inc:3139-3144` defines `H_NAME $FDF9`, `H_KILL $FDFE`,
`H_FILE $FE7B` and `H_COPY $FE08` — the STANDARD MSX hook slots, for exactly the
verbs this rung moves — and `disk/kernel.asm:2258-2263` claims all four.

<!-- TODO.md@12f23e9d:4266-4287 -->
🎯 **A HOOK IS CLAIMED BY WHICHEVER DISK ROM IS PRESENT, so interop is preserved
BY CONSTRUCTION rather than spent**: a foreign disk ROM patches the same five
bytes with its own `F7 <slot> <lo> <hi> C9`, and `FILES` reaches ITS body. That is
the entire point of the hook idiom, and my worry only looked real because I was
still reasoning from the spec's `$4004` route.
🟢 **AND THE ERR 5 THE SCOUT MEASURED IS THIS MECHANISM'S OWN SIGNATURE.**
`chan_gate` (`basic/files.asm:84`) calls THROUGH the hook cell; unclaimed it is a
bare `ret`, and the gate then raises **Illegal function call** — which is exactly
what the diskless VG-8020 answers for all four verbs, and what
`nodisk-acceptance`'s `v.dskf` row already pins for `DSKF`.
💰 **WHICH MAKES THE RUNG SMALLER AND SAFER THAN THE SPEC DESCRIBED.** Today the
hook is only a PRESENCE TEST — `disk/kernel.asm` claims it with `hk_present` and
the body then runs in main page 1. The relocation is: **point the hook at the real
body in `disk.rom` and delete the main-side body.** No `$4004`, no consumer
slot-walk, no new interpreter code, and the call site in `files.asm` already loads
the hook address and goes through `chan_gate`.
⚠️ **What still needs measuring before a byte moves**: what stays behind at each
call site (the `ld hl,H_*` + `call chan_gate` pair is already there, so the
question is what ELSE the bodies share with code that is not moving), and whether
`dirverb_op`'s sub-ROM tenant route changes. The ~226 B figure above is
provisional until that is counted.

<!-- TODO.md@12f23e9d:4288-4315 -->
> obsolete: Spec corrections 2026-09-15; the "do not move anything until each verb is classified" gate was discharged by D-VERBCLASS (block 4316) and then parked.

🟢 **BOTH SPECS' MECHANISM SECTIONS ARE CORRECTED (2026-09-15).** They said
`$4004` STATEMENT expansion and that a consumer slot-walk had to be written in
`basic/interp.asm`; both are struck, with the original text kept beside the
correction for the paper trail. The real route is the **standard MSX hook table**,
which this tree already uses and already claims — so the move needs **no consumer
slot-walk and no new interpreter code at all**, which deletes the riskiest step
the plan had.
🔴 **BUT THE FIRST LOOK AT WHAT *STAYS* IS DISCOURAGING, AND IT HAS TO BE COUNTED
BEFORE ANY BYTE MOVES.** `evidence/verbpartition.py@75c35e018` on the 2026-09-15 build
puts the FAT-light group at **258 B** (`ex_copy` 24, `ex_files` 95, `ex_kill` 44,
`ex_name` 95 — up 2 B from 256 because of D-NODISKGAP's `LFILES` gate). Reading
`ex_kill`, the smallest of them, the 44 B breaks down as: the hook gate (8 B,
which STAYS and becomes the call-through), a cursor step, `call fname_fcb` —
**which evaluates a string EXPRESSION and therefore must run main-side** — then
`diskslot_test`, then `ld a,DISKOP_SEL_KILL` / `call dirverb_op`.
🎯 **AND `dirverb_op` IS THE PART THAT MATTERS: THE REAL WORK IS ALREADY A SUB-ROM
TENANT** (`SUBROM_IDX_DIRVERB`, `sub/dirverb.asm`). So the main-side 258 B is
largely ARGUMENT EVALUATION AND ERROR DISPATCH, not the verb's work — and
argument evaluation cannot leave, because it runs the interpreter's own
expression evaluator on the statement cursor.
⚠️ **So `256 B` is an upper bound on the SPAN, not on what can actually depart**,
and the realisable relief may be materially less. ⛔ **DO NOT MOVE ANYTHING UNTIL
EACH OF THE FOUR VERBS IS CLASSIFIED BYTE BY BYTE** into (i) must stay — touches
the statement cursor, evaluates an expression, or raises a BASIC error; (ii) can
move; (iii) already elsewhere (the sub-ROM tenant). If (ii) is small, that is a
finding about the rung and Joost should hear it before the work, not after — the
same way the seam measurement refuted the parent spec's ~3 KB.

<!-- TODO.md@12f23e9d:4316-4348 (not carried into docs/roadmap.md) -->
🔴 **D-VERBCLASS (2026-09-15) — THE CLASSIFICATION IS DONE AND IT REFUTES THE
RUNG'S PRICE. 258 B OF SPAN IS 36 B OF DEPARTURE.**
[`evidence/verbclass.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/verbclass.py) splits every label inside the
four verb spans by what its own source text DOES (comments stripped, so a label
that merely NAMES a helper is not misfiled), with sizes from
`build/basic-reloc.sym` exactly as `verbpartition.py@75c35e018` takes them — the buckets
reconcile to 258 B:
| bucket | bytes | what it is |
|---|---:|---|
| **STAY** | **155** | reads the PROGRAM TEXT — statement cursor, expression evaluator, a syntax error raised while parsing, and the gate itself |
| **TENANT** | **67** | pure marshalling into `dirverb_op`/`subrom_call`; the work is ALREADY in the sub ROM |
| **MOVE** | **36** | no interpreter contact — the only bytes that can simply leave |
| | **258** | |
🎯 **SO THE RUNG IS WORTH ~36 B, OR AT MOST ~103 B** if the marshalling goes too —
and that second number is not free, because moving the marshalling means
`disk.rom` calling back into the **sub ROM**: a cross-slot hop from one expansion
ROM into another, which needs proving reachable and costs bytes at both ends.
**Against the 256 B the approval was given for.**
📉 **AND IT IS THE THIRD TIME MEASUREMENT HAS CUT THIS ESTIMATE**: the parent spec
hoped ~3 KB, the seam measurement said 256 B, the classification says 36–103 B.
🔴 **MY FIRST CUT OF THE CLASSIFIER SAID 202 B STAY / 17 B MOVE AND IT WAS
WRONG.** It counted `jp exec_stmt` as a reason to stay — but that is the
**UNIVERSAL STATEMENT EPILOGUE**, the way every handler in the tree ends, and a
relocated body ends with a cross-slot return instead. `raise_error`/`load_error`/
`disk_error` are likewise an ERROR INTERFACE a moved body satisfies by returning a
status, which is exactly what `DISKOP_STATUS` already does for the sub-ROM tenant.
Counting them as blockers put `kill_status` (14 B) and `df_nofilespec` (28 B) in
STAY **on the strength of their last instruction**.
⚠️ **The span boundaries were wrong on the first cut too** — bounding `ex_files`
by the next FAT-LIGHT verb let its span run through `ex_open`, `ex_line`,
`ex_close` and `init_filechan`: **1190 B where the verb is 95**, and a 258 B
question answered with 1578 B. A span is only a verb's if the NEXT REGION HEAD
closes it, which is the rule `verbpartition.py@75c35e018` already used.

<!-- TODO.md@12f23e9d:4355-4359 (not carried into docs/roadmap.md) -->
🎯 **WHAT STILL NEEDS THE BYTES**, and it is small enough to be worth finding
elsewhere: the three diskless gates — `FIELD $FE2B`, `LSET $FE21`, `RSET $FE26`,
all measured divergent, all with hook slots identified — cost **8 B per site**,
24 B for three or 16 B if `LSET`/`RSET` share a head the way `FILES`/`LFILES` now
do, against **3 B** free in main page 1 (2026-09-15).

<!-- TODO.md@12f23e9d:4370-4412 -->
⚡ **D-NODISKGAP (2026-09-15) — `LFILES` WAS NEVER GATED, AND THE REASON IS THAT
`do_files` IS A SHARED TAIL WITH TWO HEADS.**
🎯 **D-CHANHOOK (2026-09-03) ROUTED `FILES`/`KILL`/`NAME` THROUGH THEIR HOOKS AND
LEFT THE FOURTH ENTRY POINT OF THE SAME FILE BEHIND.** Nobody decided against
`LFILES`; `ex_files` carried the `chan_gate` call and then `jr do_files`, and
`ex_lfiles` sat AFTER that jump — it set its selector and fell into the shared
tail having touched nothing. A diskless build RAN it.
🔬 **MEASURED ON FOUR SIDES, CONTROLS FIRST**
([`evidence/nodiskgap_probe.py@3934b4f4d`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/nodiskgap_probe.py)) — and four is
the point: without the CF-3300 there is no way to tell *"wrong on the diskless
target"* from *"wrong everywhere"*.
| case | VG-8020 | CF-3300 | zb NODISK | zb DISK |
|---|---|---|---|---|
| `FROG`, `ZQ` (controls) | ERR 2 | ERR 2 | ERR 2 | ERR 2 |
| `CLS` (control) | ran | ran | ran | ran |
| `FILES` (family control) | ERR 5 | ERR 70 | ERR 5 | ERR 70 |
| `LFILES` **before** | ERR 5 | ERR 70 | **ran** | ERR 70 |
| `LFILES` **after** | ERR 5 | ERR 70 | **ERR 5** | ERR 70 |
🎯 **`FILES` BESIDE IT IS WHAT MADE THE HOLE INVISIBLE** — the family control
refuses correctly on every side, so nothing in the pinned set was red and nothing
looked wrong. The verb simply had no row: `basic_probe_nodisk.py` asked about
`FILES`, `KILL`, `NAME`, `COPY`, `OPEN`, `DSKO$`, `DSKI$` and `DSKF`, and never
about `LFILES`.
🟢 **FIXED, +2 B of main page 1 (5 B → 3 B free, 2026-09-15).** The selector now
goes in FIRST and the gate is SHARED, so a third head cannot repeat this: there is
nowhere to enter that skips it. A second inline gate would have cost 10 B.
🟢 **AND THE ROW EXISTS NOW** (`h.lfiles`), so the gate enforces it rather than
the next reader having to notice.
🔴 **`FIELD` DIVERGES THE SAME WAY AND IS *NOT* FIXED — IT IS PINNED, BECAUSE THE
FIX NEEDS A DECISION.** `ex_field` (`basic/field.asm:257`) has no disk-presence
gate at all; it goes straight to `fch_check`/`fch_mode_class`, so a diskless build
answers the CHANNEL's error where the oracle answers 5 because the verb is not
there. Both forms diverge, which is what says this is the GATE and not the parse:
| case | VG-8020 | CF-3300 | zb NODISK | zb DISK |
|---|---|---|---|---|
| `FIELD` (bare) | ERR 5 | ERR 24 | ERR 24 | ERR 24 |
| `FIELD#1,2 AS A$` | ERR 5 | ERR 59 | ERR 59 | ERR 59 |
⚠️ **The zb-DISK column matches the CF-3300 on both forms**, so this is a
diskless-only defect, not a broken verb.
📌 `h.field` is now in `basic_probe_nodisk.py`'s `PINNED` set — refilling it for
the first time since D-MKHOOK emptied it, and that is the set DOING ITS JOB: the
row is NEW, not newly broken.

<!-- TODO.md@12f23e9d:4413-4453 -->
⚡ **D-KWPLAY (2026-09-15) — `PLAY` GOES 0 → 9 OF 10 FORMS, AND DESIGNING THE
ROWS FOUND THREE DEFECTS. TWO ARE FIXED; THE THIRD IS THE ONLY THING LEFT
BETWEEN `PLAY` AND TIER 1.**
🎯 **THE BLOCKER WAS THE INSTRUMENT, NOT THE MACHINE.** `make play-acceptance`
observes music with `PLAY(n)`, which answers only WHICH VOICE is sounding — so it
covers `multi-voice` and nothing else. Pitch, volume, envelope and duration are
all invisible to it, and that is why a keyword with a whole MML language behind it
had **no kwsweep row at all**. **The PSG reads BACK**: `OUT&HA0,<reg>` selects and
`INP(&HA2)` returns, LIVE, while the interrupt drain is sounding the note — the
same trick `sound_b` already uses one row above. Control first
([`evidence/playpsg_probe.py@3934b4f4d`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/playpsg_probe.py)): `SOUND 0,200` then
read R0 → **200 on both machines**, so everything below is a verdict.
🔴 **DEFECT 1 — `N n` WAS A SEMITONE FLAT, FOR EVERY n FROM 1 TO 96.** The
reference indexes its period table AT n; `pt_cmd_n` did `dec a` first.
[`evidence/playnote_probe.py@3934b4f4d`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/playnote_probe.py) walked n = 0, 1, 2,
38…42, 96, 97 on both references: **zerobas(N n) == reference(N n−1)** on every
one, including both ends (ref `N1` = 3228 = `pt_period[1]`, ref `N96` = **13** =
an entry the table did not have). Fixed by deleting the `dec a` and appending the
97th entry — **−1 B, +2 B, net +1 B** of sub page 1 (2026-09-15).
⚠️ **THE HOST TEST AGREED WITH THE DEFECT AND COULD NOT HAVE CAUGHT IT.**
`tests/test_play_parse.py` asserted `note(39)` for `N40` because the asm table and
the host decoder are generated from the SAME `tests/mml_ref.py` — a closed loop.
**Only the differential could see it**, which is the whole argument for the
kwsweep row existing.
🔴 **DEFECT 2 — `>` AND `<` WERE IMPLEMENTED HERE AND ARE NOT MSX1 MML.** Both
references answer **Illegal function call** to all three spellings tried (`>C`,
` > C`, `O5<C`), on the VG-8020 **and** the CF-3300, while this tree happily
sounded the shifted note — an OVER-acceptance, the same class as `&` and found the
same way. Removed: **−37 B of sub page 1** (2026-09-15), which is where the `N`
fix's byte came from. `docs/archive/spec-basic-audio-play.md` §2.2 had them from the same "published MSX
Wiki" list that once carried `&`, and `tools/kwforms.py`'s PLAY bar went from
**ELEVEN forms to TEN** with them.
🔴 **DEFECT 3 — `X<var>;` IS MSX1 MML AND IS NOT IMPLEMENTED HERE. THIS IS THE
OPEN TIER 1 ITEM.** Both references run `A$="O7L1C":PLAY"XA$;"` and sound O7 C
(tone period 53) in all three spellings tried; this tree raises ERR 5. So
`substring-exec` has no row and **`PLAY` stands at 9/10**. ⚠️ It is not a small
fix: the MML parser is a **sub-ROM page-1 tenant**, and resolving a BASIC string
variable by name means reaching the interpreter's variable lookup from inside it.
The closure check says a page-1 tenant may call main low-region/BIOS (`< $4000`),
so the route exists — **whether the lookup SITS there is the unanswered
question**, and it is a spec-sized one, not a row.

<!-- TODO.md@12f23e9d:4454-4486 (D-KWPLAY rows; the S-FCH-2 item tail from 4487 went to todo/open/X-SLIM-THE-FILE-CHANNEL-CONTEXT-TOWARD.md) -->
🟢 **THE NINE ROWS, ALL SUPPORTED, ALL MATCHING** (`playkw`…`playkw_i`): `notes`
172 (C4's tone period low byte), `note-number` 83, `rest` `8 0`, `octave` 53,
`volume` 3, `envelope` `10 208 7`, `multi-voice` `0 0 -1`, `default-length`
`0 -1`, `tempo` `0 -1`. **`PLAY`'s cut is LOAD-BEARING** (knifed → MISSING).
🎯 **THE `rest` ROW CARRIES ITS OWN CONTROL.** Voice 1 sounds a note and voice 2
rests, so the two channel amplitudes read `8 0`; give voice 2 a NOTE instead and
it reads `8 8`. Without that second reading the 0 is an absence, not a rest.
⚠️ **`AND 15` IS NOT COSMETIC, AND IT WAS MEASURED BEFORE IT WAS BELIEVED.** The
VG-8020 reads R8 back as `$80|value` and R13 as `$D0|value`. Reading the same
register **three times in one run gave three equal answers** (131 131 131), so it
is a stable read-back width difference between the two emulated PSGs, **not a race
against the drain** — which is what it would have to be for no volume or envelope
row to be trustworthy anywhere.
⚠️ **THE DURATION ROWS WAIT IN FRAMES, AND THE FIRST CUT OF THEM DID NOT.** A
`FOR` loop is INTERPRETER SPEED and the reference is ~3× faster: a 200-iteration
wait sat on the wrong side of `L64` there and the right side here, so the row read
`-1 -1` against `0 -1` and that divergence was the apparatus. `T=TIME` … `IF
TIME-T<40 THEN <own line>` is the same two-thirds of a second on every MSX, and
the two sides are then EXACT frame counts from the same formula: `L64`=1 vs
`L2`=50, `T255`=11 vs `T32`=93, both straddling 40.
🎯 **AND THE TWO DURATION ROWS GO LAST — THE `save_b` RULE AGAIN.** They END WITH
MUSIC STILL PLAYING (50 and 93 frames queued against a 40-frame wait), so anything
after them that read the PSG would read their leftovers.
⚠️ **EVERY ROW SETS ITS OWN `O`/`L`/`T`/`V` INSIDE ITS OWN MML STRING**, because
the VCB state PERSISTS ACROSS `PLAY` STATEMENTS — `DRAW`'s ANGLE/SCALE hazard
wearing a different hat.
🔴 **AND THE CF-3300 NEEDED ITS OWN BOOT BEFORE IT WOULD SAY ANYTHING.** Two
scout runs got `machine stored <none>` from it and reported APPARATUS FAILURE
rather than a reading — correctly. `basic_probe_kwsweep.py` already carries the
answer (`MACH_BOOT` 14.0 s and a `SCREEN 0` reset) and the two tables not knowing
about each other is the same gap D-KWORACLE filed in 2026-09-03.
📏 **Sub page 1 free: 50 B → 87 B (2026-09-15)** — the removal paid for the fix
and left 37 B behind.

<!-- TODO.md@12f23e9d:4622-4624 (reworded in docs/roadmap.md; original kept here) -->
Two distinct axes past MSX1, captured so the boundaries aren't lost. **Neither is
scheduled**; both require a charter raise. They differ in *provenance*, which is the
whole point of listing them apart.

<!-- TODO.md@12f23e9d:4640-4657 (reworded in docs/roadmap.md; original kept here) -->
- **Yamaha V9990 (E-VDP III)** — GFX9000 / Power Graph / Video9000 video cartridge.
  **Clean**: an official Yamaha datasheet exists (A; see `docs/allowed-sources.md`,
  gen `ext`). Not V99x8-register-compatible — its own P1/P2/Bx modes + I/O ports.
- **Konami SCC / SCC+** (K051649 / K052539) — wave-table sound in Konami carts
  (Snatcher, Metal Gear 2, Nemesis…). **Caveat**: *no published manufacturer
  datasheet* — the register interface is known only through community
  reverse-engineering. So support would need our **own black-box characterisation**
  of the chip (the oracle discipline applied to silicon), with community register
  maps as **C-tier corroboration only**, never an authoritative spec.
  **Two deliverables, and the document is the more lasting one:** because no
  datasheet exists, a careful black-box characterisation *produces* primary
  documentation rather than reproducing protected work — for once zerobas is
  *upstream*, a source not a sink. The result (register + waveform reference, with
  method and reproducible raw captures — the probe corpus *is* the document) would
  be an **A-grade, clean-provenance** artifact by our own scale, promoting the SCC
  from "C-tier community-RE only" to "A, our own characterisation," and a standalone
  gift to MSX preservation (emulator authors, homebrew musicians, the next
  reimplementation) **independent of whether the BASIC extension ever ships**.

<!-- TODO.md@12f23e9d:4664-4666 -->
> obsolete: Pointer: storage-transports done-record moved to docs/archive/TODO-done.md on 2026-08-26.

➡️ **Moved to [`docs/archive/TODO-done.md`](../../docs/archive/TODO-done.md) on 2026-08-26** — a prose done-record of disk and tape; no items at all.
The record is unchanged there; this heading is kept only so the citations and
the phase narrative above still have somewhere to land.
