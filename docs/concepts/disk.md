<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# Disk BASIC — files on a 720 KB floppy

> **Compared with the real machines:** the disk statements agree with the National CF-3300, the logical drive B:
> included. The differences are listed [below](#differences-from-the-reference).

## Summary

A machine with a disk drive has a disk ROM that adds Disk BASIC: statements and functions that read and write files on
a floppy of 720 KB, in the FAT12 format that MS-DOS also uses.
Names are 8.3 and the first drive is `A:`. On a machine without a drive the directory and sector words
are `Illegal function call` (5).

This page is about Disk BASIC 1, which every machine here has. MSX-DOS 2 has its own Disk BASIC, with directories: [these pages](../../disk2/docs/disk-basic.md).

## How it works

### The disk: a FAT12 volume

A 720 KB disk is laid out like this:

| sectors | what |
|---|---|
| 0 | the boot sector: a jump, an 8-byte name, and the parameter block (BPB) — 512 bytes a sector, 2 sectors a cluster, 1 reserved sector, 2 FATs, 112 root entries, 1440 sectors, media byte `&HF9`, 3 sectors a FAT, 9 sectors a track, 2 sides |
| 1–3, 4–6 | two identical copies of the FAT |
| 7–13 | the root directory: 112 entries of 32 bytes |
| 14–1439 | file data, in clusters of 2 sectors (1 KB), numbered from 2: 713 clusters |

**The FAT** holds one 12-bit entry per cluster: `000` is free, any other
value is the next cluster of the same file, and `FFF` ends the chain. Two
entries share three bytes. `DSKF` counts the free entries, so its answer is in
kilobytes on this disk: 713 when it is empty. `CALL FORMAT` offers four layouts: 1 or 2 sides,
40 or 80 tracks (180, 360, 360 and 720 KB).

**The layout comes from the FAT's first byte, not the BPB.** That byte, the
media ID, names one of eight standard formats (`&HF8`–`&HFF`), and the machine
lays the disk out by it: where the FAT, the root directory and the data start.
The BPB is not read at all. A disk whose BPB is damaged reads
normally, and a disk whose FAT starts with something else, such as one that was never formatted, is `Disk I/O error` (69).
The same media ID also tells the drive how the sectors sit:
a single-sided disk fills one side track after track, a double-sided one
alternates sides, and the 8-sector formats have one sector less a track.

| media ID | sides | tracks | sectors a track | sectors a cluster | sectors a FAT | root entries |
|---|---|---|---|---|---|---|
| `&HF8` | 1 | 80 | 9 | 2 | 2 | 112 |
| `&HF9` | 2 | 80 | 9 | 2 | 3 | 112 |
| `&HFA` | 1 | 80 | 8 | 2 | 1 | 112 |
| `&HFB` | 2 | 80 | 8 | 2 | 2 | 112 |
| `&HFC` | 1 | 40 | 9 | 1 | 2 | 64 |
| `&HFD` | 2 | 40 | 9 | 2 | 2 | 112 |
| `&HFE` | 1 | 40 | 8 | 1 | 1 | 64 |
| `&HFF` | 2 | 40 | 8 | 2 | 1 | 112 |

**A directory entry** is 32 bytes: the name (bytes 0–7) and extension
(8–10), upper case and padded with spaces; the attributes (11); the time
(22–23) and date (24–25) of the last write; the first cluster (26–27); the
size in bytes (28–31). A deleted entry starts with `&HE5`. A date is packed as
(year − 1980) × 512 + month × 32 + day.

**File names** are 8.3 and are upper case on the disk, so `"hi.txt"` and
`"HI.TXT"` are one file. Only the check whether a file is open looks at the case: with
`TS.DAT` open, `OPEN`, `KILL`, `NAME` and `COPY` of `"ts.dat"` go through.

- a name past 8 characters is not an error: the extension starts after the
  eighth, so `SAVE"TOOLONGNAME.BAS"` writes `TOOLONGN.AME`; `AB.EXTRA` is
  `AB.EXT`;
- a second dot does not count right behind the first (`A..B` is `A.B`) or behind a
  full extension (`A.TXT.BAK` is `A.TXT`);
- an empty name, `"."`, `".."` or `"A.B.C"` is `Bad file name` (56) for
  every statement that needs a name, and so is a name containing a control
  character, `+ , / : ; = [ \ ]` or a quote;
- `?` and `*` are wildcards for `FILES`, `KILL` and `COPY`; `OPEN` refuses
  them (56).

**Dates.** A machine with a clock chip (MSX2 and up) stamps a file with its date and time. Without one the date is 1984-01-01 and the time 0, until you
type a date at the start or in MSX-DOS. `COPY` keeps the date of the file it copies; only the copy of an empty file gets the date of the moment.

**Hidden, system and read-only files.** Every statement passes a hidden or a system file by, as if it weren't there; `OPEN FOR OUTPUT` then makes a second file of that name.
Only `NAME` finds the new name taken. A read-only file is like any other: BASIC writes over it ([measured](../../evidence/typededit_probe.out)).

### Starting

**A disk that does not start MSX-DOS asks the date**, on a machine without a clock chip: `Enter date (D-M-Y):`. So does a machine that is switched on with an empty drive.
The order follows the machine: day, month, year on a European one, year, month, day (年-月-日) on a Japanese one, and on a few, such as the VG-8020, month, day, year.
Between the numbers stands `-`, `/` or `.`. With the year last it may be left out; 80–99 is 19xx, 00–79 is 20xx.
RETURN alone keeps the date, and anything else is `Invalid date` and the question again
([what 98 typed dates give](../../evidence/dateorder_probe.out)).

**A disk with an `AUTOEXEC.BAS`** starts that program, without the question. The disk can be a data disk; a disk with MSX-DOS on it starts MSX-DOS instead.

**A program can restart BASIC** by calling the disk ROM's entry `&H4022`, as the `BASIC` command of MSX-DOS does. There is no question then, `AUTOEXEC.BAS`
does not run again, and the hooks a program has set stay set.

**Some boot codes call a fixed address inside one particular disk ROM**,
`&H5E10`. On the VG-8020 with its Philips NMS 1200 interface that starts BASIC
and runs `AUTOEXEC.BAS`, with no date question; on the CF-3300 the screen
stays blank. zerobas does as the NMS 1200.

### Drives

The MSX2 machines here have two drives, `A:` and `B:`; the others have one.

On a machine with one drive, `B:` is a **second disk in the same drive**. Naming the other letter prints `Insert diskette for
drive B: and strike a key when ready` and waits for a key, so you can swap the disks. Naming `A:` again asks the same way, and naming the
same drive twice does not. `DSKF` and `DSKI$` take a number: 0 or 1 is `A:`, 2 is `B:`. A name without a letter means the drive in use, which is `A:` unless BASIC was started from another drive in MSX-DOS. A letter without a drive is `Bad drive name` (62).

With **CTRL** held at power-on there is no `B:`, and programs have 1558 bytes more memory. With **SHIFT** held there is no Disk BASIC at all.

**More drives.** A second disk interface in a cartridge slot gets the next letters:
with two interfaces of one drive each, `A:` and `B:` are the first one's and `C:` and
`D:` the second one's. The order is that of the slots. With CTRL held at power-on each
drive has one letter, so `B:` is the second interface's. This works with interfaces of different makers, in any order.

**What a program can find in memory.** `RAMAD0`–`RAMAD3` (`&HF341`–`&HF344`) hold the slot of the RAM in each of the
four pages, `&HF348` the slot of the disk ROM, `&HF347` the number of drives and `&HF33B` the date, as days since 1980-01-01. Bit 0 of `HOKVLD` (`&HFB20`) says
that the extended BIOS hook at `&HFFCA` may be called.

### The disk statements, as a family

| words | what they do |
|---|---|
| [`FILES`](../keywords/FILES.md), [`LFILES`](../keywords/LFILES.md), [`DSKF`](../keywords/DSKF.md) | list the directory (optionally by a pattern); count free clusters |
| [`KILL`](../keywords/KILL.md), [`NAME`](../keywords/NAME.md), [`COPY`](../keywords/COPY.md) | delete, rename and copy files |
| [`DSKI$`](../keywords/DSKI$.md), [`DSKO$`](../keywords/DSKO$.md) | read or write one raw sector through the buffer whose address is at `&HF351` |
| [`LOAD`](../keywords/LOAD.md), [`SAVE`](../keywords/SAVE.md), [`RUN`](../keywords/RUN.md), [`MERGE`](../keywords/MERGE.md) | programs, tokenised or as text |
| [`BLOAD`](../keywords/BLOAD.md), [`BSAVE`](../keywords/BSAVE.md) | memory images |
| [`OPEN`](../keywords/OPEN.md), [`CLOSE`](../keywords/CLOSE.md), [`EOF`](../keywords/EOF.md), [`LOF`](../keywords/LOF.md), [`LOC`](../keywords/LOC.md) | file channels (`MAXFILES` sets how many) |
| [`FIELD`](../keywords/FIELD.md), [`GET`](../keywords/GET.md), [`PUT`](../keywords/PUT.md), [`LSET`](../keywords/LSET.md), [`RSET`](../keywords/RSET.md) | random-access records |
| `CALL FORMAT` | format a disk: drive, then one of four layouts (180 KB to 720 KB) |

The file formats (`&HFF` before a tokenised program, `&HFE` and three
addresses before a `BSAVE` image) are on the keyword pages.

### Disk errors

The texts of 50 to 59 are in the main ROM, those of 60 to 71 in the disk ROM.

| code | text | where you meet it |
|---|---|---|
| 50, 52, 54, 55, 58, 59, 61 | `FIELD overflow`, `Bad file number`, `File already open`, `Input past end`, `Sequential I/O only`, `File not OPEN`, `Bad file mode` | file channels ([files and devices](files-and-devices.md)); 61 also for `BLOAD` of a file without `&HFE` |
| 53 | `File not found` | `LOAD`, `KILL`, `NAME`, `COPY`; `FILES` with no match or on an empty disk |
| 56 | `Bad file name` | see *File names* |
| 62 | `Bad drive name` | a letter without a drive |
| 64 | `File still open` | `KILL`, `NAME`, `COPY` of an open file |
| 65 | `File already exists` | `NAME` onto an existing name |
| 66 | `Disk full` | no free cluster left |
| 67 | `Too many files` | the directory is full |
| 68 | `Disk write protected` | `SAVE`, `SAVE ,A`, `BSAVE`, `OPEN … FOR OUTPUT` on a protected disk, another file open or not (`KILL`, `NAME`, `COPY` not measured) |
| 69 | `Disk I/O error` | a failed transfer |
| 70 | `Disk offline` | no disk in the drive |
| 71 | `Rename across disk` | `NAME` with two drives |

See [errors](errors.md) for all of them, and for trapping them.

### What it costs in memory

The disk ROM takes its work area from the top of BASIC's memory: 23430 bytes are free at the start, against 28815 without a disk
([memory map](memory-map.md)). Each file more in `MAXFILES` costs 267 bytes.

## Differences from the reference

- **Keys typed during long disk work**: the CF-3300 loses some of them, zerobas nearly none.
- **A disk taken out while a program writes**: `PRINT #` waits on the CF-3300, without a message. Here it is `Disk offline` (70), as for the other statements.
  And when an error handler ends with `END` after a failed `PUT`, the CF-3300 fails again on closing the file, over and over. Here the file is closed.
- **Formatting**: two of the questions have other words, and the boot code on the disk is zerobas's own. The rest of the disk is the same byte for byte.

The disk ROM's pages have [the differences for machine code](../../disk/docs/overview/differences.md).

## In zerobas

The disk ROM is [disk/disk.asm](../../disk/disk.asm), 16 KB, with [its own pages](../../disk/docs/README.md). [disk/driver.asm](../../disk/driver.asm) drives the controller.

The statements are read by the main ROM ([basic/filestmt.asm](../../basic/filestmt.asm), names in
[basic/filename.asm](../../basic/filename.asm)). They then call hooks, which the disk ROM answers ([how that works](rom-layout.md#how-disk-basic-is-connected)).

The tests are `make diskbasic-acceptance copy-acceptance dskio-acceptance dskib-acceptance savedate-acceptance namspc-acceptance wprotect-acceptance diskfull-acceptance nodiskerr-acceptance
nodisk-acceptance bootkeys-acceptance diskstart-acceptance laterdrive-acceptance`.

## Related pages

The keyword pages in the table above; [MSX-DOS](msx-dos.md),
[files and devices](files-and-devices.md), [errors](errors.md),
[memory map](memory-map.md), [ROM layout](rom-layout.md),
[cassette](cassette.md).
- More keywords: [`DSKI$`](../keywords/DSKI$.md), [`DSKO$`](../keywords/DSKO$.md), [`KILL`](../keywords/KILL.md), [`NAME`](../keywords/NAME.md), [`LFILES`](../keywords/LFILES.md).
