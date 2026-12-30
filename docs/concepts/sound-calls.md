<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The sound calls — the PSG, the music of `PLAY` and the key click

An MSX1 makes sound with a PSG: three tone channels, noise and an envelope. It is on ports `$A0` (choose a register), `$A1` (write) and `$A2` (read).
Bit 7 of port `$AA` is a second, 1-bit sound output, used for the key click. The FM music of later machines is on [its own page](fm-music.md).

## The PSG

| Call | Does |
|---|---|
| [`WRTPSG`](../bios/WRTPSG.md) | writes E to register A. Returns with the interrupts **on** |
| [`RDPSG`](../bios/RDPSG.md) | reads register A; `$FF` for a number over 15 |
| [`GICINI`](../bios/GICINI.md) | silences the PSG and resets the music of `PLAY` |
| [`BEEP`](../bios/BEEP.md) | the beep, and then what `GICINI` does: it stops the music |
| [`CHGSND`](../bios/CHGSND.md) | the 1-bit output: off for A = 0, on for anything else |

Registers 14 and 15 are not sound but [the joystick ports](input-calls.md). The timer interrupt also writes 15. Bits 6 and 7 of register 7 set the direction of these
two ports; `GICINI` writes `$B8` there.

## The music of `PLAY`

`PLAY` turns its strings into three queues of notes, one for each voice. The timer interrupt plays them while the program goes on.

| Address | Name | Holds |
|---|---|---|
| `$F959` | `QUETAB` | six bytes for each queue: where to put, where to get, a flag, the size, the address |
| `$F975`, `$F9F5`, `$FA75` | `VOICAQ`, `VOICBQ`, `VOICCQ` | the three queues, 128 bytes each |
| `$FB3F` | `MUSICF` | which voices are playing |
| `$FB40` | `PLYCNT` | how many `PLAY`s are waiting |
| `$FB41` | `VCBA` | the state of the three voices, 37 bytes each |

| Call | Does |
|---|---|
| [`PUTQ`](../bios/PUTQ.md) | puts a byte in a queue; Z is set when it is full |
| [`LFTQ`](../bios/LFTQ.md) | how much room a queue has left |
| [`GETVCP`](../bios/GETVCP.md), [`GETVC2`](../bios/GETVC2.md) | the address of a byte in a voice's state |
| [`STRTMS`](../bios/STRTMS.md) | starts the music, when nothing plays and `PLYCNT` is not 0 |

There is a fourth queue, for RS-232. With some disk interfaces its buffer (`$FAF5`–`$FB34`) is used by the interface: on a VG-8020 with a Philips NMS 1200, writing there stops the
machine.

## The key click

The timer interrupt gives a click when a key puts a character in the key buffer: the 1-bit output goes up for 62 microseconds. STOP and the accent key put nothing there but click
too. A repeated key clicks each time.

- No click: SHIFT, CTRL, GRAPH, CODE and CAPS, a key that types nothing (CTRL+1 on a European machine), a function key with an empty text or with an `ON KEY` trap.
- One click for all: a function key's text, or two keys pressed at the same moment. `CLIKFL` (`$FBD9`) sees to that: it is `$0F` from the click to the end of the interrupt.
- `CLIKSW` (`$F3DB`) switches it: 0 is off, anything else is on. [`SCREEN ,,n`](../keywords/SCREEN.md) sets it.
- When the key buffer is full, an MSX1 and an MSX2 do not click for a lost key. An MSX2+ and a turbo R do.

[Measured](../../evidence/keyclick_probe.out) on six originals with every key of the keyboard; zerobas does the same.

## Differences from the reference

None known in what these calls are documented to do. [The list of calls](../bios/index.md) names any that are found.

## Where this comes from

The addresses and names come from the published MSX2 Technical Handbook. What a call does with them was measured by calling it on the
original machines in openMSX and on zerobas; the original is the VG-8020, alone and with a disk interface. Each call's own page has the measurements.

See also [the BIOS](bios.md), [interrupts and traps](interrupts-and-traps.md) and [`PLAY`](../keywords/PLAY.md).
