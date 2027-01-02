# Statement-review tier: draft worklist (analysed 2026-08-31 while the D-CLAMPPITCH battery ran)

Denominator: 133 ex_/ev_f_ handlers; 48 have a same-named spec, 85 do not.
The 85 are NOT 85 holes -- most are covered under ARC names. Grouping, with
the crude signal refined by which arc/gate actually exercises the file:

> ✅ **AND THAT CLAIM IS NOW MEASURED, NOT ASSERTED (2026-09-08, D-TIERSCOPE,
> [`evidence/tierscope_sweep.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/tierscope_sweep.py) — has a
> `--selftest`).** 24 entries against 133 handlers *looks* like a hole, and after a
> night in which two entries that CLAIMED coverage hid six and two divergences
> (D-RAWVAL, D-SAVETRAP), it was worth a measurement.
> **135 handlers in `basic/` today** (133 when this file was written): **21**
> attributed by their own label, **58** by their BASIC verb as a whole word,
> **31** by their source file — **110 of 135 in scope**, and 25 unattributed.
> ⚠️ Attributing three ways matters: a LABEL-only match reports 114 unattributed
> and would be a scary, wrong number, because this file groups in prose
> (`field.asm / files.asm (close/files/kill/merge/name)`) so `ex_close` is scoped
> without its label ever appearing.
> 🟢 **AND OF THE 25, ONLY THREE ARE EXERCISED BY NOTHING NAMED IN `probes/` OR
> `docs/` — AND ALL THREE ARE INTERNAL LEAVES, NOT VERBS:** `ev_f_digit` (decodes
> a crunched single-digit constant `$11..$1A`, so every numeric literal 0..9 in
> every probe goes through it), `ev_f_uword` (the unsigned→FAC widening leaf,
> shared with `TIME`), and `ev_f_errfn` — **the `ERR` function, which every probe
> in this tree uses**; the sweep cannot attribute it only because "ERR" is too
> generic a string to search for. So the grouping claim holds and the residual is
> an artefact of name-based attribution, not a coverage hole.
> 🔴 **THIS MEASURES SCOPING, NOT QUALITY.** A handler attributed here is IN
> SCOPE, not correct. `ex_out`/`ex_poke`/`ex_vpoke` were named, reviewed AND
> recorded as a no-finding, and had six divergences in an argument position the
> cited table could not express
> [[a-coverage-row-whose-geometry-cannot-reach-the-case]].

## Likely THIN (no arc obviously owns the mechanism) — review these first
- 🔴 ex_out, ex_poke, ex_vpoke — **THE NO-FINDING WAS WRONG. REVIEWED AGAIN
  2026-09-08 (D-RAWVAL, [`spec-basic-rawval.md`](spec-basic-rawval.md)): SIX
  DIVERGENCES, on the exact suspicion recorded below as refuted.** `POKE x,256`
  wrote **0** and `POKE x,-1` wrote **255**, with no error, where both references
  raise ERR 5 and write nothing; same for `VPOKE`, and `OUT 0,256` / `OUT 0,-1`
  are ERR 5 on both references too.
  🎯 **THE REFUTING TABLE HAD ONE COLUMN FOR A TWO-ARGUMENT VERB.** D-F2-2 §1.1's
  Group-A row is `OUT p,v` **(both args)** with a single `arg=` column, probed at
  40000 / 99999 / −1 — and the answers recorded are the PORT's. Measured in both
  positions, two of those three values separate them: `OUT 40000,0` is cont while
  `OUT 0,40000` is **ERR 6**, and `OUT -1,0` is cont while `OUT 0,-1` is **ERR 5**.
  The port is Group-A; the value is Group-B. The table was not misread — it was
  never able to say what it was cited as saying.
  ⚠️ **AND THE ENTRY ACTIVELY DISCOURAGED THE RE-WALK THAT FOUND IT** — *"recorded
  WITH the refuting table so nobody re-walks this on the same suspicion."* A
  no-finding is a claim like any other, and one that names a citation should be
  re-checked AT ITS CITATION, not accepted on the strength of having one.
  🟢 Fixed byte-neutrally; 10 rows added to `intarg-acceptance`.
  **The original entry follows, unedited, because it is right about the port:**
- ~~✅ ex_out, ex_poke, ex_vpoke — **REVIEWED 2026-08-31, NO FINDING.**~~ All three
  bodies + the read twins (PEEK/VPEEK/INP, `ev_f_ff`) read in full. The
  suspicion the ranking was built on — a 0..255 value domain the low-byte write
  ignores — is REFUTED by D-F2-2's own VG-8020 table
  ([`spec-basic-df2-2-intarg-coercion.md`](spec-basic-df2-2-intarg-coercion.md)
  §1.1): `OUT p,v` is Group-A ADDRESS domain on the reference (`arg=40000` =
  silent truncate, only >int16 is ERR 6), POKE/VPOKE use the same measured
  domains, VPOKE/VPEEK carry the VRAM 0..16383 leaf, and the missing-paren
  surface (`PRINT PEEK`) was pinned by the I1 differential. `intarg-acceptance`
  gates it per battery. 🎯 The tier's first no-finding: recorded WITH the
  refuting table so nobody re-walks this on the same suspicion.
- ✅ ex_data + ex_restore — **REVIEWED 2026-08-31, THREE REAL DEFECTS**
  (D-DATACOLON, [`spec-basic-datacolon.md`](spec-basic-datacolon.md)): the DATA
  body scan had no quote state at BOTH sites (crunch + runtime skip), bare
  RESTORE's `ret` ended the whole line (`RESTORE:C=9` skipped `C=9`), and junk
  after RESTORE was silence where the references raise ERR 8. 6 DIFF -> 0 on
  7 rows x 3 machines. The reverse of the trio's no-finding.
- ✅ ex_deftype — **REVIEWED 2026-08-31, ONE DEFECT, hidden by a
  wrong-reason SAME** (D-DEFCORNER,
  [`spec-basic-defcorner.md`](spec-basic-defcorner.md)): the item-end check
  accepted any non-comma byte, so `DEFINT AC=7` executed `C=7` as a statement
  (refs: ERR 2). `DEFINT AB` agreed on ERR 2 by coincidence — the separating
  row made the tail harmless and observable. 9 rows x 3 machines, 0 DIFF after.
- ✅ ex_time_assign + TIME — **FALSE THIN ENTRY** (found by reading,
  2026-08-31): `spec-basic-time.md` exists with a 45/45 characterization; the
  stem-match missed it because the handler is `ex_time_assign`. The body is
  exemplary — torn-store DI guard, site-local ERR 24, adjudicated domain.
- ✅ ex_call / ex_call_us — **SUSPICION MEASURED AND FIXED 2026-08-31/09-02
  (D-FMTTAIL, `425ae88`, [`spec-basic-fmttail.md`](spec-basic-fmttail.md)):
  4 DIFF → 0 FOR ZERO BYTES.** The entry below is kept as filed; this line is
  what happened to it. The reference rejects EVERY tail — `CALL FORMATX`,
  `CALL FORMATFOO`, `CALL FORMAT X` and `_FORMAT("A:")` are all `Syntax error`
  on the CF-3300, raised BEFORE the format prompt — so the name must END the
  statement. 🔴 **THE OLD BEHAVIOUR MEANT A TYPO SILENTLY FORMATTED THE DISK**:
  `CALL FORMATX` wiped it where the reference refuses. ⚠️ And the fix is
  end-of-STATEMENT, not end-of-line: `CALL FORMAT:PRINT 1` is accepted on both
  references, which is why the test is not a bare `or a`.
  📌 This line exists because the worklist still said "unmeasured" a day after
  the fix shipped — the same stale-record class as the five battery exclusions.
- ⚠️ (as filed) ex_call / ex_call_us — **REVIEWED 2026-08-31, ONE SUSPICION FILED (TODO,
  unmeasured)**: `exc_skip` swallows everything to ':'/EOL after matching
  "FORMAT", so `CALL FORMATFOO` and `CALL FORMAT anything` both format here —
  and the skip is quote-blind (the D-DATACOLON class). Rows need the
  interactive-format rig (the CF-3300's CALL FORMAT prompts), so they are
  sketched in the TODO item rather than run tonight.
- ✅ ex_key + ex_key_stmt — **REVIEWED 2026-09-01, NO NEW FINDING**: the
  surface is two measured forms plus one pinned decline. `KEY ON/OFF` is a
  BIOS pair (ERAFNK/DSPFNK, cursor guarded); `KEY(n) ON/OFF/STOP` is the
  T3-measured trap form (byte-coerced arg, reversed band, STOP==OFF per
  D-T3-6, trappable ERR 2 on junk); `KEY <n>,"str"` and `KEY LIST` are
  stmt_error — the NOT-THIS-ONE item, already scouted (D-KEYSTR: storage
  measured, cold-boot defaults absent) and pinned in filed-row-known.txt.
- ✅ ex_motor — **REVIEWED 2026-08-31, NO FINDING**: measured to its corners
  already (spec §3.5 — `MOTOR STOP` is ERR 2 with a do-not-harmonise warning,
  bare-MOTOR toggles only at a statement boundary).
- ✅ ex_locate — **REVIEWED 2026-08-31, NO FINDING**: the surface is already
  measured to an unusual depth — screen-dumped domain-error ORDERING (parse
  all three then apply, corrected against the spec's own first reading), the
  ERR-24 missing-operand family, the fourth-argument row, and the O-3
  cursor-argument deviation recorded as such.
- ✅ ex_auto + ex_renum — **REVIEWED 2026-09-01, NO FINDING — measured deeper
  than a review reaches**: D-EDITVERB's R-AU*/R-RN* row families already cover
  every corner a read flags (empty-entry-vs-bare-lineno-DELETE separated by
  `au-emptykill`, Ctrl-STOP discard, the screen-only `*` marker, the dangling
  reference report's OLD-number format, and R-RN17's measured CONT/vars
  survival with its own separating pair). AUTO's loop stores nothing itself —
  every dispatch_line rule applies for free.

**🔴 THE FOUR REMAINING NO-FINDINGS RE-CHECKED AT THEIR CITATIONS (2026-09-08,
after D-NOFIND showed the fifth was wrong).** The trio's failure was structural —
its refuting table varied ONE argument position for a two-argument verb — so the
question asked of the others was *which axis did the cited coverage vary*, not
whether the prose reads convincingly:

* **Tail axis — COVERED.** `evidence/tailjunk_probe.py@75c35e018` sweeps a trailing `ZZ`
  across 20 verbs *including* `MOTOR OFF`, `LOCATE 0,0` and `KEY OFF`. `ex_motor`,
  `ex_locate` and `ex_key` survive this check, and the tail is the class four
  separate defects landed in (D-MAXFTAIL, D-DEFCORNER, D-FMTTAIL, D-OMITARG).
* **Later-argument domain axis — WAS a hole, now SWEPT and EMPTY.** D-DOMAIN's
  sweep put **every negative it tests in position 1** (`SOUND -1,0`, `LOCATE -1,0`,
  `SCREEN -1`, `COLOR -1`) and reached no third argument at all — the same shape
  that hid the trio, since a negative is the cell that separates the address and
  byte domains (`OUT -1,0` continues, `OUT 0,-1` raises) while a large value like
  `SOUND 0,999` cannot, being out of range for both.
  `evidence/argpos_probe.py@75c35e018` ([`.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/argpos_run.out)) sweeps
  those cells: **8 rows × 3 machines, 0 DIFF.**
  | row | vg8020 | cf3300 | zb |
  |---|---|---|---|
  | `SOUND 0,-1` / `SOUND 0,256` | ERR 5 | ERR 5 | ERR 5 |
  | `LOCATE 0,-1` | ERR 5 | ERR 5 | ERR 5 |
  | `LOCATE 0,0,2` | **ERR 0** | **ERR 0** | ERR 0 |
  | `LOCATE 0,0,-1` | ERR 5 | ERR 5 | ERR 5 |
  | `SCREEN 0,-1` / `SCREEN 0,99` | ERR 5 | ERR 5 | ERR 5 |
  🟢 **AND THE SWEEP IS NOT BLIND**: the identical row shape — a negative in a
  later position — was RED on all six raw-I/O rows hours earlier. An instrument
  that just found six divergences with this shape returning 0 here is a reading.
  ⚠️ `LOCATE 0,0,2` is worth noting: the cursor argument ACCEPTS 2 (past its
  documented 0..1) and REJECTS −1, on both references, and zerobas matches both.

**THE THIN SECTION IS FULLY WALKED (2026-09-01).** Score: 3 verb groups with
real defects (DATA/RESTORE x3, DEFtype x1, PLAY x3 slices earlier), 5
no-findings recorded with their refuting citations, 2 false-thin entries, 1
suspicion filed with its rig named (CALL FORMAT). What remains of the tier is
the arc-covered groups below — spot-verify each arc actually reads the
MECHANISM before trusting the name — and the filed suspicions.

## Covered by an arc under another name (verify the arc actually reads the
## mechanism before skipping)
- 🔴 **ex_if — REVIEWED 2026-09-02, ONE REAL DEFECT, AND THE ARC NAME WAS THE
  PROBLEM** (D-IFSEM, [`spec-basic-ifsem.md`](spec-basic-ifsem.md)). The first
  entry in this section to be checked, and it justifies the section's own
  warning. Claimed cover: "interp.asm core: lineerr + unit tests" — but
  `lineerr` is LINE ENTRY, `lnblank`'s four ELSE rows are about CRUNCHING, there
  is no `spec-basic-if.md`, and `IF` appears across dozens of probes as FIXTURE
  SCAFFOLDING with `direct_ctrl`'s single `if_then` row as the entire execution
  surface. **A statement the whole battery leans on, measured by almost
  nothing.** Found: a false outer `IF` was caught by a NESTED `IF`'s `ELSE`
  (`IF 0 THEN IF 1 THEN B=1 ELSE B=2` ran `B=2`; refs leave B alone). +27 B,
  4 DIFF → 0 of 16. ⚠️ Two rules fit the first rows and only `n.outerelse`
  separates them — "a false IF ends the line" would have been the wrong fix.
  🟢 One suspicion REFUTED and recorded: a string condition is `Type mismatch`
  on all three (eval rejects before truthiness), and `tok_skip` is already
  quote/REM/DATA/float-stride aware.
- ✅ **program.asm flow (gosub/return/next/on_*) — VERIFIED COVERED 2026-09-02,
  a FALSE THIN ENTRY.** A name search finds no `spec-basic-gosub.md` and no
  `gosub-acceptance`, which looks like a hole — it is not. `RETURN <line>` has
  `spec-basic-retln.md` + a 27-row characterization with both references
  agreeing; `ON <trap> GOSUB` has `spec-basic-reqgosub.md` (12 rows); FOR/NEXT
  has THREE suites (`forvar`, `nxary`, `nxlist`) and two specs; `ON GOTO/GOSUB`
  has `ondom` + `onlist`. The GOSUB DEPTH difference (refs 12, zb 8) is already
  filed under `trapsvc` (🙋). Same failure mode as the `ex_time_assign` entry
  above: **the stem-match misses coverage filed under a slice name.**
  ⚠️ NOT reviewed line-by-line — `ex_gosub`'s own body was read only far enough
  to confirm the depth question is the filed one. Recorded as covered, not as
  audited.
  🔴 **AUDITED 2026-09-08, AND THE SELF-FLAG WAS RIGHT: FOUR DIVERGENCES**
  (D-FLOWTAIL, [`evidence/flowtail_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/flowtail_probe.py),
  [`.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/flowtail_sep.out)). The audit found them not in
  `ex_gosub`'s body — which reads clean — but in what the tail sweep does not
  reach: **`tailjunk_probe` covers 20 verbs and NOT ONE of them branches.**
  GOTO, GOSUB, RETURN and ON..GOSUB were never asked the question that produced
  D-MAXFTAIL, D-DEFCORNER, D-FMTTAIL and D-OMITARG.
  | row | vg8020 | cf3300 | zb |
  |---|---|---|---|
  | `GOSUB 100 ZZ` | ERR 0 | ERR 0 | **ERR 2** |
  | `ON 1 GOSUB 100 ZZ` | ERR 0 | ERR 0 | **ERR 2** |
  | `GOSUB 100,` | ERR 0 | ERR 0 | **ERR 2** |
  | `GOTO 100 ZZ` | ERR 0 | ERR 0 | ERR 0 ✅ |
  🎯 **THE DIRECTION IS REVERSED FROM EVERY EARLIER TAIL FINDING** — here the
  references ACCEPT what zerobas rejects — and `GOTO` agreeing is what localises
  it: GOTO never comes back, so the tail is never reached on either machine. This
  is a RESUME-POINT difference, not a parse-time one.
  🎯 **AND THE MECHANISM WAS SEPARATED BEFORE BEING NAMED.** Two rules fit those
  rows: the reference resumes after the STATEMENT, or after the LINE. The witness
  row settles it — `GOSUB 100 ZZ:A=A+10` leaves **A=17** on both references
  (the `:`-statement still runs) against **A=7 + ERR 2** on zerobas, while the
  control `GOSUB 100:A=A+10` is 17 everywhere. So the rule is **resume after the
  STATEMENT**, and zerobas's ordinary mid-line resume is already correct
  [[two-rules-that-coincide-on-every-row-you-have]].
  💰 **PRICED, NOT SHIPPED: 5 B or 10 B of main page 1, against 2 B free
  (2026-09-08, all three carve routes measured shut — D-CARVEOUT).**
  `tok_skip_to` ([`basic/interp.asm tok_skip_to`](../../basic/interp.asm)) is a
  main-ROM token-aware skipper with a parameterised terminator, so the site cost
  is `ld c,COLON / call tok_skip_to` = **5 B** — far cheaper than reusing
  `scan_stmt_end`, which is a sub-ROM tenant needing ~13 B of marshaling.
  ⚠️ **BUT `gosub_push` HAS THREE CALLERS, AND ONLY TWO ARE THIS.** Siting the
  skip inside it fixes `ex_gosub` AND `eon_gosub` for one 5 B spend — and also
  changes the TRAP dispatcher's push ([`basic/traps.asm check_traps`](../../basic/traps.asm)),
  whose resume point is an interrupted statement, not a parsed one. That path is
  UNVERIFIED here. The safe shape is the two branch sites separately, **10 B**
  [[a-shared-tail-is-not-a-decision]].
  📌 **AND THE ENTRY'S OWN CITATION WAS STALE**: "The GOSUB DEPTH difference
  (refs 12, zb 8)" was fixed on 2026-09-04 by the control-frame pool (D-CTLPOOL /
  D-CTLLIM) — depth is now linear in `CLEAR`, measured 2868. Corrected here.
- ✅ **print/lprint/llist — REVIEWED 2026-09-02, NO FINDING**
  (`evidence/printzone_probe.py@75c35e018`, 25 rows x 3 machines).
  🎯 **THE GAP WAS REAL BUT THE SURFACE IS CORRECT.** There is no general PRINT
  spec and no `print-acceptance`: only `spec-basic-print-unparen-compare.md`
  (one corner), `spec-print-hash-using.md` (`PRINT#` USING) and
  `lptverb-acceptance` (the LPRINT/LLIST VERB). And every probe in the tree
  prints with SEMICOLONS, so COMMA ZONES, `TAB`, `SPC` and trailing separators
  were exercised by almost nothing — `IF`'s exact shape. Measured anyway:
  comma zones (14/28), empty and doubled commas, over-width comma, `TAB`
  forwards/backwards/0/1, `SPC` 0 and wide, and the numeric leading-space rule.
  **23 of 25 agree outright.**
  🔴 **THE OTHER TWO ARE A REFERENCES-DISAGREE, NOT A DEFECT**: `TAB(45)`/
  `SPC(45)` read vg8020 **8** vs cf3300 **6**, with zerobas on 6 — a column past
  the line WRAPS, so the answer is a function of each machine's BOOT WIDTH.
  Pinning it dissolves them: `WIDTH 39` → 6/6/6, `WIDTH 32` → 13/13/13, control
  `WIDTH 39:TAB(10)` → 10/10/10. [[no-oracle-is-about-the-comparison]]
  🔴 **AND ROUND 1's READOUT WAS STRUCTURALLY BLIND — ITS OWN CONTROL CAUGHT
  IT.** Reading `POS(0)` as the harness EXPRESSION returned **1 on all 21 rows**,
  because the fixture emits `60 CLS:PRINT"[";<expr>;"]"` and that CLS resets the
  cursor first. `p.ctl` (`PRINT"AB";`, expected 3) is the row that said so. The
  read now happens on the printing line.
  📌 **NOT GATED, deliberately**: a 25-row no-finding suite costs battery time
  forever and protects no fix. The rows are kept in scratchpad and named here, so
  anything that touches `basic/print.asm` has them to hand.
- ✅ **field.asm / files.asm (close/files/kill/merge/name) — VERIFIED COVERED
  2026-09-02, and the coverage READS THE MECHANISM.** `MERGE` looked like the
  risk: no `spec-basic-merge.md`, and every probe naming it (`castail`,
  `cas_match`, `lnblank`) is the CASSETTE path, while the token comment says
  "merge an ASCII program from DISK". But `disk_probe_fat_error_disposition.py`
  covers the disk path properly — and its `merge-alive` row tests the
  DISTINGUISHING property with its reasoning written down: it merges INTO an
  existing program and asserts BOTH that the file arrived (`MG`) and that the
  resident program survived (`ZQ`), noting *"a control asserting only MG would be
  green on a MERGE that behaved like LOAD"*. That is mechanism coverage, not name
  coverage.
  🔴 **BUT IT WAS EXCLUDED FROM THE BATTERY AS "NOT MEASURED", SO NOTHING RAN
  IT.** Run 2026-09-02: **20 rows printed, 11 scored, ALL PASS** over a live FAT
  layer, with merge/name/kill/append each verified AT THE DIRECTORY SECTOR rather
  than the screen. The exclusion is re-reasoned to SCOPE (Tier-2 disk-provider
  arc, needs the disk ROM + a live FAT fixture) — *"NOT MEASURED"* is a claim that
  rots the moment anyone runs it, and nobody had.
  ⚠️ **FOUR MORE EXCLUSIONS STILL SAY "NOT MEASURED"** (I first wrote two, and
  counted only the ones I had looked at): `bdos-acceptance`,
  `diskbasic-acceptance`, `input-devices-acceptance`, `lnblank-say-acceptance`.
  Same shape, same cheap remedy: run them, then re-reason the exclusion as SCOPE
  or drop it. ✅ **`lnblank-say-acceptance` DONE the same day: 208/208 gating rows
  agree** (2 allowlisted KNOWN_DIVERGE, pinned); re-reasoned to SCOPE — it is a
  `--say` variant of a suite that IS collected and green, so running both doubles
  ~134 s of battery for one subject. ~~Three left: `bdos`, `diskbasic`,
  `input-devices`.~~
  🔴 **"THREE LEFT" WAS ITSELF STALE, AND THIS ENTRY WARNED ABOUT EXACTLY THAT
  CLASS ELEVEN LINES ABOVE.** All five were measured on 2026-09-02 —
  `tools/battery-exclusions.txt` records each with its numbers — and this sentence
  was never updated. The `CALL FORMAT` entry above says *"this line exists because
  the worklist still said 'unmeasured' a day after the fix shipped — the same
  stale-record class as the five battery exclusions"*, and the sentence about the
  five exclusions then went stale in the same way, in the same file.
  🔁 **RE-CONFIRMED 2026-09-08 (D-EXCLROT), AND THAT IS THE PART THAT MATTERS.**
  An excluded target runs in **no** battery, so "MEASURED GREEN 2026-09-02" is a
  snapshot that rots exactly like a wall reading. The ROM moved FOUR times on
  2026-09-08 — D-PROMOTE, D-DONOTHING3, D-ATTRFN, D-RAWVAL, including four NEW
  crunch tokens and a changed evaluator leaf — and none of these suites had run
  since. Re-run against that ROM: `diskbasic` **34/34 verbs**, `fat-error`
  **11 scored, ALL PASS** over a live FAT layer, `input-devices` **50 cases ALL
  PASS**, `bdos` **12/12 differentials**. All still green.
  ➡️ **The exclusion reasons now carry that date and a re-run rule**: after any
  slice that moves the `kwtable`, `stmt_table` or a shared evaluator leaf, run
  these four. `lnblank-say` is exempt — it is a variant of a suite the battery
  already collects, so the battery covers its subject.
- ✅ **cload/csave/bload/bsave/save — VERIFIED COVERED 2026-09-02, four probes
  under three names.** `csave`/`bload`/`bsave` have no same-named spec, which is
  what put them on this list; all three are covered anyway. `BSAVE"CAS:"` →
  `basic_probe_tape_save`; `BSAVE"A:…"` → `disk_probe_option_hygiene`; `BLOAD` →
  the bload probes plus `fat-error`'s bload-alive/missing/nodisk; `CSAVE` →
  `cassave-acceptance` (collected); `CLOAD`/`SAVE` have specs.
  🟢 The two archived probes are allowlisted in `probe-reach-allow.txt` as
  **"ARCHIVED AND STILL RE-PROVABLE — RUN GREEN 2026-08-31"**, with no `make`
  target BY CHOICE and their findings written up. That is a coherent policy, not
  a hole — the fact can be re-proven when the code changes, which is the point.
  ⚠️ Coverage verified by READING what each probe exercises; the handlers
  themselves were not re-read line by line. Covered, not audited.
  🔴 **AUDITED 2026-09-08, AND THE SELF-FLAG WAS RIGHT AGAIN: TWO DIVERGENCES,
  FIXED BYTE-NEUTRALLY** (D-SAVETRAP,
  [`evidence/savetrap_probe.py`](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/savetrap_probe.py),
  [before](../../evidence/savetrap_run.out), [after](../../evidence/savetrap_after.out)).
  The read found two suspicious mechanisms and both were already owned —
  filename-as-expression by D-FNEXPR2, printed-vs-raised MISSING-FILE errors by
  D-LOADERR-FIX. What neither covers is the **parse** failures.
  | row | vg8020 | cf3300 | zb before |
  |---|---|---|---|
  | `BSAVE"CAS:X"` (no `,start,end`) | ERR 2, trapped | ERR 2, trapped | **ERR 0, ran on** |
  | `BSAVE"CAS:X",0` (no `,end`) | ERR 2, trapped | ERR 2, trapped | **ERR 0, ran on** |
  | `SAVE` bare / `BLOAD` bare | ERR 24, trapped | ERR 24, trapped | ERR 24 ✅ |
  `expect_comma_eval` did `jp nz,load_error`, which PRINTS and does not raise, so
  a `BSAVE` missing a REQUIRED positional argument printed `load error` and let the
  program run on with **no error at all**.
  🎯 **THE WITNESS IS WHY THIS IS READABLE.** Each row sets `A=9` inside the
  `ON ERROR` handler, so "trapped" and "printed and continued" are distinguishable
  — by `ERR` alone they are not, and the untrappability is the serious half, as in
  D-MAXFTAIL: a program guarding its saves with `ON ERROR` was told nothing had
  gone wrong.
  💰 **BYTE-NEUTRAL**: both targets are a 3-byte `jp`, and the helper's ONLY four
  callers are `do_bsave`'s own `,start`/`,end` on the disk and CAS paths, so the
  change cannot reach another verb [[a-shared-tail-is-not-a-decision]].
  ⚠️ **`bsave_opt4`'s stray-4th-token reject still prints** and is NOT changed: no
  row measures it, because every form that reaches it has a valid start/end and
  would begin a real tape write. Filed as unmeasured, not agreed.
- ✅ **`diskbasic-acceptance` RUN 2026-09-02: 34/34 verbs CONVERGED** — the whole
  Disk-BASIC verb surface still matches the oracle. Third exclusion this day
  moved from *"NOT MEASURED"* to a measurement; re-reasoned to SCOPE. Two left:
  `bdos` and `input-devices`.
- ✅ **graphics.asm handlers — VERIFIED COVERED 2026-09-02, and this group's
  cover is the STRONGEST of the seven.** `graphics-acceptance` is a collected
  ~300 s tent-pole, but the load-bearing part is
  `evidence/gate_blindness_sweep.py@75c35e018`: a MUTATION sweep that asks *"which
  graphics-acceptance rows can anything redden?"*, mutating the graphics tenant
  one instruction at a time and recording which rows go red.
  🎯 **THAT IS THIS TIER'S OWN QUESTION, AUTOMATED.** "Does the arc read the
  MECHANISM" is exactly what a mutation sweep answers, and it has already found
  **three blind gate rows in one week** — G3's clip rows (D-SPOKELINE), G6's
  `clip_left` (D-DRAWCLAMP) and `box_bf` (D-BFBYTE), each green for months while
  blind to the very thing it was named for. No other group has an instrument that
  checks its own gate this way.
  ⚠️ The open `ntwall` rows (6, PAINT) are NOT closed by this — they are a real
  divergence behind a design step, tracked on the correctness scoreboard.

**THE ARC-COVERED SECTION IS FULLY WALKED (2026-09-02).** Seven groups. Score:
**2 real defects** (`IF` — a false outer IF caught by a nested IF's ELSE, +27 B,
now gated; `PRINT USING` — six float format specifiers missing behind a stale
"arrives with Phase-3 floats" comment), **1 real gap with no defect** (`PRINT`'s
comma/TAB/SPC surface, 25 rows measured, ungated by choice), **4 verified
covered** (program.asm flow, files.asm, save/cassette verbs, graphics).
🔴 **THE ARC NAME WAS WRONG IN 3 OF 7.** And the split is worth keeping: the
defects came from READING THE CODE; the covered verdicts came from reading what
the probes exercise. Those are worth less, and are marked *covered, not audited*.
📏 **FOUR BATTERY EXCLUSIONS CONVERTED** from *"NOT MEASURED"* to a measurement
along the way: `fat-error` 11/11, `lnblank-say` 208/208, `diskbasic` 34/34,
`input-devices` 50/50. One left: `bdos` (Tier-2 DOS-boot).
- program.asm flow (gosub/return/next/on_*): lineerr shards + trap
  acceptances + D-TRAPSVC/D-ONERRARM.
- field.asm (get/lset/rset): FIELD arc + D-FLDCLOSE; files.asm
  (close/files/kill/merge): disk acceptance + D-OPEN2 rows.
- interp.asm core (let/if/goto/rem/data-sep/end): lineerr + unit tests.
- print/lprint/llist: LPT arc (cbios-lptout-followup) + print specs.
- cload/csave/bload/bsave/save: the cassette + truncload + oomtail work.
- ex_print_using: spec-print-hash-using.

## Method (calibrated on PLAY, 3 commits from 1 verb)
1. Read EVERY layer of the verb first (resident stub, tenant, servicer,
   tables). 2. Code-review for mechanism smells: wholesale stores of shared
   state, 16-bit wrap, clamps nobody measured, "mirrors X" comments, guards
   whose only outcome is deferred. 3. Write differential rows for what the
   review flags -- accept/reject FIRST, then value/trace rows where a screen
   read is blind. 4. Fix against the rows; heavy gates for the touched arc.

⚠️ A RANKED CANDIDATE ROTS. Re-verify "thin" per verb at pick-up time -- this
file records the 2026-08-31 reading, not the truth.
