<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.INDS ($FE8A) — one byte in

Reads the next byte of an input file.

**Called by:** MS-BASIC, once per byte of INPUT #, LINE INPUT #, INPUT$ and an ASCII LOAD.

## In / Out

| | In | Out |
|---|---|---|
| HL | the block | — |
| A | — | the byte |
| carry | — | clear; set at the closing Ctrl-Z |
| +3 | — | the byte after it, read ahead |
| +6 | — | incremented |

**Returns:** 6 bytes of BASIC's stack dropped; BC, DE, HL as BASIC pushed them.

## Behaviour

A byte given back by [H.BAKU](H.BAKU.md) is returned first.

## Errors

A random file: 61 Bad file mode ([every statement on every kind of file](https://github.com/andete/zerobas/blob/971cafc59690/probes/basic/answers/filemodes.out)). A file open for output is refused by BASIC, before the hook.

## Our implementation

`ms_inds` in [disk/kernel-chanout.asm](../../kernel-chanout.asm).

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
