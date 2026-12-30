<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.LOF ($FE9E) — LOF(n)

Answers the length of a file.

**Called by:** MS-BASIC, for LOF(n), after GETP.

## In / Out

| | In | Out |
|---|---|---|
| HL | the block | — |
| DAC, VALTYP | — | a double (VALTYP 8) |

**Returns:** BASIC's return word replaced: the result is a function value.

## Behaviour

The file's size; for a file being written, whole records so far (as [H.LOC](H.LOC.md)). For a random file the size in bytes, which a `PUT` past the end raises at once
([measured on six machines](https://github.com/andete/zerobas/blob/f69a29d79de6/evidence/fcbcall_probe.out)).

## Errors

None measured.

## Our implementation

`ms_lof` in [disk/kernel.asm](../../kernel.asm).

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out) · [in expressions](https://github.com/andete/zerobas/blob/81801632947e/scratchpad/AE_outfam_acc.out)

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
