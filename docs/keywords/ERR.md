<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `ERR` — the code of the last error

> **Spec:** DRAFT 1 (2026-11-25) — 11 cases measured on the Philips VG-8020 (BASIC's reference) and on
> zerobas, by typed BASIC ([`kerr.py`](../../probes/basic/spec/kerr.py), with ERROR's, ERR's, ERL's and RESUME's
> cases together; it reads the screen); every rule is executable and every recorded output is read by one. Goldfish
> pass 1 acted on (2026-11-25: every rule pinned by a control of its own, 6 more cases); not yet
> re-reviewed ([the keyword plan](spec-plan.md)).
>
> **Status (2026-10-09):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No known divergence.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`ERR` is the number of the most recent error: 5 for `Illegal function call`,
11 for `Division by zero`, and so on. An `ON ERROR GOTO` handler reads it to
decide what to do; its partner [`ERL`](ERL.md) gives the line. zerobas behaves
exactly like the Philips VG-8020 for every case we have measured.

## Syntax

```
ERR
```

No argument and no parentheses: `ERR` is used like a variable that BASIC
keeps up to date.

## Details

- **Inside a handler `ERR` is the code that brought you there**, whether BASIC
  raised it or the program did with [`ERROR`](ERROR.md) (`ERROR 53` reads 53).
- **[`RESUME`](RESUME.md), in all its forms, sets `ERR` back to 0.** `ERL` is
  left alone.
- **After an untrapped error** the program stops, and `PRINT ERR` typed at the
  prompt still shows the code.
- **After `No RESUME`** (a handler ran off the end of the program) `ERR` is 21,
  the code of that error, not the one that entered the handler.
- **On a machine that has not had an error yet**, `ERR` is 0.
- **`ERR` takes nothing after it**: `A=ERR 1` is `Syntax error` (error 2). That
  is the only error `ERR` itself causes on the VG-8020, and zerobas matches it.
- The numbers are the standard MSX error codes; the messages that go with them
  are listed by raising each one with `ERROR n` in
  [msgexact-msx1-characterization.md](../msgexact-msx1-characterization.md).

## Example

```
10 ON ERROR GOTO 70
20 A=1/0
30 PRINT ERR;ERL
40 A=ERR 1
50 PRINT "done"
60 END
70 PRINT "Error";ERR;"in";ERL
80 RESUME NEXT
RUN
Error 11 in 20
 0  20
Error 2 in 40
done
```

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_err.out`](../../evidence/kwdoc_err.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

Line 30 runs after the `RESUME NEXT`: `ERR` is back to 0, `ERL` still says 20.

## The specification

Reference: the Philips VG-8020's MSX BASIC. Ours: zerobas on the diskless machine
(`zerobas_MSX1_EU`).

**How to read the rules below.** Every rule is a sentence AND a check
([`probes/basic/spec/err_rules.py`](../../probes/basic/spec/err_rules.py), loader in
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
- **[KER FX *i*]** (ERR), the lines typed after NEW / CLS:
  12: `10 ON ERROR GOTO 100` / `20 X=1/0` / `30 END` / `100 PRINT "[";ERR;ERL;"]":RESUME NEXT` / `RUN`
  13: `10 X=1/0` / `RUN` / `PRINT ERR;ERL`
  14: `PRINT ERR;ERL`
  15: `10 ON ERROR GOTO 100` / `20 X=1/0` / `30 PRINT "[";ERR;ERL;"]":END` / `100 RESUME NEXT` / `RUN`
  18: `10 A=ERR 1` / `RUN`
- **[KER FY *i*]** (ERR, goldfish pass 1), the lines typed after NEW / CLS:
  3: `10 ON ERROR GOTO 100` / `20 D=0` / `30 X=1/D:PRINT "[";ERR;ERL;"]":END` / `100 D=1:RESUME` / `RUN`
  4: `10 ON ERROR GOTO 100` / `20 X=1/0` / `30 PRINT "[C]"` / `40 PRINT "[";ERR;ERL;"]":END` / `100 RESUME 40` / `RUN`
  5: `10 PRINT ERR;ERL` / `20 X=1/0` / `RUN` / `RUN`
  6: `10 X=1/0` / `RUN` / `CLEAR` / `PRINT ERR;ERL`
  7: `10 X=1/0` / `RUN` / `NEW` / `PRINT ERR;ERL`
  8: `10 X=1/0` / `RUN` / `20 REM` / `PRINT ERR;ERL`

**Controls** ([`kerr_controls.py`](../../probes/basic/spec/kerr_controls.py)): each changes ONE law of the interpreter and runs over the reference's cases; every rule has at least one of its own: “RESUME keeps ERR” is FALSE on 3 of the 6 cases R-ERR-VALUE selects (e.g. KER FX 15); “RUN, CLEAR, NEW and an edit clear ERR and ERL” is FALSE on 4 of the 4 cases R-ERR-KEPT selects (e.g. KER FY 5); “ERR takes a number after it” is FALSE on 1 of the 1 cases R-ERR-SYNTAX selects (e.g. KER FX 18).

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/err_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/err_rules.py --write` -->

**3 rules; 3 hold on the reference. Of the 90 recorded outputs (each case's normalised screen (prompts as <prompt>, the echo of the typed lines, the output, the messages)): 90 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The code

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-ERR-VALUE** ERR is the code of the last error -- in its handler, and at the prompt after an untrapped one -- 0 before any error, and 0 again after a RESUME (ERL keeps its line). | 6 | ✓ | ✓ |
| **R-ERR-KEPT** Nothing but the next error and RESUME changes ERR and ERL: they survive RUN, CLEAR, NEW and a program edit. | 4 | ✓ | ✓ |

#### 2. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-ERR-SYNTAX** Anything after ERR (`A=ERR 1`) is error 2. | 1 | ✓ | ✓ |

<!-- RULES END -->

## Differences from the reference

None known.

The one rung not yet proven is **RAM usage**: the RAM comparison has not yet
been able to rate `ERR`'s test programs.

## On MSX2, MSX2+ and turbo R

The same. All 2 checks of `ERR` in the keyword list give the VG-8020's answer on the NMS 8250, FS-A1WSX and FS-A1GT too
([`genlist_probe.out`](../../evidence/genlist_probe.out)). The longer lists of cases on this page were measured on MSX1 only.

## Open (not measured)

- [A] Errors inside a GOSUB or a FOR in the handler, ERR / ERL after RUN and CLEAR, an error trap
  (ON KEY ...) firing inside an error handler.

## What we found, and how

- **`ERR` arrived with error trapping on 2026-07-19.** Measuring the VG-8020
  showed that `RESUME` clears `ERR` but keeps `ERL`; the earlier design had
  guessed both were cleared:
  [spec-basic-error-handling.md](../spec-basic-error-handling.md).
- **Syntax errors in a program could not be caught** (fixed 2026-07-22), so a
  handler never saw `ERR` = 2 for a malformed statement. They are trapped now,
  as on the reference.
- **`ON ERROR GOTO 0` inside a handler swallowed the error** (fixed 2026-08-09,
  D-ONERR0) — and the row reading `ERR` and `ERL` afterwards agreed with the
  reference throughout, because the values had been written when the error was
  first raised. Only the message on the screen showed the defect; the rows now
  read both.
- **Every test raised code 7** (2026-09-14, D-KWBREADTH): an `ERR` that always
  answered 7 would have passed. A row raising 53 was added.

## Where it lives

`ev_f_errfn` in [basic/expr.asm](../../basic/expr.asm) reads the code that
`raise_error` in [basic/interp.asm](../../basic/interp.asm) stored; `ex_resume`
in the same file clears it.

## Related concepts

- [Errors](../concepts/errors.md) — codes, messages and `ON ERROR`

## Tests that cover it

- `make error-trap-acceptance` — `ERR` inside handlers, and its reset on
  `RESUME`.
- `make onerr0-acceptance` — `ERR`/`ERL` after each way a handler can end.
- `make kwsweep` — the everyday rows (7 and 53) and the error row `A=ERR 1`
  (2).
- `make kwram` — the RAM-usage comparison.
