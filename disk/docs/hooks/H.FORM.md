<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.FORM ($FFAC) — FORMAT

Passes the BIOS's FORMAT ($0147), and BASIC's CALL FORMAT, on to the disk ROM's format dialogue.

**Called by:** MS-BASIC; the main BIOS's FORMAT entry; under zerobas BASIC also CALL FORMAT.

## Behaviour

The handler shows the interface's menu ([CHOICE](../bios/CHOICE.md)), reads the key, and formats with
[DSKFMT](../bios/DSKFMT.md). The menu belongs to the interface: two choices on the NMS 1200, four on the
CF-3300. Called from an MSX-DOS program, the CF-3300's ran the same dialogue, used $8000–$98FF as its track
buffer, and returned A = 0 with the carry clear.

## Errors

DSKFMT's.

## Our implementation

`hk_format_gate` in [disk/kernel-dskfmt.asm](../../kernel-dskfmt.asm).

## Evidence

[FORMAT's menu on three machines](https://github.com/andete/zerobas/blob/18f67abce59c/scratchpad/AE_step2_format.out).

## Not yet measured

- The keys the dialogue accepts besides the choices.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
