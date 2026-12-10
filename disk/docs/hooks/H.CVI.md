<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.CVI ($FE3F) — CVI(s$)

Returns the integer held in the first 2 bytes of a string.

**Called by:** MS-BASIC; a function hook: the argument is already evaluated, in DAC with its type in VALTYP. The handler leaves by the function exit or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

The reverse of [MKI$](H.MKI.md). The string argument is freed with FRESTR, or a loop of `CVI(A$+"")` would run out of temporary strings.

## Errors

| Situation | Error |
|---|---|
| a string shorter than 2 bytes | 5 Illegal function call |
| a number | 13 Type mismatch |

## Our implementation

`ms_cvi` in [disk/kernel-rdblk.asm](../../kernel-rdblk.asm).

## Evidence

[the CVI page, with its measurements](https://github.com/andete/zerobas/blob/a09d21b32711/docs/keywords/CVI.md)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
