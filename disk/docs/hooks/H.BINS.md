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

`ms_bins` in [disk/kernel-dirsearch.asm](../../kernel-dirsearch.asm). As the CF-3300's Disk BASIC: two random block writes
([WRBLK](../bdos/WRBLK.md)), the $FF marker alone, then the whole text straight from TXTTAB; then BASIC's own close at $6B24, which calls [H.GETP](H.GETP.md) and [H.NTFL](H.NTFL.md).

A SAVE that fills the disk raises 66 (Disk full) and leaves the file holding only the $FF, on both
([the files left](https://github.com/andete/zerobas/blob/59b41eec9dc1/evidence/AE_diskfullstamp.out)). A 3.5 KB SAVE takes 1.80 s, the CF-3300's 3.60 s
([the times](https://github.com/andete/zerobas/blob/59b41eec9dc1/evidence/AE_savespeed.out)).

## Differences

None measured.

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out) · [BINS](https://github.com/andete/zerobas/blob/59d780f1c62c/scratchpad/AE_bins_ref.out)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
