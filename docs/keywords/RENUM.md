<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no run=RENUM answers="LIST|RENUM 100,20,5|LIST|RENUM 10,,0" -->

# `RENUM` — renumber the program

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

`RENUM` gives the program's lines new, evenly spaced numbers and rewrites every `GOTO`, `GOSUB`, `THEN`, `RESTORE` and
other line reference to match. It is an editor command, normally typed at the prompt.

## Syntax

```
RENUM [<new start>][,[<old start>][,<increment>]]
```

All three are optional. The defaults: new start 10, increment 10, and
renumbering begins at the program's first line. `.` may stand for either line
number.

## Details

- **`RENUM`** makes the lines 10, 20, 30, …; **`RENUM 100`** makes them 100,
  110, 120, ….
- **`RENUM 100,30`** renumbers only from the old line 30 onwards; lines below
  30 keep their numbers. A line 30 need not exist: then it starts at the next one ([measured](../../evidence/typededit_probe.out)). **`RENUM 100,,5`** sets the increment.
- **An absent new start is 10**, also in the comma forms: `RENUM ,,5` starts at
  10. (`AUTO ,7` starts at 0 — the sibling verb answers the same question the
  other way; see [`AUTO`](AUTO.md).)
- **Every line reference is rewritten**: `GOTO`, `GOSUB`, `RESTORE`, `THEN`,
  `ELSE`, `RESUME`, `RETURN`, every number in the lists of `ON … GOTO`, `ON … GOSUB` and `ON KEY GOSUB` and its kind, `RUN`, `LIST`, `LLIST`, `DELETE`, `AUTO`, `RENUM`, the number compared with `ERL`
  (`IF ERL=30`, but not `IF 30=ERL` ([measured](../../evidence/typededit_probe.out))), and references in
  lines that were not themselves renumbered.
- **Only real references are touched.** A number inside a string, a `DATA` or
  `REM` text, or a `&H` constant is left alone.
- **A reference to a line that does not exist is reported, not refused.**
  `RENUM` prints `Undefined line 77 in 3` — the target, then the containing
  line's **old** number — once per such reference, and renumbers anyway. It is
  not an error: `ERR` stays 0 and `ON ERROR` does not catch it.
- **The 0 of `ON ERROR GOTO 0` is no line number.** It stays 0, also when the program
  has a line 0, and it is not reported. A 0 anywhere else, `RESUME 0` included, is a
  line like any other: without a line 0 it gives `Undefined line 0 in …`.
- **`RENUM` keeps variables and the `CONT` point** (unlike `DELETE`), and ends
  the line: in `RENUM:B=9`, `B=9` never runs. It also works as a program
  statement, and the program stops after it.

| you type | you get |
|---|---|
| `RENUM 10,,0` (increment 0) | error 5, `Illegal function call`, nothing changed |
| new numbers that would not stay above the lines left alone (`RENUM 20,30` on 10, 20, 30) | error 5, nothing changed |
| new numbers that would pass 65529 | error 5, nothing changed |
| a typed number past 65529 (`RENUM 65530`) | error 2, `Syntax error` |
| four arguments (`RENUM 10,1,10,7`) | error 2, `Syntax error` |

## Example

```
1 PRINT "A"
2 GOTO 1
3 GOSUB 77
RENUM
Undefined line 77 in 3
LIST
10 PRINT "A"
20 GOTO 10
30 GOSUB 77
RENUM 100,20,5
Undefined line 77 in 30
LIST
10 PRINT "A"
100 GOTO 10
105 GOSUB 77
RENUM 10,,0
Illegal function call
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_renum.out)).

## Differences from the reference

- **Two numbers with only a space between them**, `10 GOTO 57000 30`, when both lines exist: the originals leave the first number as it is and renumber the second;
  zerobas renumbers both. The second number does nothing: `GOTO` jumps to the first.

## On MSX2, MSX2+ and turbo R

The same: 10 short programs give the VG-8020's answers on the NMS 8250, FS-A1WSX and FS-A1GT too ([results](../../evidence/genlist_probe.out)).
The longer lists of cases on this page were measured on MSX1 only.

## Related concepts

- [Program text](../concepts/program-text.md) — how a typed line becomes a program line

## In zerobas

- `ex_renum` in [basic/renum.asm](../../basic/renum.asm)
  ([writes to the program](../../evidence/linestore_probe.out)). First the checks. Then every line number behind `GOTO` and its like
  becomes the address of its line, the form a jump leaves behind anyway; one that is not there is reported and stays. Then the lines get their
  new numbers, and last the addresses become numbers again, which are now the new ones.
- `prg_refs` in [basic/linerefs.asm](../../basic/linerefs.asm) changes the numbers, and also serves `SAVE` and every edit.
- The design notes are in [spec-basic-editverb.md](../archive/spec-basic-editverb.md).

The tests are `make editverb-acceptance kwsweep statesweep-acceptance`.

## Not measured

- `RENUM` of a program so full that the new numbers do not fit in memory.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/renum_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/renum_rules.py --write` -->

**4 rules; 4 hold on the reference. Of the 92 recorded outputs (each case's normalised screen (prompts as <prompt>, the echo of the typed lines, the output, the messages)): 92 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The new numbers

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-RENUM-NUMBERS** RENUM makes the lines 10, 20, ...; RENUM n starts at n; RENUM n,old renumbers only from the old line `old` on; an absent new start is 10, also in the comma forms (RENUM ,,5: 10, 15). | 4 | ✓ | ✓ |

#### 2. References

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-RENUM-REFS** Every line reference is rewritten -- GOTO, GOSUB, RESTORE, every number of an ON ... GOTO list -- but not a number inside a string or a REM. A reference to a missing line is reported (`Undefined line 77 in 5`: the target, then its line's OLD number), left as it is, and the renumbering goes on: no error. The 0 of `ON ERROR GOTO 0` is no line: it stays 0 and is not reported. | 2 | ✓ | ✓ |

#### 3. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-RENUM-CHECK** An increment of 0, or new numbers that would not stay above the lines left alone, is error 5, and nothing changes. | 2 | ✓ | ✓ |
| **R-RENUM-KEEPS** RENUM is not an edit of the variables: they and the CONT point survive it (CONT goes on in the renumbered line). | 1 | ✓ | ✓ |

<!-- RULES END -->

### The runs

One probe, [`probes/basic/spec/klist.py`](../../probes/basic/spec/klist.py): it reads the SCREEN, as
[`kstop.py`](../../probes/basic/spec/kstop.py) does -- each case starts with `NEW` and `CLS`, types a short program
and the commands it names, and keeps the normalised screen (the prompt read as one token; a listed line longer than 37 characters wraps). The model is kstop's small BASIC
([`kstop_model.py`](../../probes/basic/spec/kstop_model.py)), the one interpreter for every screen-reading keyword
probe. Run file [`evidence/KNL_run1.out`](../../evidence/KNL_run1.out) (JSON, 2026-11-25).
- **[KNL FX *i*]** (RENUM), the lines typed after NEW / CLS:
  30: `5 GOTO 9` / `7 PRINT "X"` / `9 PRINT "Y"` / `RENUM` / `LIST`
  31: `5 GOTO 9` / `7 PRINT "X"` / `9 PRINT "Y"` / `RENUM 100` / `LIST`
  32: `10 PRINT "A"` / `20 PRINT "B"` / `30 GOTO 20` / `RENUM 100,20` / `LIST`
  33: `5 PRINT "A"` / `7 PRINT "B"` / `RENUM ,,5` / `LIST`
  34: `5 GOTO 77` / `RENUM` / `LIST`
  35: `5 PRINT "GOTO 7":REM 9` / `7 RESTORE 7:GOSUB 7:ON 1 GOTO 7,5` / `RENUM` / `LIST`
  36: `10 PRINT "A"` / `RENUM 10,,0` / `LIST`
  37: `10 PRINT "A"` / `20 PRINT "B"` / `30 PRINT "C"` / `RENUM 20,30` / `LIST`
  38: `10 A=5:STOP` / `20 PRINT A` / `30 REM` / `RUN` / `RENUM 100` / `CONT`
