<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `ASC` — the character code of a string's first character

> **Goldfish pass 1 (test writer) 2026-11-24:** 2 findings, 1 measured, 1 moved to open.
>
> **Compared with the real machines:** no difference known.

## Summary

`ASC(a$)` returns the character code, 0 to 255, of the first character of
`a$`. It is the inverse of [`CHR$`](CHR$.md): `ASC(CHR$(n)) = n`. zerobas
behaves exactly like the Philips VG-8020 for every case we have measured,
errors included.

## Syntax

```
ASC(<string expression>)
```

One argument, always.

## Details

- **Only the first character counts.** `ASC("abc")` is 97, the code of `a`;
  the rest of the string is ignored.
- **An empty string has no first character**, so `ASC("")` is
  `Illegal function call` (error 5).
- **A number instead of a string** (`ASC(5)`) is `Type mismatch` (error 13).
  When the number itself fails to compute, its own error wins: the argument is
  evaluated first, and only a clean number is a type mismatch.
- **No argument** (`ASC()`) is `Syntax error` (error 2).
- **A space before the parenthesis is allowed**: `ASC ("A")` is 65.

| you write | you get |
|---|---|
| `ASC("A")` | 65 |
| `ASC("abc")` | 97 |
| `ASC(CHR$(0))` | 0 |
| `ASC("")` | error 5, `Illegal function call` |
| `ASC(5)` | error 13, `Type mismatch` |
| `ASC()` | error 2, `Syntax error` |

The whole set of errors `ASC` can raise is {2, 5, 13}, the same on both
machines.

## Example

```
10 PRINT ASC("A");ASC("abc");ASC(" ")
20 PRINT ASC(CHR$(200))
30 ON ERROR GOTO 60
40 PRINT ASC("")
50 END
60 PRINT "Error";ERR:RESUME NEXT
RUN
 65  97  32
 200
Error 5
```

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_asc.out`](../../evidence/kwdoc_asc.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

None known.

`ASC` takes the same amount of free memory on both machines.

## On MSX2, MSX2+ and turbo R

The same. All 5 checks of `ASC` in the keyword list give the VG-8020's answer on the NMS 8250, FS-A1WSX and FS-A1GT too
([`genlist_probe.out`](../../evidence/genlist_probe.out)). The longer lists of cases on this page were measured on MSX1 only.

## Related concepts

- [Strings and string space](../concepts/strings-and-string-space.md) — where string values live

## The specification

> **Spec:** DRAFT 1 (2026-11-24) — 55 cases measured on the Philips VG-8020 (BASIC's reference) and on
> zerobas, by typed BASIC ([`kstr.py`](../../probes/basic/spec/kstr.py)); every rule is executable and
> every recorded output is read by one. Not yet reviewed ([the keyword plan](spec-plan.md)).

Reference: the Philips VG-8020's MSX BASIC. Ours: zerobas on the diskless machine
(`zerobas_MSX1_EU`).

**How to read the rules below.** Every rule is a sentence AND a check
([`probes/basic/spec/asc_rules.py`](../../probes/basic/spec/asc_rules.py), model in
[`kstr_model.py`](../../probes/basic/spec/kstr_model.py), run by
[`tools/spec_rules.py`](../../tools/spec_rules.py); [docs/spec-method.md](../spec-method.md) §3a,
[the keyword plan](spec-plan.md)) over the measured cases it names.
- **reference:** ✓ means the check holds on EVERY case it selects of the VG-8020's run.
- **zerobas:** the cases where zerobas fails it, which are its differences.

The tables are generated from the checks, so a sentence here cannot say more than the data does.

**Evidence.** One probe, [`probes/basic/spec/kstr.py`](../../probes/basic/spec/kstr.py) (the strings region's
second, on the shared RAM-record harness [`ramrec.py`](../../probes/basic/spec/ramrec.py)), typed on both
machines; run file [`evidence/KST_run1.out`](../../evidence/KST_run1.out) (2026-11-24; zerobas's side on that
day's build). Before every case the string result variable `R$` holds `CHR$(250)` and the numeric one `R` holds
-12345, so an error, which assigns nothing, cannot read as a result, and a result written to the wrong kind of
variable is seen. A string result is read through `VARPTR` and `PEEK`, never through a string function: its length,
first and last byte, the sum of its bytes and the sum of (position x byte); a numeric result as its variable's own
8 bytes (a double), decoded exactly. The source strings `S$` and `T$` are built byte by byte in string space and
read back after every case the same way as a string result: length, first and last byte, both sums (until goldfish
pass 1 the length and the sum only, which a keyword that reordered a source's bytes would have passed).
- **[KST SRC ASC L*l* B*b*]**: `R=ASC(S$)` with `S$` *l* characters long (0, 1, 2, 3, 127, 128, 129, 254, 255), its first byte *b* (0, 1, 65, 128, 255) and its byte at each later position p `CHR$(p)` -- so the first byte differs from every other one.
- **[KST FX *i*]**: a fixed statement, `S$` = `"ABCDE"`, `T$` = `"CD"` (both in string space); the list, with what
  each one separates, is `FX` in the probe.

**Controls** ([`kstr_controls.py`](../../probes/basic/spec/kstr_controls.py)): the LAST character's code in place of the first is FALSE on 33 of the 40 non-empty cases.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/asc_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/asc_rules.py --write` -->

**7 rules; 7 hold on the reference. Of the 935 recorded outputs (each case's error, the string result's length, first and last byte and two checksums, the numeric result's 8 bytes (in FR: FRE("") before the statement), the two source strings' length, first and last byte and two checksums): 935 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. ASC(a$)

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-ASC-VALUE** ASC(a$) is the code of a$'s first character, 0 to 255, as a number; the rest of the string is not looked at (first bytes 0, 1, 65, 128, 255 at lengths 1 to 255). | 40 | ✓ | ✓ |
| **R-ASC-EMPTY** An empty string has no first character: ASC("") is error 5 (Illegal function call) -- an empty variable, an empty literal and an empty expression alike -- and nothing is assigned. | 3 | ✓ | ✓ |
| **R-ASC-TYPE** A number as the argument is error 13 (Type mismatch), and so is assigning the result to a string variable: the result is a number. | 2 | ✓ | ✓ |
| **R-ASC-OWNERR** An argument that fails to compute raises its own error (1/0: error 11). | 1 | ✓ | ✓ |
| **R-ASC-SYNTAX** No argument, a second argument, or no closing parenthesis is error 2 (Syntax error). | 3 | ✓ | ✓ |
| **R-ASC-FORMS** Spaces before the parenthesis and around the argument are allowed, and the argument may be any string expression: ASC(T$+S$) is the code of T$'s first character, ASC("abc") (a literal in the program text) 97. | 6 | ✓ | ✓ |
| **R-ASC-KEEP** The source strings are left as they were, in every case, error or not (S$ and T$ read back after every case: length, first and last byte, the sum and the sum of position x byte). | 55 | ✓ | ✓ |

<!-- RULES END -->

## Open (not measured)

- [A] Direct mode: every case ran inside a program.
- [A] An argument's own error was measured with one kind (`1/0`, error 11); that any error of the argument wins is assumed.
- [A] Which work-area cells the call writes (the RAM-usage rung, [`kwram_full.out`](../../evidence/kwram_full.out)).
- [A] The sources kept (R-ASC-KEEP) are compared by their digest -- length, first and last byte, the sum and the sum of position x byte -- not byte for byte, and not by where they lie: a string's address is not kept by BASIC itself (garbage collection moves strings), so it is not a rule.
- [A] The result's numeric TYPE: it is assigned to a double variable, so whether the function returns an integer is not seen; only its value is.

## What we found, and how

- **`ASC("")` printed a silent `0`** where the VG-8020 raises error 5 (fixed
  2026-07-17, in the follow-up to the string-heap work). It now raises
  `Illegal function call` through the same deferred-error path the math
  functions use: [spec-basic-arrays-slice4a-string-heap.md](../spec-basic-arrays-slice4a-string-heap.md).
- **`ASC("")` was reported a moment late** (fixed 2026-10-27, D-DEFERRSTUDY):
  the error was noted and the rest of the expression ran first; in
  `A=ASC("")+USR(0)` the `USR` call ran here and not on the VG-8020. It is now
  raised at once, as there
  ([`deferr_side_run.out`](../../evidence/deferr_side_run.out)).
- **`ASC(5)` said `Syntax error`** where the reference says `Type mismatch`
  (fixed the same day, 2026-07-17). `LEN` and `VAL` share the code and were
  fixed with it.
- **A failing argument was reported as a type mismatch** (fixed 2026-08-29,
  D-STRTM). The type mismatch used to be armed before the argument was looked
  at, so a division by zero inside it was never reported. Now the argument is
  evaluated first. The measured row is on `LEN`, which shares this code:
  [spec-basic-strtm.md](../spec-basic-strtm.md).
- **Deep nesting crashed.** `LEN(CHR$(ASC(…)))` twelve levels deep crashed
  zerobas, while the references go 32 deep (fixed 2026-09-12, D-SPMERGE).
- **A space before the parenthesis** was checked when the string functions
  were found to reject it (D-NUMSPACE, 2026-09-09): `ASC ("A")` already worked
  on all three machines
  ([`numspace_run.out`](../../evidence/numspace_run.out)).

## Where it lives

`fn_asc` in [basic/str-engine.asm](../../basic/str-engine.asm). The argument in its brackets is worked out by `ev_f_ff` in [basic/expr.asm](../../basic/expr.asm),
as for every function of one argument.
`LEN`, `ASC` and `VAL` look at it through `fn_str`, which refuses a number. The empty-string error is `ev_f_ifc` in
[basic/expr.asm](../../basic/expr.asm).

## Tests that cover it

- `make kwsweep` — the everyday row (`ASC("A")`) and the error rows for
  {2, 5, 13}.
- `make string-acceptance` — `ASC("Z")` among the core string verbs.
- `make str-domain-acceptance` — `ASC("")` is its control row for an error
  raised deep inside an expression.
- `make parennest-acceptance` — `LEN(CHR$(ASC(…)))` nested 4 to 16 deep.
- `make kwram` — the RAM-usage comparison.
