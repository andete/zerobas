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
| `A`–`G` | a note; `#` or `+` raises it, `-` lowers it; a number after it is its length, up to 64 (`C0` is accepted too) | `C65` |
| `N` n | a note by number, 1–96 (`N1` is C#1, `N96` is C9); `N0` is a rest of 5 ticks. A `;` after the number may be followed by a length, 1–64, with dots, as after a note letter: `N40;8`, `N=A;4.` | `N`, `N97`, `N40 8`, `N40;65`, `N0;8` |
| `R` | a rest; a number after it is its length, and a bare `R` is a quarter whatever `L` says | `R0`, a bare `R.` |
| `O` n | octave, 1–8 | `O9` |
| `L` n | default note length, 1–64 (bigger is shorter), without a dot | `L0`, `L8.` |
| `T` n | tempo, 32–255 | `T31` |
| `V` n | volume, 0–15 | `V16` |
| `S` n | envelope shape | `S16` |
| `M` n | envelope period, 1–65535 | `M0` |
| `X` var`;` | play the MML held in a string variable, then carry on | `X` with no `;` |

- **An accidental stays inside its octave.** `C-` in octave 4 is the B at the
  top of octave 4, not the B below it, and `B#` is the C at the bottom of the same octave.
- **A number too big for its command is refused**, even when it would wrap
  round to a legal value: `T65568` is error 5, not `T32`. `M65535` is legal.
- **A setting without a number** (`T`, `O`, `L`, `V`, `S`, `M`) goes back to T120, O4, L4, V8, S1 or M255. With a `;` behind it, it is 0: `V;` is silent,
  `T;` is error 5.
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
- **`RUN` leaves it all alone**: the music plays on, and tempo, octave, length and volume stay.
- **An error in one string** ([measured](../../probes/basic/answers/trap_music_edges.bas)) ends the reading of all three, and nothing starts; music that is playing plays on. The notes read before it stay in the queue: they sound with the next `PLAY` ([measured](../../probes/basic/answers/play_errors.bas)). When the program catches the error with `ON ERROR`, that next `PLAY` sounds only in as many voices as the failed one had strings, on the originals too; a `BEEP` between them gives all three back ([measured](../../probes/basic/answers/playvoices.bas)).
- **`BEEP` starts `PLAY` afresh**: the queues are emptied and tempo, octave,
  length, volume and envelope go back to their defaults (T120 O4 L4 V8).

### `PLAY(n)`

- `PLAY(0)` is −1 if **any** voice is playing, 0 if all are quiet.
- `PLAY(1)`, `PLAY(2)`, `PLAY(3)` ask about voice 1, 2, 3.
- Right behind a `PLAY` that starts the music all of them are −1, also for a voice without a string, until the next tick of the timer. When music was
  playing already, only the voices that have notes are.
  That is why the example waits a moment in line 30.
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

The number of `PLAY(n)` is checked before the closing bracket is looked for, so `PLAY(4` without it is error 5 and
not error 2 ([program](../../probes/basic/answers/bracket.bas)).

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
- Design notes: [spec-basic-audio-play.md](../archive/spec-basic-audio-play.md) and
  [spec-basic-playfn.md](../archive/spec-basic-playfn.md); where they disagree with
  this page, this page is current.

The tests are `make playqueue-acceptance mclread-acceptance playwait-acceptance play-acceptance playeq-acceptance playarr-acceptance play-trace-acceptance gicini-acceptance kwsweep statesweep-acceptance basicint-acceptance pin-check`.

## Not measured


- How the notes sound.

## How it was measured

> **Spec:** FINAL (2026-12-30)

Every rule below is a sentence and a check, run over the measured cases it names ([how that works](../spec-method.md)). ✓ means that it holds in all of them. The
first column of results is the Philips VG-8020, the second zerobas.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/basic/spec/play_rules.py -- do not edit; `python3 tools/spec_rules.py probes/basic/spec/play_rules.py --write` -->

**15 rules; 15 hold on the reference. Of the 1855 recorded outputs (each case's error, V (9 before), and the bytes that PLAY added to the queues of the three voices): 1855 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. The statement

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PLAY-VOICES** The three strings are the voices A, B and C, each with settings of its own. A voice whose string is empty or left out plays nothing. A fourth string is an error. | 16 | ✓ | ✓ |

#### 2. Notes

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PLAY-NOTE** A letter A to G is a note of the octave, a # or + behind it makes it a semitone higher and a - lower. It stays in its octave: C- is the B at the top, B# the C at the bottom. A second sign is an error. Small letters are the same as capitals. The queue gets the period of the sound chip, 3579545 / 32 / frequency with A at 440 Hz in octave 4, as a whole number: 3421, 3228, 3047, 2876, 2715, 2562, 2419, 2283, 2155, 2034, 1920 and 1812 for C to B in octave 1. One octave higher it is a half of that, two a quarter, and so on, rounded once. | 37 | ✓ | ✓ |
| **R-PLAY-NUMBER** N1 to N96 are the notes from C# in octave 1 up to C at the top; the octave of O does not matter. N0 is a rest of 5 ticks. What stands behind a ; is a length as behind a letter. | 28 | ✓ | ✓ |

#### 3. Lengths

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PLAY-LENGTH** The number behind a note is its length, 1 to 64, the part of a whole note; without one, or with 0, it is L's. A note takes 12000 / (T x length) ticks of 1/50 second, cut to a whole number. A dot adds half of the note, each further one half of that half. Half a tick is added as a whole one, but not passed on: 25 ticks are 38, 44 and 47 with one, two and three dots. The shortest note takes 5 ticks. | 40 | ✓ | ✓ |
| **R-PLAY-REST** R is a rest, with a length as behind a note, but without one it is a quarter, whatever L says. R0, R. and R; are error 5 (Illegal function call). | 15 | ✓ | ✓ |

#### 4. Settings

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PLAY-TEMPO** T is the number of quarter notes a minute, 32 to 255. | 21 | ✓ | ✓ |
| **R-PLAY-VOLUME** V is the volume, 0 to 15. S, 0 to 15, takes the shape of an envelope in its place, until the next V. M is the envelope's period, 1 to 65535; it goes to the sound chip with the next note, and only when it has changed. | 40 | ✓ | ✓ |
| **R-PLAY-OCTAVE** O is the octave, 1 to 8. | 10 | ✓ | ✓ |
| **R-PLAY-BARE** A letter without a number sets what BEEP sets: T120, O4, L4, V8, S1 and M255. A ; alone behind it stands for 0, so L;, O; and R; are error 5. | 17 | ✓ | ✓ |
| **R-PLAY-KEEPS** The settings of each voice stay from one PLAY to the next, until BEEP. What a string has set before an error stays too. | 15 | ✓ | ✓ |

#### 5. Variables

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PLAY-VARIABLE** =name; stands for a number behind T, O, L, V, S, M, N and R, not behind a note. The name may be an element of an array; without a DIM the array is made with the elements 0 to 10. A negative value counts as 65536 more, which only M takes. The value is cut to a whole number; outside -32768 to 32767 it is error 6 (Overflow), and a string is error 13 (Type mismatch). | 30 | ✓ | ✓ |
| **R-PLAY-SUBSTRING** Xname; plays the string in that variable and goes on behind the ;. What it sets stays set. A string that plays itself ends in error 7 (Out of memory). | 15 | ✓ | ✓ |

#### 6. PLAY(n)

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PLAY-FUNCTION** PLAY(1), PLAY(2) and PLAY(3) are -1 when that voice plays, otherwise 0, and PLAY(0) is -1 when one of them does. The number is cut to a whole one. A rest counts as playing. Right behind a PLAY that starts the music all three are -1, up to the next tick, also a voice without a string. Another number is error 5 (Illegal function call). | 50 | ✓ | ✓ |

#### 7. Errors

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-PLAY-FORM** Any other sign in a string is error 5 (Illegal function call): &, < and > too, a ; that is not right behind a note, a letter or a number, a tab. Blanks do not count. Nothing starts, but the notes before it stay in the queue and sound with the next PLAY. | 19 | ✓ | ✓ |
| **R-PLAY-ERROR** The whole statement is checked before the first note, so an error here plays nothing. Nothing behind PLAY or behind the last comma is error 24 (Missing operand), a number error 13 (Type mismatch), other wrong forms error 2 (Syntax error). | 18 | ✓ | ✓ |

<!-- RULES END -->

### The runs

[`kply.py`](../../probes/basic/spec/kply.py) runs each case in a BASIC program with `ON ERROR` on a Philips VG-8020 and on zerobas, both without a disk, each after a `BEEP`. What is kept: the error, `V` (9 before), and the bytes that `PLAY` added to the queues of the three voices in the published work area. A note there is its length in ticks, its volume or envelope, and its tone; `FF` ends a voice.
[Its results](../../evidence/KPL_run1.out) are compared with what the model in [`kply_model.py`](../../probes/basic/spec/kply_model.py) says must come out.
The cases, `[KPL PLAY 0]` and on:

- 0: `PLAY"C"`, 1: `PLAY"D"`, 2: `PLAY"E"`, 3: `PLAY"F"`, 4: `PLAY"G"`, 5: `PLAY"A"`, 6: `PLAY"B"`, 7: `PLAY"c"`, 8: `PLAY"O4C+"`, 9: `PLAY"C#"`, 10: `PLAY"C-"`, 11: `PLAY"D-"`, 12: `PLAY"D#"`, 13: `PLAY"E+"`, 14: `PLAY"E-"`, 15: `PLAY"E#"`, 16: `PLAY"F-"`, 17: `PLAY"F+"`, 18: `PLAY"F#"`, 19: `PLAY"G-"`, 20: `PLAY"G+"`, 21: `PLAY"A-"`, 22: `PLAY"A#"`, 23: `PLAY"B-"`, 24: `PLAY"B+"`, 25: `PLAY"B#"`, 26: `PLAY"C++"`, 27: `PLAY"C+-"`, 28: `PLAY"O1C"`, 29: `PLAY"O1C-"`, 30: `PLAY"O8B"`, 31: `PLAY"O8B#"`, 32: `PLAY"O2A"`, 33: `PLAY"O7F"`, 34: `PLAY"O5C"`, 35: `PLAY"O6E"`, 36: `PLAY"O3G"`
- 37: `PLAY"N1"`, 38: `PLAY"N2"`, 39: `PLAY"N12"`, 40: `PLAY"N13"`, 41: `PLAY"N36"`, 42: `PLAY"N37"`, 43: `PLAY"N95"`, 44: `PLAY"N96"`, 45: `PLAY"N97"`, 46: `PLAY"N0"`, 47: `PLAY"N"`, 48: `PLAY"N40"`, 49: `PLAY"N40;8"`, 50: `PLAY"N40;8."`, 51: `PLAY"N40;"`, 52: `PLAY"N40;C"`, 53: `PLAY"N40 8"`, 54: `PLAY"N40;65"`, 55: `PLAY"N40;0"`, 56: `PLAY"N0;8"`, 57: `PLAY"N0L8"`, 58: `PLAY"O7N1C"`, 59: `PLAY"N-1"`, 60: `PLAY"N256"`, 61: `PLAY"N297"`, 62: `PLAY"N4 0"`, 63: `PLAY"N40."`, 64: `PLAY"N40;L8"`
- 65: `PLAY"C1"`, 66: `PLAY"C2"`, 67: `PLAY"C3"`, 68: `PLAY"C4"`, 69: `PLAY"C7"`, 70: `PLAY"C8"`, 71: `PLAY"C16"`, 72: `PLAY"C32"`, 73: `PLAY"C64"`, 74: `PLAY"C65"`, 75: `PLAY"C0"`, 76: `PLAY"C5"`, 77: `PLAY"C4."`, 78: `PLAY"C4.."`, 79: `PLAY"C1..."`, 80: `PLAY"C."`, 81: `PLAY"C.."`, 82: `PLAY"C8.D"`, 83: `PLAY"C#8"`, 84: `PLAY"C8#"`, 85: `PLAY"C-8"`, 86: `PLAY"L8C"`, 87: `PLAY"L8CD4E"`, 88: `PLAY"L8C."`, 89: `PLAY"L1C"`, 90: `PLAY"L64C"`, 91: `PLAY"L65"`, 92: `PLAY"L0"`, 93: `PLAY"L"`, 94: `PLAY"L8.C"`, 95: `PLAY"L."`, 96: `PLAY"L3CC"`, 97: `PLAY"C 1 6"`, 98: `PLAY"C4;"`, 99: `PLAY"C4;D"`, 100: `PLAY"C;D"`, 101: `PLAY"C256"`, 102: `PLAY"C260"`
- 103: `PLAY"R"`, 104: `PLAY"R4"`, 105: `PLAY"R1"`, 106: `PLAY"R8"`, 107: `PLAY"R8."`, 108: `PLAY"R64"`, 109: `PLAY"R65"`, 110: `PLAY"R0"`, 111: `PLAY"R."`, 112: `PLAY"R4."`, 113: `PLAY"L8R"`, 114: `PLAY"L8RC"`, 115: `PLAY"R;C"`, 116: `PLAY"CR8C"`, 117: `PLAY"R256"`
- 118: `PLAY"T32C"`, 119: `PLAY"T60C"`, 120: `PLAY"T120C"`, 121: `PLAY"T121C"`, 122: `PLAY"T255C"`, 123: `PLAY"T31"`, 124: `PLAY"T256"`, 125: `PLAY"T0"`, 126: `PLAY"T"`, 127: `PLAY"T255L64C"`, 128: `PLAY"T255C16"`, 129: `PLAY"T200C16"`, 130: `PLAY"T32C1."`, 131: `PLAY"T32C1"`, 132: `PLAY"T100L3C"`, 133: `PLAY"T150C8."`, 134: `PLAY"T77C5"`, 135: `PLAY"T65568"`, 136: `PLAY"T-120"`, 137: `PLAY"T255C64..."`, 138: `PLAY"T240C64R64"`
- 139: `PLAY"V0C"`, 140: `PLAY"V15C"`, 141: `PLAY"V16"`, 142: `PLAY"V8C"`, 143: `PLAY"V"`, 144: `PLAY"V9"`, 145: `PLAY"V10CC"`, 146: `PLAY"V5CV6D"`, 147: `PLAY"S0C"`, 148: `PLAY"S1C"`, 149: `PLAY"S15C"`, 150: `PLAY"S16"`, 151: `PLAY"S"`, 152: `PLAY"S8C"`, 153: `PLAY"S8CC"`, 154: `PLAY"S8V9C"`, 155: `PLAY"V9S8C"`, 156: `PLAY"S8M100C"`, 157: `PLAY"M100S8C"`, 158: `PLAY"M100C"`, 159: `PLAY"M1C"`, 160: `PLAY"M65535C"`, 161: `PLAY"M0"`, 162: `PLAY"M65536"`, 163: `PLAY"M"`, 164: `PLAY"M256S1CD"`, 165: `PLAY"S1M255C"`, 166: `PLAY"S1M5CM5C"`, 167: `PLAY"S1M5CS1C"`, 168: `PLAY"M255C"`, 169: `PLAY"V3R4C"`, 170: `PLAY"S3R4C"`, 171: `PLAY"M9R4C"`, 172: `PLAY"V-1"`, 173: `PLAY"V256"`, 174: `PLAY"M-1C"`, 175: `PLAY"M32768C"`, 176: `PLAY"S256"`, 177: `PLAY"V9V3C"`, 178: `PLAY"S1S2C"`
- 179: `PLAY"T60TC"`, 180: `PLAY"O6OC"`, 181: `PLAY"L8LC"`, 182: `PLAY"V3VC"`, 183: `PLAY"S3SC"`, 184: `PLAY"M9MC"`, 185: `PLAY"V3SC"`, 186: `PLAY"S3VC"`, 187: `PLAY"L8L;C"`, 188: `PLAY"T60T;C"`, 189: `PLAY"O6O;C"`, 190: `PLAY"V3V;C"`, 191: `PLAY"N;"`, 192: `PLAY"M9CM9M255C"`, 193: `PLAY"M9M255C"`, 194: `PLAY"M9V3C"`, 195: `PLAY"S3M9CVC"`
- 196: `PLAY"O0"`, 197: `PLAY"O1C"`, 198: `PLAY"O9"`, 199: `PLAY"O"`, 200: `PLAY"O5"`, 201: `PLAY"O5CO3C"`, 202: `PLAY"O256"`, 203: `PLAY"O257C"`, 204: `PLAY"O-1"`, 205: `PLAY"O=4;C"`
- 206: `PLAY"T60":PLAY"C"`, 207: `PLAY"O6":PLAY"C"`, 208: `PLAY"L8":PLAY"C"`, 209: `PLAY"V3":PLAY"C"`, 210: `PLAY"S8":PLAY"C"`, 211: `PLAY"M99":PLAY"C"`, 212: `PLAY"T60":PLAY"C","C"`, 213: `PLAY"T60O6L8V3":BEEP:PLAY"C"`, 214: `PLAY"C":PLAY"D"`, 215: `PLAY"C","E":PLAY"D"`, 216: `PLAY"","T60":PLAY"C","C"`, 217: `PLAY"S8M99C":PLAY"C"`, 218: `PLAY"T60O6L8V3C":SOUND7,184:PLAY"C"`, 219: `PLAY"O6Q"`, 220: `PLAY"O6CQ"`
- 221: `A=60:PLAY"T=A;C"`, 222: `A%=60:PLAY"T=A%;C"`, 223: `A=5:PLAY"O=A;C"`, 224: `A=5.9:PLAY"O=A;C"`, 225: `A=8:PLAY"L=A;C"`, 226: `A=8:PLAY"R=A;C"`, 227: `A=40:PLAY"N=A;"`, 228: `A=40:PLAY"N=A;4."`, 229: `A=3:PLAY"V=A;C"`, 230: `A=3:PLAY"S=A;C"`, 231: `A=300:PLAY"M=A;C"`, 232: `A=8:PLAY"C=A;"`, 233: `PLAY"T=Q;C"`, 234: `PLAY"V=Q;C"`, 235: `A=32768:PLAY"T=A;"`, 236: `A=-32769:PLAY"T=A;"`, 237: `A$="E":PLAY"T=A$;"`, 238: `PLAY"T=A"`, 239: `PLAY"T=60;"`, 240: `PLAY"T=(A);"`, 241: `B(1)=60:PLAY"T=B(1);C"`, 242: `B(2)=60:J=2:PLAY"T=B(J);C"`, 243: `PLAY"T=B(11);"`, 244: `A=60:PLAY"T = A ;C"`, 245: `A=-5:PLAY"V=-A;C"`, 246: `A=5:PLAY"V=A;;C"`, 247: `PLAY"T="`, 248: `PLAY"T=;"`, 249: `A=-1:PLAY"M=A;C"`, 250: `A=40000:PLAY"M=A;C"`
- 251: `A$="E":PLAY"CXA$;D"`, 252: `A$="L8O6":PLAY"XA$;C"`, 253: `A$="XB$;D":B$="E":PLAY"XA$;C"`, 254: `PLAY"XZ$;C"`, 255: `PLAY"XA;C"`, 256: `A$="E":PLAY"XA$"`, 257: `A$="E":PLAY"X=A$;"`, 258: `PLAY"X"`, 259: `PLAY"X;"`, 260: `A$="E":PLAY"XA$;XA$;"`, 261: `A$="C":PLAY"XA$;8"`, 262: `A$="N40;":PLAY"XA$;8"`, 263: `D$(2)="E":PLAY"XD$(2);C"`, 264: `A$="Q":PLAY"CXA$;"`, 265: `A$="XA$;":PLAY"XA$;"`
- 266: `PLAY"C","E","G"`, 267: `PLAY"C","E"`, 268: `PLAY"","E"`, 269: `PLAY"","","G"`, 270: `PLAY""`, 271: `PLAY"",""`, 272: `PLAY"C","E","G","B"`, 273: `PLAY"CD","E"`, 274: `A$="C":PLAYA$`, 275: `A$="CD":PLAYA$,A$,A$`, 276: `PLAY"C"+"D"`, 277: `PLAY("C")`, 278: `PLAY"T60C","C"`, 279: `PLAY"O6C","C","L8C"`, 280: `PLAY CHR$(67)`, 281: `PLAY"T60","O6","V3":PLAY"C","C","C"`
- 282: `PLAY"H"`, 283: `PLAY"&"`, 284: `PLAY">"`, 285: `PLAY"<"`, 286: `PLAY"C&D"`, 287: `PLAY";"`, 288: `PLAY"C;;D"`, 289: `PLAY";C"`, 290: `PLAY"+C"`, 291: `PLAY"4"`, 292: `PLAY"."`, 293: `PLAY"C,D"`, 294: `PLAY"C!"`, 295: `PLAY"Y7,8"`, 296: `PLAY"@1"`, 297: `PLAY" "`, 298: `PLAY" C D "`, 299: `PLAY"C	"`, 300: `PLAY"CDQE"`
- 301: `PLAY`, 302: `PLAY,`, 303: `PLAY"C",`, 304: `PLAY,"E"`, 305: `PLAY"C",,"E"`, 306: `PLAY"C"X`, 307: `PLAY"C";`, 308: `PLAY5`, 309: `PLAYA`, 310: `PLAY"C",5`, 311: `PLAY1/0`, 312: `PLAY"Q",5`, 313: `PLAY"C","Q"`, 314: `PLAY"CQ","E"`, 315: `PLAY"C","E","G",1/0`, 316: `PLAY"C"=1`, 317: `PLAY#1,"C"`, 318: `PLAY"C",""X`
- 319: `V=PLAY(0)`, 320: `V=PLAY(1)`, 321: `PLAY"L1C":V=PLAY(1.9)`, 322: `PLAY"L1C":V=PLAY(3.7)`, 323: `V=PLAY(4)`, 324: `V=PLAY(-1)`, 325: `V=PLAY(-.9)`, 326: `V=PLAY(256)`, 327: `V=PLAY(32768)`, 328: `V=PLAY("A")`, 329: `V=PLAY`, 330: `V=PLAY()`, 331: `V=PLAY(1`, 332: `V=PLAY(1,2)`, 333: `V=PLAY(1/0)`, 334: `PLAY"L1C":BEEP:V=PLAY(0)`, 335: `PLAY"L1C":SOUND8,0:V=PLAY(0)`, 336: `PLAY"R1":V=PLAY(1)`, 337: `PLAY"L1C":V=PLAY(0)+PLAY(1)`, 338: `PLAY"L1C":FORI=0TO99:NEXT:V=PLAY(0)`, 339: `PLAY"L1C":FORI=0TO99:NEXT:V=PLAY(1)`, 340: `PLAY"L1C":FORI=0TO99:NEXT:V=PLAY(2)`, 341: `PLAY"L1C":FORI=0TO99:NEXT:V=PLAY(3)`, 342: `PLAY"","L1C":FORI=0TO99:NEXT:V=PLAY(0)`, 343: `PLAY"","L1C":FORI=0TO99:NEXT:V=PLAY(1)`, 344: `PLAY"","L1C":FORI=0TO99:NEXT:V=PLAY(2)`, 345: `PLAY"","L1C":FORI=0TO99:NEXT:V=PLAY(3)`, 346: `PLAY"","","L1C":FORI=0TO99:NEXT:V=PLAY(0)`, 347: `PLAY"","","L1C":FORI=0TO99:NEXT:V=PLAY(1)`, 348: `PLAY"","","L1C":FORI=0TO99:NEXT:V=PLAY(2)`, 349: `PLAY"","","L1C":FORI=0TO99:NEXT:V=PLAY(3)`, 350: `PLAY"L1C","","L1C":FORI=0TO99:NEXT:V=PLAY(0)`, 351: `PLAY"L1C","","L1C":FORI=0TO99:NEXT:V=PLAY(1)`, 352: `PLAY"L1C","","L1C":FORI=0TO99:NEXT:V=PLAY(2)`, 353: `PLAY"L1C","","L1C":FORI=0TO99:NEXT:V=PLAY(3)`, 354: `PLAY"":FORI=0TO99:NEXT:V=PLAY(0)`, 355: `PLAY"":FORI=0TO99:NEXT:V=PLAY(1)`, 356: `PLAY"":FORI=0TO99:NEXT:V=PLAY(2)`, 357: `PLAY"":FORI=0TO99:NEXT:V=PLAY(3)`, 358: `PLAY"T60":FORI=0TO99:NEXT:V=PLAY(0)`, 359: `PLAY"T60":FORI=0TO99:NEXT:V=PLAY(1)`, 360: `PLAY"T60":FORI=0TO99:NEXT:V=PLAY(2)`, 361: `PLAY"T60":FORI=0TO99:NEXT:V=PLAY(3)`, 362: `PLAY"L1C":FORI=0TO99:NEXT:BEEP:V=PLAY(0)`, 363: `PLAY"L64C":FORI=0TO99:NEXT:FORI=0TO99:NEXT:V=PLAY(0)`, 364: `TIME=0:FORI=0TO1:I=-(TIME>0):NEXT:PLAY"L1C":V=PLAY(0)`, 365: `TIME=0:FORI=0TO1:I=-(TIME>0):NEXT:PLAY"L1C":V=PLAY(1)`, 366: `TIME=0:FORI=0TO1:I=-(TIME>0):NEXT:PLAY"L1C":V=PLAY(2)`, 367: `TIME=0:FORI=0TO1:I=-(TIME>0):NEXT:PLAY"L1C":V=PLAY(3)`, 368: `TIME=0:FORI=0TO1:I=-(TIME>0):NEXT:PLAY"":V=PLAY(3)`
