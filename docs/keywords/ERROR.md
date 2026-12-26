<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `ERROR` — raise an error on purpose

> **Spec:** DRAFT 1 (2026-11-25) — 17 cases measured on the Philips VG-8020 (BASIC's reference) and on
> zerobas, by typed BASIC ([`kerr.py`](../../probes/basic/spec/kerr.py), with ERROR's, ERR's, ERL's and RESUME's
> cases together; it reads the screen); every rule is executable and every recorded output is read by one. Goldfish
> pass 1 acted on (2026-11-25: every rule pinned by a control of its own, 5 more cases); not yet
> re-reviewed ([the keyword plan](spec-plan.md)).
>
> **Status (2026-10-24):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No recorded
> difference since 2026-11-04 (disk codes on the diskless build, below).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`ERROR n` raises error number `n` exactly as if BASIC had found it itself: an
armed `ON ERROR GOTO` handler catches it, and `ERR` and `ERL` read `n` and the
line. Without a handler the program stops with the message for `n`. It is how
a program signals its own errors, and how you test an error handler.
zerobas matches the Philips VG-8020 for every code and every malformed
argument measured.

## Syntax

```
ERROR <numeric expression>
```

One argument, an error code from 1 to 255.

## Details

- **Codes 1 to 255 are raised as given.** `ERROR 53` sets `ERR` to 53 and
  prints `File not found`. A code with no message of its own still sets
  `ERR` to that code: `ERROR 200` reads back as 200.
- **A code with no message prints `Unprintable error`.** Measured on the
  VG-8020 for 23 and 26, and for 60 to 64 (on a diskless machine the disk
  messages start at 50 and stop at 59). The messages themselves are the
  reference's text, letter for letter, capitals included (`Can't CONTINUE`,
  `NEXT without FOR`).
- **`ERROR 0` and `ERROR 256`** are `Illegal function call` (error 5).
- **In a program the message names the line** (`Division by zero in 60`); typed
  at the prompt it does not.
- **A typed `ERROR` is caught too.** After a program has armed a handler and
  ended, `ERROR 7` typed at the prompt still jumps into the handler.
  So does an error in a typed line that never runs: a number that is too big (`PRINT 1E99`, `20 A=&H10000`), a
  line number past 65529, or `CONT` with nothing to continue.
- **`ERROR 21` and `ERROR 22`** print `No RESUME` and `RESUME without error`,
  the two messages that belong to [`RESUME`](RESUME.md).

| you write | you get |
|---|---|
| `ERROR 7` | error 7, `Out of memory` |
| `ERROR 200` | error 200, `Unprintable error` |
| `ERROR 0`, `ERROR 256` | error 5, `Illegal function call` |
| `ERROR "A"` | error 13, `Type mismatch` |
| `ERROR` | error 24, `Missing operand` |
| `ERROR 70000` | error 6, `Overflow` |
| `ERROR 300,1`, `ERROR -1,1` | error 5 — a code outside 0 to 255 is refused before anything else is looked at |
| `ERROR 1,1`, `ERROR 0,1`, `ERROR 1 X` | error 2, `Syntax error` — then the rest of the statement, before the code is raised |

The whole set of errors the VG-8020 raises for a malformed `ERROR` is
{2, 5, 6, 13, 24}.

### `ON ERROR GOTO`

`ON ERROR GOTO <line>` arms a handler; `ERROR` is the simplest way to reach it.
How a handler is armed, disarmed and left is on the [`RESUME`](RESUME.md) page.

## Example

```
10 ON ERROR GOTO 80
20 ERROR 53
30 ERROR 200
40 ERROR 0
50 ON ERROR GOTO 0
60 ERROR 11
70 END
80 PRINT "Error";ERR;"in";ERL
90 RESUME NEXT
RUN
Error 53 in 20
Error 200 in 30
Error 5 in 40
Division by zero in 60
```

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_error.out`](../../evidence/kwdoc_error.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## The specification

Reference: the Philips VG-8020's MSX BASIC. Ours: zerobas on the diskless machine
(`zerobas_MSX1_EU`).

**How to read the rules below.** Every rule is a sentence AND a check
([`probes/basic/spec/error_rules.py`](../../probes/basic/spec/error_rules.py), loader in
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
- **[KER FX *i*]** (ERROR), the lines typed after NEW / CLS:
  0: `10 ERROR 11` / `RUN`
  1: `ERROR 11`
  2: `10 ERROR 200` / `RUN`
  3: `10 ERROR 0` / `RUN`
  4: `10 ERROR 256` / `RUN`
  5: `10 ERROR 1.7` / `RUN`
  6: `10 ERROR "A"` / `RUN`
  7: `10 ERROR` / `RUN`
  8: `10 ERROR 70000` / `RUN`
  9: `10 ERROR 1,1` / `RUN`
  10: `10 ON ERROR GOTO 100` / `20 ERROR 200` / `100 PRINT "[";ERR;ERL;"]":END` / `RUN`
  11: `10 ON ERROR GOTO 100` / `20 END` / `100 PRINT "[";ERR;ERL;"]":END` / `RUN` / `ERROR 7`
- **[KER FY *i*]** (ERROR, goldfish pass 1), the lines typed after NEW / CLS:
  19: `10 ON ERROR GOTO 100` / `20 END` / `100 PRINT ERR;ERL;:RESUME NEXT` / `RUN` / `ERROR 7:PRINT "[T]"`
  24: `10 ERROR 40000` / `RUN`
  25: `10 ERROR -32769` / `RUN`
  26: `10 ERROR 300,1` / `RUN`
  27: `10 ON ERROR GOTO 100` / `20 ERROR 22` / `100 PRINT "[H]";ERR:END` / `RUN`

**Controls** ([`kerr_controls.py`](../../probes/basic/spec/kerr_controls.py)): each changes ONE law of the interpreter and runs over the reference's cases; every rule has at least one of its own: “an error typed at the prompt never reaches a handler” is FALSE on 2 of the 7 cases R-ERROR-RAISE selects (e.g. KER FX 11); “code 22 itself is never trapped” is FALSE on 1 of the 7 cases R-ERROR-RAISE selects (e.g. KER FY 27); “the code is rounded, not cut” is FALSE on 1 of the 10 cases R-ERROR-CODE selects (e.g. KER FX 5); “Overflow only past 65535” is FALSE on 1 of the 10 cases R-ERROR-CODE selects (e.g. KER FY 24); “a comma after the code is error 2 at once” is FALSE on 1 of the 10 cases R-ERROR-CODE selects (e.g. KER FY 26).

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/error_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/error_rules.py --write` -->

**2 rules; 2 hold on the reference. Of the 96 recorded outputs (each case's normalised screen (prompts as <prompt>, the echo of the typed lines, the output, the messages)): 96 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. Raising

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-ERROR-RAISE** ERROR n raises error n as BASIC would: its message, `in` the line in a program, alone when typed; a code with no message of its own prints `Unprintable error`; a handler sees ERR = n -- also for an ERROR typed at the prompt (ERL 65535), whose line then goes on after RESUME NEXT, and for ERROR 22 (RESUME without error's own code: it is a RESUME that is never trapped, not the code). | 7 | ✓ | ✓ |

#### 2. The code

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-ERROR-CODE** The code is cut to an integer (1.7 is 1); outside -32768..32767 it is error 6 (Overflow: 40000, 70000, -32769); then outside 1..255 error 5 (Illegal function call: 0, 256); a string is 13, nothing 24 (Missing operand); anything after the code is 2 (`ERROR 1,1`) -- but only once the code itself was accepted (`ERROR 300,1` is 5). | 10 | ✓ | ✓ |

<!-- RULES END -->

## Differences from the reference

The other rung not yet proven is **RAM usage**: the RAM comparison has not yet
been able to rate `ERROR`'s test programs.

## On MSX2, MSX2+ and turbo R

The same. All 8 checks of `ERROR` in the keyword list give the VG-8020's answer on the NMS 8250, FS-A1WSX and FS-A1GT too
([`genlist_probe.out`](../../evidence/genlist_probe.out)). The longer lists of cases on this page were measured on MSX1 only.

## Open (not measured)

- [A] Errors inside a GOSUB or a FOR in the handler, ERR / ERL after RUN and CLEAR, an error trap
  (ON KEY ...) firing inside an error handler.

## What we found, and how

- **Disk codes 67 and 71 had no text, and 60 to 65 were not the disk ROM's**
  (fixed 2026-12-03). A VG-8020 with no disk interface prints `Unprintable
  error` for every code from 60 to 71; with one, all twelve print
  ([readings](../../evidence/AE_errtexts_vg.out)) -- so the texts are the
  disk interface's, not BASIC's. zerobas's disk ROM printed only 66 and 68
  to 70, its overflow ROM held 60 to 65, and 67 / 71 printed `Unprintable error`.
  All twelve are the disk ROM's now, so they also print under a foreign BASIC
  ([readings](../../evidence/AE_errtexts_zb.out)).
- **The diskless build printed disk texts** (fixed 2026-11-04, D-NODISKERRTXT).
  `ERROR 60` to `65` printed `Bad FAT` .. `File already exists` on the diskless
  build, because the overflow ROM keeps those six texts for both builds. The VG-8020
  prints `Unprintable error` for every code from 60 up. zerobas now uses those
  texts only when a disk ROM is present (it has claimed the error-print hook);
  66 and up already came from the disk ROM itself. The disk build is unchanged:
  it still prints the CF-3300's texts.

- **The error hook was never called** (fixed 2026-10-27, D-HERRO): machine
  code hooked into `H.ERRO` (`&HFFB1`) now sees every error, `ERROR` included,
  with the code in E, as on the VG-8020; see
  [Errors](../concepts/errors.md).
- **A malformed argument was always error 5** (fixed 2026-10-24, D-ERRORARG).
  The VG-8020 checks `ERROR`'s argument in a fixed order: first the expression
  itself (a string is `Type mismatch`, nothing at all is `Missing operand`, a
  value past 32767 is `Overflow`), then that the code fits in 0 to 255, then
  that the statement ends, and only then that the code is not 0. zerobas
  reported 5 for every faulty expression, and raised `ERROR 1` before it saw
  the `,1`. It now uses the same argument reader and end-of-statement check as
  other statements, which give exactly that order; 15 cases agree
  ([`errorarg_run.out`](../../evidence/errorarg_run.out),
  [`errorarg_after.out`](../../evidence/errorarg_after.out), from
  [`errorarg_probe.py`](../../evidence/errorarg_probe.py)).
- **An error did not stop a running program** (fixed 2026-07-18, the first
  slice of the error-handling work). zerobas printed the message and carried on
  with the next line; the VG-8020 stops. The same slice added the
  ` in <line>` suffix: [spec-basic-error-handling.md](../spec-basic-error-handling.md).
- **`ERROR n` took only the low byte of `n`** (fixed 2026-07-19), so `ERROR 300`
  raised error 44, and 0, 256 and −1 were mishandled. Measuring the VG-8020 pinned the
  rule above: 1 to 255 as given, 0 and 256 are error 5.
- **`ERROR 21` and `ERROR 25` printed the wrong text.** Both had a slot in the
  message table that pointed nowhere (fixed 2026-07-29 for 25, 2026-07-31 for
  21, D-ERR21).
- **Message wording followed a house style** until 2026-08-02 (D-MSGEXACT,
  D-MSGSUB): lower-case text, and fourteen codes with no message at all. Every
  message is now the reference's own, measured by raising each code with
  `ERROR n` on both reference machines:
  [msgexact-msx1-characterization.md](../msgexact-msx1-characterization.md).
- **Every test raised code 7** (2026-09-14, D-KWBREADTH). An `ERROR` that
  ignored its argument and always raised 7 would have passed them all; a row
  raising 53 and reading both `ERR` and `ERL` was added.
- **A handler could run with the frame interrupt off** (fixed
  2026-10-29, D-LATEINT). Without a disk, an error raised inside `OPEN`
  (`OPEN "NUL:"` is `Bad file name`) left the interrupt off, and the
  `ON ERROR` handler ran that way until it first used a variable. Every
  raised error now switches the interrupt back on, as BASIC always
  runs with it on.

## Where it lives

`ex_error` in [basic/interp.asm](../../basic/interp.asm) checks the range and
hands the code to `raise_error` in the same file, which records `ERR`/`ERL`
and either jumps to the handler or stops the program. The messages are
one list, in [basic/errtext.asm](../../basic/errtext.asm).

## Related concepts

- [Errors](../concepts/errors.md) — codes, messages and `ON ERROR`

## Tests that cover it

- `make error-acceptance` and `make error-trap-acceptance` — the abort, the
  ` in <line>` suffix, trapping, and the message-table bounds (25 has a
  message, 26 does not).
- `make errtxt60-acceptance` — `ERROR 59` to `70` on the diskless build
  against the VG-8020, and on the disk build against the CF-3300.
- `make msgexact-gate` — every message's text against both references.
- `make kwsweep` — the everyday rows (`ERROR 7`, `ERROR 53`) and one row for
  each error a malformed `ERROR` can raise (2, 5, 6, 13, 24).
- `make missing-acceptance` — `ERROR 1,1` and `ERROR 0,1` under `ON ERROR`
  (rows `er-extra`, `er-zero`).
- `make kwram` — the RAM-usage comparison.
- `make gcdi-acceptance`, row `raise` — an `ON ERROR` handler keeps the
  frame interrupt, against the VG-8020.
