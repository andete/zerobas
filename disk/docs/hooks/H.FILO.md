<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.FILO ($FE85) — one byte out

Writes one byte to an output file.

**Called by:** MS-BASIC, once per byte of PRINT # (CR and LF included) and of SAVE ,A.

## In / Out

| | In | Out |
|---|---|---|
| HL | the block | — |
| the byte | in the high half of the word BASIC pushed with AF | — |
| A | — | the byte |
| +6 | — | incremented |

**Returns:** 8 bytes of BASIC's stack dropped; BC, DE, HL as BASIC pushed them.

## Behaviour

The byte is not in a register: it is on BASIC's stack, in the word BASIC pushed with AF.

## Errors

Bad file mode (61) when the block is not open for output (+0 is not 2): a random file, or an input file
BASIC let through.

## Our implementation

`ms_filo` in [disk/kernel-chanout.asm](../../kernel-chanout.asm).

## Evidence

[PRINT # to a random file](https://github.com/andete/zerobas/blob/b51907e14cfe/scratchpad/AE_fix3_close_after.out) · [The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out) · [where the byte is](https://github.com/andete/zerobas/blob/81801632947e/scratchpad/AE_filo_ref.out)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
