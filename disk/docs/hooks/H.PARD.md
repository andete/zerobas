<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.PARD ($FEB2) — parse a device name

Lets the disk ROM take a file name that starts with a drive, such as `A:`.

**Called by:** MS-BASIC, at the start of every statement that names a file (OPEN, LOAD, SAVE, BSAVE, BLOAD, FILES, KILL, NAME, ...).

## In / Out

| | In | Out |
|---|---|---|
| HL | the file name text | past the drive prefix, if it took one |
| A | the name's length | — |

**Returns:** plain (0 bytes dropped).

## Behaviour

A name without a drive prefix: a plain return, and BASIC goes on to H.NODE. A name with one (`A:`): the
handler moves HL past it. Any single character before `:` other than A or B is "Bad drive name".

For **BSAVE and BLOAD** only, the NMS 1200's handler also changes one word on BASIC's stack, so that BASIC's
name parse returns into the disk ROM, which then reads the statement's arguments itself and moves the bytes
(BASIC's own BSAVE and BLOAD know only the cassette).

## Errors

| Condition | Error |
|---|---|
| HL left on a prefixed name | Bad file name (56) |
| a drive letter other than A or B | Bad drive name (62) |

## Our implementation

`ms_pard` in [disk/kernel-errtext.asm](../../kernel-errtext.asm).

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out) · [the stack word for BSAVE and BLOAD](https://github.com/andete/zerobas/blob/e2cc6c17eda4/scratchpad/AE_pardslot_ref.out) · [the drive errors](https://github.com/andete/zerobas/blob/0ac6b8b09d52/scratchpad/AE_namescout.out)

## Not yet measured

- How a parsed `B:` reaches NULO.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
