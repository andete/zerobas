<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no wait=12 -->

# `ON` — the start of eight different statements

> `ON` has no form of its own: it only ever starts one of the statements below, and each is described as that statement.
> `ON INTERVAL GOSUB`, which has no other page, is described in full here.

## Summary

`ON` is never a statement by itself. It is the first word of eight
statements, which fall into two families:

- **a choice of line** — `ON n GOTO` and `ON n GOSUB` jump to the n-th line of
  a list;
- **a trap** — `ON ERROR GOTO` and the five `ON … GOSUB` interrupt traps name a
  line to run when something happens: an error, a function key, a joystick
  button, a sprite collision, Ctrl-STOP, or a timer.

## Where each `ON` statement is described

| statement | what it does | page |
|---|---|---|
| `ON n GOTO l1,l2,…` | jump to the n-th line of the list | [`GOTO`](GOTO.md) |
| `ON n GOSUB l1,l2,…` | call the n-th line of the list as a subroutine | [`GOSUB`](GOSUB.md) |
| `ON ERROR GOTO l` | run line l when an error happens | [`RESUME`](RESUME.md), section *`ON ERROR GOTO`*; also [`ERROR`](ERROR.md), [`ERR`](ERR.md), [`ERL`](ERL.md) |
| `ON KEY GOSUB l1,…,l10` | run a line when a function key is pressed | [`KEY`](KEY.md) (`KEY(n) ON`/`OFF`/`STOP`) |
| `ON STRIG GOSUB l1,…,l5` | run a line when the space bar or a joystick button is pressed | [`STRIG`](STRIG.md) |
| `ON SPRITE GOSUB l` | run a line when two sprites collide | [`SPRITE`](SPRITE.md), section *`SPRITE ON` / `OFF` / `STOP`* |
| `ON STOP GOSUB l` | run a line instead of stopping on Ctrl-STOP | [`STOP`](STOP.md) |
| `ON INTERVAL=n GOSUB l` | run a line every n frames | this page, below |

Blanks may stand on both sides of a comma in any of these lists: `ON N GOTO 80 , 70`.

The five interrupt traps share one model: `ON … GOSUB` **arms** the trap, a
separate statement (`KEY(n) ON`, `STRIG(n) ON`, `SPRITE ON`, `STOP ON`,
`INTERVAL ON`) **enables** it, and `… OFF` disables it; the handler ends with
`RETURN`. An `ON … GOSUB` with no line number disarms the trap. `… STOP` after
`… ON` remembers one event and calls the handler after the next `… ON`; without `… ON` before it, nothing is
remembered. An event that comes after `… ON` but before the trap has a line waits for `ON … GOSUB` ([interrupts and traps](../concepts/interrupts-and-traps.md)).

## `ON INTERVAL=n GOSUB` — a timer

```
ON INTERVAL=<numeric expression> GOSUB [<line number>]
INTERVAL ON | OFF | STOP
```

`INTERVAL` is not a keyword of its own: it is stored as the keywords `INT` and `VAL` around the letters `ER`.

- **The period is exactly n frames** (screen refreshes, as `TIME`
  counts them, but a new value for `TIME` does not move the next call). `n=1` fires every frame.
- **n is converted like an address**: anything from −32768 to 65535 is
  accepted, a fraction is dropped (`2.7` gives 2; only `65535.5` becomes 65536, which counts as 0), `0` is
  `Illegal function call` (error 5), and outside that range is `Overflow`
  (error 6). A variable works: `ON INTERVAL=Q GOSUB 800`.
- **Arming is not enabling.** Nothing fires until `INTERVAL ON`.
  `INTERVAL ON` with nothing armed is accepted and does nothing.
- **`INTERVAL STOP` remembers, `INTERVAL OFF` forgets.** While stopped the
  timer keeps running; at most one missed period is held back and fires
  once `INTERVAL ON` and the statement after it have run, however many
  periods went by. That is only so when the timer was on before the first `INTERVAL STOP`.
- **The handler runs between two statements**, also in the middle of a line;
  after its `RETURN` the rest of the line runs.
- **The period counts from the frame in which the call was due**, not from the
  start of the handler or its `RETURN`. So a handler that takes longer than the period runs
  again the moment it returns, and the main program never gets another turn.
- **`ON INTERVAL=n GOSUB` again restarts the count** (a call that waits already goes to the new line); `INTERVAL OFF` /
  `INTERVAL ON` do not.
- **No line number** (`ON INTERVAL=10 GOSUB`) is accepted: nothing is called, but the timer runs, and one
  call waits until there is a line again. That needs no second `INTERVAL ON`.
- **An `ON INTERVAL` that ends with an error** leaves the trap as it was when the period is wrong. When the line is not there the new period counts, with the old line;
  when something wrong stands behind the line number, the new trap is set ([measured](../../probes/basic/answers/trap_music_edges.bas)).
- **A handler that is left with `GOTO`** keeps the next call waiting until there is a `RETURN` or an `INTERVAL ON` ([measured](../../probes/basic/answers/interval_trap.bas)).
- **`INTERVAL STOP` in the handler lasts only until its `RETURN`.** `INTERVAL OFF` there does end the calls.
- **At the prompt** nothing is called, but after `END` or `STOP` the timer runs on, and one call waits for `GOTO` or `CONT`. `RUN` and `CLEAR` end the trap.

| you write | you get |
|---|---|
| `ON INTERVAL=10 GOSUB 777` (no line 777) | error 8, `Undefined line number`, when the statement runs |
| `ON INTERVAL=10 GOTO 800` | error 2, `Syntax error` |
| `ON INTERVAL GOSUB 800` (no `=n`) | error 2 |
| `INTERVAL` alone, `INTERVAL FOO` | error 2 |
| `ON INTERVAL=0 GOSUB 800` | error 5 |
| `ON INTERVAL=65536 GOSUB 800` | error 6 |

## Example

```
10 ON ERROR GOTO 120
20 ON INTERVAL=10 GOSUB 100
30 INTERVAL ON:T=TIME
40 IF TIME-T<100 THEN 40
50 INTERVAL OFF:PRINT C>=9 AND C<=10
60 ON INTERVAL=0 GOSUB 100
70 END
100 C=C+1:RETURN
120 PRINT "Error";ERR:RESUME NEXT
RUN
-1
Error 5
```

The handler counts its calls for 100 frames; with a 10-frame period that is 9
or 10 calls, depending on where the first frame falls, so the program prints
the test rather than the count. The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_on.out)).

## Differences from the reference

None known for `ON INTERVAL`.

## Related concepts

- [Errors](../concepts/errors.md) — codes, messages and `ON ERROR`
- [Interrupts and traps](../concepts/interrupts-and-traps.md) — what runs between statements

## In zerobas

`ON INTERVAL` and the other `ON … GOSUB` trap statements are parsed in the
main ROM ([basic/trapstmt.asm](../../basic/trapstmt.asm)), reached from `ex_on` in [basic/program.asm](../../basic/program.asm); the
shared trap machinery (the per-frame poll in
[basic/traps.asm](../../basic/traps.asm)) serves all five interrupt traps.

The tests are `make interval-trap-acceptance trapstmt-acceptance kwsweep`.

## Not measured

- What `ON n GOTO`, `ON n GOSUB`, `ON ERROR GOTO` and the traps of keys, triggers, sprites and STOP do: their pages have that.

## How it was measured

> **Spec:** DRAFT 1 (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/on_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/on_rules.py --write` -->

**7 rules; 7 hold on the reference. Of the 104 recorded outputs (what the screen shows after each command): 104 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. ON INTERVAL

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-ON-NUMBER** The period is a number as PEEK's address, so 2.7 is 2, but 65535.5 is 65536, which is 0. -32768 to 65535 will do, and a negative one counts as 65536 more. 0 is error 5 (Illegal function call), others are error 6 (Overflow), and a string is error 13 (Type mismatch). After an error the trap is as it was. | 21 | ✓ | ✓ |
| **R-ON-PERIOD** ON INTERVAL=n GOSUB calls the line every n frames, the first time n frames after the statement. A frame is a step of TIME. | 12 | ✓ | ✓ |
| **R-ON-LINE** The line must be there, otherwise it is error 8 (Undefined line number); the trap then keeps its old line, but has the new period. Without a line nothing is called, but the timer runs, and one call waits until there is a line again. A second ON INTERVAL takes the place of the first. | 5 | ✓ | ✓ |

#### 2. INTERVAL ON, OFF and STOP

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-ON-SWITCH** Nothing is called before INTERVAL ON, which may come before ON INTERVAL. After INTERVAL OFF the calls are lost. After INTERVAL STOP one call waits, however many were due, and comes one statement after the next INTERVAL ON. INTERVAL STOP while the calls are off does nothing, and a second INTERVAL STOP changes nothing. The timer runs on through all of these; only ON INTERVAL starts it again. | 11 | ✓ | ✓ |

#### 3. The subroutine

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-ON-RUNS** It is called between two statements. While it runs, one call waits, which comes right after its RETURN. INTERVAL ON in it lets the next call in at once, INTERVAL OFF ends the calls, and INTERVAL STOP lasts only until the RETURN. RETURN with a line number does the same as one without. In a subroutine of ON ERROR no call comes before the RESUME. | 9 | ✓ | ✓ |
| **R-ON-ENDS** At the prompt nothing is called, but after END or STOP the timer runs on: one call waits, and comes when GOTO or CONT starts the program again. RUN and CLEAR end the trap. | 4 | ✓ | ✓ |

#### 4. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-ON-FORMS** ON with nothing behind it and INTERVAL= with nothing behind it are error 24 (Missing operand). Other wrong forms, and INTERVAL without ON, OFF or STOP, are error 2 (Syntax error). A blank inside INTERVAL is one too. | 37 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kon.py`](../../probes/basic/spec/kon.py) types the lines of each case at the first prompt of a Philips VG-8020 and of zerobas, both without a disk; `⏎` stands for the Return key. The programs count and wait with `TIME`, which runs in step with the timer. What is kept: what the screen shows after each command up to the next `Ok`.
[Its results](../../evidence/KOI_run1.out) are compared with what the model in [`kon_model.py`](../../probes/basic/spec/kon_model.py) says must come out.
The cases, `[KOI ON 0]` and on:

- 0: `['ON']`, 1: `['ON 1']`, 2: `['ON:PRINT 1']`, 3: `['ON=1']`, 4: `['PRINT ON']`, 5: `['ON A']`, 6: `['ON 1 PRINT 2']`, 7: `['ON 1 GO TO 5']`, 8: `['ON 1 THEN 5']`, 9: `['ON "A" GOTO 5']`, 10: `['ON GOTO 5']`, 11: `['ON GOSUB 5']`, 12: `['ON KEY']`, 13: `['ON STOP']`, 14: `['ON SPRITE']`, 15: `['ON STRIG']`, 16: `['ON ERROR']`, 17: `['ON INTERVAL']`, 18: `['ON KEY GOTO 5']`, 19: `['ON STOP GOTO 5']`, 20: `['ON INTERVAL=5']`, 21: `['ON INTERVAL=5 GOTO 5']`, 22: `['ON INTERVAL GOSUB 5']`, 23: `['ON INTERVAL=GOSUB 5']`, 24: `['ON INTERVAL 5 GOSUB 5']`, 25: `['ON TIME=5 GOSUB 5']`, 26: `['INTERVAL']`, 27: `['INTERVAL=1']`, 28: `['INTERVAL FOO']`, 29: `['INTERVAL ON:PRINT 1']`, 30: `['INTERVALON:PRINT 1']`, 31: `['INT ERVAL ON:PRINT 1']`, 32: `['ON INTERVAL=5 GOSUB 5X']`, 33: `['ON INTERVAL=5 GOSUB 5,6']`, 34: `['10 on interval=5 gosub 5', 'LIST']`, 35: `['10 oninterval=5gosub5', 'LIST']`, 36: `['10 ON INTERVAL=5 GOSUB:INTERVAL ON:PRINT 1', 'RUN']`
- 37: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=0 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 38: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=1 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 39: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=-1 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 40: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=0.9 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 41: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=-0.9 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 42: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=1.5 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 43: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=32767 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 44: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=32768 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 45: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=65535 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 46: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=65536 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 47: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=-32768 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 48: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=-32769 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 49: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=-32768.5 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 50: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=65535.5 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 51: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=1E9 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 52: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL="A" GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 53: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=A$ GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 54: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=1/0 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 55: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=N GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 56: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=2*3 GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`, 57: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=&HFFFF GOSUB 100:PRINT 1', '20 END', '100 RETURN', 'RUN']`
- 58: `['10 ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<48 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 59: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<95 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 60: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<105 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 61: `['10 ON INTERVAL=1 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<20 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 62: `['10 ON INTERVAL=2 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<21 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 63: `['10 ON INTERVAL=30 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<45 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 64: `['10 ON INTERVAL=30 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<25 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 65: `['10 ON INTERVAL=2.7 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<21 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 66: `['10 ON INTERVAL=50 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<120 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 67: `['10 ON INTERVAL=-1 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<60 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 68: `['10 ON INTERVAL=-65516 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<60 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 69: `['10 ON INTERVAL=65535 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<60 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`
- 70: `['1 ON ERROR GOTO 900', '900 PRINT ERR;ERL:RESUME NEXT', '10 ON INTERVAL=5 GOSUB 777:PRINT 1', '20 END', 'RUN']`, 71: `['10 ON INTERVAL=5 GOSUB 100:ON INTERVAL=5 GOSUB:INTERVAL ON:TIME=0', '30 IF TIME<48 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 72: `['10 ON INTERVAL=5 GOSUB 200:INTERVAL ON:TIME=0', '30 IF TIME<48 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', '200 C=C+10:RETURN', 'RUN']`, 73: `['10 ON INTERVAL=5 GOSUB 200:ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<48 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', '200 C=C+10:RETURN', 'RUN']`, 74: `['10 ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<23 THEN 30', '40 ON INTERVAL=5 GOSUB:TIME=0', '50 IF TIME<23 THEN 50', '60 PRINT C:ON INTERVAL=5 GOSUB 100:TIME=0', '70 IF TIME<23 THEN 70', '80 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`
- 75: `['10 ON INTERVAL=5 GOSUB 100:TIME=0', '30 IF TIME<48 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 76: `['10 INTERVAL ON:TIME=0', '30 IF TIME<20 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 77: `['10 INTERVAL ON:ON INTERVAL=5 GOSUB 100:TIME=0', '30 IF TIME<23 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 78: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<25 THEN 30', '40 INTERVAL OFF', '50 IF TIME<75 THEN 50', '60 PRINT C:INTERVAL ON', '70 IF TIME<95 THEN 70', '80 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 79: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<25 THEN 30', '40 INTERVAL STOP', '50 IF TIME<75 THEN 50', '60 PRINT C:INTERVAL ON:A=1:PRINT C', '70 IF TIME<95 THEN 70', '80 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 80: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL STOP:TIME=0', '30 IF TIME<35 THEN 30', '40 INTERVAL ON:A=1:PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 81: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:INTERVAL STOP:TIME=0', '30 IF TIME<35 THEN 30', '40 INTERVAL ON:A=1:PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 82: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:INTERVAL STOP:TIME=0', '30 IF TIME<35 THEN 30', '40 INTERVAL OFF:INTERVAL ON:A=1:PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 83: `['10 ON INTERVAL=10 GOSUB 100:TIME=0', '30 IF TIME<35 THEN 30', '40 INTERVAL ON:A=1:PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 84: `['10 ON INTERVAL=40 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<25 THEN 30', '40 INTERVAL OFF:INTERVAL ON', '50 IF TIME<48 THEN 50', '60 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 85: `['10 ON INTERVAL=40 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<25 THEN 30', '40 ON INTERVAL=40 GOSUB 100', '50 IF TIME<48 THEN 50', '60 PRINT C', '70 IF TIME<75 THEN 70', '80 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`
- 86: `['10 ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0', '20 IF TIME<8 THEN 20', '25 PRINT 1:PRINT C', '40 END', '100 C=C+1:RETURN', 'RUN']`, 87: `['10 ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0', '20 FOR I=1 TO 500:NEXT:PRINT C>0:END', '100 C=C+1:RETURN', 'RUN']`, 88: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<100 THEN 30', '40 PRINT C:END', '100 C=C+1:T=TIME', '110 IF TIME<T+6 THEN 110', '120 RETURN', 'RUN']`, 89: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<100 THEN 30', '40 PRINT 4:END', '100 C=C+1:N=N+1:T=TIME:IF N>M THEN M=N', '105 IF C=5 THEN PRINT C;M:END', '110 IF TIME<T+15 THEN 110', '120 N=N-1:RETURN', 'RUN']`, 90: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<48 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN 200', '200 D=D+1:IF TIME<48 THEN 200', '210 PRINT C;D>0:END', 'RUN']`, 91: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<95 THEN 30', '40 PRINT C:END', '100 C=C+1:INTERVAL ON:T=TIME', '110 IF TIME<T+13 AND C<4 THEN 110', '120 RETURN', 'RUN']`, 92: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<95 THEN 30', '40 PRINT C:END', '100 C=C+1:INTERVAL OFF:RETURN', 'RUN']`, 93: `['10 ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<95 THEN 30', '40 PRINT C:END', '100 C=C+1:INTERVAL STOP:RETURN', 'RUN']`, 94: `['10 ON ERROR GOTO 200:ON INTERVAL=10 GOSUB 100:INTERVAL ON:TIME=0:ERROR 50', '30 IF TIME<95 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', '200 T=TIME', '210 IF TIME<T+35 THEN 210', '220 PRINT C:RESUME NEXT', 'RUN']`
- 95: `['10 ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<23 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN', 'TIME=0', 'PRINT C']`, 96: `['10 IF A=0 THEN A=1:ON INTERVAL=5 GOSUB 100:INTERVAL ON:CLEAR:A=1:TIME=0', '30 IF TIME<23 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN']`, 97: `['10 ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0', '30 IF TIME<23 THEN 30', '40 PRINT C:STOP', '50 TIME=0', '60 IF TIME<25 THEN 60', '70 PRINT C:END', '100 C=C+1:RETURN', 'RUN', 'CONT']`, 98: `['10 PRINT C:ON INTERVAL=5 GOSUB 100:INTERVAL ON:TIME=0:END', '20 TIME=0', '30 IF TIME<25 THEN 30', '40 PRINT C:END', '100 C=C+1:RETURN', 'RUN', 'GOTO 20', 'RUN 20']`
