<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Slots — how an MSX reaches more than 64 KB

The Z80 sees 64 KB, in four **pages** of 16 KB. An MSX has more memory and ROM than that, spread over **slots**. There are four primary slots, and
each can be **expanded** into four secondary slots. Every page shows one slot at a time. The BIOS has calls to read, write and call code in a slot
that is not shown, and to switch a page. What the machine does with the ROMs it finds at power-on: [How a cartridge starts](cartridge-start.md).

## The slot number

The calls name a slot with one byte:

| Bits | Meaning |
|---|---|
| 0–1 | the primary slot, 0–3 |
| 2–3 | the secondary slot, 0–3; only when bit 7 is set |
| 7 | set when the primary slot is expanded |

`$03` is slot 3 when it is not expanded, `$83` is slot 3-0 and `$87` is slot 3-1. Bits 4 to 6 are ignored.

## The registers

- **The primary slot register** is I/O port `$A8`, two bits for each page: page 0 in bits 0–1, page 3 in bits 6–7.
  [`RSLREG`](../bios/RSLREG.md) reads it and [`WSLREG`](../bios/WSLREG.md) writes it.
- **The secondary slot register** of an expanded slot is at `$FFFF` in that slot, with the same layout. It reads back inverted. You can only reach it
  while page 3 shows that primary slot.

## The tables in RAM

| Address | Name | Holds |
|---|---|---|
| `$FCC1`–`$FCC4` | `EXPTBL` | a byte for each primary slot, bit 7 set when it is expanded. The first is also the main ROM's slot number |
| `$FCC5`–`$FCC8` | `SLTTBL` | a copy of each expanded slot's secondary register |
| `$F341`–`$F344` | `RAMAD0`–`RAMAD3` | the slot of the RAM for each page, on a machine with a disk ROM ([work area](../../disk/docs/overview/work-area.md)) |

[`ENASLT`](../bios/ENASLT.md) keeps `SLTTBL` right when it switches a page.

## The calls

| Call | Does |
|---|---|
| [`RDSLT`](../bios/RDSLT.md), [`WRSLT`](../bios/WRSLT.md) | read, write a byte in a slot |
| [`CALSLT`](../bios/CALSLT.md), [`CALLF`](../bios/CALLF.md) | call a routine in a slot; `CALLF` has the slot and address behind the call itself |
| [`CALBAS`](../bios/CALBAS.md) | calls a routine in BASIC |
| [`ENASLT`](../bios/ENASLT.md) | switches a page and leaves it switched |
| [`RSLREG`](../bios/RSLREG.md), [`WSLREG`](../bios/WSLREG.md) | read, write the primary slot register |

What they share:

- They switch only the page of the address you give. The other pages stay as they are.
- All but `ENASLT` put the slots back before they return.
- **Interrupts are off when they return**, except after `RSLREG` and `WSLREG`, which leave them as they were.
- `CALSLT`, `CALLF` and `CALBAS` hand AF, BC, DE and HL to the routine as you set them, and give back its AF, BC, DE, HL, IX and IY.

## Which slot has what

| Machine | Main ROM | RAM | Cartridges | Expanded |
|---|---|---|---|---|
| Philips VG-8020 | 0 | 3 | 1, 2 | none |
| National CF-3300 | 0 | 3-0 | 1, 2 | slot 3 |
| zerobas MSX1 without a drive | 0 | 3 | 1, 2 | none |
| zerobas MSX1 with a drive | 0 | 3-0 | 1, 2 | slot 3 |

[This table](../variants.md#slot-maps) has zerobas's other machines. A program should not count on any of this, but read `EXPTBL`.

## Differences from the reference

The value of IY that a routine sees when it is called through `CALLF`, or through `CALSLT` in an expanded slot, is another one. The Handbook says `CALLF` destroys IY,
so a program should not use it.

## Where this comes from

The addresses and names come from the published MSX2 Technical Handbook. What a call does with them was measured by calling it on the
original machines in openMSX and on zerobas; the originals are the VG-8020, alone and with a disk interface, and the CF-3300, whose RAM is in an expanded slot. Each call's own page has the measurements.
