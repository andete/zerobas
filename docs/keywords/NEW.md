<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no answers="NEW|LIST|PRINT A" -->

# `NEW` — erase the program and its variables

> **Compared with the real machines:** no difference known.

## Summary

`NEW` erases the stored program and every variable, so you can start typing a
new program. It is usually typed at the prompt, but it is also a legal
statement inside a program. zerobas behaves like the Philips VG-8020 in every
case we have measured.

## Syntax

```
NEW
```

No arguments, ever.

## Details

- **The program and all variables go**, arrays and strings included, and an
  `ON ERROR` handler is switched off.
- **The string-space size set by `CLEAR` stays**: after `CLEAR 500` and `NEW`,
  `FRE("")` still reads 500.
- **Inside a running program `NEW` erases the program and stops**, with no
  error. The rest of the line, and anything after it, never runs.
- **Anything after `NEW` is `Syntax error`** (error 2) — `NEW 1`, `NEW "A"` —
  and then **nothing is erased**.

The whole set of errors `NEW` can raise is {2}, the same on both machines.

## Example

```
10 ON ERROR GOTO 50
20 A=5:NEW 1
30 PRINT "Kept";A
40 END
50 PRINT "Error";ERR:RESUME NEXT
RUN
Error 2
Kept 5
NEW
LIST
PRINT A
 0
```

`NEW 1` is refused and erases nothing, so the program carries on; the plain
`NEW` typed afterwards erases it, and `LIST` shows nothing.

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_new.out`](../../evidence/kwdoc_new.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

None known.

## On MSX2, MSX2+ and turbo R

The same. All 2 checks of `NEW` in the keyword list give the VG-8020's answer on the NMS 8250, FS-A1WSX and FS-A1GT too
([`genlist_probe.out`](../../evidence/genlist_probe.out)). The longer lists of cases on this page were measured on MSX1 only.

## Related concepts

- [Program text](../concepts/program-text.md) — how a typed line becomes a program line
- [Variables](../concepts/variables.md) — names, types, arrays, and where they live

## The specification

> **Spec:** DRAFT 1 (2026-11-25) — 6 cases measured on the Philips VG-8020 (BASIC's reference) and on
> zerobas, by typed BASIC ([`klist.py`](../../probes/basic/spec/klist.py), with NEW's, LIST's, DELETE's and RENUM's
> cases together; it reads the screen); every rule is executable, every recorded output is read by one,
> and every rule is pinned by a control of its own. Not yet reviewed ([the keyword plan](spec-plan.md)).

Reference: the Philips VG-8020's MSX BASIC. Ours: zerobas on the diskless machine
(`zerobas_MSX1_EU`).

**How to read the rules below.** Every rule is a sentence AND a check
([`probes/basic/spec/new_rules.py`](../../probes/basic/spec/new_rules.py), loader in
[`klist_model.py`](../../probes/basic/spec/klist_model.py), run by
[`tools/spec_rules.py`](../../tools/spec_rules.py); [docs/spec-method.md](../spec-method.md) §3a,
[the keyword plan](spec-plan.md)) over the measured cases it names.
- **reference:** ✓ means the check holds on EVERY case it selects of the VG-8020's run.
- **zerobas:** the cases where zerobas fails it, which are its differences.

The tables are generated from the checks, so a sentence here cannot say more than the data does. The check is the
whole interpreter; what pins a rule's SENTENCE is its controls -- each rule has at least one rival law that is false
on its own cases.

**Evidence.** One probe, [`probes/basic/spec/klist.py`](../../probes/basic/spec/klist.py): it reads the SCREEN, as
[`kstop.py`](../../probes/basic/spec/kstop.py) does -- each case starts with `NEW` and `CLS`, types a short program
and the commands it names, and keeps the normalised screen (the prompt -- "Ok" there, "ZB" here, a deliberate
difference -- read as one token; a listed line longer than 37 characters wraps). The model is kstop's small BASIC
([`kstop_model.py`](../../probes/basic/spec/kstop_model.py)), the one interpreter for every screen-reading keyword
probe. Run file [`evidence/KNL_run1.out`](../../evidence/KNL_run1.out) (JSON, 2026-11-25).
- **[KNL FX *i*]** (NEW), the lines typed after NEW / CLS:
  0: `10 PRINT "A"` / `NEW` / `LIST`
  1: `10 A=5` / `RUN` / `NEW` / `PRINT A`
  2: `10 CLEAR 500` / `RUN` / `NEW` / `PRINT FRE("")`
  3: `10 PRINT "A":NEW:PRINT "B"` / `20 PRINT "C"` / `RUN` / `LIST`
  4: `10 PRINT "A"` / `NEW 1` / `LIST`
  5: `10 ON ERROR GOTO 90` / `20 END` / `90 PRINT "[H]":END` / `RUN` / `NEW` / `PRINT 1/0`

**Controls** ([`klist_controls.py`](../../probes/basic/spec/klist_controls.py)): each changes ONE law of the
interpreter and runs over the reference's cases: “NEW inside a program goes on” is FALSE on 1 of the 5 cases R-NEW-ERASE selects (e.g. KNL FX 3); “NEW takes the string space back to 200” is FALSE on 1 of the 5 cases R-NEW-ERASE selects (e.g. KNL FX 2); “NEW with an argument erases, then errors” is FALSE on 1 of the 1 cases R-NEW-ERRORS selects (e.g. KNL FX 4).

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/new_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/new_rules.py --write` -->

**2 rules; 2 hold on the reference. Of the 51 recorded outputs (each case's normalised screen (prompts as <prompt>, the echo of the typed lines, the output, the messages)): 51 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. Erasing

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-NEW-ERASE** NEW erases the program and the variables and switches ON ERROR off; the string-space size stays. Inside a running program it erases the program and stops, with no error. | 5 | ✓ | ✓ |

#### 2. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-NEW-ERRORS** Anything after NEW is error 2, and then nothing is erased. | 1 | ✓ | ✓ |

<!-- RULES END -->

## Open (not measured)

- [A] NEW with open files; NEW inside a GOSUB or an error handler.

## What we found, and how

- **`NEW` left open files open** (fixed 2026-12-24). On both references it
  closes them; here a disk file open for output lost what was written to it
  ([`devcart_probe.out`](../../evidence/devcart_probe.out)).
- **`NEW` inside a program was a `Syntax error`** (fixed 2026-09-12,
  D-NEWSTMT). zerobas only recognised `NEW` as a word typed at the prompt; a
  program that reached it failed. Before fixing it, the VG-8020 was asked what
  happens *after* a program's `NEW`: it erases the program and stops, so a fix
  that merely stopped raising the error would have kept running erased text
  ([readings](../../evidence/kwdrain_newdefect.out)). The fix also removed
  the separate prompt-only path, so one implementation now serves both.
- **`NEW 1` erased the program** (fixed 2026-09-28, D-NEWARG). The VG-8020
  says `Syntax error` and keeps the program; zerobas erased it — a typo after
  `NEW` lost your work. The check now comes before anything is cleared
  ([before](../../evidence/newarg_before.out),
  [after](../../evidence/newarg_after.out)).
- **Which resets belong to `NEW` was measured, not assumed** (2026-07-29). The
  `ON ERROR` handler is switched off exactly when the variables are cleared —
  by `RUN`, `NEW`, `CLEAR`, `MAXFILES` and every program edit — and zerobas
  keeps that rule in one place for all of them.

## Where it lives

`ex_new` in [basic/program.asm](../../basic/program.asm): it checks that
nothing follows, then calls `clear_vars`
([basic/vars.asm](../../basic/vars.asm)) and `new_prog`, and stops the run.

## Tests that cover it

- `make unit-test` — `tests/test_statements.py` runs `NEW` inside a program,
  and a deliberately broken build fails it with the old `Syntax error`.
- `make kwsweep` — the everyday row (a program that reaches `NEW` stops
  cleanly) and the error row for {2}.
- `make kwram` — the RAM-usage comparison.
