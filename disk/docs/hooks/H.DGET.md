<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.DGET ($FE80) — GET and PUT

Moves one record of a random file between the disk and the file's buffer.

**Called by:** MS-BASIC, for GET and PUT on a random file.

## In / Out

| | In | Out |
|---|---|---|
| A | the mode | 0 |
| HL | the block; the text is at the record number's `,` or the statement's end | the text past the record number |
| the stack | the return address, the text, then a word: high byte $00 for GET, $80 for PUT | — |
| C | on MSX1 $91 for GET, $06 for PUT; from the MSX2 on the same for both | — |
| PTRFIL | the block | 0 |

**Returns:** 4 bytes of BASIC's stack dropped.

## Behaviour

The handler reads `,n` from the text itself. The word on the stack tells GET from PUT on every generation.
GET puts the record in the block from its +9 on, where FIELD's variables point ([six machines](https://github.com/andete/zerobas/blob/01379b04df16/probes/basic/answers/fileblock.out)).

## Errors

| Situation | Error |
|---|---|
| something other than `,` after the channel | 2 Syntax error; nothing is read or written |
| record 0 | 5 Illegal function call |
| the file is not open as a random file | 61 Bad file mode, before the text is looked at ([every statement on every kind of file](https://github.com/andete/zerobas/blob/971cafc59690/probes/basic/answers/filemodes.out)) |

## Our implementation

`ms_dget` in [disk/fat.asm](../../fat.asm). A record number that is not an integer goes through BASIC's own math, as in the disk ROMs of five makers: division (`$289F`) by 65536, `INT` (`$30D1`) and the address conversion (`$5432`). The first two run with the disk ROM in page 1, so the ROM needs its own type test at [$5597](../fixed/5597.md).

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the word on the stack](https://github.com/andete/zerobas/blob/02db6c303428/evidence/dgetverb_probe.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out) · [GET against PUT in C](https://github.com/andete/zerobas/blob/fbb08b669621/scratchpad/AE_dget_verb.out)


**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
