<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The input calls — keys, joysticks and CTRL+STOP in the BIOS

## The keyboard

The keyboard is a table of 11 rows with 8 keys each. The low four bits of port `$AA` choose a row and port `$A9` returns it, with a 0 for each key that is
held. The timer interrupt reads all rows, keeps them in `OLDKEY` and `NEWKEY`, and puts the characters of new keys in the key buffer.

| Call | Does |
|---|---|
| [`SNSMAT`](../bios/SNSMAT.md) | returns one row of keys. Rows 11 to 15 read `$FF`. A row number of 16 or more changes other bits of port `$AA`, such as the CAPS light |
| [`KILBUF`](../bios/KILBUF.md) | empties the key buffer |
| [`CHGCAP`](../bios/CHGCAP.md) | CAPS light on for A = 0, off for anything else. The CAPS state itself, `CAPST`, does not change |

Reading characters is on the page of [the screen editor](screen-editor.md): [`CHGET`](../bios/CHGET.md), [`CHSNS`](../bios/CHSNS.md).

## Joysticks, pads and paddles

They are on port A of the sound chip. Bit 6 of its register 15 chooses the connector.

| Call | Does |
|---|---|
| [`GTSTCK`](../bios/GTSTCK.md) | a direction, 0 to 8. For A = 0 from the cursor keys, where opposite keys cancel each other |
| [`GTTRIG`](../bios/GTTRIG.md) | a button, `$FF` while it is held. For A = 0 the space bar |
| [`GTPAD`](../bios/GTPAD.md) | a touch pad |
| [`GTPDL`](../bios/GTPDL.md) | a paddle |

With nothing plugged in, directions and buttons read 0 and paddles `$FF`.

## CTRL+STOP

- [`BREAKX`](../bios/BREAKX.md) looks at the keys itself. The carry is set while CTRL and STOP are both held; the call then also empties the key buffer.
  It works with the interrupts off.
- [`ISCNTC`](../bios/ISCNTC.md) and [`CKCNTC`](../bios/CKCNTC.md) look at `INTFLG` (`$FC9B`), which the timer interrupt sets. When CTRL+STOP was not pressed
  they return A = 0 with the interrupts on. When it was, they go to BASIC's handling of a break.

## Differences from the reference

None known in what these calls are documented to do. [The list of calls](../bios/index.md) names any that are found.

## Where this comes from

The addresses and names come from the published MSX2 Technical Handbook. What a call does with them was measured by calling it on the
original machines in openMSX and on zerobas; the original is the VG-8020, alone and with a disk interface. Each call's own page has the measurements.

See also [the BIOS](bios.md) and [interrupts and traps](interrupts-and-traps.md).
