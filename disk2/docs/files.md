<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Drives, files and directories

`$F37D` with C = the function. A = the error, 0 for none. The Function Specification describes the calls; this page has what it leaves open, as kernel 2.20 does it.
Handles on devices have [their own page](device-handles.md), and so have [the calls with a file control block](fcb.md), [formatting and the RAM disk](drives.md) and [the start beside other disk ROMs](start.md#beside-other-disk-roms).

## The calls

| C | Calls |
|---|---|
| 0Dh, 0Eh, 18h, 19h, 1Ah, 1Bh, 2Fh-31h, 5Fh | reset, select and list drives, transfer address, free space, sectors, disk parameters, flush |
| 2Ah-2Eh, 57h, 58h | date, time, verify |
| 40h-42h | find first, find next, find new |
| 43h-4Ch, 52h-56h | handles |
| 4Dh-51h | delete, rename, move, attributes, date of a file |
| 59h-5Eh | current directory, parse a path or a name, check a character, whole path |

## Is it still the same disk?

```mermaid
flowchart TD
    A["a call needs a drive"] --> B{"was the last transfer on it<br>less than 21 interrupts ago?"}
    B -- yes --> OK["go on"]
    B -- no --> C{"the driver's DSKCHG"}
    C -- "not changed" --> OK
    C -- "changed, or it cannot tell" --> D["read the boot sector"]
    D --> E{"layout and volume id<br>as before?"}
    E -- yes --> F{"does the call name<br>a drive or a path?"}
    F -- "yes" --> K["forget the buffers without changes"]
    F -- "no, a handle" --> OK
    E -- no --> G{"does something wait for<br>the disk before?"}
    G -- yes --> H["disk error F5h: wrong disk"]
    G -- no --> I["a new disk: its layout is taken over"]
    K --> J["look the current directory up by name;<br>the root when it is not there"]
    I --> J
```

- 21 is measured on 2.20, give or take one: 0.42 s at 50 Hz and 0.35 s at 60 Hz ([dos2k_drv_220.out](../../evidence/dos2k_drv_220.out)). The HB-F700P's driver never can tell, so without this
  rule every call there reads the boot sector.
- The driver of the NMS 8250 says "not changed" while the motor turns. A disk that is changed 0.6 s after a transfer goes unnoticed, on 2.20 too.
- An open file remembers its disk's volume id. On another disk a call on its handle gives disk error F4h: wrong disk for this file.
- Both errors reach the disk error routine with flags 02h, no sector, and DOS 1 code 12. After "abort", CLOSE has closed the handle all the same.
- A copy of a disk has the same volume id, but its files may be others. So a call with a drive or a path reads the FAT and the directories again. A call on a handle does not, with or without a volume id.
- An error while the kernel looks at the disk cannot be ignored: after "ignore" it asks again.
- Functions 2Fh and 30h, for sectors, do not look at a disk that is known already. The next other call does. On the turbo R they never look: [versions.md](versions.md).
- Without a volume id two disks of one format look the same. 2.20 then writes what it had kept back on the wrong disk. Ours does the same.

## When a change reaches the disk

Changes wait in the sector buffers, and reach the disk

- at the next call that names a drive or a path (search, open, delete, attributes, current directory, free space...): that call writes them first. A call that names
  its file by a file info block does not;
- when a read or write of a file comes to the end of a sector;
- at ENSURE, CLOSE, FLUSH, disk reset and JOIN;
- when their buffer is needed for another sector.

So a write-protected disk shows itself one call late: DELETE succeeds, the call after it fails. Calls on a handle and on the console write nothing extra. The undelete mark in the
boot sector is written at once, and of a new directory every sector but the first. After "abort" nothing waits any more: the changes are lost. Measured by calls on a write-protected disk (`lazy`, `lazyid` and `lazyfib` in the recording).

With two drives, a call about one drive writes only that drive's changes: a write-protected disk in the other drive is not noticed yet. ENSURE and CLOSE write what waits for the drive of their file,
also when the file itself has not changed. FLUSH with a drive writes that one. FLUSH for all drives, disk reset, ALLOC and JOIN write everything (`twodrives` in
[dos2k_order_220.out](../../evidence/dos2k_order_220.out)). In Disk BASIC `KILL` and `NAME` write everything too, so an error there can be about the other drive.

The buffer that has been used least lately is written first. For most calls that gives: the FAT, the file's data, its directory. The order can be seen when the user
answers "ignore" ([dos2k_order_220.out](../../evidence/dos2k_order_220.out)). After an ignored error in the first FAT the second one is not written.

Calls that change an open file's entry (time, attributes, name, directory) only change it in the buffer. ENSURE and CLOSE write it. A question about its time or attributes is
answered without what was written since the last ENSURE.

When "abort" loses the entry of a file that is still open, because the file was new or was renamed by its handle, CLOSE and ENSURE write nothing for it and give no error. Renaming and
deleting by that handle give D7h. For this the file's record has 7 bits made of the name, which are compared with the entry in its place. Measured with `lost` and `hentry`
([dos2k_files_220.out](../../evidence/dos2k_files_220.out), [dos2k_order_220.out](../../evidence/dos2k_order_220.out)).

One difference: 2.20 still gives the time and attributes of such a file. Ours gives D7h.

## Disk errors

The flags the disk error routine gets in B: bit 0 = writing, bit 1 = better not ignored (a sector of the FAT or a directory), bit 3 = DE is the sector. The DOS 1 code in C is odd when
writing. CLOSE and the deletion of a handle's file release the handle also when they fail.

DE is the sector that went wrong, also when several were asked for: the driver tells how many are left. The file pointer moves only when the whole read or write is done. After
an abort in ENSURE the next CLOSE does not try again; after one in WRITE it still writes the directory entry.

JOIN closes the files of the processes that end one after the other. An abort there closes the others too, and what they still had to write is lost. After an
aborted JOIN 0 the open handles are there again on ours; on 2.20 they come back only with the next JOIN 0.

When a sector of the first FAT cannot be read, the kernel takes that sector from the second FAT and tells nobody. The next write of that sector
goes to both FATs. Only when the second FAT's sector cannot be read either comes the error, with the first FAT's sector in DE. A
write that fails in the second FAT is passed over in silence too; one that fails in the first FAT is an error. MSX-DOS 1
reads the whole second FAT then, and its next write puts both right. Measured on 2.20 ([programs in Disk BASIC](../../evidence/dos2k_badfat_220.out); calls: `badfat1`, `badfat2` and `badfat12` in
[the recording](../../evidence/dos2k_files_220.out)).

On a disk with a volume id the second FAT is no copy of the first from the moment a file is deleted until clusters are allocated again
([below](#deleted-files)). In that time a sector of the first FAT that cannot be read is an error, and when the second FAT is made a copy again, every sector comes from the
first. They are all read before anything is written: when one cannot be read, a new file leaves no entry behind. 2.20 and 2.31 also forget the sectors of the FAT that they have in memory at both moments, and read them again. Ours keeps them, so on a damaged disk it can
go on where the originals give an error.

A chain of clusters that goes to a cluster the disk does not have gives disk error F2h: DOS 1 code 8Ch, flags 04h, no sector. A chain that ends before the file's size gives C8h.

## Deleted files

On a disk with a volume id a deleted file can be restored. Its entry keeps the first letter of the name at offset 12, and gets the archive bit. The first FAT frees its clusters at
once; the second keeps the chains, and byte 26h of the boot sector becomes 1. When a cluster is allocated again, the second FAT becomes a copy of the first, and the byte 0.
Function 31h shows the byte at offset 19 of its block.

RENAME, MOVE and a new date give a file its archive bit, as writing does.

## Sizes and dates

The directory entry gets a file's size, first cluster and date when its handle is ensured or closed. Until then a search shows the old ones, and another handle on the file that
is open already reads to the old end.

A sector that is written for the first time is filled up with zeros.

A position from 32 MB on (sector 65536) gives C8h for READ and WRITE. "Input ready" (IOCTL 2) is FFh at the end of a file and 0 before it.

## File info blocks

- After a search that failed, byte 0 is still FFh and byte 25 the drive. "Find next" then gives D7h, or DBh when there is no such drive.
- Bytes 26 to 63 are internal by the specification. ASCII's UNDEL.COM uses two fields there all the same: the pattern, 11 characters at 20h, and the first cluster of the
  directory at 35h, FFFFh for the root. It takes them from the block of a search that found nothing. We found this by changing the bytes on our own kernel
  ([dos2k_undel_fib.out](../../evidence/dos2k_undel_fib.out)).

## Names

- Characters that cannot be in a path give D9h, but a drive in the string that is not there gives DBh first.
- `.` and `..` are names only when nothing follows. `..A` is an empty name with the extension empty, and stops at the second dot.
- A device name counts in every directory: `SUB\NUL` is NUL. A name that comes from a `?` or from the block at IX counts too: `COPY NUL SUB` makes no file, and renaming `NAL` to `?UL` is error C1h, as for `NUL` itself. A search finds it, with attribute 80h and the time of the clock.
- In the root `.` gives D7h, `..` D9h, `..\X` D6h.
- Capitals come from the international character set's table, for the accented letters as well: 84h becomes 8Eh.
- A name can begin with character 229 (E5h, な on a Japanese machine), which in a directory entry marks a deleted file: the entry then has 05h there, for a volume name too. Every call takes and shows it as 229.
- A volume name is taken as it is typed, spaces and dots included. `/`, `<`, `>` and `|` cannot be in it.
- The current directory becomes the root when it, or one above it, is renamed, moved or deleted.

### In which order a path is looked at

- The directories are looked up first: one that is not there gives D6h. Only then do wrong characters behind it give D9h. CHDIR takes every item for a directory.
- A directory needs a main name and cannot have `*` or `?`: `.SUB\A` and `S*\A` give D9h.
- CREATE refuses `*` and `?` with DAh, also where they are cut off: `ABC.DATX?`.
- "Whole path string" gives the directory that was reached, without a name unless the last item was reached. For a device it gives the name only.
- CREATE with bit 3 of the attributes set gives CFh, whatever the string is.
- One difference: after a search for `DIR\|` ours gives `DIR` as the whole path, and 2.20 `DIR\????????.???`.

### How long a path may be

- The directories and the name together are at most 63 characters, without the drive and the first `\`. A longer one gives D8h in every call that looks a path up, so it always fits in a
  program's buffer of 64 bytes. What counts is the path from the root: a short name in a deep directory can be too long.
- The name counts as it is typed or filled in: in a directory of 53 characters `*` can be searched for, and `*.*` cannot.
- RENAME does not look at the length of the new path. A directory or file that ends up too deep can be reached again after its directory gets a shorter name.
- One difference: a `?` in a new name takes the letter from the file information block. When that holds a volume name, 2.20 gives DAh and ours takes the letter.
- One difference: renaming to `.` or `..` is error DAh on ours. 2.20 gives CEh or DAh, depending on the file.
- One difference: 2.20 refuses CHDIR to a directory of 63 characters when a `\` follows the name. Ours accepts it.

### The whole path string

The kernel keeps the last path as text, and does not look at the disk again for it.

- `.` changes nothing in it and `..` takes the last directory away, so `D\DD\..\F1` reads back as `D\F1`.
- After a directory was renamed or moved the text still has the old name.
- A "find next" does not change it, and neither does a call with a handle or with a file info block as the file. After a CHDIR it is the new directory.
- A search *inside* a file info block adds its pattern to the text, whatever the text was: after a search for `D` and one for `F*` in that block it is `D\F???????`, and one more
  for `G*` in the same block makes it `D\F???????\G???????`.

### Characters of two bytes

| Kernel | 80h-9Fh and E0h-FCh on a Japanese machine |
|---|---|
| 2.20 and 2.30 | letters like any other |
| 2.31 | the first byte of a character of two bytes |
| ours | as 2.31, on every generation |

On a machine that is not Japanese all of them see letters of one byte. A machine is Japanese when the low four bits of `$002B` are 0.

The second byte can be anything but 0. It is never changed to a capital, and is no wildcard and no separator, also when it is `\` or `|`. A character that does not fit in the name
as a whole is left out.

Evidence: [dos2k_kanji.out](../../evidence/dos2k_kanji.out); `make dos2-check-kanji`.

## Our implementation

| File | What |
|---|---|
| [disk.asm](../disk.asm) | drives, the sector buffers, the driver, disk errors |
| [fat.asm](../fat.asm) | cluster chains |
| [dir.asm](../dir.asm) | directory entries: search, create, delete, rename, move |
| [path.asm](../path.asm), [names.asm](../names.asm) | paths and patterns; the calls on names, the path as text |
| [direct.asm](../direct.asm) | whole sectors straight between the disk and the caller's memory |
| [files.asm](../files.asm), [handles.asm](../handles.asm) | reading, writing, sectors; the calls on handles |
| [dates.asm](../dates.asm) | the calls for date and time |

Whole sectors that follow each other on the disk go in one call of the driver; the rest goes through the sector buffers.

A driver lies in page 1. So the kernel puts the program's memory in page 2 for the call, and calls once for each page of 16 KB: a read of 16 KB to
`$5000` is one call for `$9000`-`$BFFF` and one for `$8000`-`$8FFF`. Without this a driver has to copy every sector for page 1 itself and misses a turn
of the disk each time. Evidence: [dos2pages_probe.out](../../evidence/dos2pages_probe.out), 2.20's calls. One difference: a sector that lies across two
pages goes through a buffer on 2.20, and straight to its address on ours.

Evidence: [dos2k_files_220.out](../../evidence/dos2k_files_220.out), sets of calls on a fresh disk each, with an independent check of the disk image after them.
`make dos2-check` compares ours on the NMS 8250 and the HB-F700P.
