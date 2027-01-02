<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The FCB, the DTA and the extent

MSX-DOS 1 inherits its file calls from CP/M. A program does not get a file handle; it hands each call a
**File Control Block** (FCB): 37 bytes of its own memory that name the file and remember where the program
is in it.

## The FCB

| Offset | Size | Field | Set by |
|---|---|---|---|
| +0 | 1 | drive: 0 = the current drive, 1 = A:, 2 = B:; plus $80: hidden, system and directory entries are found too ([below](#hidden-system-and-directory-entries)) | the program |
| +1 | 8 | file name, padded with spaces; `?` matches any character | the program |
| +9 | 3 | extension, padded with spaces | the program |
| +12 | 1 | extent (see below) | the program, then the record functions |
| +13 | 1 | — | |
| +14 | 2 | record size, for the block functions. After FOPEN, +14 is 0 and +15 the records in the extent (CP/M's record count) | the program, FOPEN |
| +16 | 4 | file size in bytes | FOPEN, FMAKE |
| +20 | 2 | date, in the directory's packed format | FOPEN, FMAKE, a write |
| +22 | 2 | time | FOPEN, FMAKE, a write |
| +24 | 1 | $40 after FOPEN or FMAKE; a write clears bit 6 | the disk ROM |
| +25 | 1 | the file's index in the directory | FOPEN, FMAKE |
| +26 | 2 | first cluster | FOPEN |
| +28 | 2 | the cluster the last record was in | the disk ROM |
| +30 | 2 | which cluster of the file that is: 0 for the first | the disk ROM |
| +32 | 1 | current record within the extent | the sequential functions |
| +33 | 4 | random record number | the program, FSIZE, the random functions |

The fields from +12 on are the disk ROM's working state. A program fills in +0..+11 (and +12 and +32,
usually 0), and then leaves the rest alone.

## A drive that does not exist

When +0 names a drive that the machine does not have, nothing is done on any disk. FOPEN, FCLOSE, SFIRST, FDEL, FMAKE,
FREN and FSIZE answer A = $FF. The calls that read or write a record answer A = 1. B: exists on a machine with one drive too:
there it is the same drive with another diskette. MSX-DOS programs get the same answers.
([The calls and their answers, on five machines](https://github.com/andete/zerobas/blob/02db6c303428/evidence/bdosprot_probe.out).)

## A name that no file can have

A name with a control character or one of `" + , . / : ; = [ ]` in it, or with a blank as its first letter, is refused before the
disk is touched: no question for another diskette, no error when the disk cannot be read. FOPEN, FCLOSE, SFIRST, FDEL, FMAKE, FREN
(either name) and FSIZE then answer A = $FF. FMAKE refuses a `?` too.
([The characters, on six machines](https://github.com/andete/zerobas/blob/02db6c303428/evidence/fcbodd_probe.out); [for FMAKE](https://github.com/andete/zerobas/blob/e27c5098a126/evidence/fcbchars_probe.out).)

`TYPE` without a name in MSX-DOS is such a call: it says `File not found`.

## When the disk fails

A disk that is write-protected, missing or unreadable is not an answer in A. Who hears of it depends on who runs:

| The program runs | What happens |
|---|---|
| under MSX-DOS, or it has put its own handler's address at $F323 | the disk-error handler is called, and decides: Ignore, Retry or Abort |
| under BASIC, without a handler | BASIC's error, as for a statement: 68 for a write-protected disk, 70 for an empty drive. The call does not return, and `ON ERROR GOTO` catches it |
| in a boot sector, before BASIC has started | the call returns |

The handler is asked once for a bad sector, also when a program reads it in records of 128 bytes
([six machines](https://github.com/andete/zerobas/blob/02db6c303428/evidence/ignore_probe.out)).

WRSEQ, WRRND and WRBLK keep a partly written sector in memory. The error for that sector comes when it is written, which can be at
a later call.

## Hidden, system and directory entries

A directory entry whose attribute byte has bit 1 (hidden), bit 2 (system) or bit 4 (directory) set is only
there for an FCB whose drive byte has bit 7 set ($80 the current drive, $81 A:, $82 B:). With 0, 1 or 2 it
is passed by:

| Function | Drive byte 0..2 | Drive byte $80..$82 |
|---|---|---|
| [FOPEN](../bdos/FOPEN.md) | $FF, not found | opens it (a directory entry too) |
| [SFIRST](../bdos/SFIRST.md) / [SNEXT](../bdos/SNEXT.md) | skipped | found |
| [FDEL](../bdos/FDEL.md) | $FF, the file stays | deleted |
| [FREN](../bdos/FREN.md) | $FF, not renamed | renamed |
| [FMAKE](../bdos/FMAKE.md) | a second entry of the same name | the entry is made again |

The volume label (bit 3) follows the same rule: with $80 SFIRST finds it, FOPEN opens it and FDEL deletes it
([measured](https://github.com/andete/zerobas/blob/02db6c303428/evidence/fcbcall_probe.out)). Read-only (bit 0) stops nothing: FDEL deletes such a file, WRSEQ and
WRRND write into it, FREN renames it, and FMAKE or COPY over it makes a new file, its attribute byte 0
([measured](https://github.com/andete/zerobas/blob/c8fef5d8f938/evidence/AE_rowrite.out)). Plain writes and a rename keep the read-only bit.

COMMAND.COM searches with $80 and leaves hidden and system files out of DIR itself; TYPE, COPY, REN and DEL
report them as not found. Disk BASIC never sets bit 7: FILES does not list them, and OPEN, KILL and NAME
give "File not found".

Measured on the CF-3300, the same on ours: [FCB functions and commands](https://github.com/andete/zerobas/blob/e27c5098a126/evidence/AE_fcbhid.out) ·
[Disk BASIC](https://github.com/andete/zerobas/blob/ea33ef396a2b/evidence/AE_basfcbhid.out) · [probe](https://github.com/andete/zerobas/blob/ea33ef396a2b/evidence/fcbhid_probe.py) ·
[its program](https://github.com/andete/zerobas/blob/d92ead8f1781/evidence/fcbhid.asm).

## The extent

CP/M read a file in **extents** of 16384 bytes: 128 records of 128 bytes. +12 says which extent the FCB is
looking at and +32 the record inside it; the sequential calls step +32 and roll over into +12. They take +14 as the
high byte of the extent, so it must be 0 for them: a program that used the block functions with a record size of its
own clears it first. The random
record number at +33 counts across the whole file instead, so most programs leave +12 at 0 and use that.

## Capitals in a name

The calls make capitals of the small letters `a` to `z` in a name; the FCB itself keeps what the program put there. On a European machine the accented letters change too: `ü` becomes `Ü` and
`ñ` becomes `Ñ`, and a letter whose capital is not in the character set loses its accent (`é` becomes `E`, `á` becomes `A`). On a Japanese machine the same codes are kana and signs, so they
stay. So a file that a European machine saves as `müller` stands on the disk as `MÜLLER`, and a Japanese machine finds it only under the codes that are on the disk. The codes that change are
`$81` to `$A4` and `$B0` to `$B9` ([the European machines](https://github.com/andete/zerobas/blob/fe7d05fd064a/probes/basic/answers/namecaps.eu.out), [the Japanese ones](https://github.com/andete/zerobas/blob/fe7d05fd064a/probes/basic/answers/namecaps.jp.out)).

Our disk ROM takes the machine for a Japanese one when the BIOS writes the year first in a date ([`$F30E`](work-area.md) is 0).

## Kanji in a name

The second half of a kanji can look like such a letter, so it stays as it is. Which bytes are first halves is in a small
table at [$F30F](work-area.md); it is empty but in the kanji mode of `CALL KANJI`. When a first half stands in the last place of the name or of the extension, no call finds such a file, FMAKE
does not make it and FREN does not give a file that name: A is $FF ([measured on six machines](https://github.com/andete/zerobas/blob/b9d4f6f9c8ab/probes/basic/answers/kanjifcb.out), with the table filled in by hand; [from BASIC](https://github.com/andete/zerobas/blob/b9d4f6f9c8ab/probes/basic/answers/kanjitable.out)).

## A name that begins with character 229

229 (`$E5`; な on a Japanese machine) in the first byte of a directory entry marks a deleted file. A file whose name begins with it
therefore has 5 there on the disk. The FCB and the DTA hold 229: the disk ROM changes the one into the other. On the HB-F700P and
on ours every file call finds such a file by its name. The HBD-F1, the CF-3300, the NMS 8250, the FS-A1WSX and the FS-A1GT write it in the
same way, but can take another file for it when they look for it again ([measured](https://github.com/andete/zerobas/blob/ce98ca960bb0/evidence/fcbname229.out)).

## The DTA

The **Disk Transfer Address** is the memory a call reads from or writes into: a record for the record
functions, a directory entry for [SFIRST](../bdos/SFIRST.md) / [SNEXT](../bdos/SNEXT.md). A program sets
it with SETDTA ($1A); as in CP/M, a program under MSX-DOS starts with it at $0080.

## Answers

Most file calls answer in A: 0 for done, $FF for not found or refused. The carry tells two kinds of $FF
apart: it is **set** when the name was not found, and **clear** when the file was found but the call
refused it (FREN onto a name that exists, FOPEN of an extent the file does not reach).
