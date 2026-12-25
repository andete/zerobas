<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no wait=15 -->

# Interrupts and traps — what runs between statements

> **Status (2026-11-05):** the five `ON … GOSUB` traps, Ctrl-STOP, `TIME` and
> background `PLAY` match the VG-8020 in every case measured, except that
> `INTERVAL STOP` holds back a period here even when the timer was never on or
> was last switched off (D-TRAPNEVERON). Open: traps are
> not dispatched at the prompt, where the reference has not been measured
> (D-DIR-3); `PLAY(n)` on the statement right after a `PLAY` (declined by
> ruling). Keys typed during long disk work are nearly all kept here, where the
> CF-3300 loses some (D-FDCDI, 2026-10-11; D-TOKOVF, 2026-10-12).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

Fifty times a second (on the VG-8020, a European machine) the video chip
interrupts whatever the computer is doing. In that moment the machine counts
`TIME`, scans the keyboard, feeds the next notes of a `PLAY` to the sound chip
— so music plays on while the program runs — and notices the events a program
has asked to hear about.

A program asks with a **trap**: `ON KEY`, `ON STRIG`, `ON SPRITE`, `ON STOP`
or `ON INTERVAL` followed by `GOSUB <line>`. When the event happens, BASIC
finishes the current statement and calls the handler as if the program had
written `GOSUB` there; its `RETURN` carries on where the program was. Errors
have their own trap, `ON ERROR GOTO` ([errors.md](errors.md)). zerobas
follows the VG-8020's rules for all of this.

## How it works

### The five traps

| trap | arm | switch | the event | handlers |
|---|---|---|---|---|
| `KEY` | `ON KEY GOSUB l1,…,l10` | `KEY(n) ON`/`OFF`/`STOP`, n 1–10 | a function key types (press and each auto-repeat) | one per key, F1–F10 |
| `STRIG` | `ON STRIG GOSUB l0,…,l4` | `STRIG(n) ON`/`OFF`/`STOP`, n 0–4 | the space bar or a fire button goes down | one per trigger |
| `SPRITE` | `ON SPRITE GOSUB l` | `SPRITE ON`/`OFF`/`STOP` | two sprites overlap | one |
| `STOP` | `ON STOP GOSUB l` | `STOP ON`/`OFF`/`STOP` | Ctrl-STOP is pressed | one |
| `INTERVAL` | `ON INTERVAL=n GOSUB l` | `INTERVAL ON`/`OFF`/`STOP` | n frames have passed | one |

The handler lists are positional: in `ON KEY GOSUB 100,,300`, F1 calls 100, F2
nothing, F3 300. `INTERVAL` is not a keyword on MSX1 — it is typed as `INT`,
`ER`, `VAL`, and both machines recognise the combination
([`ON`](../keywords/ON.md) has the details).

### The model they share

- **Arming is not enabling.** `ON … GOSUB` names the handler; nothing fires
  until the matching `… ON`. `ON … GOSUB` with no line number removes the
  handler.
- **`… OFF` forgets.** An event while the trap is off is lost.
- **A handler runs between two statements**, never in the middle of one, and
  not only at the end of a line: after its `RETURN` the rest of the line runs.
- **`… STOP` differs per trap.** For `INTERVAL` it holds back one missed period,
  which fires once `INTERVAL ON` and the statement after it have run. For `KEY`, `STRIG` and `SPRITE`
  it behaves exactly like `OFF`, measured on the VG-8020: a function key is
  typed normally, a press or collision is not remembered.
- **A trap is suspended while its own handler runs**, and switched back on by
  the handler's `RETURN`. A key or button pressed during the handler is
  remembered and calls it once more after the `RETURN`.
- **A handler left without `RETURN`** — by `GOTO`, or an error handled with
  `RESUME <line>` — leaves its trap suspended for good, until the program
  switches it on again. Measured with `ON INTERVAL` on both references; zerobas
  matches, and its other traps share the same code.
- **Traps are cleared** by `RUN`, `NEW` and `CLEAR`.
- **zerobas serves one trap per check**, the next one at the next check.
  Function keys struck in the same frame are served highest number first, as
  on the VG-8020.

### Each trap's own rules

- **`KEY`** fires once when the key goes down and again at every auto-repeat
  while it is held. While `KEY(n)` is on, the key's text is
  *not* typed — even when no handler line is set. F6–F10 are SHIFT with F1–F5.
  The trap fires whether or not the key has text: after `KEY 1,""` the key
  types nothing and still fires the handler (measured on the VG-8020). An
  empty slot in `ON KEY GOSUB` clears that key's handler, but `KEY(n) ON`
  still holds, so the key is still not typed and nothing fires.
  An 11th line in `ON KEY GOSUB` is `Syntax error`; `KEY(0) ON` and
  `KEY(11) ON` are `Illegal function call`.
- **`STRIG`** fires once per press; holding the button does not repeat, and a
  button already held when `STRIG(n) ON` runs does not fire.
  `STRIG(5) ON` is `Illegal function call`.
- **`SPRITE`** fires once per frame for as long as two sprites overlap. The
  collision flag is not used up: `VDP(8)` still shows it.
- **`STOP`**: while `STOP ON`, Ctrl-STOP no longer breaks the program — it calls
  the handler instead, and a held Ctrl-STOP calls it again at the keyboard's
  repeat rhythm. After `STOP OFF`, or with the handler removed, Ctrl-STOP breaks
  as usual.
- **`INTERVAL`** fires every n frames (`n=1` every frame); n is converted like
  an address, so 0 is error 5 and 65536 error 6. The count runs from the
  moment the trap fires, so a handler that takes longer than n frames runs
  again as soon as it returns, and the main program never gets another turn —
  on both machines.

### The function-key trap in the BIOS

On the reference the keyboard scan itself decides whether a function key is
typed, by three published work-area cells. Measured on the VG-8020 by reading
them while keys were pressed on the keyboard matrix
([`keytrapref_vg2.out`](../../evidence/keytrapref_vg2.out),
[`keytrapref_vg3.out`](../../evidence/keytrapref_vg3.out),
[`keytrapref_vg4.out`](../../evidence/keytrapref_vg4.out),
[`keytrapref_vg5.out`](../../evidence/keytrapref_vg5.out)):

- **`FNKFLG`** (`&HFBCE`, one byte per key, F1–F10): `KEY(n) ON` sets it to 1,
  `KEY(n) OFF` and `KEY(n) STOP` to 0.
- **`TRPTBL`** (`&HFC4C`, three bytes per trap: a status byte and the
  handler's line). `KEY` 1–10 are entries 0–9. Status 1 is on, 2 stopped, 3 on
  while its handler runs; bit 2 means "the event happened".
- **`ONGSBF`** (`&HFBD8`): set to 1 when a trap is waiting to be served.

When function key n is pressed while `FNKFLG(n)` is not 0 and a program is
running (`CURLIN` is not `&HFFFF`), its text is not typed. If the key's entry
is on, the scan sets bit 2; if its handler is not running as well, it also
sets `ONGSBF`. A press during the handler is thus remembered without waking
BASIC, and BASIC serves it after the handler's `RETURN`. With `FNKFLG(n)` 0, or
at the `Ok` prompt, the key is typed as usual, even when `KEY(n) ON` was
used and the cell cleared afterwards by `POKE`. A program can also set
`FNKFLG(n)` with `POKE`: the key is then swallowed while the program runs,
with nothing recorded.

zerobas does the same: the scan is C-BIOS's, which has this rule since its commit fff98e8 (zerobas's proposal),
and BASIC writes `FNKFLG` and keeps its trap table in the reference's `TRPTBL`
order ([`keytrapref_zb3.out`](../../evidence/keytrapref_zb3.out)).

### When traps are checked

Traps fire **between statements**, never in the middle of one. zerobas checks
at the start of every program line and wherever the program jumps — `GOTO`,
`GOSUB`, `RETURN`, a `NEXT` that loops — but not between statements joined with
`:` when execution simply flows on; whether the reference checks there has not
been measured. No handler runs while the program waits inside `INPUT`
(measured with `ON KEY` on the VG-8020), nor after the program has ended
(measured with `ON STRIG`).

### Ctrl-STOP and `STOP`

Without a `STOP` trap, Ctrl-STOP ends the program at the next check with
`Break in <line>`, and [`CONT`](../keywords/CONT.md) carries on with the next
statement. The [`STOP`](../keywords/STOP.md) statement does the same on
purpose; it also silences the music and, in a graphics mode, returns to the
text screen first. In zerobas Ctrl-STOP takes the same path (`do_break`).

A Ctrl-STOP that is taken, by a break or by a `STOP` trap, also empties the keyboard buffer: the `^C` the key itself puts
there, and whatever was typed before it. Both references do it right after they clear `INTFLG`
([measured](../../evidence/breakbuf_probe.out)).
Typed at the prompt, `STOP` prints a bare `Break`.

### The frame counter and the music

- **`TIME`** is the documented `JIFFY` cell (`&HFC9E`), counted up by the frame
  interrupt; it stops if a program switches that interrupt off in video
  register 1. It also pauses while the disk moves a sector, on both machines;
  until 2026-10-10 it stopped for the whole of every long disk command here
  (D-LOADDI, D-HOOKDI, D-BLDI, [disk](disk.md)). See [`TIME`](../keywords/TIME.md).
- **`PLAY`** puts the notes in queues and returns; the interrupt plays them.
  `PLAY(0)` is −1 while any voice is playing, `PLAY(1)`–`PLAY(3)` ask about one
  voice. The music outlives `END`, `NEW` and a trapped error; an untrapped
  error, `STOP` and `BEEP` silence it. See [`PLAY`](../keywords/PLAY.md).
- **During long disk work** the CF-3300 loses some typed keys; zerobas keeps
  them (D-FDCDI, below; [disk.md](disk.md)).

## Example

```
10 ON INTERVAL=50 GOSUB 200
20 INTERVAL ON
30 INTERVAL STOP:T=TIME
40 IF TIME-T<120 THEN 40
50 PRINT "stopped";C
60 INTERVAL ON:T=TIME
65 IF TIME-T<5 THEN 65
70 PRINT "on again";C
80 INTERVAL OFF:T=TIME
90 IF TIME-T<120 THEN 90
100 INTERVAL ON
110 PRINT "after off";C
120 END
200 C=C+1:RETURN
RUN
stopped 0
on again 1
after off 1
```

Stopped for two whole periods, the timer fires nothing but holds one period
back, which fires soon after line 60 switches it on. Switched off for as long,
it forgets; switching it on again fires nothing. The period is long enough
that no new one ends between a switch and the `PRINT`.

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_interrupts-and-traps.out`](../../evidence/kwdoc_interrupts-and-traps.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

- **`INTERVAL STOP` on a timer that is not on** (D-TRAPNEVERON, found
  2026-11-05, open, TIER 6). The VG-8020 holds a period back only if the timer
  was on when `INTERVAL STOP` ran: after `ON INTERVAL=50 GOSUB 100:INTERVAL
  STOP`, or after `INTERVAL ON:INTERVAL OFF:INTERVAL STOP`, two periods later
  `INTERVAL ON` calls nothing. zerobas holds one back in both cases and calls
  the handler ([`trapneveron_run.out`](../../evidence/trapneveron_run.out)).
- **Keys typed during long disk work** are nearly all kept here, and the
  CF-3300 loses some (D-FDCDI). Not every one: a key that lands while a
  sector's bytes move can still go, as on the reference -- one in 22 at one of
  three timings measured on 2026-10-12, when an unrelated change shifted the
  timing ([what the interrupt waits for](../../evidence/irqlat_fdcdi.out)). Until 2026-10-11, zerobas's disk driver kept the interrupt off
  for each whole sector operation, and fewer keys arrived than on the
  CF-3300. Now it waits for each sector with the interrupt on, and turns it
  off only while the sector's bytes move.
- **Traps at the prompt** (D-DIR-3). After a program with an enabled trap
  stops, zerobas runs no handler for commands typed at the prompt. What the
  reference does there has not been measured.
- **`PLAY(n)` on the very next statement after a `PLAY`** can differ for a
  voice the `PLAY` did not name. Joost ruled on 2026-09-27 to leave it.
- **A sixth line in `ON STRIG GOSUB`** takes the VG-8020 down; zerobas raises
  `Syntax error` instead, deliberately.

## What we found, and how

- **The function-key trap lives in the BIOS's keyboard scan** (changed
  2026-11-22, D-KEYTRAPREF). zerobas used to catch a trapped key through a
  hook it added to C-BIOS at `&HFFCF`; C-BIOS declined that hook, since that
  address is the MIDI hook on machines with MSX-MIDI. Reading `FNKFLG`,
  `TRPTBL` and `ONGSBF` on the VG-8020 while keys were pressed showed the
  reference's own rule (above). Two cases separated it from zerobas's old
  one: a `FNKFLG` set by `POKE` with no `KEY ON` swallows the key on the
  VG-8020, where zerobas typed it; and `KEY(1) ON` followed by clearing
  `FNKFLG` types the key, where zerobas swallowed it. Now the scan follows the
  cells, and zerobas's trap table uses the reference's entry order. With
  `KEY` 1 at entry 0, BASIC searches the table from the end, which keeps the
  measured "highest key first"; the order between different traps that fire
  in the same frame (a key and a button, say) has not been measured.
- **Traps were served at the end of a line, not between its statements**
  (fixed 2026-11-05, D-TRAPSTMT and D-TRAPLATCHWHEN). With a timer firing every
  frame and markers between a line's statements, the VG-8020's handler ran at
  every statement boundary and zerobas's only at the line's end
  ([`trapstmt_run.out`](../../evidence/trapstmt_run.out)). A held-back period
  released by `INTERVAL ON` fires after the statement that follows it on the
  reference; zerobas fired it at the next boundary, or with line-level serving
  at the line's end. The first fix had to be backed out: a handler as small as
  `H(M)=H(M)+1:RETURN` took more than a frame here, so under a timer firing
  every frame the program never moved on. Making handlers cheaper came first
  (D-TRAPCOST); the gate is `make trapstmt-acceptance`.

- **Storing a typed program line held the interrupt off** (fixed 2026-10-12,
  D-TOKLAG). Each stored line walked the program with interrupts off, for
  about half a frame at worst; the VG-8020 and the CF-3300 take the frame
  interrupt almost at once while lines are typed. A test that types a whole
  program quickly started losing and doubling keys when an unrelated change
  moved the timing slightly. The line store now runs with interrupts on, and
  no frame interrupt waits long while a program is typed
  ([before](../../evidence/irqlat_probe.out),
  [after](../../evidence/irqlat_after.out)).
- **An error handler ran with the interrupt off** (fixed 2026-10-29,
  D-LATEINT, found by a test program). Without a disk, `OPEN "NUL:"` is
  `Bad file name`, raised from inside a statement zerobas keeps in its second
  overflow ROM. The error left that code without switching the interrupt back on,
  so the `ON ERROR` handler ran with it off until the handler first used a
  variable, and a frame interrupt came about 10 ms late. Three array moves held
  it off as well: `DIM` clearing a new array, a new variable moving the arrays
  up, and `ERASE` moving them down. Each took over 10 ms with large arrays; the
  VG-8020 keeps the interrupt on through all four.
- **Keys typed in the first seconds after power-on were lost** (fixed
  2026-10-09, D-BOOTSCAN, reported by Joost). The interrupt scans the keyboard
  only when a countdown cell (`SCNCNT`, `&HF3F6`) reaches 0; the VG-8020's
  start-up clears it, C-BIOS leaves it at its power-on `&HFF`, so zerobas
  showed `ZB` about 2.5 seconds before it took the first key. zerobas now sets
  it at start-up, and the first key is taken as soon as the prompt shows, as
  on the reference.
- **A held key started repeating too soon, and a key could come out twice**
  (fixed 2026-10-23, D-KEYREP). Both references wait 13 keyboard scans before a
  held key repeats (about 0.8 s on the 50 Hz VG-8020); C-BIOS waited 5, so a
  key held for a third of a second repeated, and holding one for 1.5 s typed
  22 characters where the VG-8020 types 14
  ([`keyrep_run.out`](../../evidence/keyrep_run.out),
  [`keyrep_run_cf.out`](../../evidence/keyrep_run_cf.out),
  [after](../../evidence/keyrep_after.out)). And a key pressed at one
  particular moment of the scan was taken as already repeating, so it came out
  twice (`PPUT` for `PUT`): rare when typing by hand, and reproducible with a
  test that types at fixed times
  ([`step7c_keyrep.out`](../../evidence/step7c_keyrep.out)).
- **`INTERVAL` was first written off as an MSX2 feature** (2026-07-24) because
  it is not in the keyword table; running it showed it works on the VG-8020,
  built from `INT` and `VAL`. It shipped on 2026-07-26 with a 149-case gate.
- **The `STOP` handler was broken by its own key** (fixed 2026-07-25): the
  Ctrl-STOP that fired the handler was still down at the handler's first
  statement, and zerobas treated it as a second press and broke.
- **The reference was misread twice by too short a capture window**: "a press
  during the handler is lost" and "a held Ctrl-STOP aborts the handler" were
  both the handler not having finished yet
  ([spec-traps-t2-strig.md](../spec-traps-t2-strig.md) §10.1,
  [spec-traps-t1-stop-reslice.md](../spec-traps-t1-stop-reslice.md) §12.3).
- **A held Ctrl-STOP fired the handler once** where the reference keeps firing
  (fixed 2026-09-20, D-STOPRELATCH), and then fired it too often for a short
  tap until it followed the keyboard's repeat rhythm (2026-09-25, D-STOPTAP).
- **Leaving a handler without `RETURN` kills its trap — on every machine**
  (2026-08-23, D-TRAPSVC, [control-stack.md](../control-stack.md) §4):
  faithful, not a defect. zerobas alone stopped with `Out of memory` after six
  such handlers; that limit went when traps moved onto the shared control
  stack (D-CTLPOOL).
- **`CLEAR` did not switch traps off** (fixed 2026-08-30, D-CLRTRAP,
  [spec-basic-clrtrap.md](../spec-basic-clrtrap.md)): an armed `ON INTERVAL`
  kept firing, and a killed trap could come back to life.
- **A stopped program kept playing music** (fixed 2026-09-03, D-GICINI).

## How zerobas does it

The interrupt is C-BIOS's, and so is the event side of every trap except STOP,
as on the reference. Its routine at `&H0038` calls the documented hook `H.TIMI`
(`&HFD9F`), which zerobas leaves alone (hooks are for extensions, such as a disk
ROM), then raises the `SPRITE` event when the VDP reports a collision, counts
`INTCNT` down and raises the `INTERVAL` event when it runs out (starting again
from `INTVAL`), plays one frame of music, scans the keyboard and raises a `STRIG`
event on a button's press. Each event goes through one rule, the reference's: an
entry that is on gets its event bit, and when it is neither stopped nor in its
handler `ONGSBF` is set too. The `KEY` trap's event comes from the keyboard scan
itself: the repacked C-BIOS checks `FNKFLG`, `CURLIN` and the key's `TRPTBL`
entry before typing a function key (C-BIOS took zerobas's proposal as its
commit fff98e8). The others came from zerobas's `traps-bios.patch`, now C-BIOS's own
([cbios/src](../../cbios/src)), measured on the
VG-8020 ([AE_trapref.out](../../evidence/AE_trapref.out) ..
[AE_trapref3.out](../../evidence/AE_trapref3.out)) and written as a C-BIOS
change. None of it touches page 1, so an overflow ROM routine holding that part of
memory never costs a frame.
Ctrl-STOP is taken from `INTFLG`, where the BIOS leaves it, before every statement (`exec_stmt` in
[basic/interp.asm](../../basic/interp.asm), `rp_break` in [basic/program.asm](../../basic/program.asm)).

The trap table is the reference's `TRPTBL` order: `ZTRAP`
in [basic/sysvars.inc](../../basic/sysvars.inc), 18 entries (`KEY` 1–10, `STOP`,
`SPRITE`, `STRIG` 0–4, `INTERVAL`) of a status byte in the reference's bits
(bit 0 on; bit 1 stopped, or in the handler; bit 2 the event) and the handler's
line. `INTERVAL`'s period and count are the published `INTVAL` and `INTCNT`.
zerobas keeps its own bookkeeping in the unused rest of `TRPTBL`, where the
reference has zeros. The interrupt side only sets bits and the `TRAPPEND` flag,
which is `ONGSBF`; Ctrl-STOP's event is BASIC's, from the `INTFLG` the
interrupt sets, and its repeat while held is the keyboard's auto-repeat. The
run loop reads that flag at `rp_trapchk`, and `check_traps` in
[basic/traps.asm](../../basic/traps.asm) pushes a `GOSUB` frame with the
address of the trap's entry in it, as the references do, marks the trap in
service and jumps to the handler. `RETURN` finds the entry in the frame
(`trap_return_check`) and switches
the trap back on. `trap_init` empties the table at power-on, `RUN`, `NEW` and
`CLEAR` (`clear_vars` in [basic/vars.asm](../../basic/vars.asm)).

## Related pages

- Keywords: [`ON`](../keywords/ON.md) (and `ON INTERVAL`), [`KEY`](../keywords/KEY.md),
  [`STRIG`](../keywords/STRIG.md), [`SPRITE`](../keywords/SPRITE.md),
  [`STOP`](../keywords/STOP.md), [`CONT`](../keywords/CONT.md),
  [`RETURN`](../keywords/RETURN.md), [`TIME`](../keywords/TIME.md),
  [`PLAY`](../keywords/PLAY.md), [`BEEP`](../keywords/BEEP.md).
- Concepts: [errors.md](errors.md) (`ON ERROR GOTO`),
  [screen-editor.md](screen-editor.md), [screen-modes.md](screen-modes.md),
  [disk.md](disk.md), [memory-map.md](memory-map.md).
- Design notes: [spec-basic-interrupt-traps.md](../spec-basic-interrupt-traps.md),
  [T1](../spec-traps-t1-stop-reslice.md), [T2](../spec-traps-t2-strig.md),
  [T3](../archive/spec-traps-t3-key.md), [T4](../spec-traps-t4-sprite.md),
  [T5](../spec-traps-t5-interval.md); where they disagree, this page is current.
- More keywords: [`GOSUB`](../keywords/GOSUB.md).

## Tests that cover it

- `make stop-trap-acceptance`, `strig-trap-acceptance`, `key-trap-acceptance`,
  `sprite-trap-acceptance`, `interval-trap-acceptance` — each trap vs the VG-8020.
- `make trapsvc-acceptance` — handlers left without `RETURN`.
- `make bootkey-acceptance` — the first key after power-on is taken as soon
  as the prompt shows, on zerobas with and without its disk ROM; the VG-8020
  is the control.
- `make time-acceptance`; `make play-acceptance`, `make play-trace-acceptance`
  and `make gicini-acceptance` — `TIME`, `PLAY`, `PLAY(n)`, what stops music.
- `make direct-ctrl-acceptance` — Ctrl-STOP and `STOP` at the prompt.
- `make gcdi-acceptance` — the frame interrupt keeps coming during string
  work, math, `READ`, `CIRCLE`, `PLAY`, array moves and an error handler,
  and a line typed meanwhile arrives whole; the VG-8020 is the reference.
- `make unit-test` — the trap state machine (`tests/test_traps.py`).
