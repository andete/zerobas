<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.GETP ($FE4E) — get the file block

Answers the block of the file in use, and its mode.

**Called by:** MS-BASIC, before most channel operations: PRINT #, CLOSE, EOF, LOC, LOF, after OPEN.

## In / Out

| | In | Out |
|---|---|---|
| HL | block + 4 | the block |
| DE | 4 | — |
| A | — | the block's mode (+0) |
| flags | — | as after `and a` on the mode: NZ for an open file, carry clear |

**Returns:** 2 bytes of BASIC's stack dropped.

## Behaviour

A CLOSE that finds the carry set goes wrong, so the carry must be clear.

## Errors

None measured.

## Our implementation

`ms_getp` in [disk/kernel-chanrand.asm](../../kernel-chanrand.asm).

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
