<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `CLEAR` — reset the variables, and size the string space

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

`CLEAR` throws away every variable and array, and can at the same time set the size of the string space (where string
values are kept) and the highest memory address BASIC may use.

## Syntax

```
CLEAR [<string space>[,<memory top>]]
```

## Details

- **All variables and arrays are cleared**, and `DEF FN` definitions with them.
- **Every open `GOSUB` and `FOR` is forgotten.** A `RETURN` after a `CLEAR` in a subroutine is `RETURN without GOSUB` ([measured](../../probes/basic/answers/flowedges.bas)).
- **`DEFINT`, `DEFSTR` and the like are forgotten**, and the traps of `ON INTERVAL` and its kind are off ([measured](../../probes/basic/answers/clear_order.out)).
- **An `ON ERROR` handler is switched off** by a `CLEAR` that succeeds, so set
  it up after the `CLEAR`.
- **The next `READ` starts from the first `DATA` again.**
- **The program keeps running** after a `CLEAR` inside it.
- **A stopped program cannot be continued** after a `CLEAR` typed at the
  prompt: `CONT` says `Can't CONTINUE`.
- **`CLEAR n` sets the string space to exactly `n` bytes**: `FRE("")` reads
  `n` afterwards. The size at start-up is 200. A bare `CLEAR`, `NEW` and `RUN`
  keep whatever size was set last.
- **`CLEAR n,top`** also moves the top of BASIC's memory to `top` (it must lie
  between &H8000 and &HF380 and leave room for the program, its string space
  and the file blocks); moving the top does not change the string-space size.
- **How much room it wants**: `top` − 2 − 267 × (`MAXFILES` + 1) − `n` must lie
  at least 160 bytes above the program's end.
- **A refused `CLEAR` changes no values**: the variables, the handler and the old
  string-space size all stay, and open files stay open. Only when the reason
  is `Out of memory` are the open `GOSUB`s and `FOR`s gone.
- **A `CLEAR` that succeeds closes every open file**, on a machine without a disk too.
- **In an error handler `CLEAR` ends the handler**, and so does `MAXFILES=`: a new `ON ERROR GOTO` and the traps work again, and a `RESUME` is
  `RESUME without error` ([measured](../../probes/basic/answers/clearinhandler.bas)).

| you write | you get |
|---|---|
| `CLEAR -1` | 5 `Illegal function call` |
| `CLEAR 70000` | 6 `Overflow` |
| `CLEAR 30000` (more than there is) | 7 `Out of memory` |
| `CLEAR "A"`, `CLEAR 200,"A"` | 13 `Type mismatch` |
| `CLEAR 200,&H7000` (below &H8000), `CLEAR 200,65535` | 5 `Illegal function call` |
| `CLEAR 200,&H8050` (no room left for the program) | 7 `Out of memory` |
| `CLEAR 200,` | 24 `Missing operand` |
| `CLEAR,`, `CLEAR ,&HD000` | 2 `Syntax error` |
| anything after the last argument: `CLEAR 1,2,3`, `CLEAR 200,&HF000,3`, `CLEAR 200 X` | 2 `Syntax error`, before a bad value is reported and before anything is cleared; only an error in reading an argument (`Overflow`, a string: `CLEAR "A",1,2` is 13) and a negative first argument come first |

## Example

```
10 A=5:CLEAR 300
20 PRINT A;FRE("")
30 ON ERROR GOTO 60
40 CLEAR -1
50 PRINT FRE(""):END
60 PRINT "Error";ERR:RESUME NEXT
RUN
 0  300
Error 5
 300
```

`FRE("")` is known once `CLEAR` has set the string space, which is why the example can print it.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_clear.out)).

## Differences from the reference

- **With a disk drive, a disk statement after a top of `&HEC00` or more gives `Disk offline` (70).** The program has the disk ROM's own memory then. The
  originals start again or hang at that point ([measured](../../evidence/clearhigh_ref.out)). After a `CLEAR` to a lower top the disk works again.
- **With a disk drive, a top from `&HE595` to `&HEBFF` counts as `&HE595`.** The disk ROM keeps a copy of the disk's FAT from there on. `FRE(0)` is lower than on the
  originals, and the disk goes on working, as there.

## On MSX2, MSX2+ and turbo R

The same: 12 short programs give the VG-8020's answers on the NMS 8250, FS-A1WSX and FS-A1GT too ([results](../../evidence/genlist_probe.out)).
The longer lists of cases on this page were measured on MSX1 only.

## Related concepts

- [Files and devices](../concepts/files-and-devices.md) — numbered channels to the disk, the tape, the screen and the printer
- [The memory map](../concepts/memory-map.md) — where BASIC keeps things in RAM
- [Strings and string space](../concepts/strings-and-string-space.md) — where string values live
- [Variables](../concepts/variables.md) — names, types, arrays, and where they live

## In zerobas

- `ex_clear` in [basic/clear.asm](../../basic/clear.asm): `clr_himem` reads the memory top, `clr_chk` checks that it leaves room, and `clr_done` clears.
- The variables are cleared by `clear_vars` in [basic/vars.asm](../../basic/vars.asm).

The tests are `make clearpool-acceptance memedge-acceptance clearclose-acceptance clearhigh-acceptance kwsweep missing-acceptance statesweep-acceptance`.

## Not measured

- A `CLEAR` typed at the prompt with a wrong argument: every case ran inside a program.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/clear_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/clear_rules.py --write` -->

**3 rules; 3 hold on the reference. Of the 129 recorded outputs (each case's normalised screen (prompts as <prompt>, the echo of the typed lines, the output, the messages)): 129 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. What it clears

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-CLEAR-RESET** CLEAR clears the variables and the GOSUB / FOR stack (a RETURN after it is error 3), switches ON ERROR off, takes READ back to the first item, and the program goes on after it. | 5 | ✓ | ✓ |

#### 2. The string space

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-CLEAR-SIZE** The string space is 200 bytes at start-up; CLEAR n makes it exactly n (FRE of an empty string reads n), also with a new top (CLEAR n,top: the size is n); a bare CLEAR keeps the last size. | 4 | ✓ | ✓ |

#### 3. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-CLEAR-ERRORS** Every argument is checked before anything changes, so a refused CLEAR leaves the variables and the handler as they were -- in this order: the size, a string 13, past 32767 6, negative 5; the top, a string 13, nothing behind the comma 24 (Missing operand); something behind the last argument 2; a top below &H8000 5; more than the memory (or than the top leaves) 7. A comma and no size is 2. | 15 | ✓ | ✓ |

<!-- RULES END -->

### The runs

One probe, [`probes/basic/spec/kdim.py`](../../probes/basic/spec/kdim.py): it reads the SCREEN, as
[`kstop.py`](../../probes/basic/spec/kstop.py) does -- each case starts with `NEW` and `CLS`, types a short program
and the commands it names, and keeps the normalised screen (the prompt read as one token). The memory-limit cases are far from the edge (`DIM A%(20000)`, `CLEAR 30000` exceed
any free memory a 32 K VG-8020 has -- `CLEAR 30000` by a few hundred bytes only), and the model's
one memory figure (29000 bytes, which the string space and the arrays share) sits between the reference's
accepted CLEAR 28000 and refused CLEAR 30000. The model is kstop's small
BASIC ([`kstop_model.py`](../../probes/basic/spec/kstop_model.py)), the one interpreter for every screen-reading keyword
probe. Run file [`evidence/KDM_run1.out`](../../evidence/KDM_run1.out) (JSON, 2026-11-25).
- **[KDM FX *i*]** (CLEAR), the lines typed after NEW / CLS:
  26: `10 A=5:CLEAR:PRINT A` / `RUN`
  27: `10 ON ERROR GOTO 90:CLEAR` / `20 X=1/0` / `90 PRINT "[H]":END` / `RUN`
  28: `10 READ A:CLEAR:READ B:PRINT A;B` / `20 DATA 1,2` / `RUN`
  29: `10 CLEAR:PRINT "[K]"` / `RUN`
  30: `10 CLEAR 500:PRINT FRE("")` / `RUN`
  31: `PRINT FRE("")`
  32: `10 CLEAR 500` / `RUN` / `CLEAR` / `PRINT FRE("")`
  33: `10 CLEAR 300,&HC000:PRINT FRE("")` / `RUN`
  34: `10 CLEAR -1` / `RUN`
  35: `10 CLEAR 70000` / `RUN`
  36: `10 CLEAR 30000` / `RUN`
  37: `10 CLEAR "A"` / `RUN`
  38: `10 CLEAR 200,&H7000` / `RUN`
  39: `10 CLEAR 200,` / `RUN`
  40: `10 CLEAR,` / `RUN`
  41: `10 A=5:ON ERROR GOTO 90:CLEAR -1` / `20 END` / `90 PRINT "[";A;"]":END` / `RUN`
- **[KDM FY *i*]** (CLEAR, goldfish pass 1), the lines typed after NEW / CLS:
  0: `10 CLEAR 32768` / `RUN`
  1: `10 CLEAR 40000` / `RUN`
  2: `10 CLEAR 65535` / `RUN`
  3: `10 CLEAR 200,&H8050` / `RUN`
  4: `10 CLEAR -1,2,3` / `RUN`
  5: `10 CLEAR 70000,2,3` / `RUN`
  6: `10 CLEAR 20000:DIM A%(6000)` / `RUN`
  7: `10 GOSUB 30:PRINT "R":END` / `30 CLEAR:RETURN` / `RUN`
