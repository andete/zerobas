<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `PLAY` — play music in the background

> **Compared with the real machines:** the differences are listed [below](#differences-from-the-reference).

## Summary

`PLAY "mml"` plays music written in MML, a small music language of note letters and commands, on up to three voices of
the sound chip at once. The statement returns straight away — unless the music already waiting fills the queue — and the
music plays on in the background while the program runs. `PLAY(n)` asks whether a voice is still playing.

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
  top of octave 4, not the B below it, and `B#` is the C at the bottom of the same octave.
- **A number too big for its command is refused**, even when it would wrap
  round to a legal value: `T65568` is error 5, not `T32`. `M65535` is legal.
- **`&` (tie), `>` and `<` (octave up and down) are not part of it.** They are error 5.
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
  half a second on both. Switching an MSX2 or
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
- **CTRL+STOP while `PLAY` waits** for room in the queue ends the music and the program: `Break in <line>`, and `CONT` goes on behind the `PLAY`. With a
  `STOP` trap the music ends and the handler runs ([results](../../evidence/brkcont_probe.out)).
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

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_play.out)).

## How `PLAY` waits for room

The original machines have two odd faults here, and zerobas has them too ([measured](../../evidence/playwait_probe.out) on the VG-8020 and the NMS 8250).

- A voice without a string is finished at once, before voice 1 is read. An empty string `""` is finished when its turn comes and there is room.
- The voices take turns. A voice goes on until fewer than 8 bytes of its queue are free; then the next voice has its turn.
- A voice that runs out of room looks one character further. If its string ends there, it is finished and does not wait.
- **A voice that has to wait inside an `X` string does not come back to the string around it**: the rest of the outer string is not
  played. Waiting inside `X` strings more than two deep is error 5.
- Tempo, octave, length, volume and envelope are kept in the published voice blocks at `&HFB41`.

The string itself is read as [`DRAW`](DRAW.md#how-the-string-is-read) reads its own.

## Differences from the reference

**Computed strings in more than one voice.** `PLAY "T120L16"+A$,"T120L16"+B$` does not play what it says on the
VG-8020 and the CF-3300: the music lasts longer than the notes given (43 ticks instead of 22 in the shortest case,
715 instead of 125 in the longest). One computed string, or strings held in variables, play correctly there.
zerobas plays all of them as written ([times](../../evidence/playtemp.out)).

**`PLAY` returns sooner.** Both machines read the whole string before the first note, as far as it fits in the
queue. zerobas reads 24 notes in 45 ms, the VG-8020 in 126, so the music starts and ends that much earlier; the
notes last equally long ([times](../../evidence/playspeed_probe.out)).

## Related concepts

- [FM music](../concepts/fm-music.md) — `CALL MUSIC` and `PLAY #2`, on an MSX2+, a turbo R or with an MSX-MUSIC cartridge
- [Interrupts and traps](../concepts/interrupts-and-traps.md) — what runs between statements

## In zerobas

- `PLAY` is in [basic/mcl.asm](../../basic/mcl.asm): the reader shared with `DRAW` (`mcl_...`) and the voices and commands of `PLAY` (`pl_...`).
- The function `PLAY(n)`, `ev_f_play`, is in [basic/play.asm](../../basic/play.asm).
- The background player is the BIOS's ([cbios/src/player.asm](../../cbios/src/player.asm)), run from the timer interrupt.
- The BIOS's [`BEEP`](../bios/BEEP.md), and so also the beep of an error, `STOP` and a break, stops the music.
- Design notes: [spec-basic-audio-play.md](../spec-basic-audio-play.md) and
  [spec-basic-playfn.md](../spec-basic-playfn.md); where they disagree with
  this page, this page is current.

The tests are `make playqueue-acceptance mclread-acceptance playwait-acceptance play-acceptance playeq-acceptance playarr-acceptance play-trace-acceptance gicini-acceptance kwsweep kwram basicint-acceptance pin-check`.
