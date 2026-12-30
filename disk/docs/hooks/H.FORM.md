<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.FORM ($FFAC) — FORMAT

Passes the BIOS's FORMAT ($0147), and BASIC's CALL FORMAT, on to the disk ROM's format dialogue.

**Called by:** MS-BASIC; the main BIOS's FORMAT entry; under zerobas BASIC also CALL FORMAT.

## Behaviour

The handler asks for the drive, with a letter for every drive of the machine ("Drive name? (A,B)"); a machine with one letter is not
asked. It shows the menu of the interface the drive belongs to ([CHOICE](../bios/CHOICE.md)), reads the key, and formats with
that interface's [DSKFMT](../bios/DSKFMT.md); an interface with one format (CHOICE answers 0) shows no menu. The menu belongs to the interface: two choices on the NMS 1200, four on the
CF-3300. Called from an MSX-DOS program, the CF-3300's ran the same dialogue, used $8000–$98FF as its track
buffer, and returned A = 0 with the carry clear.

## Errors

The dialogue tells them on the screen and returns as after a format that worked ([the texts](../fixed/4025.md#errors)).

## Our implementation

`hk_format_gate` in [disk/kernel-dskfmt.asm](../../kernel-dskfmt.asm).

## Evidence

[FORMAT's menu on three machines](https://github.com/andete/zerobas/blob/18f67abce59c/scratchpad/AE_step2_format.out).

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
