<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.LOC ($FE99) — LOC(n)

Answers the position in a file.

**Called by:** MS-BASIC, for LOC(n), after GETP.

## In / Out

| | In | Out |
|---|---|---|
| HL | the block | — |
| DAC, VALTYP | — | a double (VALTYP 8) |

**Returns:** BASIC's return word replaced: the result is a function value.

## Behaviour

For an input file: the bytes read into its record so far (41 after one LINE INPUT of a 41-byte file, 256 after the first line of a 1,293-byte one). For a file being written: whole records (1,280 after 1,293 bytes, before CLOSE). For a random file: the number of the last record read or written, 0 after OPEN; after a
`GET` past the end, which gives error 55, one less than the record asked for ([measured on six machines](https://github.com/andete/zerobas/blob/7b7b9cd1badd/evidence/fcbcall_probe.out)).

## Errors

None measured.

## Our implementation

`ms_loc` in [disk/kernel.asm](../../kernel.asm).

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out) · [in expressions](https://github.com/andete/zerobas/blob/81801632947e/scratchpad/AE_outfam_acc.out)

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
