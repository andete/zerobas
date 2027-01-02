- [x] **Capture on a done sentinel: the program announces completion instead of fixed-time budgets** The original framing is kept for its
      reasoning; the speed case it was filed on is DEAD (the window it removes is
      idle emulation, ~0.3 s/case, under the noise floor) and the win was the
      budgets' SCOPE instead. Filed 2026-08-24 (user), out of the
      budget instrumentation. **The budgets are not timeouts, they are GUESSES AT
      THE COMPLETION TIME**: `_tcl` schedules the capture at `after time
      RUN+step`, so it fires whether or not the work finished. That is why the
      budget cannot be cut (fires MID-FILL, and a partial result reads as
      SEMANTICS) and why leaving it generous is ruinous — **one graphics PAINT
      case buys 676 emulated seconds** (6 slots × `PAINT_STEP` 90) for work whose
      worst measured need is 53.6 s.
      🔴 **THE ROOT CAUSE IS AN OVER-GENERALISED CONSTRAINT.** The clean-room rule
      forbids disassembling the reference ROMs → no breakpoint on *ROM internals*
      → which became "completion cannot be detected", hence fixed-time schedules
      everywhere. **But the PROGRAM can announce its own completion**, which
      watches emulated *RAM* and needs no ROM knowledge on any machine:
      `30 POKE &HE000,255` + `debug set_watchpoint write_mem 0xE000 {} {
      <capture>; exit }`. The repo ALREADY does the sentinel pattern on the disk
      side (`omsx_run.py --bp`, `spec-rdblk-anchor-flake.md` §2 *"the readout is
      already sentinel-gated inside the emulator"*) and the standing lesson says
      *gate every reading on a `done` sentinel* — the BASIC side just never got it.
      ✅ **WHY THIS BEATS TIGHT BOUNDS**: the capture fires the instant the work
      ends (no wasted emulated time at ANY generosity), the bound becomes a PURE
      FAILURE DETECTOR that only fires when the test or harness actually failed,
      **no per-case measurement is needed at all**, no budget can be cut below its
      need, and it self-adapts to the slowest machine (zerobas writes both VRAM
      tables, so it currently sets a floor everyone pays for).
      ⚠️ **IT CHANGES WHAT IS MEASURED, SO IT NEEDS THE SAVESTATE TREATMENT.**
      Today both machines are sampled at the SAME emulated instant; with sentinels
      each is captured at ITS OWN completion. Arguably more correct (final states,
      not an arbitrary shared moment) — but *arguably* is not a licence. Gate it
      exactly as `savestate-check` gates restore-vs-cold: sentinel-captured
      results **byte-identical** to fixed-time ones across the corpus, subject AND
      both oracles, with a teeth control, BEFORE it replaces anything.
      🔬 **FIRST STEP IS THE DIFFERENTIAL, NOT A FEASIBILITY RUN.** openMSX is
      mature and `throttle off` is implemented properly (user, 2026-08-24) —
      *"does the watchpoint fire?"* is not a real doubt and must not be dressed up
      as one. The earlier `savestate` feasibility runs earned their keep on **API
      SHAPE** (`savestate -f` is not the API; `loadstate` re-appends `.oms`; a
      relative name resolves against `~/.openMSX/savestates/`) — shape is
      discovered while building, not in its own ceremony. **The risk here is not
      the emulator, it is the SEMANTICS CHANGE above**, so build the
      byte-identical differential directly and let it find the API on the way.
      ⚠️ Cases that ERROR never reach their `POKE`, so the generous bound remains
      the backstop for that path — which is exactly "no bound needed unless there
      is a test or harness failure".
      📏 **STATE AS OF 2026-08-26, MEASURED NOT INHERITED.** The mechanism is
      **BUILT** (`sentinel` + `sentinel_capture` in `omsx_repl._tcl`: the
      watchpoint captures, and the fixed-time schedule is demoted to the pure
      failure detector this item asked for). **ADOPTION IS ZERO** — no probe
      under `probes/basic/` uses it; only `probes/lib/`, `probe_signal.py` and
      scratchpad experiments — so nothing has been replaced and nothing is at
      risk today. 🔴 **AND THE MODEL GATE THIS ITEM NAMES DOES NOT EXIST:**
      `savestate-check` was **WITHDRAWN 2026-08-24** and the code reverted
      ([`docs/archive/spec-probe-savestate.md`](../../docs/archive/spec-probe-savestate.md)). The
      PATTERN it stands for survives; the target to copy does not.
      ✅ **THE GRAPHICS HALF WAS ALREADY DIFFERENTIALLED** —
      [`evidence/sentinel_screen_diff.py@3934b4f4d`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/sentinel_screen_diff.py),
      re-run today: 3 cases × 2 sides, raw **differs** (the prompt, so the
      sentinel demonstrably fired), answers **identical**, teeth fire. But every
      answer there is a VRAM point sample, and it never drove the second oracle.
      ✅ **THE TEXT HALF IS NOW MEASURED TOO —
      [`evidence/sentinel_text_diff.py@3934b4f4d`](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/sentinel_text_diff.py),
      12/12 SPANS IDENTICAL ON ALL THREE MACHINES** (value / string / FOR-loop /
      error × vg8020, cf3300, zb), with `' 42 '` vs `'ZB'` as teeth.
      🎯 **AND `screen_tail` BREAKS EXACTLY WHERE THE CODE SAID IT WOULD — BUT
      ASYMMETRICALLY, WHICH THE CODE DID NOT SAY.** `result_span_after_echo`
      (strips the prompt) is identical on 12/12. `screen_tail` (TERMINATES at the
      prompt) **DIFFERS on 6 of 12: both references, all three signalling cases,
      and NOT on zerobas.** So converting a tail-style readout would not merely
      lose 2 characters — it would manufacture a **machine-asymmetric** reading,
      i.e. an apparatus-made divergence between subject and oracle
      [[apparatus-is-part-of-the-measurement]].
      ✅ **THE FALLBACK PATH IS EVIDENCED, NOT ASSUMED.** The `1/0` case dies
      before its `POKE`, so the sentinel *cannot* fire — and all three machines
      still read `Division by zero in 10`, identically, from the fixed-time
      schedule.
      🔴 **THE FIRST RUN OF THAT DIFFERENTIAL WAS VACUOUS ON 8 OF 12 ROWS AND
      EXITED 0.** The CF-3300 got the same `("NEW","CLS")` reset as the others
      and returned `None` for every span; the error case returned `None` on both
      sides because a dead program prints no `[...]`. Four "same"s agreeing on
      nothing, plus a `3/3 FALLBACK` claim resting on `None == None`
      [[a-case-that-agrees-can-agree-for-the-wrong-reason]]. Fixed: Disk BASIC
      gets `("", "SCREEN 0", "NEW")` like every other probe that drives it, the
      aborted case is scored on its MESSAGE, and a row with no reading on the
      fixed side is now an INSTRUMENT FAULT (rc 2) rather than a pass.
      ➡️ **WHAT REMAINS IS THE GATE AND THE CORPUS**, not the question: a
      standing check that sentinel-vs-fixed stays byte-identical, over the real
      acceptance corpus rather than 7 hand-written cases. **Adoption is licensed
      for span-style readouts and REFUSED for tail-style ones**, on the rows
      above.
      🎚️ APPARATUS — capture sentinel
      🤖 AUTONOMOUS — the reference or a gate settles it; finishable unattended (both halves differentialled 2026-08-26; the standing gate remains).
      📜 FROM TODO.md (2026-12-05): the `- [~]` SENTINEL item body (TODO.md@12f23e9d:2033-2161), which had no item file; moved verbatim and quoted, so its tier/marker lines do not count as this item's own:
      > - [~] 🕐 **SENTINEL — SHIPPED AS A *STOPWATCH* (`f6bb5a0`); SHIPPED BUT *NOT
      >       ADOPTED* AS A CAPTURE TRIGGER (`c04606b`).** Both modes exist and are gated;
      >       what changed is which one is justified.
      >       🟢 **ADOPTED — the emulated-time stopwatch.** `sentinel=(addr,val)` +
      >       `settle_out` logs `(emulated instant, value)` for every write the case's own
      >       BASIC makes, so marks either side of an operation give its EXACT duration,
      >       on the black-box references too. **Emulated time is DETERMINISTIC** —
      >       measured bit-identical across repeats (14.736728 s twice, 46.252527 s twice)
      >       — so this is the only basis on which a performance differential can be gated
      >       **without flaking**, which wall-clock timing (±0.2 s noise here) can never
      >       offer. It produced the exact PAINT figures in the item above.
      >       ✅ **SHIPPED 2026-08-25 (D-SNCAP) — THE REFUSAL IS LIFTED AND THE PAINT
      >       PHASES CAPTURE ON SIGNAL.** `graphics-acceptance` 216.7 → 186 s solo
      >       (−14 %), battery **502 → 445 s**, 37/37 green, ROM hashes unchanged.
      >       🟢 **THE DIFFERENTIAL THAT CARRIES IT** (`evidence/sentinel_screen_diff.py@3934b4f4d`,
      >       6 rows × 2 machines): **RAW differs on every row** — the `Ok`/`ZB` prompt,
      >       exactly as the old measurement said, *and that is also the proof the
      >       sentinel FIRED* — while the **ANSWER after `_points` is identical on every
      >       row**, with a teeth control (flood `[15,15]` vs box `[7,1]`) so a 0-DIFF
      >       tally cannot be vacuous. The 2 characters are precisely what `_answer()`
      >       documents itself as stripping.
      >       🔬 **AND THE ADOPTION IS FALSIFIABLE, WHICH MATTERS MORE THAN THE 14 %.** A
      >       case whose sentinel never fires falls back to the budget and passes
      >       IDENTICALLY, so a green phase proves nothing on its own
      >       ([[savestate-slice]]). Each converted phase now prints its tally: **28 / 34
      >       / 52 captured on signal, 0 fallbacks**, in the battery as well as solo.
      >       🎯 **THE BUDGETS ARE NOW FAILURE DETECTORS**: `PAINT_STEP` = 90 s fires only
      >       if a case never signals at all. Deterministically the captures land at
      >       **23.2–50.6 emulated s** against that 90 s.
      >       ⚠️ **PHASE J (PAINT errors) IS DELIBERATELY NOT CONVERTED** — a case that
      >       raises never reaches its `POKE`. Measured, not assumed: an `ONERRORGOTO` row
      >       falls back (`fallback 113.0 s`) and saves nothing. That is the intended
      >       backstop.
      >       ✅ **EXTENDED TO EVERY BOOT-PER-CASE PHASE (2026-08-25): 321 captures on
      >       signal, 0 fallbacks**, `graphics-acceptance` PASS, battery 37/37 at 452 s,
      >       ROM hashes unchanged. Phases A, C, E, G, I, K, N, P, Q1, Q3, R joined
      >       H/H-V/H-MC. `paint_mark()` handles all four program shapes this module
      >       produces — a `:END` readout, a `GOTO`-self hold (renumbered so the hold
      >       stays self-referential and the poke runs ONCE), a program that runs off its
      >       end, and a two-exit `ON ERROR` case which is marked on **BOTH** paths.
      >       🔬 **THE CHECK THE TALLY CANNOT MAKE**: a fallback proves a mark was never
      >       REACHED, but nothing in the tally would catch a mark placed too EARLY —
      >       that would capture a half-finished machine on both sides and could agree
      >       wrongly. So each conversion round was verified by diffing all **395 row
      >       values** against the previous run: byte-identical every time.
      >       ⛔ **THE 8 BATCHED PHASES ARE DELIBERATELY NOT CONVERTED** (B, D, F, J, L,
      >       M, O, Q2). With one boot per matrix the later cases are scheduled at FIXED
      >       emulated instants and the generated Tcl only exits early on the LAST case,
      >       so capturing early reclaims nothing there. PHASE J additionally cannot
      >       work: its programs raise, so they never reach a `POKE`.
      >       📏 **AND CONVERTING THE SMALL BUDGETS BOUGHT NO WALL, MEASURED**: the
      >       90 s/30 s/25 s phases went 186 → 184 s. The remaining phases run at the
      >       2.5 s default and were converted for the FAILURE-DETECTOR property and
      >       uniformity, not for speed — stated so nobody reads a performance claim into
      >       them later.
      >       ✅ **EXTENDED TO SIX MORE GATES (2026-08-25, D-SNCAP2): 1344 captures on
      >       signal, 1 fallback**, `penderr` / `screenerr` / `stmtpend` / `tmfp` /
      >       `lineerr` / `deffn-strict`, all 6/6 green, ROM hashes unchanged. The
      >       plumbing moved to **`probes/lib/probe_signal.py`** (address, kwargs,
      >       tally) so it is no longer copy-pasted; `basic_probe_graphics.py` delegates
      >       to it and its `paint_mark()` — the part that is NOT shareable, because
      >       where the mark goes is the only part that can be silently wrong — stays
      >       local. See `docs/archive/spec-probe-mark.md`.
      >       🔬 **VERIFIED THE ONLY WAY THAT HAS TEETH: 557 report rows across 13
      >       reports, byte-identical before vs after** (`evidence/sncap/rowdiff.py@3934b4f4d`,
      >       itself teeth-checked against a mutated log).
      >       🎯 **THE DETECTOR EARNED ITS KEEP ON ITS FIRST RUN.** `deffn`'s
      >       `o.clearwipe3` never signalled — its `CLEAR` wipes the `ON ERROR` handler
      >       along with the DEF FN table, so the row aborts UNTRAPPED and reaches
      >       neither `END`. Its reading is unchanged and correct; the tally is the only
      >       thing in the tree that could have said so. 🔴 **AND THE FIRST TALLY COULD
      >       NOT NAME IT** — it printed `1 fell back` out of 72 and the gate had to be
      >       re-run to find out which row. `Tally.add(label=...)` now names them: an
      >       unnamed outcome reads as no outcome.
      >       📏 **THE DETERMINISTIC COST/BENEFIT, COMPUTED NOT TIMED**
      >       (`evidence/sncap/emutotal.py@a5bdd1314` reads `_tcl`'s own generated timeline, no
      >       emulator): **71 104 → 63 927 emulated s, −10.1 %** over the six gates ≈
      >       **21 s of wall** at §5's measured 0.003 s/emulated s. 🔴 **NO WALL CLAIM IS
      >       MADE AND NONE CAN BE**: the emulator-free warm-up control moved **7 s →
      >       14 s** between the before and after batteries, and two converted runs of
      >       the same battery differed by **59 s** — both an order of magnitude above
      >       the effect. Measured signal instants land within **0.1–0.7 emulated s** of
      >       the computed `t_run` floor, so the old budgets were pure idle.
      >       ⚠️ **`screenerr` IS THE OUTLIER AT −5.1 %, AND THE REASON IS THE MARK
      >       ITSELF.** `POKE&HE000,255` pushes its line 50 from 36 to 51 characters,
      >       past the 38-char KEYBUF chunk boundary, buying an extra typing slot that
      >       gives back half the reclaim. A mark is BASIC TEXT and text is not free.
      >       ⛔ **STILL UNCONVERTED, AND EACH FOR A STATED REASON.** `array`, `math`,
      >       `float` and every other `batch=True` matrix (rule 1 — capturing early
      >       reclaims nothing in a shared boot). `interval-trap-acceptance` does not go
      >       through `run_cases` at all and its subject IS emulated timing. The
      >       untrapped/cold rows of the six converted suites (rules 2 and the
      >       `screen_tail` prompt burden). `deffn`'s five `ADDR` rows (rule 3).
      >
      >       🟢 **DECIDED 2026-08-25 (user): ADOPT IT FOR SCREEN CAPTURES TOO —
      >       *"even if we verify via a screenshot, a sentinel still makes sense"*.** The
      >       refusal below was measured but it was WEIGHED WRONG, and the item may not
      >       keep quoting the measurement as if it settled the question.
      >       ✅ **DONE 2026-08-25 — the refusal was lifted, both graphics and six more
      >       gates adopted it, and `probes/lib/probe_signal.py` carries the burden that
      >       replaced it. The block below is the record of what the refusal SAID; read
      >       it as history, not as current behaviour.**
      >       ⏸️ **~~IMPLEMENTED, GATED, NOT YET ADOPTED~~ — `sentinel_capture=True`.** It
      >       makes the budget a pure failure detector and measures 1.1 s → 0.2 s with the
      >       capture byte-identical. It is currently refused for `capture="screen"`, and
      >       that refusal is MEASURED, not caution: the sentinel fires before the
      >       interpreter prints its `Ok`/`ZB` prompt, and text captures differed by
      >       exactly those 2 characters on all three machines. **Every PAINT-phase case
      >       in `graphics-acceptance` is a screen capture whose program `END`s** — i.e.
      >       exactly that shape.
      >       🔴 **AND THOSE 2 CHARACTERS ARE THE ONE THING EVERY TEXT READOUT ALREADY
      >       THROWS AWAY.** `basic_probe_graphics.py`'s `_answer()` says so in its own
      >       docstring — *"the trailing BASIC prompt / 'Ok' / 'No RESUME' text (which
      >       differs per machine) is ignored"* — and `_points` is built on it. A capture
      >       taken BEFORE the prompt is not a degraded reading of the same screen, it is
      >       the screen WITHOUT the machine-specific noise the readouts exist to strip,
      >       and `screen_tail` terminating AT the prompt is a property of the
      >       TERMINATOR, not evidence that the reading is wrong. The real argument for
      >       the sentinel was never the 0.3 s: it is that **a fixed-time budget captures
      >       a half-finished machine and a partial result reads as SEMANTICS**, and that
      >       hazard is identical whether the capture is text or VRAM.
      >       ~~To pick up: lift the `capture="screen"` refusal in `omsx_repl`, prove each
      >       phase's readout is prompt-independent (assert the sentinel-captured and
      >       fixed-time answers are equal AFTER `_answer`, not before), then adopt
      >       per-phase behind that differential with a teeth control.~~ ✅ **ALL THREE
      >       DONE** — refusal lifted, `sentinel_screen_diff.py` for graphics and
      >       `evidence/sncap/rowdiff.py@3934b4f4d` (557 rows) for the six error-shaped gates.
      >       ⛔ BLOCKED — neither of us can start it now (needs an idle host).
      ✅ **CLOSED 2026-12-29**: tests on zerobas stop when the prompt is back, and probes/lib/basrun.py waits for the end of a program.
