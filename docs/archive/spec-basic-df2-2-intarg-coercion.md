<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Scope + spec — **D-F2-2 int-argument coercion** (Overflow/illegal-fn on out-of-domain args)

Status: **✅ ARC COMPLETE — all stages LANDED 2026-07-19.** Signed off; **stage A1 (OUT) LANDED 2026-07-19** (self-funded by
tightening the sibling `do_vpoke` to the shared `check_fperr_only`, page-1 0→6 B; gated in
`make intarg-acceptance`). A1's empirical pass also CORRECTED the surface: VPOKE's domain is
the VRAM size 0..16383, not the address domain — it moves to stage B (§1.1). **A2's empirical
pass (2026-07-19, `char_a2_vpeek.py`) then (i) RESOLVED Q1 → an inline FPERR check at
`ev_ff_arg`, not the statement boundary (the ref aborts even in FOR bounds), and (ii) caught
a SECOND missing site: `VPEEK`, the read-twin of VPOKE with the identical VRAM 0..16383 domain
(§1.1).** **Stage A2+VPEEK LANDED 2026-07-19** — funded by the disk/file cluster eviction
Phase 1 (`[[diskfile-cluster-eviction]]`, page-1 6→1146 B; the A2 block cost the measured 39 B),
repack-only + lean byte-identical. The parked a2-vpeek-impl.patch (never
committed, not in the repo) re-applied cleanly;
all 8 differentials (PEEK/INP address-domain → ERR 6, incl. the `FOR I=PEEK(99999)` non-checking
consumer; VPEEK VRAM 0..16383 → ERR 5 / >32767 → ERR 6) now MATCH the VG-8020 ref and are
**promoted to the gated `ASSERTED` set** (19/19). No regression at the shared `ev_ff_arg` point
(EOF/LOF/DSKF/CVI/INPUT# still converge). **Stage B (STRING$/SPACE$/ON/WIDTH byte 0..255 +
VPOKE/VPEEK VRAM 0..16383) LANDED 2026-07-19 — the LAST of the arc, closing it.** Two shared
main-resident leaves at the end of `interp.asm` (repack-gated): `get_byte_arg` (int16-coerce →
ERR 6, then 0..255 range → ERR 5) and `get_vram_arg` (int16 → ERR 6, then 0..16383 `and $C0`
→ ERR 5), both over the shared `get_int16_checked` (HL-guarded `fac_to_int_strict` +
`check_fperr_only`). Wired: `do_vpoke` addr (was the too-wide 0..65535 address domain F2
mis-wired), `ex_on` selector, `ex_width` column, `str_fn_string` count+char, `str_fn_space`
count; the landed VPEEK inline block deduped to `call get_vram_arg` (−11 B). Placed at the file
tail because a mid-file 31 B insert split page 1's dense forward `jr`s to `goto_resolve`/`ex_if`.
**All 7 stage-B differentials PROMOTED to gated `ASSERTED` (`make intarg-acceptance` 37/37)**;
lean byte-identical; page-1 1146→1120 B, low region 3→19 B (the removed STRMAX clamp + D-3
negative check freed 16 B). **My adversarial + empirical pass caught a real state-dependency the
green build hid** ([[error-handling-arc]] recurring lesson): `get_byte_arg`'s FPERR check is
correct, but the host `test_str_fn.py` harness cleared ERRMARK/TEMPTOP per case yet **not FPERR**,
so a stale `FPERR=4` from a prior `STRING$(3,"")` deferred-error case misfired the next case's
coercion — fixed by making the harness's `stmt_boundary()` mirror `exec_stmt` fully (clear
TMISMATCH + FPERR, interp.asm `exec_stmt`). All standing gates green (unit-test 46/46, string/error/
error-trap/float/math/input/subrom, diskbasic 34/34; array 149/150 = one `arrelem.varptr.nested`
divergence, logged here at the time as "PRE-EXISTING, baseline-identical,
unrelated" — **that annotation was wrong on every count**. It was a real bug
introduced by the VARPTR-array-element slice (missing `FACTYP=2`), root-caused
and fixed 2026-07-20, commits 7afc3d0 / a9de159; gate now 151/151. See
`spec-basic-varptr-array-element.md` §8. Lesson: a red case must be
root-caused, not annotated as someone else's problem).
This is the scope/design doc for the last cross-cutting faithfulness residual after the
error-handling arc closed (2026-07-19). It fixes the "silent eager `flt_to_int16`" that
every int-argument statement/function *not* explicitly wired during F2 (POKE/VPOKE/HEX$/
PRINT) still uses, so out-of-domain integer arguments raise the reference's error instead
of silently coercing to a wrong value. Surface is **empirically pinned on the Philips
VG-8020** (never by reading the reference ROM — [[no-reference-rom-disasm]]).

Provenance anchor: `basic/PROVENANCE.md` §3077 ("D-F2-2: OUT's port/value … every OTHER
int-argument statement not explicitly named above is the same residue — deferred, not a
correctness bug within F2's stated scope"). Related landed sibling: the channel-eval
`eval_chan` coercion (INPUT#/PRINT# channel numbers, spec-basic-error-handling.md §5.7) and
the `ERROR n` 1..255 validation (2026-07-19) — both are the same "wire a checked coercion"
move at one site; this doc generalises it to the remaining surface.

---

## 1. The empirically-pinned surface

Every case below: `10 ON ERROR GOTO 100 / 20 <stmt with out-of-domain arg> / 30 …:END /
100 …ERR…` on VG-8020 (ref) vs the repack (zb). Result = the trapped `ERR`, or `cont`
(no error, silently continued). Probe: a throwaway char_intarg.py (never
committed, not in the repo) (to be promoted to a
gated differential, §7).

### 1.1 Divergent sites (ref raises, zb silently continues)

**Group A — ADDRESS domain** (`fac_to_int_addr`: valid −32768..65535 wrap-then-truncate;
Overflow ERR 6 only beyond). This is the SAME domain POKE/VPOKE already use.

| Site | Code | `arg=40000` | `arg=99999` | `arg=-1` | zb today |
|---|---|---|---|---|---|
| `OUT p,v` — **PORT ONLY, see below** | `basic/vdpio.asm` `do_out` | cont | **ERR 6** | cont | cont (silent) |
| `PEEK(a)` | `basic/expr.asm` (ev PEEK) | cont | **ERR 6** | cont | cont (silent) |
| `INP(p)` | `basic/expr.asm` (ev INP) | cont | **ERR 6** | cont | cont (silent) |

🔴 **THE `OUT p,v` ROW SAID "(both args)" AND MEASURED ONE (corrected 2026-09-08,
D-RAWVAL).** This table has a single `arg=` column, so it *cannot express* a
two-argument verb — and the values recorded are the PORT's. The VALUE is a
Group-B byte site, and **two of the three probe values above separate the two
positions**, measured on the VG-8020 and the CF-3300 alike
(`evidence/rawval_probe.py@a5bdd1314`, [`.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/rawval_f22.out)):

| | `OUT <arg>,0` (port) | `OUT 0,<arg>` (value) |
|---|---|---|
| `arg=40000` | cont | **ERR 6** |
| `arg=-1` | cont | **ERR 5** |
| `arg=99999` | ERR 6 | ERR 6 |

So `OUT`'s port IS Group-A address domain, exactly as recorded, and its value is
Group-B 0..255 — as are `POKE`'s and `VPOKE`'s, which the Group-A heading below
also generalises to ("the SAME domain POKE/VPOKE already use": true of their
ADDRESS, false of their value). ⚠️ **The heading and the row are kept rather than
rewritten**, because the analysis is right about the port and only the scope of
the claim was wrong; D-RAWVAL wires the three values onto `get_byte_arg`'s leaf.
🎯 **AND THIS TABLE WAS LATER CITED AS A REFUTATION.** The review-tier worklist
recorded the raw-I/O trio as a NO FINDING on the strength of these cells and
wrote *"recorded WITH the refuting table so nobody re-walks this on the same
suspicion"* — see [`review-tier-worklist.md`](review-tier-worklist.md).

**Group B — RANGE-checked** (int16-coerce → Overflow ERR 6 if `|x|>32767`; then range-check
to the site's valid max → illegal function call ERR 5 outside). The GETBYT pattern, with a
per-site upper bound (0..255 for the byte sites, 0..16383 for VPOKE's VRAM address).

| Site | Code | valid max | `=max+1` | `=32768` | `=-1` | zb today |
|---|---|---|---|---|---|---|
| `STRING$(n,…)` count | `basic/str-engine.asm` `str_fn_string` | 255 | ERR 5 | ERR 6 | ERR 5 | cont |
| `STRING$(n,c)` char-code | `str_fn_string` | 255 | ERR 5 | ERR 6 | ERR 5 | cont |
| `SPACE$(n)` | `str-engine.asm` `str_fn_space` | 255 | ERR 5 | ERR 6 | ERR 5 | cont |
| `ON n GOTO/GOSUB` | `basic/program.asm` `ex_on` | 255 | ERR 5 | ERR 6 | ERR 5 | cont |
| `WIDTH n` | `basic/screen.asm` `ex_width` | 255 | ERR 5 | ERR 6 | ERR 5 | cont |
| **`VPOKE addr`** | `basic/vdpio.asm` `do_vpoke` | **16383** | ERR 5 | ERR 6 | ERR 5 | **cont (WRONG)** |
| **`VPEEK(addr)`** | `basic/expr.asm` `ev_ff_vpeek` | **16383** | ERR 5 | ERR 6 | ERR 5 | **cont (MISSING)** |

**VPEEK correction (found by the A2 empirical pass 2026-07-19, by a throwaway
char_a2_vpeek.py harness that was never committed — not in the repo, so this
reading cannot be re-run from it):**
VPEEK was **absent from the draft surface entirely** — the read-twin of VPOKE, and the second
VPOKE-class omission the empirical discipline has caught. The VG-8020 domain sweep is byte-for-byte
identical to VPOKE's: `VPEEK(16383)`=cont, `VPEEK(16384)`=**ERR 5**, `VPEEK(32768)`/`(40000)`/
`(99999)`=**ERR 6**, `VPEEK(-1)`=**ERR 5**. So VPEEK is a Group-B VRAM site (int16-coerce → ERR 6
if `|x|>32767`, then 0..16383 range-check → ERR 5 outside), NOT the address domain PEEK/INP use. It
is a *function* though (Q1 propagation applies), so it lands with VPOKE on the shared VRAM leaf
(stage B) but reuses A2's inline-abort-at-the-function mechanism (§3.1).

`ON 0 GOTO` = cont on BOTH (0 is the valid "no branch" selector, not an error).

**VPOKE correction (found by the A1 empirical pass 2026-07-19):** VPOKE was wired during F2
to `fac_to_int_addr` (address domain 0..65535) and previously assumed "already faithful"
(only `VPOKE 99999`→ERR 6 had been checked, which the too-wide domain happens to get right).
But the reference restricts VPOKE's address to the **VRAM size 0..16383** — `VPOKE 16384..
32767`→**ERR 5**, `>32767`→**ERR 6**, `-1`→**ERR 5**. So VPOKE is a Group-B site (int16 +
0..16383 range-check), NOT an address-domain one. The A1 `do_vpoke` tidy (§3.1) left this
pre-existing domain behaviour-equivalent (still too wide); the fix belongs to stage B.

### 1.2 Already faithful (NO work — regression-guard only)

POKE addr/val, HEX$, PRINT (F2-wired, full address domain — POKE `40000`/`-1`/`65535` all
cont, `99999`→ERR 6, confirmed); `DIM A(n)`, array subscripts. These prove the fix
templates already ship. (**VPOKE was mistakenly here in the draft — it is a Group-B site,
see above.**)

> 🔴 **CORRECTION 2026-07-26 — `TAB(n)` and `SPC(n)` were listed here and DO NOT
> EXIST.** They were certified "already faithful" on the observation that
> `PRINT TAB(99999)` raises ERR 6 on both sides. It does — **for structurally
> different reasons.** zerobas has no `TAB(`/`SPC(` (neither is in
> [`basic/kwtable.inc`](../../basic/kwtable.inc)), so `TAB` is an ordinary **array**
> and the *subscript* bound-check produces the same error code. The visible
> difference is in the ordinary case, not the error case: `PRINT "[";TAB(5);"X]"`
> gives `[    X]` on the VG-8020 and `[ 0 X]` here — the array element, printed.
> Both are now tracked as SILENT-GAPs in
> [`kwsweep-msx1-coverage.md`](kwsweep-msx1-coverage.md) and in `TODO.md`.
>
> **The reusable lesson: a differential case that AGREES proves nothing unless the
> absent-feature parse would have answered DIFFERENTLY.** Before trusting a
> passing case, ask what a machine *without* the feature would print; if that is
> the same value, the case is worthless. `make kwsweep` keeps a deliberately weak
> row in-tree as a standing demonstration.

### 1.3 Out of scope

* Statements zerobas does not implement: `WAIT`, `LOCATE`, integer-typed `FOR I%` loop var
  (each currently `syntax error` — a *feature-absence* matter, not a coercion one).
* `FOR`/`STEP` bounds with a **float** loop variable: the bound is legitimately a float
  (no coercion) — `FOR I=1 TO 99999` = cont on both. Correct as-is.
* The int16→float PRINT widening (`ERL`, ABS(-32768), …) — already handled (F3/S2a).

---

## 2. Current zerobas mechanism (why it silently coerces)

`eval` returns `DE` = the value run through **`flt_to_int16`** (`basic/float.asm flt_to_int16`):
out-of-int16 → **DE = 0, no FPERR**. So any `call eval` + use-`DE`/`E` site silently
accepts a wrong value. The checked alternatives already exist and are used by the wired
sites:

* **`fac_to_int_addr`** (`float-arith.asm eval_addr` / helper `eval_addr`) — address domain
  −32768..65535, wrap-then-truncate, **FPERR=1 (Overflow) outside**. Group A wants this.
* **`fac_to_int_strict`** (`float-arith.asm fac_to_int_strict`) — strict int16 −32768..32767, **FPERR=1
  outside**. The int16 layer of Group B.

The wired template (POKE, `basic/poke.asm do_poke`): `call eval_addr` (replaces `call eval`,
byte-neutral) then ONCE per statement `ld a,(FPERR) / or a / jp nz,fp_runtime_error`.
`fp_runtime_error` maps FPERR 1 → ERR 6 via `fperr_to_err` (interp.asm) and aborts/traps
through the landed S1/S2a/S2b funnel.

---

## 3. Design

### 3.1 Group A (address domain) — `eval_addr` + FPERR check

* **`OUT p,v`** (`do_out`, a *statement*): mirror POKE exactly — both `call eval` →
  `call eval_addr` (repack-gated, lean keeps `eval`), one `FPERR` check before the `OUT`.
  Lowest risk; the template is proven.
* **`PEEK(a)` / `INP(p)`** (*functions*): swap their coercion (`flt_to_int16` →
  `fac_to_int_addr`) so an out-of-domain arg sets FPERR **at the function**, then an
  **INLINE FPERR check at `ev_ff_arg`** (`expr.asm`, the shared PEEK/VPEEK/INP parse point)
  aborts immediately via `fp_runtime_error`.
  **Q1 RESOLVED 2026-07-19 (the same char_a2_vpeek.py harness, not in the repo)
  — inline, NOT the boundary path.**
  Two empirical facts settle it: (a) the FPERR model is sound for propagation — `exec_stmt`
  (interp.asm `exec_stmt`) clears FPERR once per statement, float ops only ever *set* it (sticky, no
  mid-expression unwind, interp.asm `type_mismatch_error`), so `A=PEEK(99999)+1` carries the flag to a boundary.
  BUT (b) the reference aborts at the function in **every** consuming context, including ones
  that run **no** `check_expr_errors`: `FOR I=PEEK(99999) TO 1` and `FOR I=1 TO PEEK(99999)`
  both → **ERR 6** on VG-8020 (FOR bounds skip the check per [[empty-expr-syntax-error]]'s
  landmine). The boundary path structurally cannot reproduce those, so it is **rejected**. An
  inline check at `ev_ff_arg` reproduces the ref in all contexts (LET/PRINT/IF/POKE-addr/FOR/
  nested `PEEK(PEEK(…))`/array-subscript — all pinned → ERR 6) with **one** check covering
  PEEK+INP+VPEEK, since all three share that parse point. Raising from inside `eval` is safe
  now that the error arc's `raise_error`/SAVSTK unwinds from arbitrary call depth (the F2-era
  reason the boundary model existed no longer binds; `ev_f_err` already aborts from here).
  Cost: the inline check is **not** byte-neutral (unlike A1's statement-site swaps) — needs a
  small funder (§5).

### 3.2 Group B (byte domain) — int16 overflow + 0..255 guard

zerobas currently does **neither** layer (STRING$(256) = cont). Faithful = coerce int16
(Overflow ERR 6 outside), then `0..255` range-check (illegal fn ERR 5 outside). A shared
leaf, `get_byte_arg` (working name):

```
get_byte_arg:            ; in: FAC/DE = evaluated numeric; out: A = byte 0..255
        call fac_to_int_strict   ; DE = int16, FPERR=1 if |x|>32767
        ld   a,(FPERR)
        or   a
        jp   nz,fp_runtime_error ; -> ERR 6 Overflow
        ld   a,d
        or   a
        jr   nz,gba_illegal      ; high byte set -> >255 -> illegal fn
        ld   a,e
        ret                      ; 0..255 OK (E)
gba_illegal:
        ld   a,5
        jp   raise_error         ; ERR 5 illegal function call
```

Each of `str_fn_string` (×2 args), `str_fn_space`, `ex_on`, `ex_width` routes its arg
through `get_byte_arg` instead of the silent low-byte read. **OPEN QUESTION Q2 (page
visibility):** `fac_to_int_strict`/`raise_error` are page-0/page-1 **main**; STRING$/SPACE$
live partly in **sub-ROM string tenants** (`str-engine.asm` OVF_IDX_STRHEAP family).
`get_byte_arg` must sit where each caller can reach it — likely **main-resident**, with the
sub-side callers marshalling the arg out to main (the shape-C pattern already used for the
string tenants). Confirm each Group-B caller's page before siting the leaf.

### 3.3 Shared vs per-site

Group A = 3 sites, one proven template, ~byte-neutral swaps + a couple FPERR checks.
Group B = 5 arg-sites through one shared `get_byte_arg` leaf. Total NEW code ≈ **40–70 B**
(leaf + per-site glue) — a real page-1 cost against **0 B free** (§5).

---

## 4. Staging (each stage independently gated + lead-verified)

1. **A1 — `OUT`** ✅ **LANDED 2026-07-19.** Mirrored the POKE `eval_addr` template + one
   `check_fperr_only` (both port/value are the address domain; FPERR sticky across the two
   `eval_addr`s → one end-check catches either). **Self-funded** by tightening the sibling
   `do_vpoke`: it used a 10 B inline FPERR check + a stack-balancing `pop bc` because its
   address was still on the stack; popping the address *before* the check (as `do_out` now
   does) makes the site SP-clean so it reuses the shared `check_fperr_only` (−7 B; +1 B for
   OUT → page-1 0→6 B). Lean byte-identical. Gate: `make intarg-acceptance`.
2. **A2 — `PEEK`/`INP` + `VPEEK`** ✅ **LANDED 2026-07-19.** Q1 RESOLVED (§3.1): the coercion
   swaps to `fac_to_int_addr`/`fac_to_int_strict` + an **inline** FPERR check at `ev_ff_arg`
   (the shared PEEK/VPEEK/INP parse point), dispatched by the selector token in `C` so EOF/LOF/
   DSKF/CVI skip it. PEEK/INP = address domain → ERR 6; VPEEK = int16 (ERR 6 >32767) then VRAM
   `and $C0` range-check → ERR 5. Fires even in non-checking consumers (FOR bounds, verified).
   Funded by the disk/file eviction Phase 1 (39 B; page-1 1185→1146 B). Lean byte-identical.
   Gate: `make intarg-acceptance` (8 differentials promoted to ASSERTED, 19/19).
3. **B — `get_byte_arg`/`get_vram_arg` range-check + STRING$/SPACE$/ON/WIDTH (0..255) + VPOKE
   (0..16383) + VPEEK (0..16383)** ✅ **LANDED 2026-07-19 — closes the arc.** Two shared leaves
   at the tail of `interp.asm` over `get_int16_checked` (HL-guarded `fac_to_int_strict` +
   `check_fperr_only` → ERR 6). `get_byte_arg`: high byte set → ERR 5; `get_vram_arg`:
   `ld a,d / and $C0` → ERR 5. VPOKE addr moved OFF the F2-mis-wired 0..65535 address domain;
   the landed VPEEK inline block deduped to `call get_vram_arg`. **Q2 resolved:** every Group-B
   caller is main-resident (str-engine is page-0 low region, the rest page 1) so ONE main leaf
   reaches all; no sub-ROM marshalling needed. Leaf sited at the file tail (not inline near
   `check_fperr_only`) because a 31 B mid-file insert split page 1's dense forward `jr`s to
   `goto_resolve`/`ex_if` (out-of-range at assembly). Gate: `make intarg-acceptance` 37/37 (7
   stage-B differentials promoted to ASSERTED + boundary/negative/in-domain guards). Empirical
   pass caught a host-harness FPERR-leak (see status header). Lean byte-identical; page-1 1146→
   1120 B, low region 3→19 B.

Order rationale: A1 validates the address-domain move end-to-end at a statement site (no
propagation question); A2 resolves the function-propagation question on a small surface; B
is the largest and gated on the shared leaf. Land + gate + adversarial-pin each stage.

---

## 5. Space budget & funder (the blocker)

**A2+VPEEK MEASURED 2026-07-19 (implemented on `ev_ff_arg`, then reverted pending a funder):
the checked-coercion block is 39 B; page-1 had 6 B free → `__MEAS_PAGE1_END` $7FFA→$8021, a
33 B overrun past the $8000 ceiling.** The block is already golfed hard: shared `push bc`
selector guard, both overflow gates reuse the existing `check_fperr_only` helper (3 B/site,
the OUT/eval_chan pattern), VPEEK's VRAM range = `ld a,d / and $C0` (top-two-bits). The ~33 B
is irreducible new function (checked coercion for 3 functions across 2 domains). **Funder
NEEDED — this stage nets +33 B, unlike A1 (self-funded +1).** Note: both paved evictions
(PRINT USING 2026-07-18 +217 B; CALL FORMAT for S2b) are already SPENT — the S2a/S2b/ERROR-n
landings consumed page-1 back to 6 B. The only recorded reserve left is `format.asm`'s
value-render/deref paths (`pu_do_number`/`pu_do_string`/`pu_fmt_int`/`INT2DEC`) deliberately
left resident by the printusing as-built (§0 of [docs/archive/spec-evict-printusing.md]) — the code
that has "bitten us ~12×", so a HIGH-regression-risk eviction.

**Page-1 = 6 B free** (post the 2026-07-19 ERROR-n landing; `tools/check_reloc.py`). The
arc needs a funder before any stage that nets positive:

* **Lever 1 — golf** (proven this session): the ERROR-n slice self-funded via a raise_error
  guard golf + FPERR-special-case factoring. Re-measure remaining error-path dups/folds;
  likely thin now.
* **Lever 2 — `format.asm` render-engine eviction to a sub-ROM tenant** — the flagged
  reserve (S2 packet §8 lever 2; the CALL FORMAT eviction that funded S2b is the paved
  pattern, [docs/archive/spec-evict-call-format.md]). Highest-yield, proven.
* Group A alone may fit in golf (mostly byte-neutral swaps); Group B almost certainly needs
  Lever 2. **Decide the funder per stage after measuring the stage's real delta.**

Lean 16 KB stays byte-identical throughout (every byte repack-gated, like all Phase-3 work).

---

## 6. Faithfulness / open decisions (sign-off)

1. **Q1 — PEEK/INP FPERR propagation** (§3.1). ✅ **RESOLVED 2026-07-19 → inline check at
   `ev_ff_arg`.** The ref aborts at the function in every context incl. FOR bounds (which run
   no `check_expr_errors`), so the cheap boundary path is rejected; a single inline check at
   the shared PEEK/VPEEK/INP parse point reproduces it and also serves VPEEK (stage B). The
   empirical pass ALSO surfaced VPEEK as a missing Group-B VRAM site (§1.1). Sign-off needed:
   inline path confirmed, and whether VPEEK folds into A2 or stays in stage B with VPOKE.
2. **Q2 — Group-B leaf siting** (§3.2) vs the sub-ROM string tenants' page.
3. **Scope confirm:** all 8 arg-sites (this doc), or a subset (e.g. Group A only) first.
4. **Funder:** golf-first per stage, `format.asm` eviction held as the reserve — confirm.
5. **`ON n` upper bound:** pinned 0..255 (0 = no-branch). Confirm no higher valid selector
   (real MSX `ON` indexes a line list; >list-length just falls through — verify vs the
   0..255 illegal-fn wall we pinned, which may be `ON`'s own separate rule).

---

## 7. Acceptance & gates

* Promote the char_intarg.py harness (not in the repo) → `probes/basic/basic_probe_intarg.py`, a VG-8020
  differential over all sites × {in-domain, boundary, over-int16, negative}, gated
  `make intarg-acceptance`. Include the §1.2 already-faithful sites as regression guards.
* Standing gates that MUST stay green (this touches eval consumers + the shared error
  funnel + string/screen/vdp verbs): `unit-test`, `array-acceptance` (150), `string`/
  `input`/`float`/`math`/`error`/`error-trap`-acceptance, `diskbasic` (34 lean + 34
  repack), lean `basic.rom` byte-identity.
* **Adversarial + empirical pass mandatory per stage** ([[error-handling-arc]] recurring
  lesson): a green build hid catastrophic register/order bugs every prior slice; Q1 is
  exactly that class.

---

## 8. Clean-room

Original code; the int-argument error semantics (Overflow vs Illegal function call, and
each site's valid domain) are **black-box behaviour** pinned on the VG-8020, cross-checked
against the published MSX-BASIC language-reference error numbering (allowed-source L110).
No reference-ROM disassembly. To record in `basic/PROVENANCE.md` per stage on landing.
