<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.NAME ($FDF9) — rename a file

Renames a file: `NAME "old" AS "new"`. Only the directory entry changes.

**Called by:** MS-BASIC; a statement hook: HL is the text just past the keyword, A the next character. The handler leaves by the statement exit, back to whoever called the statement, or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

The file keeps its place in the directory, so it keeps its place in the FILES listing.

## Errors

| Situation | Error |
|---|---|
| the old file does not exist | 53 File not found |
| the new name exists | 65 File already exists |
| the old file is open (looked at before the disk, `AS` and the new name) | 64 File still open |
| a number as either name | 13 Type mismatch |
| no AS part, the old file present | 2 Syntax error |
| a new name with the other drive (`NAME "A.TXT" AS "B:C.TXT"`) | 71 Rename across disk |
| no disk in the drive | 70 Disk offline |

## Our implementation

`hk_name` in [disk/kernel-filecmd.asm](../../kernel-filecmd.asm). It looks the old name up, then renames through the
kernel's [FREN](../bdos/FREN.md), as the CF-3300's NAME enters SFIRST and then FREN. FREN's FCB is in BASIC's
line buffer, as on the references (the old name's block at $F568, the new name's at $F578), so a `?` follows FREN's rule: the file keeps its own
character there. FREN's two $FF answers tell a new name that exists (65) from no file renamed (53).

## Evidence

[the kernel calls per statement](https://github.com/andete/zerobas/blob/c7609149464b/evidence/AE_basdup.out) · [a write-protected disk](https://github.com/andete/zerobas/blob/62bf6fe9a651/evidence/namewp_probe.py) · [the NAME page, with its measurements](https://github.com/andete/zerobas/blob/156338a9faed/docs/keywords/NAME.md)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
