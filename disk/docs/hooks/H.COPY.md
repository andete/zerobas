<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.COPY ($FE08) — copy files

Copies a file, or every file matching a pattern, under a new name: `COPY "source" TO "destination"`.

**Called by:** MS-BASIC; a statement hook: HL is the text just past the keyword, A the next character. The handler leaves by the statement exit (NEWSTT) or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

The copy gets the same bytes and the source's date. A wildcard source copies every match.

## Errors

| Situation | Error |
|---|---|
| the source does not exist, or a wildcard matches nothing | 53 File not found |
| a file copied onto itself | 5 Illegal function call |
| no TO part (53 instead when the source is missing too) | 5 Illegal function call |
| a wildcard copy meets a file it just made | 5 Illegal function call, after the other copies |
| the source or the destination is open | 64 File still open |
| a number instead of a name | 13 Type mismatch |
| no disk in the drive | 70 Disk offline |

## Our implementation

`hk_copy` in [disk/kernel-filecmd.asm](../../kernel-filecmd.asm).

## Evidence

[the COPY page, with its measurements](https://github.com/andete/zerobas/blob/95f62ef9a4e8/docs/keywords/COPY.md)

## Not yet measured

- A disk that fills up during the copy; a write-protected disk; device names (`CRT:`, `LPT:`) as source or destination.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
