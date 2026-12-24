<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.FIELD ($FE2B) — FIELD #n

Divides a random file's record buffer into string variables.

**Called by:** MS-BASIC; a statement hook: HL is the text just past the keyword, A the next character. The handler leaves by the statement exit (NEWSTT) or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

`FIELD #n, w AS v$, ...`: the first w bytes become v$, the next ones the next variable. The variables point into the buffer; [LSET](H.LSET.md) and [RSET](H.RSET.md) fill them, GET shows a record in them.

## Errors

| Situation | Error |
|---|---|
| the channel is not open | 59 File not OPEN |
| a channel above MAXFILES | 52 Bad file number |
| a sequential channel | 61 Bad file mode |
| the widths pass the record length | 50 FIELD overflow |
| a width below 0 or above 255 | 5 Illegal function call |
| a string as the width, a number after AS | 13 Type mismatch |
| no AS part | 2 Syntax error |
| nothing after the channel (`FIELD #1`) | 2 Syntax error, before the channel is looked at |

## Our implementation

`ms_fiel` in [disk/kernel-console.asm](../../kernel-console.asm).

## Differences

- On a file opened to `LPT:`, the reference raises 5 (Illegal function call); ours raises 61 (Bad file mode).
  Tracked as D-LPTFIELD.

## Evidence

[the FIELD page, with its measurements](https://github.com/andete/zerobas/blob/62bf6fe9a651/docs/keywords/FIELD.md)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
