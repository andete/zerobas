<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.MKD ($FE3A) — MKD$(x)

Returns a double as a 8-byte string of its raw bytes, for a random-file record.

**Called by:** MS-BASIC; a function hook: the argument is already evaluated, in DAC with its type in VALTYP. The handler leaves by the function exit or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

The string is built through BASIC's own entries, as on [how a hook works](../overview/basic-hooks.md#a-string-result). The CV function ([CVD](H.CVD.md)) turns the bytes back.

## Errors

| Situation | Error |
|---|---|
| a string | 13 Type mismatch |

## Our implementation

`ms_mkd` in [disk/kernel-rdblk.asm](../../kernel-rdblk.asm); an integer and a string as in [H.MKS](H.MKS.md).

## Differences from the reference

None found.

## Evidence

[the MKD$ page, with its measurements](https://github.com/andete/zerobas/blob/f62eb8907bf8/docs/keywords/MKD$.md)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
