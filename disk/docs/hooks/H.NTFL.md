<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.NTFL ($FE62) — close a file

Closes a file: the last data, the directory entry, the block freed.

**Called by:** MS-BASIC, in CLOSE, after GETP, and when BASIC closes files itself (END, RUN, LOAD).

## In / Out

| | In | Out |
|---|---|---|
| A | the block's mode | 0 |
| HL | the block | — |
| PTRFIL | the block | 0 |
| +0 | — | 0: the block free |

**Returns:** 4 bytes of BASIC's stack dropped.

## Behaviour

An output file gets its closing Ctrl-Z, its partial last record and its directory entry (size, first cluster, date); a random file its entry. A failure raises the error with the file still open.

## Errors

None measured.

## Our implementation

`ms_ntfl` in [disk/kernel-chanout.asm](../../kernel-chanout.asm).

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
