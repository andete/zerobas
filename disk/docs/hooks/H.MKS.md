<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.MKS ($FE35) — MKS$(x)

Returns a single as a 4-byte string of its raw bytes, for a random-file record.

**Called by:** MS-BASIC; a function hook: the argument is already evaluated, in DAC with its type in VALTYP. The handler leaves by the function exit or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

The string is built through BASIC's own entries, as on [how a hook works](../overview/basic-hooks.md#a-string-result). The CV function ([CVS](H.CVS.md)) turns the bytes back.

## Errors

| Situation | Error |
|---|---|
| a string | 13 Type mismatch |

## Our implementation

`ms_mks` in [disk/kernel-rdblk.asm](../../kernel-rdblk.asm). BASIC's FRCSNG (`$2FB2`) goes on in page 1 for an integer and for the error on a string, where the disk ROM is. So our handler does those two itself.

## Differences from the reference

None found.

## Evidence

[the MKS$ page, with its measurements](https://github.com/andete/zerobas/blob/ae0b36dd6360/docs/keywords/MKS$.md)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
