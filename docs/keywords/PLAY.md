<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `PLAY` — play music in the background

> **Status (2026-12-25):** level 3 — happy path ✓ · reasonable time ✓ · common
> errors ✓ · RAM usage not yet proven · every error ✓. Two recorded
> differences, both small (below).
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

`PLAY "mml"` plays music written in MML, a small music language of note
letters and commands, on up to three voices of the sound chip at once. The
statement returns straight away — unless the music already waiting fills the
queue — and the music plays on in the background while the program runs. `PLAY(n)` asks whether a voice is still playing.
zerobas plays the same notes, at the same pitch, volume and length, as the
Philips VG-8020, and raises the same errors, in every case we have measured.

## Syntax

```
PLAY <string>[,<string>[,<string>]]
PLAY(<voice>)                        (a function: is it playing?)
```

Each string is any string expression (`PLAY A$,B$` works) and drives one
voice: the first channel A, the second B, the third C. An empty string `""`
leaves that voice alone, so `PLAY "","","C"` plays on the third voice only.

## Details

### The MML commands

| command | meaning | refused (error 5) |
|---|---|---|
| `A`–`G` | a note; `#` or `+` raises it, `-` lowers it; a number after it is its length | — |
| `N` n | a note by number, 1–96 (`N1` is C#1, `N96` is C9). A `;` after the number may be followed by a length, 1–64, with dots, as after a note letter: `N40;8`, `N=A;4.` | `N97`, `N40 8`, `N40;65`, `N0;8` |
| `R` | a rest; a number after it is its length, and a bare `R` is a quarter whatever `L` says | `R0`, a bare `R.` |
| `O` n | octave, 1–8 | `O9` |
| `L` n | default note length, 1–64 (bigger is shorter); a `.` after a length dots it | `L0` |
| `T` n | tempo, 32–255 | `T31` |
| `V` n | volume, 0–15 | `V16` |
| `S` n | envelope shape | `S16` |
| `M` n | envelope period, 1–65535 | `M0` |
| `X` var`;` | play the MML held in a string variable, then carry on | `X` with no `;` |

- **An accidental stays inside its octave.** `C-` in octave 4 is the B at the
  top of octave 4, not the B below it, and `B#` is the C at the bottom of the
  same octave. Both machines do this at every octave.
- **A number too big for its command is refused**, even when it would wrap
  round to a legal value: `T65568` is error 5, not `T32`. `M65535` is legal.
- **`&` (tie), `>` and `<` (octave up and down) are not MSX1 MML.** Both
  references refuse them with error 5, and so does zerobas.
- **`X` runs a sub-string like a subroutine**: the outer string continues
  after it, and settings made inside it (an `O7`, say) stay in force after it.
  `X` may be nested. An undefined variable is an empty string; a numeric one is
  `Type mismatch` (13); a string that includes itself ends in `Out of memory`
  (7), which `ON ERROR` can trap.
- **A command's number can come from a variable**, written `=name;`:
  `PLAY "T=T;V=V;O=O;"`. `T`, `V`, `N`, `O`, `L`, `S`, `M` and `R` take it; a
  note's length does not (`C=L;` is error 5). The value is cut toward zero
  the way `CINT` cuts (`O=X;` with X = 8.6 plays octave 8), and a value past
  32767 is `Overflow` (6). An undefined variable is 0, a string variable is
  `Type mismatch` (13), and a missing `;`, a number written in place of the
  name or a bracketed name is error 5. Spaces inside are allowed.
- **An array element works too**: `PLAY "V=A(1);"`, `"O=B%(J,2);"`. Each
  subscript must be a number or a plain variable (an expression such as
  `A(J+1)` is `Syntax error`); out of range, or the wrong number of
  subscripts, is `Subscript out of range` (9); an array never dimensioned
  reads 0.
- **A tune lasts as long on a 60 Hz machine as on a 50 Hz one**: a quarter note
  at `T120` is 25 ticks of `TIME` on a European machine and 30 on a Japanese one,
  half a second on both
  ([`playrate60.out`](../../evidence/playrate60.out)). Switching an MSX2 or
  later between 50 and 60 Hz with `VDP(10)` does not change the number, so the
  tune then plays faster or slower
  ([Generations and countries](../concepts/generations.md)).
- **No note or rest lasts less than 5 ticks of the 50 Hz clock** (60 Hz on a
  Japanese machine), however fast the tempo and short the length: 16 notes of
  `T255L64` take 80 ticks, not 16. Above that the tempo rules as written
  (`T120L16` is 6 ticks a note). The floor applies after the dots, and to
  notes behind long ones in the queue as much as to notes alone.
- **The music outlives the program.** A clean `END` leaves it playing, and so
  do `NEW` and a trapped error. An *untrapped* error or `STOP` stops
  it and silences the sound chip; `CONT` does not bring it back. `BEEP` stops
  it too; `SOUND` does not.
- **A `PLAY` that names fewer voices than are playing** leaves the others
  playing: `PLAY "C"` while voice 2 is busy does not cut voice 2 off.
- **A `PLAY` while a voice is still playing adds to it.** The notes queue up
  behind the ones still waiting, so a song can be played one bar per `PLAY`,
  straight from `DATA`. Each voice queues up to 128 bytes: a note takes 5, a
  rest 3, and each `PLAY` 1 more; an `M` adds 2 to the next note, and the
  other settings take nothing. When the queue is full, `PLAY` waits until the
  music has played enough to take the rest: twelve bars of seven notes in a
  loop return at once three times, then each `PLAY` about one bar later.
- **The voices meet at the end of each `PLAY`.** A voice that finishes its
  part waits, silent, until every other voice still playing has finished
  too, and only then goes on to what was queued after it — even when the next
  `PLAY` names that voice alone. While it waits, `PLAY(n)` for it is 0.
- **`BEEP` starts `PLAY` afresh**: the queues are emptied and tempo, octave,
  length, volume and envelope go back to their defaults (T120 O4 L4 V8).

### `PLAY(n)`

- `PLAY(0)` is −1 if **any** voice is playing, 0 if all are quiet.
- `PLAY(1)`, `PLAY(2)`, `PLAY(3)` ask about voice 1, 2, 3.
- The argument is truncated toward zero: `PLAY(3.7)` is `PLAY(3)`.
- `PLAY(4)` and `PLAY(-1)` are `Illegal function call` (error 5).

### Errors

| situation | error |
|---|---|
| a value out of range, an unknown command letter (`PLAY "H"`), `&`, `>`, `<` | 5 `Illegal function call` |
| a number instead of a string (`PLAY 5`, `PLAY "C",5`) | 13 `Type mismatch` |
| `X` naming a numeric variable (`PLAY "XA;"`) | 13 `Type mismatch` |
| `X` sub-strings that include themselves | 7 `Out of memory` |
| nothing after `PLAY`, or a trailing comma (`PLAY "A",`) | 24 `Missing operand` |
| an empty slot before a comma (`PLAY ,"E"`), or four strings | 2 `Syntax error` |

## Example

```
10 ON ERROR GOTO 100
20 PLAY "T120O4L8CDEFG","O3L2C"
30 FOR I=1 TO 9:NEXT
40 FOR I=0 TO 3:PRINT PLAY(I);:NEXT
50 PRINT
60 IF PLAY(0) THEN 60
70 PRINT PLAY(0)
80 PLAY "V16C"
90 END
100 PRINT "Error";ERR:RESUME NEXT
RUN
-1 -1 -1  0
 0
Error 5
```

Two voices are given, so `PLAY(0)`, `PLAY(1)` and `PLAY(2)` read −1 and
`PLAY(3)` reads 0. Line 60 waits until the music has finished.

Run on the VG-8020 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_play.out`](../../evidence/kwdoc_play.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## How `PLAY` waits for room

Measured on the VG-8020 and the NMS 8250 ([`playwait_probe.out`](../../evidence/playwait_probe.out),
[`vcbstate_probe.out`](../../evidence/vcbstate_probe.out)); zerobas does the same, faults included.

- A voice without a string is finished at once, before voice 1 is read. An empty string `""` is finished when its turn comes and there is room.
- The voices take turns. A voice goes on until fewer than 8 bytes of its queue are free; then the next voice has its turn.
- A voice that runs out of room looks one character further. If its string ends there, it is finished and does not wait.
- **A voice that has to wait inside an `X` string does not come back to the string around it**: the rest of the outer string is not
  played. Waiting inside `X` strings more than two deep is error 5. Both are faults of the reference that a program can hear.
- Tempo, octave, length, volume and envelope are kept in the published voice blocks at `&HFB41`, in the reference's layout.

The string itself is read as [`DRAW`](DRAW.md#how-the-string-is-read) reads its own.

## Differences from the reference

**Computed strings in more than one voice.** `PLAY "T120L16"+A$,"T120L16"+B$` does not play what it says on the
VG-8020 and the CF-3300: the music lasts longer than the notes given (43 ticks instead of 22 in the shortest case,
715 instead of 125 in the longest). One computed string, or strings held in variables, play correctly there.
zerobas plays all of them as written; copying the fault would help no program. Times:
[`playtemp.out`](../../evidence/playtemp.out).

**`PLAY` returns sooner.** Both machines read the whole string before the first note, as far as it fits in the
queue. zerobas reads 24 notes in 45 ms, the VG-8020 in 126, so the music starts and ends that much earlier; the
notes last equally long ([times](../../evidence/playspeed_probe.out)).

The one rung not yet proven is **RAM usage**: the work-area cells written
differ between the machines, and in the last comparison (2026-10-01) three of
the ten test programs also showed a different amount of free string space.

## What we found, and how

- **What a full queue does inside an `X` string** (2026-12-25). When `DRAW` and `PLAY` got one reader, the waiting was measured first:
  29 cases with a string just too long for the queue. zerobas used to read a string again from its start each time it waited, and so
  finished strings that the references cut short; it also marked only the voices it was given as playing, so `PLAY(n)` on the very next
  statement could differ. Both now follow the references.

- **When the music starts — not a difference after all** (measured
  2026-11-06, D-PLAYSTART). It looked as if the VG-8020 started a song a few
  ticks later than zerobas. A grid of `PLAY`s, varying the number of notes,
  the tempo, the voices and how the lengths are written, timed on the VG-8020,
  the CF-3300 and zerobas, shows the same rule on all three: the music starts
  when the statement has finished reading its strings, or as soon as the queue
  is full, and from there it lasts exactly as long
  ([readings](../../evidence/playstart_grid.out)). What differs is how long
  the statement takes to read its strings, and that is speed, not behaviour.

- **A `PLAY` while a voice was playing replaced its music** (fixed
  2026-10-31, D-PLAYQUEUE; found by a jukebox test program). A song played
  bar by bar kept only its last bar: four bars took 396 jiffies on the
  VG-8020 and 104 here. Now the music queues as on the VG-8020, with the same
  number of bytes per note, rest and `PLAY` (measured by watching the queue's
  pointers in the documented work area), `PLAY` waits when the queue is full,
  and the voices meet at the end of each `PLAY`. Two bugs in the first version
  were caught by the existing tests: `BEEP` lost its place in the line, and
  an envelope note with a new `M` was played at a wrong volume.
- **Short notes were too short, and a bare `R` took `L`'s length** (fixed
  2026-11-05, D-PLAYRATE / D-PLAYBARER / D-PLAYRDOT). Eight `T255L64` notes took
  41 ticks on the VG-8020 and 9 here. Measuring first ruled out the obvious
  guess, that `PLAY` cannot fill its queue fast enough: short notes queued
  behind long ones were just as slow. Every note and rest simply lasts at least
  5 ticks, on the VG-8020 and the CF-3300 alike
  ([readings](../../evidence/playrate_grid_3way.out)). The same programs showed
  that a bare `R` is a quarter whatever `L` says, and that `R.` is error 5 on
  both references ([readings](../../evidence/playrate_rdot.out)). All three
  now match ([after](../../evidence/playrate_rest_after.out)).
- **A `PLAY` waiting for room returned a jiffy late every few bars**
  (fixed 2026-11-05, D-PLAYPHASE; found when an interpreter speed-up turned
  the queue test red). Twelve bars `PLAY`ed in a loop return 98 jiffies apart
  on the VG-8020; here the gaps ran 97, 98, 99 in turn, and which of them a
  program saw depended on how its other statements happened to line up with
  the 50 Hz tick ([readings](../../evidence/playphase_k.out)). The waiting
  `PLAY` re-reads its string each time it tries for room, and that try took
  about a whole tick, so it noticed the room either in the tick it appeared or
  the next. The note-length calculation inside that try is now much shorter,
  and a try that straddles a tick is repeated at once instead of waiting
  another; the gaps are 98 every time, whatever the program does around the
  `PLAY` ([readings](../../evidence/playphase_k_after.out)).
- **`BEEP` kept the tempo and the other `PLAY` settings** (fixed 2026-10-31,
  found with D-PLAYQUEUE). After `PLAY "T255L16"` and `BEEP`, a `C` lasted 3
  jiffies here and 27 on the VG-8020, which goes back to its defaults; a
  trapped error keeps them on both.

- **An array element after `=` was error 5** (fixed 2026-10-30,
  D-PLAYEQARR); twenty forms measured
  ([readings](../../evidence/playarr_measure.out)).
- **`=name;` was error 5 in every form** (fixed 2026-10-30, D-PLAYEQ), where
  the VG-8020 takes it for eight commands. Found by a turtle-graphics program
  written for the program ladder; thirty forms measured
  ([readings](../../evidence/playeq_measure.out)).
- **A voice given as a string variable played nothing** (fixed 2026-10-22,
  D-PLAYIY). `A$="L1CDEFGAB":PLAY "",A$` sounded no voice at all; both
  references sound voice 2. Looking up a variable's value is a call into
  zerobas's second ROM, and that call changed a register `PLAY` was keeping its
  place in. So the variable's details were written somewhere else in memory.
  In a long program that place was the program itself: the tape game Blocker
  lost its lines from 140 on and stopped with `Undefined line number in 88`.
  Found by watching which code wrote to the damaged line, on zerobas only. The
  call now hands that register back for every caller. The earlier tests had
  missed it because the host test harness stands in for that call and never
  changed the register; a test now runs the real call.
- **A game plays its music by calling BASIC's own `PLAY` code directly**
  (supported 2026-10-15, D-AVTAK). A View to a Kill jumps into the reference's
  `PLAY` handler at the fixed address `&H73E5`, with its own music strings, and
  expects it to return. Measured from the outside on the VG-8020 with our own
  test code: valid strings are queued as music, an invalid character is error 5,
  a number is error 13. zerobas now has the same behaviour at that address, and
  the game loads and plays again; it had stopped with `Syntax error in 140` when
  other code at that address moved.
- **`PLAY(n)` did not exist** (added 2026-08-28, D-PLAYFN). `PLAY(0)` was
  `Missing operand`. Measuring it showed that `n = 0` means "any voice" rather
  than "the first voice" — two rules that agreed until a program played only
  the second or the third voice — and that the argument is truncated, not
  rounded.
- **Too-large numbers slipped through** (fixed 2026-08-31, D-PLAYCORNER).
  `T65568` wrapped round to `T32` and played; `M0` was accepted. Both
  references refuse all of them.
- **Accidentals at the edge of an octave played the wrong note** (fixed
  2026-08-31, D-CLAMPPITCH). zerobas borrowed from the next octave; a trace of
  the sound chip showed the reference stays inside the octave.
- **A shorter `PLAY` cut another voice off** (fixed 2026-08-31, D-MUSICF): the
  other voice stopped advancing but kept sounding, forever.
- **An aborted program kept playing forever** (fixed 2026-09-03, D-GICINI). An
  untrapped error, `STOP`, or a `BEEP` stops the music on both references.
  zerobas had a note in the code deferring this to a later slice; the later
  slice shipped and the note was never revisited.
- **`N` was a semitone flat, and `>` and `<` were accepted** (fixed 2026-09-15,
  D-KWPLAY). Both came out of designing rows that read the sound chip's
  registers while a note plays, rather than only asking `PLAY(n)` whether
  something is playing.
- **`X` substring execution arrived on 2026-09-24** (D-PLAYX12), the last
  missing piece of MSX1 MML. Joost ruled the shape: *"Tenant walks the
  chain"* — the music parser looks the variable up itself.

## Where it lives

- `PLAY` is in [basic/mcl.asm](../../basic/mcl.asm): the reader shared with `DRAW` (`mcl_...`) and the voices and commands of `PLAY` (`pl_...`).
- The function `PLAY(n)`, `ev_f_play`, is in [basic/play.asm](../../basic/play.asm).
- The background player is the BIOS's ([cbios/src/player.asm](../../cbios/src/player.asm)), run from the timer interrupt.
- The BIOS's [`BEEP`](../bios/BEEP.md), and so also the beep of an error, `STOP` and a break, stops the music.
- Design notes: [spec-basic-audio-play.md](../spec-basic-audio-play.md) and
  [spec-basic-playfn.md](../spec-basic-playfn.md); where they disagree with
  this page, this page is current.

## Related concepts

- [FM music](../concepts/fm-music.md) — `CALL MUSIC` and `PLAY #2`, on an MSX2+, a turbo R or with an MSX-MUSIC cartridge
- [Interrupts and traps](../concepts/interrupts-and-traps.md) — what runs between statements

## Tests that cover it

- `make playqueue-acceptance` — the bytes each MML element takes in the queue,
  an `M` left over across `PLAY` and `BEEP`, a song queued bar by bar (when
  `PLAY` waits), the voices meeting, and `BEEP`'s reset (D-PLAYQUEUE).
- `make mclread-acceptance`, `make playwait-acceptance` — how the strings are read and what a full queue does, on MSX1 and MSX2.
- `tests/test_mcl.py` — the tones and lengths, against the measured numbers.
- `make play-acceptance` — MML parsing and errors, and the `PLAY(n)` values,
  against the VG-8020.
- `make playeq-acceptance` — `=name;` for every command that takes it, and the
  ways it fails (D-PLAYEQ); and the length after `N`'s number.
- `make playarr-acceptance` — `=name;` with an array element (D-PLAYEQARR).
- `make play-trace-acceptance` — the sound chip's registers, frame by frame,
  while music plays.
- `make gicini-acceptance` — what stops the music and what does not.
- `make kwsweep` — one row per MML command, each reading the sound chip back,
  and the error rows.
- `make kwram` — the RAM-usage comparison.
- `make basicint-acceptance` — the `&H73E5` entry games call, against the
  VG-8020; `make pin-check` keeps it at that address.
