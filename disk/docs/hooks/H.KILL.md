<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.KILL ($FDFE) — delete files

Deletes a file, or every file matching a pattern, and frees its space.

**Called by:** MS-BASIC; a statement hook: HL is the text just past the keyword, A the next character. The handler leaves by the statement exit, back to whoever called the statement, or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

The name may contain `?` and `*`; every match is deleted. The disk ends byte for byte as the CF-3300 leaves it.

## Errors

| Situation | Error |
|---|---|
| no such file | 53 File not found |
| the file is open (looked at before the disk) | 64 File still open |
| a drive past B: | 62 Bad drive name |
| a number instead of a name | 13 Type mismatch |
| no name at all | 24 Missing operand |
| anything after the name | 2 Syntax error; nothing is deleted |
| no disk in the drive | 70 Disk offline |
| the disk write-protected | 68 Disk write protected |

## Our implementation

`hk_kill` in [disk/kernel-filecmd.asm](../../kernel-filecmd.asm). After the open-file check it deletes through the
kernel's [FDEL](../bdos/FDEL.md), every match of a wildcard in one call, as the CF-3300's KILL enters FDEL and nothing
else. It mounts the disk before that, so a missing disk answers `Disk offline`: FDEL alone would read that as no match.

## Evidence

[the KILL page, with its measurements](https://github.com/andete/zerobas/blob/c7b6cc4a48ad/docs/keywords/KILL.md) · [a write-protected disk](https://github.com/andete/zerobas/blob/db54050efffc/scratchpad/AE_openfailclose.out) · [the kernel calls per statement](https://github.com/andete/zerobas/blob/c7609149464b/evidence/AE_basdup.out)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
