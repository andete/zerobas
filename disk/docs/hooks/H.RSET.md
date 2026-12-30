<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.RSET ($FE26) — RSET v$ = s$

Copies a string into the bytes a string variable already has, right-justified, filling the rest with spaces.

**Called by:** MS-BASIC; a statement hook: HL is the text just past the keyword, A the next character. The handler leaves by the statement exit, back to whoever called the statement, or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

The length of v$ never changes; a longer s$ is cut. Its usual target is a [FIELD](H.FIELD.md) variable, before PUT writes the record.

## Errors

| Situation | Error |
|---|---|
| a numeric target or value | 13 Type mismatch |
| no value after `=` | 24 Missing operand |
| no `=`, or not a variable | 2 Syntax error |

## Our implementation

`ms_rset` in [disk/kernel-console.asm](../../kernel-console.asm).

## Evidence

[the RSET page, with its measurements](https://github.com/andete/zerobas/blob/c7b6cc4a48ad/docs/keywords/RSET.md)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
