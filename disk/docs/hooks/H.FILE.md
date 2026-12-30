<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.FILE ($FE7B) — FILES and LFILES

Lists the names of the files on the disk, all or those matching a pattern, on the screen (FILES) or the printer (LFILES).

**Called by:** MS-BASIC; a statement hook: HL is the text just past the keyword, A the next character. The handler leaves by the statement exit, back to whoever called the statement, or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

`FILES` lists every file, `FILES "pattern"` those matching, with `?` and `*` as wildcards, in directory
order, several names per line as the screen width allows. A drive alone (`FILES "A:"`)
or a blank pattern is every file; `FILES ""` and a blank before the drive are 56 Bad file name. LFILES sends the same listing to the printer.

## Errors

| Situation | Error |
|---|---|
| no file matches; an empty disk | 53 File not found |
| a drive past B: | 62 Bad drive name |
| a number instead of a pattern | 13 Type mismatch |
| junk after the statement | 2 Syntax error |
| no disk in the drive | 70 Disk offline |

LFILES gives the same errors ([measured](https://github.com/andete/zerobas/blob/4cd99c9341b0/probes/basic/answers/fileerrors.bas)).

## Our implementation

`hk_files` in [disk/kernel-filecmd.asm](../../kernel-filecmd.asm). It searches with the kernel's
[SFIRST](../bdos/SFIRST.md) and [SNEXT](../bdos/SNEXT.md), as the CF-3300's FILES does ([the kernel calls per
statement](https://github.com/andete/zerobas/blob/c7609149464b/evidence/AE_basdup.out)): the search FCB is the parse's name block (all `?` for a bare FILES) and
the DTA they fill is at $F5B2 in BASIC's line buffer, as on the references, the DTA pointer put back after. The names go through
OUTDO ($0018) and BASIC's new line ($7328, H.CRDO), which send them to the printer when `PRTFLG` ($F416) is set, as BASIC sets it for LFILES. A listing ends with BASIC's $4AFF (H.FINP), as on the references. So the volume label, hidden and system
files are left out, and a device name is listed: `FILES "CON"` prints `CON` on both references and on ours
([device names](https://github.com/andete/zerobas/blob/0e4851c60f9e/evidence/AE_filesdev.out)).

## Evidence

[the FILES page, with its measurements](https://github.com/andete/zerobas/blob/c7b6cc4a48ad/docs/keywords/FILES.md) · [the LFILES page, with its measurements](https://github.com/andete/zerobas/blob/c7b6cc4a48ad/docs/keywords/LFILES.md)

## Not yet measured

Nothing.

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
