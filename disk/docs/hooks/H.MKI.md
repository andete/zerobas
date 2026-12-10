<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.MKI ($FE30) — MKI$(x)

Returns a integer as a 2-byte string of its raw bytes, for a random-file record.

**Called by:** MS-BASIC; a function hook: the argument is already evaluated, in DAC with its type in VALTYP. The handler leaves by the function exit or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

A float argument is truncated toward zero first. The string is built through BASIC's own entries, as on [how a hook works](../overview/basic-hooks.md#a-string-result). The CV function ([CVI](H.CVI.md)) turns the bytes back.

## Errors

| Situation | Error |
|---|---|
| a value outside −32768..32767 | 6 Overflow |
| a string | 13 Type mismatch |

## Our implementation

`ms_mki` in [disk/kernel-errtext.asm](../../kernel-errtext.asm).

## Differences from the reference

`S$=MKI$` with no parenthesis: ours raises 24 (Missing operand), the references 2 (Syntax error). Tracked as D-MKNOPAREN.

## Evidence

[the MKI$ page, with its measurements](https://github.com/andete/zerobas/blob/a09d21b32711/docs/keywords/MKI$.md)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
