<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=VG-8020 disk=no -->

# `BEEP` — sound one short beep

> **Compared with the real machines:** no difference known.

## Summary

`BEEP` sounds one short, fixed tone and then carries on with the program.

## Syntax

```
BEEP
```

No arguments, ever. There are no other forms.

## Details

- **The tone is fixed**: channel A of the sound chip, a tone period of 85
  (about 1316 Hz), volume 7, for about two screen frames, then silence.
  
- **Afterwards the mixer is reset, not restored.** The mixer register (which
  channels are audible) ends with the three tone channels on and noise off,
  even when a program had set something else with `SOUND 7,…` before the beep.
  The volume of channel A ends at 0, even when a program had set it with
  `SOUND 8,…`.
- **It leaves the tone period set.** After a `BEEP`, register 0 of the sound
  chip reads 85, whatever it held before. The example below
  shows this.
- **`BEEP` stops music.** If a `PLAY` is still playing in the background, `BEEP`
  stops it. `SOUND`, even a write to the mixer, does not.
  It also empties what was queued and puts `PLAY`'s tempo, octave, length,
  volume and envelope back to their defaults.
- **Anything after `BEEP`** other than `:` or the end of the line is
  `Syntax error` (error 2): `BEEP 1`.
- **Other beeps.** `PRINT CHR$(7)`, an error message, `STOP` and a break with Ctrl-STOP make the same sound, and stop the music too
  ([measured](../../evidence/errbeep_probe.out)).

The errors of `BEEP` are 2.

## Example

```
10 ON ERROR GOTO 90
20 SOUND 0,0
30 BEEP
40 T=TIME
50 IF TIME=T THEN 50
60 OUT &HA0,0:PRINT INP(&HA2)
70 BEEP 1
80 END
90 PRINT "Error";ERR:RESUME NEXT
RUN
 85
Error 2
```

Line 60 selects register 0 of the sound chip (port `&HA0`) and reads it back
(port `&HA2`). Lines 40–50 wait for the next clock tick first, because the
VG-8020's interrupt routine selects a different sound-chip register every
tick; reading straight after a tick leaves no room for it to get in between.

The VG-8020 and zerobas print the same ([screens](../../evidence/kwdoc_beep.out)).

## Differences from the reference

None known.

It takes as much memory as on the original machine.

## On MSX2 and up

`BEEP` sounds what [`SET BEEP`](SET.md) chose: one of four sounds at one of four
volumes. The machine's main ROM hands it to its sub-ROM (`$017D`). The screen
does not change ([`keystmt2_probe.out`](../../evidence/keystmt2_probe.out)).

## Related concepts

- [Interrupts and traps](../concepts/interrupts-and-traps.md) — what runs between statements

## In zerobas

`ex_beep` in [basic/pubent-ptrget.inc](../../basic/pubent-ptrget.inc) calls the BIOS's
[`BEEP`](../bios/BEEP.md); C-BIOS has it in [cbios/src/main.asm](../../cbios/src/main.asm) for MSX1 and in
[cbios/src/sub.asm](../../cbios/src/sub.asm) for the others.

The tests are `make playqueue-acceptance beep-acceptance soundreset-acceptance gicini-acceptance kwsweep kwram`.
