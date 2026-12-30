<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.DSKO ($FDEF) — DSKO$ d,s

Writes the disk system's sector buffer to a sector.

**Called by:** MS-BASIC; a statement hook: HL is the text just past the keyword, A the next character. The handler leaves by the statement exit, back to whoever called the statement, or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

The buffer is the one [DSKI$](H.DSKI.md) reads into (the word at $F351). It writes below the file system, so it can damage a disk.

## Errors

The statement is read to its end before the drive is looked for, and before anything is written.

| Situation | Error |
|---|---|
| `DSKO$ 0`, or three arguments | 2 Syntax error |
| `DSKO$` alone | 24 Missing operand |
| a string drive | 13 Type mismatch |
| a drive below 0 or above 255 | 5 Illegal function call |
| drive 3 to 255 | 62 Bad drive name |
| drive 2 | the swap prompt |
| no disk | 70 Disk offline |
| a sector the disk does not have, or a write-protected disk | none; nothing is written |

## Our implementation

`hk_dsko` in [disk/kernel-console.asm](../../kernel-console.asm). The CF-3300 claims the hook at $FDEF.

## Evidence

[the DSKO$ page, with its measurements](https://github.com/andete/zerobas/blob/f425c37cfb9e/docs/keywords/DSKO$.md) · [the arguments on three machines](https://github.com/andete/zerobas/blob/18f67abce59c/scratchpad/AE_step2_basic.out)

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
