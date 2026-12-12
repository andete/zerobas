<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.NAME ($FDF9) — rename a file

Renames a file: `NAME "old" AS "new"`. Only the directory entry changes.

**Called by:** MS-BASIC; a statement hook: HL is the text just past the keyword, A the next character. The handler leaves by the statement exit (NEWSTT) or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

The file keeps its place in the directory, so it keeps its place in the FILES listing.

## Errors

| Situation | Error |
|---|---|
| the old file does not exist | 53 File not found |
| the new name exists | 65 File already exists |
| the old file is open | 64 File still open |
| a number as either name | 13 Type mismatch |
| no AS part, the old file present | 2 Syntax error |
| no disk in the drive | 70 Disk offline |

## Our implementation

`hk_name` in [disk/kernel-filecmd.asm](../../kernel-filecmd.asm).

## Differences from the reference

On a write-protected disk the references raise 68 (Disk write protected); ours raises error 0. Tracked as D-NAMEWP.

## Evidence

[the NAME page, with its measurements](https://github.com/andete/zerobas/blob/62bf6fe9a651/docs/keywords/NAME.md)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
