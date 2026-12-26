<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `ERL` — the line of the last error

> **Compared with the real machines:** no difference known.

## Summary

`ERL` is the line number on which the most recent error happened. An
`ON ERROR GOTO` handler uses it, with [`ERR`](ERR.md), to tell one error from
another. zerobas behaves exactly like the Philips VG-8020 for every case we
have measured.

## Syntax

```
ERL
```

No argument and no parentheses, like `ERR`.

## Details

- **It is the line that was running when the error happened** — the same
  number an untrapped error's message shows after `in`. It survives the stop:
  `PRINT ERL` typed at the prompt afterwards still shows it.
- **It is a single-precision number**, as a line number can be above 32767
  ([evidence/frestack_probe.out](../../evidence/frestack_probe.out)); `ERR` is an integer.
- **[`RESUME`](RESUME.md) does not change it.** `ERR` goes back to 0, `ERL`
  keeps the failing line until the next error.
- **An error typed at the prompt has no line**: `ERL` is then 65535. The same
  goes for a line the editor refuses as you type it (`70 X=1E99` is
  `Overflow`, `70000 X=1` is `Syntax error`): `ERL` reads 65535 afterwards.
- **On a machine that has not had an error yet**, `ERL` is 0.
- **`No RESUME`** (a handler ran off the end of the program) sets `ERL` to the
  last line that ran.
- **`ON ERROR GOTO 0` inside a handler** re-raises the original error with its
  original line, not the handler's.
- **`ERL` takes nothing after it**: `A=ERL 1` is `Syntax error` (error 2), the
  only error `ERL` itself causes on the VG-8020.

## Example

```
10 ON ERROR GOTO 60
20 PRINT "A":X=SQR(-1)
30 GOTO 1000
40 PRINT "B"
50 END
60 PRINT "Error";ERR;"in";ERL
70 IF ERL=30 THEN RESUME 50
80 RESUME NEXT
RUN
A
Error 5 in 20
Error 8 in 30
```

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_erl.out`](../../evidence/kwdoc_erl.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

The handler lets the error on line 20 pass, but uses `ERL` to jump past
line 40 after the bad `GOTO` on line 30.

## Differences from the reference

None known.

## On MSX2, MSX2+ and turbo R

The same. All 2 checks of `ERL` in the keyword list give the VG-8020's answer on the NMS 8250, FS-A1WSX and FS-A1GT too
([`genlist_probe.out`](../../evidence/genlist_probe.out)). The longer lists of cases on this page were measured on MSX1 only.

## Related concepts

- [Errors](../concepts/errors.md) — codes, messages and `ON ERROR`

## The specification

> **Spec:** DRAFT 1 (2026-11-25) — 2 cases measured on the Philips VG-8020 (BASIC's reference) and on
> zerobas, by typed BASIC ([`kerr.py`](../../probes/basic/spec/kerr.py), with ERROR's, ERR's, ERL's and RESUME's
> cases together; it reads the screen); every rule is executable and every recorded output is read by one. Goldfish
> pass 1 acted on (2026-11-25: every rule pinned by a control of its own, 0 more cases); not yet
> re-reviewed ([the keyword plan](spec-plan.md)).

Reference: the Philips VG-8020's MSX BASIC. Ours: zerobas on the diskless machine
(`zerobas_MSX1_EU`).

**How to read the rules below.** Every rule is a sentence AND a check
([`probes/basic/spec/erl_rules.py`](../../probes/basic/spec/erl_rules.py), loader in
[`kerr_model.py`](../../probes/basic/spec/kerr_model.py), run by
[`tools/spec_rules.py`](../../tools/spec_rules.py); [docs/spec-method.md](../spec-method.md) §3a,
[the keyword plan](spec-plan.md)) over the measured cases it names.
- **reference:** ✓ means the check holds on EVERY case it selects of the VG-8020's run.
- **zerobas:** the cases where zerobas fails it, which are its differences.

The tables are generated from the checks, so a sentence here cannot say more than the data does.

**Evidence.** One probe, [`probes/basic/spec/kerr.py`](../../probes/basic/spec/kerr.py). A probe that records into RAM
catches every error with ON ERROR / RESUME NEXT -- the keywords under test -- so this one reads the SCREEN, as
[`kstop.py`](../../probes/basic/spec/kstop.py) does: each case starts with `NEW` and `CLS`, types a short program and
the commands it names, and keeps the normalised screen (the prompt -- "Ok" there, "ZB" here, a deliberate difference
-- read as one token). The model is kstop's small BASIC ([`kstop_model.py`](../../probes/basic/spec/kstop_model.py)),
ONE interpreter for every screen-reading keyword probe: it types each case and predicts the WHOLE screen, every prompt
included. Run file [`evidence/KER_run1.out`](../../evidence/KER_run1.out) (JSON, 2026-11-25).
- **[KER FX *i*]** (ERL), the lines typed after NEW / CLS:
  16: `PRINT 1/0` / `PRINT ERR;ERL`
  17: `10 X=1/0` / `RUN` / `PRINT 1/0` / `PRINT ERR;ERL`

**Controls** ([`kerr_controls.py`](../../probes/basic/spec/kerr_controls.py)): each changes ONE law of the interpreter and runs over the reference's cases; every rule has at least one of its own: “an error typed at the prompt leaves ERL 0” is FALSE on 2 of the 2 cases R-ERL-LINE selects (e.g. KER FX 16).

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/erl_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/erl_rules.py --write` -->

**1 rules; 1 hold on the reference. Of the 18 recorded outputs (each case's normalised screen (prompts as <prompt>, the echo of the typed lines, the output, the messages)): 18 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The line

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-ERL-LINE** An error typed at the prompt has no line: ERL is 65535 -- also after a program's error was followed by a typed one. | 2 | ✓ | ✓ |

<!-- RULES END -->

## Open (not measured)

- [A] Errors inside a GOSUB or a FOR in the handler, ERR / ERL after RUN and CLEAR, an error trap
  (ON KEY ...) firing inside an error handler.

## What we found, and how

- **`ERL` arrived with error trapping on 2026-07-19**, together with the rule
  that `RESUME` keeps it:
  [spec-basic-error-handling.md](../spec-basic-error-handling.md).
- **`No RESUME` named the wrong line** in its first write-up: the handler's
  line instead of the last line that ran (corrected before it shipped,
  2026-07-31, D-ERR21). The program it had been measured on ended on the
  handler's line, so the two answers could not be told apart:
  [spec-basic-err21-no-resume.md](../spec-basic-err21-no-resume.md).
- **A line refused by the editor left `ERL` stale** (fixed 2026-08-30,
  D-ERLENTRY): `ERL` kept whatever the last run had left, where both
  references read 65535. Ten older test rows had been carrying this as a
  second, unnoticed difference: [spec-basic-erlentry.md](../spec-basic-erlentry.md).
- **The test rows read `ERR` and `ERL` together** (2026-09-14, D-KWBREADTH),
  so "the right error" and "an error on the right line" are checked
  separately.

## Where it lives

`ev_f_erlfn` in [basic/expr.asm](../../basic/expr.asm) returns the line that
`record_errline` in [basic/interp.asm](../../basic/interp.asm) stored. It is
returned as an unsigned number, so 65535 prints as 65535 rather than −1. The
editor's case is `dl_direct` in
[basic/program.asm](../../basic/program.asm).

## Tests that cover it

- `make error-trap-acceptance` — `ERL` inside handlers, after `RESUME`, and
  for `No RESUME`.
- `make onerr0-acceptance` — `ERL` after each way a handler can end.
- `make kwsweep` — the everyday row (reads 10, the failing line) and the error
  row `A=ERL 1` (2).
- `make kwram` — the RAM-usage comparison.
