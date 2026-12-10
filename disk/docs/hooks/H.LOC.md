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

For an input file: the bytes read into its record so far (41 after one LINE INPUT of a 41-byte file, 256 after the first line of a 1,293-byte one). For a file being written: whole records (1,280 after 1,293 bytes, before CLOSE).

## Errors

None measured.

## Our implementation

`ms_loc` in [disk/kernel.asm](../../kernel.asm).

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out) · [in expressions](https://github.com/andete/zerobas/blob/81801632947e/scratchpad/AE_outfam_acc.out)

## Not yet measured

- A random file.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
