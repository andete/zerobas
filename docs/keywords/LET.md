<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `LET` — give a variable a value

> **Spec:** DRAFT 1 (2026-11-24) — 27 cases measured on the Philips VG-8020 (BASIC's reference) and on
> zerobas, by typed BASIC ([`klet.py`](../../probes/basic/spec/klet.py)); every rule is executable and
> every recorded output is read by one. Not yet reviewed ([the keyword plan](spec-plan.md)).
>
> **Status (2026-11-24):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. No known divergence.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`LET A=5` stores the value of an expression in a variable or an array element.
The word `LET` is optional: `A=5` does exactly the same, and is how almost
every program writes it. zerobas behaves exactly like the Philips VG-8020 for
every case we have measured, errors included.

## Syntax

```
[LET] <variable> = <expression>
```

The variable may be a plain name (`A`, `NAME$`), a typed name (`A%`, `A!`,
`A#`, `A$`) or an array element (`Q(3)`, `Q$(I,J)`).

## Details

- **Names count by their first two characters.** `ZQ9` and `ZQ7` are the same
  variable, on both machines.
- **The type comes from the name**: `%` integer, `!` single precision, `#`
  double precision, `$` string. A name without a suffix is double precision
  unless a `DEFINT`, `DEFSNG`, `DEFDBL` or `DEFSTR` says otherwise for its first
  letter.
- **A number is converted to the variable's type as it is stored:**
  - to an integer by **truncating** toward zero: `A%=1.7` stores 1,
    `A%=-1.7` stores −1;
  - to single precision by **rounding** to 6 digits: `A!=1234567` stores
    1234570;
  - to double precision exactly.

  Note the asymmetry: integers truncate, single precision rounds.
- **A new variable is created before the right-hand side is worked out.**
  `X=FRE(0)` with no `X` yet reads `FRE(0)` with X's 11 bytes already spent
  (5 for `X%`, 7 for `X!`, 6 for `X$`, whose characters come later), and
  `X=VARPTR(X)` gives X's own address. A variable that already exists is
  simply overwritten.
- **A string into a number variable, or a number into a string variable**, is
  `Type mismatch` (error 13), and the value is not stored: `LET A="X"`, `A$=5`,
  `A$=1+1`, `Q$(0)=1`. A variable that did not exist yet has been created by
  then, holding 0 (or `""`) — the same holds when the right-hand side raises any
  other error.
- **The target must be a variable.** `LET 5=1`, `LET "A"=1` and `LET TIME=5`
  are `Syntax error` (error 2). (`TIME=5` *without* `LET` is legal: it is the
  `TIME` statement, which sets the clock.)
- **An incomplete statement** — `LET` alone, or `LET A` with no `=` — is
  `Syntax error` (error 2).

| you write | you get |
|---|---|
| `LET A=5`, `A=5` | A is 5 |
| `A%=1.7` | A% is 1 |
| `LET A="X"`, `LET A$=5` | error 13, `Type mismatch` |
| `LET`, `LET A`, `LET 5=1` | error 2, `Syntax error` |

The whole set of errors `LET` can raise is {2, 13}, the same on both machines.

## Example

```
10 LET A=5
20 B=A*2
30 LET C$="LET"+"TER"
40 LET D%=7.9:E!=1234567
50 PRINT A;B;C$;D%;E!
60 ON ERROR GOTO 90
70 LET F="X"
80 LET 5=1
85 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
 5  10 LETTER 7  1234570
Error 13
Error 2
```

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_let.out`](../../evidence/kwdoc_let.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## The specification

Reference: the Philips VG-8020's MSX BASIC. Ours: zerobas on the diskless machine
(`zerobas_MSX1_EU`).

**How to read the rules below.** Every rule is a sentence AND a check
([`probes/basic/spec/let_rules.py`](../../probes/basic/spec/let_rules.py), model in
[`klet_model.py`](../../probes/basic/spec/klet_model.py), run by
[`tools/spec_rules.py`](../../tools/spec_rules.py); [docs/spec-method.md](../spec-method.md) §3a,
[the keyword plan](spec-plan.md)) over the measured cases it names.
- **reference:** ✓ means the check holds on EVERY case it selects of the VG-8020's run.
- **zerobas:** the cases where zerobas fails it, which are its differences.

The tables are generated from the checks, so a sentence here cannot say more than the data does.

**Evidence.** One probe, [`probes/basic/spec/klet.py`](../../probes/basic/spec/klet.py) (on the shared RAM-record
harness [`ramrec.py`](../../probes/basic/spec/ramrec.py)), typed on both machines; run file
[`evidence/KLT_run1.out`](../../evidence/KLT_run1.out) (2026-11-24; zerobas's side on that day's build). Every case
starts from nothing -- its line begins with `CLEAR` -- runs its statement(s), the one under test last, and the next
line records ERR and the variables it names, read through VARPTR: a number's own bytes, a string's length and first 7
bytes. A variable the case did not create reads 0 or "" (reading it creates it). The probe's own variables (all
starting with W) are created before the case, because a variable created later moves the arrays and would make an
array element's address stale -- measured on both machines while building the probe.
- **[KLT FX *i*]** (LET):
  0: `A%=1.7`
  1: `A%=-1.7`
  2: `A%=2.5`
  3: `A%=32767.9`
  4: `A%=-32768.9`
  5: `A%=32768`
  6: `A!=1234567`
  7: `A!=1.2345649999999#`
  8: `A!=1.234565#`
  9: `A!=-1.234565#`
  10: `A#=1.5!`
  11: `A#=1/3`
  12: `A=7%`
  13: `LET A=5`
  14: `ZQ9=5:ZQ7=ZQ7+1`
  15: `DEFINT D:D=2.7`
  16: `A$="AB":A$=A$+"C"`
  17: `LET A="X"`
  18: `A$=5`
  19: `A=3:A=1/0`
  20: `B=1/0`
  21: `Q$(0)=1`
  22: `LET 5=1`
  23: `LET "A"=1`
  24: `LET TIME=5`
  25: `LET`
  26: `LET A`

**Controls** ([`klet_controls.py`](../../probes/basic/spec/klet_controls.py)): each is a rival rule run over the
reference's cases: “rounded half away from zero (not truncated)” is FALSE on 5 of the 6 cases R-LET-INT selects (e.g. KLT FX 0); “the 7th digit dropped (not rounded)” is FALSE on 3 of the 4 cases R-LET-SNG selects (e.g. KLT FX 6); “a double target kept to 6 digits” is FALSE on 1 of the 4 cases R-LET-DBL selects (e.g. KLT FX 11); “names count by three characters” is FALSE on 1 of the 3 cases R-LET-NAMES selects (e.g. KLT FX 14); “a right-side error stores 0” is FALSE on 1 of the 2 cases R-LET-RHS selects (e.g. KLT FX 19).

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/let_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/let_rules.py --write` -->

**7 rules; 7 hold on the reference. Of the 81 recorded outputs (each case's ERR and the bytes of the (up to two) variables it names, read after it): 81 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. Storing a number

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-LET-INT** A number stored into an integer variable is truncated toward zero, as CINT does: A%=1.7 is 1, A%=-1.7 -1, A%=2.5 2, A%=32767.9 32767, A%=-32768.9 -32768; A%=32768 is error 6 (Overflow) and A% (new) holds 0. | 6 | ✓ | ✓ |
| **R-LET-SNG** Into a single it is ROUNDED to 6 digits, half up by size, as CSNG does: A!=1234567 is 1234570, A!=1.2345649999999# 1.23456, A!=1.234565# 1.23457, A!=-1.234565# -1.23457. | 4 | ✓ | ✓ |
| **R-LET-DBL** Into a double it is stored exactly: A#=1.5! is 1.5 (the single's digits, eight zeros added), A#=1/3 .33333333333333, a plain name A=7% the double 7. | 4 | ✓ | ✓ |

#### 2. Names, types and errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-LET-NAMES** A name counts by its first two characters (ZQ9 and ZQ7 are one variable); a plain name is a double unless a DEF says otherwise for its first letter (after DEFINT D, D=2.7 stores the integer 2); a string variable takes a string. | 3 | ✓ | ✓ |
| **R-LET-TYPE** A string into a number variable, or a number into a string variable (or element), is error 13 (Type mismatch); the variable, created by then, holds 0 or "". | 3 | ✓ | ✓ |
| **R-LET-RHS** When the right side raises an error (1/0: 11), nothing is stored: a variable that existed keeps its value; a new one holds 0. | 2 | ✓ | ✓ |
| **R-LET-SYNTAX** LET alone, LET A with no `=`, and a target that is not a variable (5, "A", TIME) are error 2 (Syntax error). | 5 | ✓ | ✓ |

<!-- RULES END -->

## Differences from the reference

None known.

The one rung not yet proven is **RAM usage**: `LET` uses the same amount of free
memory on both machines, but the two machines write different work-area cells
along the way — the VG-8020 some that zerobas does not, and zerobas a few the
VG-8020 does not. Until 2026-10-19 a `FRE(0)` inside the right-hand side of an
assignment to a *new* variable did differ (below); nothing else a program can
observe through `FRE` is known to.

## On MSX2, MSX2+ and turbo R

The same. All 4 checks of `LET` in the keyword list give the VG-8020's answer on the NMS 8250, FS-A1WSX and FS-A1GT too
([`genlist_probe.out`](../../evidence/genlist_probe.out)). The longer lists of cases on this page were measured on MSX1 only.

## Open (not measured)

- [A] Direct mode: every case ran inside a program.
- [A] Which work-area cells the statement writes (the RAM-usage rung).
- [A] Whether a failed LET creates its target in every error path (measured: 13 and 11).
- [A] `X=FRE(0)` / `X=VARPTR(X)` (the page's claim that a new variable exists before its right side): memory-layout values, not compared here.

## What we found, and how

- **The spec probe** (D-KWSPEC, 2026-11-24): a number stored into an integer is truncated as CINT does, into a single rounded as CSNG does, into a double exactly; a failed store leaves the old value (or a new variable at 0). zerobas agrees in every case.
- **A new variable was created after its value, not before** (fixed
  2026-10-19, D-LETNEWFIRST). `X=FRE(0)` with no `X` yet read 11 bytes more on
  zerobas than on the VG-8020 — the size of the double the reference has
  already made — and 5, 7 and 6 for `X%`, `X!` and `X$`; with the variable
  already there, both read the same
  ([`letnew_run.out`](../../evidence/letnew_run.out), from
  [`letnew_probe.py`](../../evidence/letnew_probe.py)). An array element
  agreed already: the array is made when the element is reached, on both. Found
  while sizing a `DIM` to the edge of memory with `FRE(0)` (D-FREPLUS14).
  zerobas now looks the variable up — creating it if it is new — before it
  reads the right-hand side, and stores through what that one look-up found,
  so a variable that exists costs no more than before (fewer steps, in fact).
- **`LET 5=1` corrupted the screen and could restart the machine** (fixed
  2026-09-27, D-LETNUM). The VG-8020 answers `Syntax error`. zerobas's
  assignment code assumed the target started with a letter, which was only
  checked when `LET` was left out; with `LET`, a number reached it and the
  value was written to the wrong place. Typing `PRINT 7`, `LET 5=1`, `PRINT 8`
  rebooted zerobas. Now any target that does not start with a letter is
  `Syntax error`, `LET TIME=5` included. Found by measuring every error each
  keyword can raise.
- **A number into a string variable gave the wrong error** (fixed 2026-07-28,
  D-MISS-1). `A$=1`, `LET A$=A`, `Q$(0)=1` and similar were `Syntax error`
  instead of `Type mismatch`, so an `ON ERROR` handler saw the wrong code. The
  string assignment never checked the type of its right-hand side:
  [spec-basic-missing-class.md](../spec-basic-missing-class.md) §3.6.
- **Storing a fraction follows the variable's type** (since typed variables
  arrived, July 2026). The VG-8020 showed that an integer store truncates while
  a single-precision store rounds, and settled that a plain name is double
  precision, not single:
  [variables.md](../concepts/variables.md)
- **A second assignment needs a colon** (2026-12-25): `A=1 B=2` sets `A` and is
  then a `Syntax error`, on the VG-8020 and the NMS 8250
  ([135 statements](../../evidence/stmtend_probe.out)). zerobas carried out both.

## Where it lives

`ex_let` in [basic/interp.asm](../../basic/interp.asm), with the word `LET` or
without it: `ptr_get` finds or makes the variable or the array element, `let_val`
works out the value and stores it. `FOR` stores its start through `let_val` too.

## Related concepts

- [Strings and string space](../concepts/strings-and-string-space.md) — where string values live
- [Variables](../concepts/variables.md) — names, types, arrays, and where they live

## Tests that cover it

- `make kwsweep` — the everyday row (`LET A=5`), the error rows for {2, 13}
  including `LET 5=1`, and the deliberately-broken-build check.
- `make float-acceptance` — storing into `%`, `!` and `#` variables, and the
  cross-type `Type mismatch`.
- `make missing-acceptance` — the number-into-string-variable rows.
- `make kwram` — the RAM-usage comparison.
