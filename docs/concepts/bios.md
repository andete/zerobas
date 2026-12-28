<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The BIOS — calling the machine's own routines

The BIOS is the set of routines in the main ROM that every MSX program can call: write a character, read a key, set up the screen, play a
sound, reach another slot. zerobas's BIOS is C-BIOS. This page has what all calls share; [the list of calls](../bios/index.md) leads to a page for
each of the 108 calls of the MSX1. What later machines add is under [MSX2 and MSX2+](../msx2/index.md) and [turbo R](../turbor/index.md).

## Calling it

The BIOS is at `$0000`–`$3FFF` in the main ROM's slot. The ROM starts with a table of fixed addresses, one jump for each call. A program calls the
address in the table, so it works on every MSX, wherever that machine has the routine itself.

- **From BASIC or a cartridge**, `$0000`–`$3FFF` is the main ROM already: `CALL $00A2` writes a character.
- **From MSX-DOS** there is RAM at that place. Call through another slot, with [`CALSLT`](../bios/CALSLT.md) or [`CALLF`](../bios/CALLF.md).
  The main ROM's slot is in `EXPTBL` (`$FCC1`).

Which registers a call wants, gives back and changes is on its page. Do not count on a register the page does not name.

## Hooks

Many calls first call a hook: five bytes in RAM that normally hold `RET`. A cartridge or disk ROM can put a jump there and so add to the call or
take it over. [Slots](slots.md) has how to reach your code from there, [Adding to BASIC](extension-hooks.md) the hooks of BASIC.

## The work area

The BIOS keeps its state in RAM from `$F380` up, at published addresses. Some that many calls use:

| Address | Name | Holds |
|---|---|---|
| `$F3B0` | `LINLEN` | the width of the text screen |
| `$F3B1` | `CRTCNT` | its number of rows |
| `$F3DC`, `$F3DD` | `CSRY`, `CSRX` | the cursor's row and column, counted from 1 |
| `$F3DE` | `CNSDFG` | whether the function keys are shown |
| `$FBB2` | `LINTTB` | which rows continue on the next one |

[This map](../bios/shared-state.md) shows which call reads and writes which address, register and port.

## By subject

- [The screen editor](screen-editor.md): characters, keys, the cursor
- [Screen modes](screen-modes.md) and [the graphics calls](graphics-calls.md)
- [The sound calls](sound-calls.md) and [the input calls](input-calls.md)
- [Slots](slots.md) and [interrupts](interrupts-and-traps.md)
- [Files and devices](files-and-devices.md): the printer, the tape
- [BASIC's own helpers](interpreter-entries.md)

## Differences from the reference

They are on each call's page, and [the list of calls](../bios/index.md) names the calls that have one.

## How the pages are made

Each call was called with many inputs on the Philips VG-8020 in openMSX, and most also on the National CF-3300 and on MSX2, MSX2+ and turbo R machines.
What came out is written as rules, and every rule is checked against all recorded cases and against zerobas ([how](../spec-method.md)). The BIOS itself
is in [cbios/](../../cbios/), with [where it comes from](../cbios-provenance.md).
