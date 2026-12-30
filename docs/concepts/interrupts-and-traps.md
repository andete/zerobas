<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no wait=15 -->

# Interrupts and traps — what runs between statements

> **Compared with the real machines:** the five `ON … GOSUB` traps, Ctrl-STOP, `TIME` and music in the background
> agree in every case measured, but for the few listed [below](#differences-from-the-reference).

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
have their own trap, `ON ERROR GOTO` ([errors.md](errors.md)).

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
nothing, F3 300. `INTERVAL` is not a keyword on MSX1 — BASIC puts it together from `INT`,
`ER` and `VAL` ([`ON`](../keywords/ON.md) has the details).

### The model they share

- **Arming is not enabling.** `ON … GOSUB` names the handler; nothing fires
  until the matching `… ON`. `ON … GOSUB` with no line number removes the
  handler.
- **`… OFF` forgets.** An event while the trap is off is lost.
- **A handler runs between two statements**, never in the middle of one, and
  not only at the end of a line: after its `RETURN` the rest of the line runs.
- **`… STOP` after `… ON` remembers one event.** The handler is not called; the
  event is kept, and the handler runs once `… ON` and the statement after it have
  run. A function key is not typed meanwhile. All five traps work this way.
- **`… STOP` without `… ON` before it remembers nothing**: a function key is
  typed as usual, and a press, collision or period is lost.
- **A trap is suspended while its own handler runs**, and switched back on by
  the handler's `RETURN`, also after a `… STOP` in the handler; only `… OFF` there ends it. A key or button pressed during the handler is
  remembered and calls it once more after the `RETURN`.
- **While an `ON ERROR` handler runs, no trap is served.** Its events are remembered, and the trap runs after `RESUME`. An
  error handler left with `GOTO` keeps all traps waiting ([measured](../../evidence/keytrap_probe.out)).
- **A handler left without `RETURN`** — by `GOTO`, or an error handled with
  `RESUME <line>` — leaves its trap suspended for good, until the program
  switches it on again.
- **Traps are cleared** by `RUN`, `NEW` and `CLEAR`.
- **When several traps are due at once**, the order is `KEY` 1 to 10, `STOP`, `SPRITE`, `STRIG` 0 to 4, `INTERVAL`. The first one's
  handler starts and does one statement; then the next one interrupts it, and so on. So the handlers *finish* the other way round:
  with `KEY 1` and `KEY 2` both due, the handler of `KEY 2` is done first ([measured](../../evidence/traporder_probe.out)).
- **A trap that is always due can keep the others and the main program waiting**: an `ON INTERVAL` handler that takes longer than its
  period is called again right after its `RETURN`.
- **No handler runs** while the program waits inside `INPUT`, nor after the program has ended: a trap that is still on does nothing at the prompt.

### Each trap's own rules

- **`KEY`** fires once when the key goes down and again at every auto-repeat
  while it is held. While `KEY(n)` is on, the key's text is
  *not* typed — even when no handler line is set. F6–F10 are SHIFT with F1–F5.
  The trap fires whether or not the key has text: after `KEY 1,""` the key
  types nothing and still fires the handler. An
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
  as usual. A statement that waits hears of the key too: `INPUT` ends with an empty answer, `PLAY` stops the music, and `WAIT` waits on.
- **`INTERVAL`** fires every n frames (`n=1` every frame); n is converted like
  an address, so 0 is error 5 and 65536 error 6. The count runs from the
  moment the trap fires, so a handler that takes longer than n frames runs
  again as soon as it returns, and the main program never gets another turn.

### The function-key trap in the BIOS

The keyboard scan in the BIOS decides whether a function key is typed. It looks at three published cells
([measured](../../evidence/keytrapref_vg5.out)):

- **`FNKFLG`** (`&HFBCE`, one byte per key, F1–F10): `KEY(n) ON` sets it to 1,
  `KEY(n) OFF` to 0. `KEY(n) STOP` leaves it as it is.
- **`TRPTBL`** (`&HFC4C`, three bytes per trap: a status byte and the
  handler's line). `KEY` 1–10 are entries 0–9. In the status byte bit 0 means on
  and bit 1 stopped, also while the handler runs; bit 2 means "the event happened".
- **`ONGSBF`** (`&HFBD8`): how many traps have an event that waits to be served. BASIC looks at the table only when it is not 0.
  - An event of a trap that is on adds one, but only its first: more events before the handler has run change nothing.
  - The handler's start takes one off, and so do `OFF` and `STOP` for a trap whose event waits. After `STOP`, the next `ON` adds it again.
  - An event without a handler stays in the count. When `ON ... GOSUB` gives the trap a line, the handler runs at once.
  - Measured on six original machines; zerobas gives the same ([program](../../probes/basic/answers/trap_count.bas), [answers](../../probes/basic/answers/trap_count.out)).

When function key n is pressed while `FNKFLG(n)` is not 0 and a program is
running (`CURLIN` is not `&HFFFF`), its text is not typed. If the key's entry
is on, the scan sets bit 2; if its handler is not running as well, it also
adds one to `ONGSBF`. A press during the handler is thus remembered without waking
BASIC, and BASIC serves it after the handler's `RETURN`. With `FNKFLG(n)` 0, or
at the `Ok` prompt, the key is typed as usual, even when `KEY(n) ON` was
used and the cell cleared afterwards by `POKE`. A program can also set
`FNKFLG(n)` with `POKE`: the key is then swallowed while the program runs,
with nothing recorded.

### Ctrl-STOP and `STOP`

Without a `STOP` trap, Ctrl-STOP ends the program at the next check with
`Break in <line>`, and [`CONT`](../keywords/CONT.md) carries on with the next statement; after a [`WAIT`](../keywords/WAIT.md) or an `INPUT$` that was broken off it can't, and an `INPUT` asks again. The [`STOP`](../keywords/STOP.md) statement does the same on
purpose; it also silences the music and, in a graphics mode, returns to the
text screen first.

A Ctrl-STOP that is taken, by a break or by a `STOP` trap, also empties the keyboard buffer: the `^C` the key itself puts
there, and whatever was typed before it.
Typed at the prompt, `STOP` prints a bare `Break`.

### The frame counter and the music

- **`TIME`** is the documented `JIFFY` cell (`&HFC9E`), counted up by the frame
  interrupt; it stops if a program switches that interrupt off in video
  register 1. It also pauses while the disk moves a sector. See [`TIME`](../keywords/TIME.md).
- **`PLAY`** puts the notes in queues and returns; the interrupt plays them.
  `PLAY(0)` is −1 while any voice is playing, `PLAY(1)`–`PLAY(3)` ask about one
  voice. The music outlives `END`, `NEW` and a trapped error; an untrapped
  error, `STOP` and `BEEP` silence it. See [`PLAY`](../keywords/PLAY.md).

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

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_interrupts-and-traps.out)).

## Differences from the reference

- **Keys typed during long disk work**: the CF-3300 loses some of them, zerobas nearly none. The interrupt is off only while the bytes of a sector move,
  and a key pressed exactly then can still be lost.
- **A sixth line in `ON STRIG GOSUB`** is a `Syntax error`. The VG-8020 crashes on it.

## In zerobas

The interrupt is C-BIOS's. Its routine at `&H0038` calls the hook `H.TIMI` (`&HFD9F`), which BASIC leaves free for extensions. Then it looks at sprite collisions and the
`INTERVAL` count, plays one frame of music, scans the keyboard and looks at the triggers. For each event it sets a bit in that trap's entry in `TRPTBL`, and counts it in `ONGSBF` when the trap may run
([cbios/src](../../cbios/src)).

BASIC looks at `INTFLG` (Ctrl-STOP) and `ONGSBF` before every statement, in `exec_stmt` in [basic/interp.asm](../../basic/interp.asm). `check_traps` in
[basic/traps.asm](../../basic/traps.asm) then does the `GOSUB`. Its frame on the stack holds the address of the trap's entry, so `RETURN` can switch the trap on again.

The tests are `make stop-trap-acceptance strig-trap-acceptance key-trap-acceptance sprite-trap-acceptance interval-trap-acceptance trapsvc-acceptance trapstmt-acceptance time-acceptance
play-acceptance direct-ctrl-acceptance bootkey-acceptance gcdi-acceptance`.

## Related pages

- Keywords: [`ON`](../keywords/ON.md) (and `ON INTERVAL`), [`KEY`](../keywords/KEY.md),
  [`STRIG`](../keywords/STRIG.md), [`SPRITE`](../keywords/SPRITE.md),
  [`STOP`](../keywords/STOP.md), [`CONT`](../keywords/CONT.md),
  [`RETURN`](../keywords/RETURN.md), [`TIME`](../keywords/TIME.md),
  [`PLAY`](../keywords/PLAY.md), [`BEEP`](../keywords/BEEP.md).
- Concepts: [errors.md](errors.md) (`ON ERROR GOTO`),
  [screen-editor.md](screen-editor.md), [screen-modes.md](screen-modes.md),
  [disk.md](disk.md), [memory-map.md](memory-map.md).
- More keywords: [`GOSUB`](../keywords/GOSUB.md).
