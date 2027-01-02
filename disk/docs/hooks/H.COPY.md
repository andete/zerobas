<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# H.COPY ($FE08) — copy files

Copies a file, or every file matching a pattern, under a new name: `COPY "source" TO "destination"`.

**Called by:** MS-BASIC; a statement hook: HL is the text just past the keyword, A the next character. The handler leaves by the statement exit, back to whoever called the statement, or the error exit; see [how a hook works](../overview/basic-hooks.md#statement-and-function-hooks).

## Behaviour

The copy gets the same bytes and the source's date. A wildcard source copies every match. A drive without a name
means every file, on either side: `COPY "A.TXT" TO "B:"` keeps the name, `COPY "A:" TO "B:"` copies the whole disk. A device name is a device:
`COPY "X.TXT" TO "CON"` prints the file, `COPY "NUL" TO "X.TXT"` makes an empty X.TXT, as on the CF-3300.

The copy goes through BASIC's free RAM, from the end of the arrays (STREND) up to about 500 bytes under the stack. With less than 256 bytes there it
goes through the buffer of file 0. Each pass reads as much of the source as fits, then writes it. So a copy also works in a program that has
filled the memory, or from many nested `GOSUB`s, as on six original machines
([measured](https://github.com/andete/zerobas/blob/c7b1c10aa46a/probes/basic/answers/copyroom.bas)).

It runs on the MSX-DOS kernel's calls, as the CF-3300's Disk BASIC does ([its calls, with their
registers](https://github.com/andete/zerobas/blob/1708e515147b/evidence/AE_copyregs.out)): [SFIRST](../bdos/SFIRST.md) finds the source, and the entry it
returns is opened in place ([FOPEN](../bdos/FOPEN.md)); [FMAKE](../bdos/FMAKE.md) makes the destination (an old one
is made again); then [RDBLK](../bdos/RDBLK.md) of the buffer's size and [WRBLK](../bdos/WRBLK.md) of what it read,
pass by pass; the source's date and time go into the destination's FCB, [FCLOSE](../bdos/FCLOSE.md) writes the
entry; [SNEXT](../bdos/SNEXT.md) finds the next match. The names and both FCBs are [in BASIC's line
buffer](../overview/ram-sharing.md#file-names-in-basics-line-buffer). A 4 KB COPY takes 2.17 s, the CF-3300's 4.59 s; a 30 KB one
6.59 s (14.20 s) ([the times](https://github.com/andete/zerobas/blob/87bf68ca0f25/evidence/AE_copyspeed.out)).

```mermaid
sequenceDiagram
    participant B as BASIC
    participant A as Source drive (A:)
    participant D as Destination drive (B:)
    B->>A: find the source
    B->>D: make the new file
    loop until the file is copied
        B->>A: read a buffer full
        B->>D: write it
    end
    B->>A: back to the source
```

On a machine with one drive, A: and B: are two diskettes in the same drive, so every arrow above that changes drive
is a swap prompt. A file up to the buffer's size takes 4 prompts, as on the CF-3300 (6 for a 25 KB file). The same
name on the other drive is not a copy onto itself.

## Errors

| Situation | Error |
|---|---|
| the source does not exist, or a wildcard matches nothing | 53 File not found |
| a file copied onto itself | 5 Illegal function call |
| no TO part (53 instead when the source is missing too) | 5 Illegal function call |
| a wildcard copy meets a file it just made | 5 Illegal function call, after the other copies |
| the source is open on that drive (looked at before `TO` and the destination) | 64 File still open |
| the destination is open on that drive (looked at before any disk is read) | 64 File still open |
| anything after the destination's name (looked at after the open files, before any disk is read) | 2 Syntax error; nothing is copied |
| a number instead of a name | 13 Type mismatch |
| no disk in the drive | 70 Disk offline |
| the destination's disk is write-protected | 68 Disk write protected |
| the disk fills up | 66 Disk full; the destination stays, empty |
| to or from `CRT:` or `CAS:` | 62 Bad drive name |
| to or from `LPT1:` | 56 Bad file name |

## Our implementation

`hk_copy` in [disk/kernel-filecmd.asm](../../kernel-filecmd.asm) parses; `hkc_body` in
[disk/kernel-date.asm](../../kernel-date.asm) copies.

## Evidence

[the COPY page, with its measurements](https://github.com/andete/zerobas/blob/02db6c303428/docs/keywords/COPY.md)

- [the swap prompts by file size](https://github.com/andete/zerobas/blob/ef4c28522804/evidence/AE_copyab_swaps.out) and [with two diskettes](https://github.com/andete/zerobas/blob/1708e515147b/evidence/AE_copyab2_twodisks.out)
- [device names](https://github.com/andete/zerobas/blob/1708e515147b/evidence/AE_copydev.out)
- [where the CF-3300 keeps the buffer](https://github.com/andete/zerobas/blob/9757c52bc11e/evidence/AE_copyram_cf.out)

**See also:** [How a hook works](../overview/basic-hooks.md) · [File channels](../overview/file-channels.md)
