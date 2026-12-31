<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `RESUME` — leave an error handler and carry on

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

`RESUME` ends an `ON ERROR GOTO` handler and tells BASIC where to continue: at the statement that failed (to try it
again), at the statement after it, or at a line you name. It is the other half of `ON ERROR GOTO`, which is why that
statement is described here too.

## Syntax

```
RESUME
RESUME 0
RESUME NEXT
RESUME <line number>
```

## Details

- **`RESUME` and `RESUME 0` run the failing statement again**, from its start.
  The handler is expected to have fixed the cause first; if it has not, the
  same error happens again.
- **Leftover text behind a statement is a failing statement of its own.** In `10 A=A+1 B=2` the first part is done, then comes `Syntax error`;
  `RESUME` tries the leftover text again and does not add 1 once more ([measured](../../probes/basic/answers/resumetail.out)).
- **`RESUME NEXT` continues with the statement after the failing one** — on
  the same line if the failing statement was followed by `:`, otherwise on the
  next line. A `:` inside a string in the failing statement does not confuse it.
  When the failing statement was the last one of the program — or of a line
  typed at the prompt, with a program's `ON ERROR GOTO` still set — the run
  simply ends and `Ok` appears.
- **`RESUME <line>` continues at the start of that line.** If the line is not there, it is `Undefined line number` (error 8) in the handler's own line,
  and not caught.
- **Open loops and subroutines stay open** through an error and its `RESUME`, but not after two errors: `Out of memory`, and the `Overflow` of a `NEXT`. After these every `GOSUB` and `FOR` is gone ([measured](../../probes/basic/answers/flowedges.bas)).
- **Every `RESUME` sets `ERR` back to 0 but leaves `ERL` alone**: read after
  the `RESUME`, they give `0` and the line that failed.
- **`RESUME` with no error to resume from** is `RESUME without error` (error 22). It switches `ON ERROR GOTO` off, so a handler gets neither this error nor a later one ([measured](../../probes/programs/random_direct.py)).
  A [`CLEAR`](CLEAR.md) or `MAXFILES=` in the handler, a program line typed or deleted after a `STOP` in it, and `NEW` also leave no error to resume from.
- **A handler that runs off the end of the program without `RESUME`** stops with
  `No RESUME` (error 21), naming the *last line that ran* — not the handler's
  first line — and `ERL` becomes that line. A handler that ends with `END`
  instead stops quietly.
- **An error inside the handler, before its `RESUME`,** is not caught again:
  the program stops with that second error's message.
- **`STOP` inside a handler keeps the handler open**; `CONT` carries on inside
  it, and its `RESUME` still works.

### `ON ERROR GOTO`

- **`ON ERROR GOTO <line>`** arms a handler; any later error jumps to that line.
  An undefined line is `Undefined line number` (error 8) when the statement
  runs, not when the error happens.
- **`ON ERROR GOTO 0`** disarms it — and, executed *inside* an active handler,
  it also re-raises the error that entered the handler, untrapped, with the
  original code and the original line. This is how a handler hands an error it
  does not want back to BASIC.
- **`ON ERROR GOTO` with nothing after it** is the same as `ON ERROR GOTO 0`.
- **`ON ERROR GOTO <line>` inside a handler** simply arms the new line and
  carries on.
- **A non-number after `GOTO`** (`ON ERROR GOTO A`) reads as no line, so it is `ON ERROR GOTO 0`: inside a handler it re-raises the original error. Outside a handler it is an untrapped
  Syntax error, because the statement does not end there.
- **The handler is disarmed** whenever the variables are cleared: `RUN`, `NEW`,
  `CLEAR` (and `MAXFILES`), and editing any program line.

## Example

```
10 ON ERROR GOTO 90
20 B=-1
30 A=SQR(B):PRINT "SQR";A
40 ERROR 7:PRINT "after"
50 ERROR 9
60 PRINT "not run"
70 PRINT "line 70":END
90 PRINT "Error";ERR;"in";ERL
100 IF ERR=5 THEN B=9:RESUME
110 IF ERR=7 THEN RESUME NEXT
120 RESUME 70
RUN
Error 5 in 30
SQR 3
Error 7 in 40
after
Error 9 in 50
line 70
```

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_resume.out)).

The first error is repaired and retried (`SQR(9)` is 3), the second is
skipped, and the third jumps over line 60.

## Differences from the reference

- **`RESUME NEXT` after leftover text that is a number.** After `20 X=(1)10`, with `90 N=1:RESUME NEXT`, the VG-8020 goes on inside the handler, behind its
  last number, and says `RESUME without error in 20`; zerobas goes on after line 20's statement ([measured](../../evidence/resume_contxt.out)). A handler
  without a number in it, and any other error, is the same on both.

## On MSX2, MSX2+ and turbo R

The same: 4 short programs give the VG-8020's answers on the NMS 8250, FS-A1WSX and FS-A1GT too ([results](../../evidence/genlist_probe.out)).
The longer lists of cases on this page were measured on MSX1 only.

## Related concepts

- [Errors](../concepts/errors.md) — codes, messages and `ON ERROR`

## In zerobas

`ex_resume` in [basic/interp.asm](../../basic/interp.asm). `RESUME NEXT` finds the end of the failing statement with `skip_stmt_tail`, as `GOSUB` does. `ON ERROR
GOTO` is `ex_on_error` in [basic/onerror.asm](../../basic/onerror.asm).

The tests are `make error-trap-acceptance onerr0-acceptance resnext-acceptance resnextend-acceptance kwsweep statesweep-acceptance`.

## Not measured

- How deep a handler may nest `GOSUB` and `FOR` of its own.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/resume_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/resume_rules.py --write` -->

**4 rules; 4 hold on the reference. Of the 343 recorded outputs (each case's normalised screen (prompts as <prompt>, the echo of the typed lines, the output, the messages)): 343 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. Where it goes on

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-RESUME-FORMS** RESUME and RESUME 0 run the failing statement again (the handler having fixed the cause); RESUME NEXT runs the statement after it -- on the same line after a `:`, else the next line; a `:` inside a string does not count; RESUME n goes to line n, and a missing n is error 8 in the handler's line, untrapped, and a non-number (`RESUME A`) error 2 there. RESUME with no error is error 22 (RESUME without error). RESUME NEXT after the program's -- or a typed line's -- last statement simply ends the run; RESUME and RESUME n work for an error typed at the prompt too (retry, or a jump into the program). Statements after RESUME on its line never run. | 14 | ✓ | ✓ |

#### 2. The handler

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-RESUME-HANDLER** A handler is entered by any error while it is armed and none is active -- one typed at the prompt too (RESUME NEXT then goes on along the typed line), and after an earlier handler ended with END; NOT RESUME's own error, and not an error inside the active handler (that one stops the program). After RESUME the handler catches the next error again. A handler that runs off the end of the program stops with `No RESUME` in the last line that ran (ERR 21, ERL that line). Any untrapped stop -- No RESUME, an error inside the handler -- finishes the handler: a typed RESUME is then error 22. RUN inside it clears it. | 11 | ✓ | ✓ |
| **R-RESUME-FRAMES** RESUME leaves the GOSUB / FOR stack as it is: an error inside a subroutine RESUMEs NEXT and the RETURN still works; a GOSUB made in the handler outlives the handler's RESUME (a later RETURN goes back into the handler); a FOR opened in the handler is found by a NEXT after RESUME (which then runs the handler's RESUME again: error 22); an error in a FOR body RESUMEs inside the loop. | 4 | ✓ | ✓ |

#### 3. ON ERROR GOTO

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-RESUME-ONERROR** ON ERROR GOTO n arms line n -- a missing n is error 8 at once; ON ERROR GOTO 0 disarms, and so does a non-number after GOTO (`ON ERROR GOTO A` is GOTO 0). Inside the active handler, GOTO 0 re-raises the error that entered it -- untrapped, with its own line, and with the failing statement as CONT's resume point; it is a re-raise, not a re-run (a fixed cause still stops). GOTO n there arms n for the next error. ON ERROR GOTO acts on its number FIRST and checks the rest after: `ON ERROR GOTO A` outside a handler is error 2 with the trap already off, untrapped. | 10 | ✓ | ✓ |

<!-- RULES END -->

### The runs

One probe, [`probes/basic/spec/kerr.py`](../../probes/basic/spec/kerr.py). A probe that records into RAM
catches every error with ON ERROR / RESUME NEXT -- the keywords under test -- so this one reads the SCREEN, as
[`kstop.py`](../../probes/basic/spec/kstop.py) does: each case starts with `NEW` and `CLS`, types a short program and
the commands it names, and keeps the normalised screen (the prompt read as one token). The model is kstop's small BASIC ([`kstop_model.py`](../../probes/basic/spec/kstop_model.py)),
ONE interpreter for every screen-reading keyword probe: it types each case and predicts the WHOLE screen, every prompt
included. Run file [`evidence/KER_run1.out`](../../evidence/KER_run1.out) (JSON, 2026-11-25).
- **[KER FX *i*]** (RESUME), the lines typed after NEW / CLS:
  19: `10 ON ERROR GOTO 100` / `20 D=0` / `30 X=1/D:PRINT "[";X;"]":END` / `100 D=1:RESUME` / `RUN`
  20: `10 ON ERROR GOTO 100` / `20 D=0` / `30 X=1/D:PRINT "[";X;"]":END` / `100 D=1:RESUME 0` / `RUN`
  21: `10 ON ERROR GOTO 100` / `20 X=1/0:PRINT "[B]"` / `30 PRINT "[C]":END` / `100 RESUME NEXT` / `RUN`
  22: `10 ON ERROR GOTO 100` / `20 X=1/0` / `30 PRINT "[C]":END` / `100 RESUME NEXT` / `RUN`
  23: `10 ON ERROR GOTO 100` / `20 PRINT ":";1/0:PRINT "[B]":END` / `100 RESUME NEXT` / `RUN`
  24: `10 ON ERROR GOTO 100` / `20 X=1/0` / `30 PRINT "[C]"` / `40 PRINT "[D]":END` / `100 RESUME 40` / `RUN`
  25: `10 ON ERROR GOTO 100` / `20 X=1/0` / `100 RESUME 99` / `RUN`
  26: `10 RESUME` / `RUN`
  27: `10 ON ERROR GOTO 100` / `20 X=1/0` / `30 PRINT "[C]"` / `100 PRINT "[H]"` / `RUN`
  28: `10 ON ERROR GOTO 100` / `20 X=1/0` / `30 PRINT "[C]"` / `100 PRINT "[H]"` / `RUN` / `PRINT ERR;ERL`
  29: `10 ON ERROR GOTO 100` / `20 X=1/0:PRINT "[B]":END` / `100 Y=1/0:RESUME NEXT` / `RUN`
  30: `10 ON ERROR GOTO 100` / `20 X=1/0:PRINT "[B]":END` / `100 ON ERROR GOTO 0` / `RUN`
  31: `10 ON ERROR GOTO 999` / `20 PRINT "[B]"` / `RUN`
  32: `10 ON ERROR GOTO 100` / `20 ON ERROR GOTO 0` / `30 X=1/0:PRINT "[B]"` / `100 PRINT "[H]":RESUME NEXT` / `RUN`
  33: `10 ON ERROR GOTO 100` / `20 X=1/0:PRINT "[B]":END` / `100 PRINT "[H]":ON ERROR GOTO 200:RESUME NEXT` / `200 PRINT "[I]":RESUME NEXT` / `RUN`
  34: `10 ON ERROR GOTO 100` / `20 X=1/0:PRINT "[B]":END` / `100 ON ERROR GOTO A` / `RUN`
  35: `10 ON ERROR GOTO 100` / `20 X=1/0:Y=1/0` / `30 PRINT "[";ERR;"]":END` / `100 PRINT "[H]";ERR;:RESUME NEXT` / `RUN`
  36: `10 ON ERROR GOTO 100` / `20 END` / `100 PRINT "[H]":RESUME NEXT` / `RUN` / `PRINT 1/0:PRINT "[T]"`
  37: `10 ON ERROR GOTO 100` / `20 X=1/0` / `30 PRINT "[C]":END` / `100 PRINT "[H]":RUN 30` / `RUN` / `RESUME`
  38: `10 ON ERROR GOTO 100` / `20 X=1/0` / `100 PRINT "[H]":END` / `RUN` / `PRINT 1/0:PRINT "[T]"`
  39: `10 ON ERROR GOTO 100` / `20 END` / `100 PRINT "[H]":END` / `RUN` / `RESUME`
- **[KER FY *i*]** (RESUME, goldfish pass 1), the lines typed after NEW / CLS:
  0: `10 ON ERROR GOTO 100` / `20 X=1/0` / `100 PRINT "[H]"` / `110 PRINT "[I]"` / `RUN` / `PRINT ERR;ERL`
  1: `10 ON ERROR GOTO 100` / `20 X=1/0:Y=1/0:PRINT "[B]":END` / `100 PRINT "[H]":ON ERROR GOTO 200:RESUME NEXT` / `200 PRINT "[I]":RESUME NEXT` / `RUN`
  2: `10 ON ERROR GOTO 100` / `20 X=1/D:PRINT "[B]":END` / `100 D=1:ON ERROR GOTO 0` / `RUN`
  9: `10 ON ERROR GOTO 100` / `20 X=1/0` / `30 PRINT "[C]"` / `100 PRINT "[H]"` / `RUN` / `RESUME NEXT`
  10: `10 ON ERROR GOTO 100` / `20 X=1/0:PRINT "[B]":END` / `100 Y=1/0:RESUME NEXT` / `RUN` / `RESUME NEXT`
  11: `10 ON ERROR GOTO 100` / `20 GOSUB 50:PRINT "[R]":END` / `50 X=1/0:PRINT "[S]":RETURN` / `100 RESUME NEXT` / `RUN`
  12: `10 ON ERROR GOTO 100` / `20 X=1/0:PRINT "[B]"` / `30 RETURN` / `100 GOSUB 200:PRINT "[X]":END` / `200 RESUME NEXT` / `RUN`
  13: `10 ON ERROR GOTO 100` / `20 X=1/0` / `30 NEXT:PRINT "[N]"` / `100 FOR I=1 TO 2:RESUME NEXT` / `RUN`
  14: `10 ON ERROR GOTO 100` / `20 FOR I=1 TO 3:X=1/0:PRINT I;:NEXT` / `30 PRINT "[E]":END` / `100 RESUME NEXT` / `RUN`
  15: `10 ON ERROR GOTO 30` / `20 GOTO 40` / `30 RESUME NEXT` / `40 X=1/0` / `RUN`
  16: `10 ON ERROR GOTO 100` / `20 END` / `100 PRINT "[H]";:RESUME NEXT` / `RUN` / `PRINT "[A]";:X=1/0`
  17: `10 ON ERROR GOTO 100` / `20 END` / `100 D=1:RESUME` / `RUN` / `D=0:PRINT 1/D:PRINT "[T]"`
  18: `10 ON ERROR GOTO 100` / `20 END` / `30 PRINT "[C]":END` / `100 RESUME 30` / `RUN` / `PRINT 1/0:PRINT "[T]"`
  20: `10 ON ERROR GOTO 100` / `20 X=1/0:PRINT "[B]":END` / `100 RESUME NEXT:PRINT "[Z]"` / `RUN`
  21: `10 ON ERROR GOTO 100` / `20 X=1/0:PRINT "[B]":END` / `100 RESUME A` / `RUN`
  22: `10 ON ERROR GOTO 100` / `20 ON ERROR GOTO` / `30 X=1/0` / `100 PRINT "[H]":RESUME NEXT` / `RUN`
  23: `10 ON ERROR GOTO 100` / `20 ON ERROR GOTO A` / `30 X=1/0` / `100 PRINT "[H]":RESUME NEXT` / `RUN`
  28: `10 ON ERROR GOTO 100` / `20 X=1/0:PRINT "[B]":END` / `100 ON ERROR GOTO 0` / `RUN` / `PRINT ERR;ERL` / `CONT`
