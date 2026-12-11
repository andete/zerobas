<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.BINS ($FE71) — SAVE a tokenised program

Writes the program in memory to the file NULO opened.

**Called by:** MS-BASIC, for SAVE without `,A`, after NULO.

## In / Out

| | In | Out |
|---|---|---|
| HL | the text after the name | — |
| DE | $0080 | — |
| PTRFIL | the block | 0 |

**Returns:** BASIC's return word dropped. A plain return leaves BASIC to say "Bad file name".

## Behaviour

The handler writes the program, then closes the file itself (its own GETP and NTFL), so BASIC does not close it again.

## Errors

None measured.

## Our implementation

`ms_bins` in [disk/kernel-hooks.asm](../../kernel-hooks.asm).

## Differences

- A SAVE that fills the disk: both raise 66 (Disk full), but the CF-3300's file then holds only the $FF, ours the
  first 1 KB of the program. Tracked as D-DISKFULLSTAMP.

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out) · [BINS](https://github.com/andete/zerobas/blob/59d780f1c62c/scratchpad/AE_bins_ref.out)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
