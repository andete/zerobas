<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.NOFO ($FE58) — OPEN's own hook

Lets the disk ROM read the parts of an OPEN statement BASIC does not, such as `LEN=n`.

**Called by:** MS-BASIC, during OPEN, after H.NODE.

## In / Out

| | In | Out |
|---|---|---|
| A | the file number | kept |
| HL | the text after the OPEN clauses | past `LEN=n` for a random file, else kept |
| DE | — | the record length of a random file |
| stack | above the return address one word: the device (high byte), the mode (low: 1 input, 2 output, 4 random, 8 append) | — |

**Returns:** plain.

## Behaviour

The mode is only on the stack. Register C holds it too when the file number is a plain integer such as `AS 1`, but not after `AS 1#` or `AS N/5` ([opennumbers.bas](https://github.com/andete/zerobas/blob/067ecfd861c1/probes/basic/answers/opennumbers.bas)).

For a random OPEN the handler reads `LEN=n` itself and moves HL past it. When that word on the stack does not name a drive (`CRT:`, `LPT:`),
it leaves the text alone, and BASIC finds a `Syntax error` ([measured](https://github.com/andete/zerobas/blob/main/probes/basic/answers/filesedges.bas)).

## Errors

`LEN=` outside 1 to 256 is `Illegal function call`.

## Our implementation

`ms_nofo` in [disk/kernel-basent.asm](../../kernel-basent.asm).

## Evidence

[The hook sequence](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out) · [the returns](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out)


**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
