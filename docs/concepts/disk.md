<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: reference=CF-3300 disk=yes -->

# Disk BASIC — files on a 720 KB floppy

> **Compared with the real machines:** the disk statements agree with the National CF-3300, the logical drive B:
> included. The differences are listed [below](#differences-from-the-reference).

## Summary

A disk MSX1 such as the National CF-3300 has one 3.5" drive and a disk ROM
that adds Disk BASIC: statements and functions that read and write files on
a 720 KB floppy in the FAT12 format MS-DOS also uses. zerobas has its own
disk ROM in the same place (slot 3-1), checked against the CF-3300 with the
same test disk on both machines.

For a user it works as on the reference: names are 8.3, the drive is `A:`,
the disk errors are numbered 50 to 72, and the directory and sector words
answer `Illegal function call` (5) on a machine without a disk.

## How it works

### The disk: a FAT12 volume

The test disk has the standard 720 KB layout that a CF-3300 writes for a
"2 sides, double track" format (numbers read from its boot sector):

| sectors | what |
|---|---|
| 0 | the boot sector: a jump, an 8-byte name, and the parameter block (BPB) — 512 bytes a sector, 2 sectors a cluster, 1 reserved sector, 2 FATs, 112 root entries, 1440 sectors, media byte `&HF9`, 3 sectors a FAT, 9 sectors a track, 2 sides |
| 1–3, 4–6 | two identical copies of the FAT |
| 7–13 | the root directory: 112 entries of 32 bytes |
| 14–1439 | file data, in clusters of 2 sectors (1 KB), numbered from 2: 713 clusters |

**The FAT** holds one 12-bit entry per cluster: `000` is free, any other
value is the next cluster of the same file, and `FFF` ends the chain. Two
entries share three bytes. `DSKF` counts the free entries, so its answer is in
kilobytes on this disk: 706 on the fresh test disk, whose six files use 7
clusters. `CALL FORMAT` offers the CF-3300's four layouts: 1 or 2 sides,
40 or 80 tracks (180, 360, 360 and 720 KB; media `&HFC`, `&HFD`, `&HF8`,
`&HF9`). The dialogue belongs to the disk ROM, so it is the same under another
BASIC (the VG-8020's) and through the BIOS's `FORMAT` entry; with no zerobas
BASIC around, its work area starts at `&H8000`, as on the CF-3300.

**The layout comes from the FAT's first byte, not the BPB.** That byte, the
media ID, names one of eight standard formats (`&HF8`–`&HFF`), and the machine
lays the disk out by it: where the FAT, the root directory and the data start.
The BPB is not read at all — a disk whose BPB is damaged or entirely zero reads
normally, and one whose FAT starts with another media ID than its real layout
loses its files. Both reference machines do this, and so does zerobas since
2026-10-21. (zerobas still reads the BPB of a disk whose FAT does not start
with a media ID.) The same media ID also tells the drive how the sectors sit:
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
`"HI.TXT"` are one file — a `SAVE`, an `OPEN` and MSX-DOS's create all write
the upper-case name. Only the check for an OPEN file keeps the typed case: with
`TS.DAT` open, `OPEN`, `KILL`, `NAME` and `COPY` of `"ts.dat"` go through, as on
the CF-3300 (since 2026-10-28). Measured on the CF-3300 and matched (D-FSPEC, 2026-09-04;
D-FSPECCHAR, 2026-09-05):

- a name past 8 characters is not an error: the extension starts after the
  eighth, so `SAVE"TOOLONGNAME.BAS"` writes `TOOLONGN.AME`; `AB.EXTRA` is
  `AB.EXT`;
- an empty name, `"."`, `".."` or `"A.B.C"` is `Bad file name` (56) for
  every statement that needs a name, and so is a name containing a control
  character, `+ , / : ; = [ \ ]` or `&HFF`;
- `?` and `*` are wildcards for `FILES`, `KILL` and `COPY`; `OPEN` refuses
  them (56).

**Dates.** A file written from BASIC is stamped 1984-01-01 (`&H0821`), time 0,
as on the CF-3300 (Joost, 2026-10-01: *"Stamp as 3300"*). The date is a day
count kept at `&HF33B`; a `DATE` typed in MSX-DOS moves it, and a program
`SAVE`d in a disk BASIC entered with `A>BASIC` is stamped with that date, on
both machines ([MSX-DOS](msx-dos.md)). `COPY` keeps the source's date.

**A disk that does not start MSX-DOS asks the date.** When a disk's boot code
looks for `MSXDOS.SYS`, does not find it, and hands back to the disk ROM — or
is a plain data disk whose boot code just returns — the machine clears the
screen and asks `Enter date (M-D-Y):` before Disk BASIC starts — on the VG-8020
with a Philips NMS 1200 disk interface and on the CF-3300 (whose question reads
year first), and on zerobas since 2026-10-21 (the data disk since 2026-10-23).
The CF-3300 asks for a disk with no boot code at all, an all-zero image, too,
and so does zerobas. So does a machine switched on with its drive EMPTY -- both references, and zerobas since
2026-12-02 (before, it skipped the question and started Disk BASIC: D-NODISKHIMEM). The keyboard answers as soon as the question shows. The answer takes
`-`, `/` or `.` between month, day and an optional year (two digits: 80–99 is
19xx, 00–79 is 20xx; no year keeps the current one); a plain RETURN keeps the
date; anything else is `Invalid date` and the question again. The answer is the
date `SAVE` stamps. Returning from MSX-DOS with `A>BASIC` does not ask, and
neither does a disk with an `AUTOEXEC.BAS` on it — of any size, an empty one
too: Disk BASIC starts and runs it straight away, on both machines.

**A program can restart BASIC too**, by calling the disk ROM's standard entry
`&H4022` ("start BASIC") the way MSX-DOS's `BASIC` command does. The CF-3300
then shows a fresh BASIC and nothing else: no date question, `AUTOEXEC.BAS`
is not run again, and the hooks a program set in the work area stay set.
zerobas does the same since 2026-10-22.

**Some boot codes call a fixed address inside one particular disk ROM**,
`&H5E10`. On the VG-8020 with its Philips NMS 1200 interface that starts BASIC
and runs `AUTOEXEC.BAS`, with no date question; on the CF-3300 the screen
stays blank. zerobas follows the NMS 1200 (Joost, 2026-10-27).

### Drives

`A:` is the one drive and the default; `DSKF` and `DSKI$` take 0 or 1 for it.
The CF-3300 also has a **logical drive B: on the same mechanism**: naming it
(`DSKF(2)`, `DSKI$(2,0)`, a `"B:"` file name) prints `Insert diskette for
drive B: and strike a key when ready` and waits for one key, so two disks
can share one drive; naming `A:` again prompts the same way, and naming the
same drive twice does not. A name or drive argument without `B:` (or drive 2)
means `A:`. zerobas does the same since 2026-10-27. Other letters (`C:`–`H:`,
`Q:` measured) are `Bad drive name` (62) on both.

**More drives.** A second disk interface in a cartridge slot gets the next letters:
with two interfaces of one drive each, `A:` and `B:` are the first one's and `C:` and
`D:` the second one's. The order is that of the slots. With CTRL held at power-on each
drive has one letter, so `B:` is the second interface's. zerobas does this with its
own interface and with another maker's, whichever comes first
([measured](../../evidence/laterdrive_ref.out) on the VG-8020 with an NMS 1200 and an
HBD-F1). The MSX2 machines here have two real drives, `A:` and `B:`.

**Work-area cells the disk system fills.** From the Disk BASIC prompt on,
`RAMAD0`–`RAMAD3` (`&HF341`–`&HF344`) hold the slot of the RAM in each of the
four pages — `&H83` four times on the CF-3300 (slot 3-0), `&H03` on the VG-8020
with an NMS 1200 (slot 3) — and bit 0 of `HOKVLD` (`&HFB20`) is set, saying the
extended-BIOS hook at `&HFFCA` may be called (it is a plain `RET`). Programs
that look for RAM or extend the BIOS read them. zerobas fills both the same way
since 2026-10-21. `&HF348` holds the slot of the disk ROM itself (`&H87` on the
CF-3300, slot 3-1), so a program can call it; zerobas fills it since
2026-10-22.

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

Codes 50–59 are main-BASIC texts (the diskless VG-8020 has them too); 60
and up are the disk ROM's.

| code | text | where you meet it |
|---|---|---|
| 50, 52, 54, 55, 58, 59, 61 | `FIELD overflow`, `Bad file number`, `File already open`, `Input past end`, `Sequential I/O only`, `File not OPEN`, `Bad file mode` | file channels ([files and devices](files-and-devices.md)); 61 also for `BLOAD` of a file without `&HFE` |
| 53 | `File not found` | `LOAD`, `KILL`, `NAME`, `COPY`; `FILES` with no match or on an empty disk |
| 56 | `Bad file name` | see *File names* |
| 62 | `Bad drive name` | a drive past `B:` |
| 64 | `File still open` | `KILL`, `NAME`, `COPY` of an open file |
| 65 | `File already exists` | `NAME` onto an existing name |
| 66 | `Disk full` | no free cluster left |
| 68 | `Disk write protected` | `SAVE`, `SAVE ,A`, `BSAVE`, `OPEN … FOR OUTPUT` on a protected disk, another file open or not (`KILL`, `NAME`, `COPY` not measured) |
| 69 | `Disk I/O error` | a failed transfer |
| 70 | `Disk offline` | no disk in the drive |

zerobas also holds the texts of 51, 57, 60 and 63 (`Internal error`, `Direct
statement in file`, `Bad FAT`, `Bad sector number`); no keyword page records
a case that raises them. 67 prints `Too many files` and 71 `Rename across
disk` since 2026-12-03, the texts a reference disk interface prints
([readings](../../evidence/AE_errtexts_vg.out)); 72 has no text. All of 60
to 71 come from the disk ROM. See
[errors](errors.md) for trapping.

### What the disk system costs in RAM

The CF-3300's disk ROM takes its work area from the top of BASIC's memory:
it boots with `HIMEM` `&HDE77` and 23430 bytes free, the diskless VG-8020 with
`&HF380` and 28815. zerobas's disk ROM lowers `HIMEM` by 750 bytes (disk state
for 15 channels); the rest of its cells sit in zerobas's own reserved RAM
([memory map](memory-map.md)). On 2026-09-30 zerobas's disk machine booted
with 23354 bytes free, 76 fewer than the CF-3300
([`engrow0_run.out`](../../evidence/engrow0_run.out)). Each extra `MAXFILES`
channel costs 267 bytes on both.

Two keys held at power-on give memory back on the CF-3300
([`bootkeys_run.out`](../../evidence/bootkeys_run.out)): **SHIFT** leaves the
disk system out altogether — no Disk BASIC (`DSKF` is `Illegal function
call`), `HIMEM` `&HF380`, 5385 bytes more free — and **CTRL** keeps Disk BASIC
with one drive instead of two, 1558 bytes more free. zerobas honours SHIFT
since 2026-10-10: its disk ROM then installs nothing and BASIC starts as on the
diskless machine (`HIMEM` `&HF380`, as on the VG-8020, since 2026-10-16 —
[memory map](memory-map.md)).

**The driver alone needs far less.** The six driver entries a program calls —
[DSKIO](../disk/DSKIO.md) `&H4010`, [DSKCHG](../disk/DSKCHG.md) `&H4013`,
[GETDPB](../disk/GETDPB.md) `&H4016`, [CHOICE](../disk/CHOICE.md) `&H4019`,
[DSKFMT](../disk/DSKFMT.md) `&H401C`, MTOFF `&H401F` — use, in
zerobas (read from the driver's own code and the work-area map; addresses in
`disk/equates.inc`):

| cells | bytes | what for |
|---|---|---|
| `&HF314`–`&HF31A` | 7 | the transfer in flight: the caller's interrupt state, sectors left, the current sector and address, the retry count |
| `&HF2F0` | 1 | the media ID DSKIO seats a sector by (sides, sectors per track) |
| `&HF1C0` | 1 | interrupts left in which DSKCHG answers "unchanged": 60 at each sector command, counted down to 0 (also the rule for keeping the FAT image) |
| `&HF30D` | 1 | VERIFY: 0 = off, anything else = on |
| `&HED95`, `&HF2F7`, `&HEFFE` | 512 + 2 + 27 | a transfer to or from page 1 — where the disk ROM itself sits — goes through the file-data buffer (the CF-3300's `&HED95`), copied by a routine in page 3 |
| the drive's DPB at `&HF195` and the geometry cells from `&HF2B8` | 19 + ~12 | the disk's layout (sectors per cluster, FAT start and size, root and data start), which GETDPB reads — and DSKCHG through it, when it answers "unknown"; the FAT layer shares them |

plus the published cells every disk ROM fills (`DRVTBL`, the drive's DPB, the
disk ROM's slot at `&HF348`, the `H.PHYD` / `H.FORM` hooks the BIOS's `PHYDIO`
and `FORMAT` go through). None of the rest — the FAT image and the directory buffer, the six
FCB slots under `HIMEM`, zerobas BASIC's own layout — is the driver's (the disk
work area, place by place: [work-area.md](../disk/work-area.md)).

**What every interface keeps, and what is its own.** Measured on three disk interfaces — the
VG-8020 with an NMS 1200, the CF-3300, and the NMS 8250's built-in drive (2026-11-22) — the driver entries
agree on what a caller acts on: the bytes moved, A, the carry, PHYDIO's B, DSKCHG's answer and its 48 /
96-interrupt windows, GETDPB's block for media bytes `&HF8`, `&HF9` and `&HFA`. They differ in what a port may choose
freely: the interrupt state after a call (off on the NMS 1200 and the CF-3300, ON on the NMS 8250), the
working C, DE and HL, MTOFF's registers, and which media bytes a drive takes (the NMS 8250 refuses
`&HFC`–`&HFF` in GETDPB and `&HFF` in PHYDIO). Each page has the details:
[PHYDIO](../bios/PHYDIO.md), [DSKIO](../disk/DSKIO.md), [DSKCHG](../disk/DSKCHG.md),
[GETDPB](../disk/GETDPB.md), [CHOICE](../disk/CHOICE.md).

**The DOS 1 driver interface's own routines are not entries.** A Disk BASIC
ROM maker writes `INIHRD`, `DRIVES`, `INIENV`, `DEFDPB`, `MYSIZE` / `SECLEN`,
`OEMSTA` and `DSKSTP` for the shared Disk BASIC kernel to call; they sit
wherever that maker put them, and no program calls them. zerobas's disk ROM
is written whole, not as a driver under that kernel, so it has none of them.
The disk pages measure only what a program sees: the six entries above, and
`PHYDIO` / `FORMAT` through the BIOS ([PHYDIO](../bios/PHYDIO.md)).

## Example

Read the boot sector and the FAT, write a file, read its directory entry
back. On the test disk (`TEST.BIN`, `HI.TXT`, `PROG.BIN`, `PROG.BAS`,
`PROG2.BAS`, `PROG3.BAS`):

```
10 A$=DSKI$(0,0)
20 B=PEEK(&HF351)+256*PEEK(&HF352)
30 PRINT PEEK(B+13);PEEK(B+17);
35 PRINT PEEK(B+22);HEX$(PEEK(B+21))
40 A$=DSKI$(0,1)
50 PRINT PEEK(B+3);PEEK(B+4);PEEK(B+5)
60 OPEN "N.TXT" FOR OUTPUT AS #1
70 PRINT #1,"AB":CLOSE
80 A$=DSKI$(0,7):E=B+192
90 FOR I=0 TO 10:PRINT CHR$(PEEK(E+I));
100 NEXT:D=PEEK(E+24)+256*PEEK(E+25)
110 PRINT PEEK(E+28);HEX$(D);DSKF(0)
RUN
 2  112  3 F9
 3  240  255
N       TXT 5 821 705
```

Row 1: 2 sectors a cluster, 112 root entries, 3 sectors a FAT, media `&HF9`.
Row 2: `TEST.BIN`'s chain — `03 F0 FF` unpack to `003` for cluster 2 (go on
at 3) and `FFF` for cluster 3 (the end). Row 3: the seventh directory entry,
the new file — name, size (5, as [`LOF`](../keywords/LOF.md) says), date
`&H0821` = 1984-01-01 — and the free count, one cluster below 706.

Run on the CF-3300 and on zerobas on 2026-10-09; both print exactly this
([`kwdoc_disk.out`](../../evidence/kwdoc_disk.out), from
[`kwdoc_examples.py`](../../evidence/kwdoc_examples.py)).

## Differences from the reference

- **`COPY "A:X" TO "B:Y"`** prompts four times on the CF-3300 (B:, A:, B:,
  A: for one small file -- it swaps per buffer); zerobas prompts once
  (D-DSKIB). The copy itself is the same.
- **Keys typed during long disk work** are nearly all kept here; the CF-3300
  loses some of them (D-FDCDI). A key that lands while a sector's bytes move
  can still go (one in 22 at one of three timings, 2026-10-12). zerobas's driver keeps interrupts on while it waits
  for a sector to come round, and off only while the sector's bytes move.
  Until 2026-10-11 it kept them off for the whole sector operation and lost
  more keys than the CF-3300 ([gate](../../probes/disk/disk_probe_fdcdi.py)).
- **Own touches**: a format writes zerobas's own boot code (the rest of the
  disk matches the CF-3300's byte for byte, including the `&H40` it leaves in
  every empty sector), and two of `FORMAT`'s prompts are worded differently
  (a ruled, presentation-only difference); the banner's disk line is ours.

## What we found, and how

- **An open file was matched in any case** (fixed 2026-10-28; Joost ruled on
  2026-10-27 for an exact match that costs no more memory than the reference).
  The CF-3300 checks whether a file is open by the name as it was typed, upper
  and lower case distinct, while its disk treats both spellings as one file:
  with `TS.DAT` open, a second `OPEN "ts.dat"`, `KILL`, `NAME` and `COPY` of it all
  go through there, and zerobas refused all four. MSX-DOS's create call
  (`_FMAKE`) given a lower-case name wrote a lower-case entry here and an
  upper-case one there. The name now keeps its typed case in each channel's
  block, the open check compares it byte for byte, and every write to the
  directory upper-cases it — no extra memory. The disk itself is upper case on both machines
  ([`fcbcase2_run.out`](../../evidence/fcbcase2_run.out),
  [`fcbcase_run.out`](../../evidence/fcbcase_run.out)).
- **A disk whose boot code calls `&H5E10` restarted the machine for ever**
  (fixed 2026-10-27, D-DISKRUN). The collection's `mb.dsk` does that from its
  boot code; in zerobas the address was the middle of a routine, which
  restarted the machine, which booted the disk again. The two references
  disagree there: the VG-8020 with an NMS 1200 starts BASIC and runs the
  disk's `AUTOEXEC.BAS` with no date question, and the CF-3300 shows a blank
  screen ([`mbtime_run.out`](../../evidence/mbtime_run.out), from
  [`mbtime_probe.py`](../../evidence/mbtime_probe.py)). Joost chose the
  NMS 1200; `&H5E10` now jumps to zerobas's own "start BASIC" entry
  ([`mbtime_after.out`](../../evidence/mbtime_after.out)).
- **CTRL held at power-on did nothing** (drive half fixed 2026-10-27,
  D-BOOTKEYS). On the CF-3300 it turns the logical drive B: off: `DSKF(2)` and
  `FILES"B:"` are `Bad drive name`, and the drive count at `&HF347` reads 1
  ([`bootctrl_run.out`](../../evidence/bootctrl_run.out), from
  [`bootctrl_probe.py`](../../evidence/bootctrl_probe.py)). zerobas now does
  the same.
- **CTRL held at power-on left the RAM as it was** (fixed 2026-10-27,
  D-BOOTKEYS; Joost: *"Ctrl boot should behave same as ref"*). On the CF-3300
  a CTRL boot puts `HIMEM` at `&HE48D` instead of `&HDE77`: 1558 bytes more
  for programs, and the same after `MAXFILES` and `CLEAR`
  ([`ctrlram_run.out`](../../evidence/ctrlram_run.out), from
  [`ctrlram_probe.py`](../../evidence/ctrlram_probe.py)). zerobas kept its
  disk buffers in that RAM; they now sit above it, and a CTRL boot gives the
  same numbers.
- **Drive B: was missing** (fixed 2026-10-27, D-DSKIB). The CF-3300 has one
  drive and two logical ones on it: naming the other one prints, from a fresh
  line, `Insert diskette for drive B:` / `and strike a key when ready`, waits
  for one key and carries on with the same disk; naming the same drive again
  is silent, and no drive (or drive 0 or 1) means `A:`
  ([`dskib_run.out`](../../evidence/dskib_run.out),
  [`dskib_run2.out`](../../evidence/dskib_run2.out),
  [`dskib_run3.out`](../../evidence/dskib_run3.out), from
  [`dskib_probe.py`](../../evidence/dskib_probe.py)). zerobas now does the
  same for `DSKF`, `DSKI$`, `DSKO$`, `FILES` and every `"B:"` file name.
- **A program that restarted BASIC booted the disk round and round** (fixed
  2026-10-22, D-MASTERS and D-BASENTRUN). The three MemMan disks call the disk
  ROM's "start BASIC" entry when the machine has no memory mapper. Logging the
  published slot calls on both machines showed the call going to the slot
  held at `&HF348`: the CF-3300's disk ROM there, the unset `&HC9` here
  ([`slotcalls_nowaste.out`](../../evidence/slotcalls_nowaste.out)). With
  that cell filled, zerobas's restart then ran `AUTOEXEC.BAS` again each time.
  A test disk of our own counts its runs: 1 on the CF-3300, 4 here
  ([`basent_autoexec.out`](../../evidence/basent_autoexec.out)). The
  restart also cleared every hook; the CF-3300 keeps them
  ([`basent_hooks.out`](../../evidence/basent_hooks.out)). The loop is gone.
  The CF-3300 then prints `No free segment for MemMan` from a hook BASIC
  calls whenever it resets its stack (`H.STKE`, `&HFEDA`), which zerobas
  never called; it does since the same day (D-HSTKE, see
  [the memory map](memory-map.md)), and the message appears
  ([`stke_when_zb.out`](../../evidence/stke_when_zb.out)).
- **A single-sided disk was read wrongly past its first 9 KB** (fixed
  2026-10-21, D-SIDES). The drive code placed every sector as on a two-sided
  disk; on a single-sided one the two agree only for the first 18 sectors. A
  test disk with its program at sector 18 ran on both references and not here
  ([`bpbrule_p8f.out`](../../evidence/bpbrule_p8f.out)). Found while chasing a
  game whose loader gave up at once — which turned out to be a different cause.
- **The RAM-slot cells and the extended-BIOS flag were left unset** (fixed
  2026-10-21, D-RAMAD). Three disks of the collection install the MemMan
  memory manager; the references stop at `No free segment for MemMan`, zerobas
  went on. Reading documented cells on both machines found zerobas holding the
  start-up fill (`&HC9`) in `RAMAD0`–`RAMAD3` and 0 in `HOKVLD`
  ([`memman_cells.out`](../../evidence/memman_cells.out),
  [`memman_hokvld.out`](../../evidence/memman_hokvld.out)); its disk ROM
  filled `RAMAD` only on a host that left it at `&HFF`, which C-BIOS does not.
  (The three disks still parted ways; the cells were one cause, not the last
  -- see the restart above.)
- **A disk with a damaged boot sector could not be read** (fixed 2026-10-21,
  D-MEDIAID). One disk of the collection (a demo) has text over its BPB's
  sector size; the CF-3300 ran its `AUTOEXEC.BAS`, zerobas listed no file.
  Disks built for the test — the BPB damaged, zeroed, or contradicting the
  FAT — showed both references going by the FAT's media ID alone
  ([`bpbrule_run.out`](../../evidence/bpbrule_run.out)). The table's sectors
  a FAT were measured for all eight IDs (each root directory was found); the
  data start for `&HF8`, `&HF9`, `&HFD` and `&HFE` — the emulator could not
  seat the other four formats' tracks
  ([`bpbrule_media.out`](../../evidence/bpbrule_media.out)).
- **A boot disk without MSX-DOS skipped the date question** (fixed 2026-10-21,
  D-BOOTDATE). Found by booting a disk collection on both machines (D-DISKRUN):
  18 of 143 disks reached a date question on the CF-3300 and BASIC on zerobas. A
  second reference, the VG-8020 with an NMS 1200, asks too — so it is how a disk
  ROM behaves, not one machine's habit — and the answers were measured there
  ([`bootdate_run.out`](../../evidence/bootdate_run.out)). The first fix asked
  on every such disk; one of the collection (UR-1) then got a question the
  references never ask, because it carries an `AUTOEXEC.BAS`. Saving one onto
  a disk that asked, and booting it again, removed the question on both
  references, and an empty one did too
  ([`bootpath_autoexec00.out`](../../evidence/bootpath_autoexec00.out)).
- **A data disk in the drive at power-on skipped the date question** (fixed
  2026-10-23, D-STEP7DATE). A disk made for the test with a boot sector whose
  code only returns, and no system files, got `Enter date` on the CF-3300 and
  on the VG-8020 + NMS 1200, and BASIC at once on zerobas
  ([`stepret_plain_cf.out`](../../evidence/stepret_plain_cf.out),
  [`stepret_plain_nms.out`](../../evidence/stepret_plain_nms.out)); the
  CF-3300 asked for an all-zero image as well. On the way, the question turned
  out to ignore keys for its first two seconds or so: the keyboard was not
  scanned until a countdown left over from power-on ran out, which BASIC resets
  only after the question. The question now resets it first
  ([`step7b_scncnt.out`](../../evidence/step7b_scncnt.out)).
- **A disk taken out during file work** (2026-10-11, D-GETEJECT, D-LINEJECT):
  `GET`, `PUT`, `LINE INPUT #`, `LOAD`, `BLOAD`, `FILES` and `OPEN` all raise
  `Disk offline` (70) in their own line on both machines, so `ON ERROR` sees
  it. Before, a `GET` answered a blank record and `LINE INPUT #` said
  `Input past end`. Two reference faces are not copied. The CF-3300 waits,
  with no message, on a `PRINT #` whose disk has gone, where zerobas raises 70.
  And when a handler ends with `END` after a failed `PUT`, the CF-3300's `END`
  tries to close the file, fails again inside the handler and loops; zerobas's
  `END` closes it ([readings](../../evidence/ejectsweep_run.out),
  [gate](../../probes/disk/disk_probe_geteject.py)).

- **The clock stood still while disk commands worked** (fixed 2026-10-10,
  D-LOADDI, D-HOOKDI and D-BLDI): `LOAD`, `SAVE`, `KILL`, `COPY`, `NAME`,
  `DSKF`, `FILES`, `BLOAD` and `BSAVE` ran with interrupts off from start to
  end, so `TIME` did not advance and keys typed meanwhile were lost. The CF-3300
  switches them off only while it moves each sector. Each disk-ROM entry arrived
  with interrupts off, every call back into the BASIC ROM switched them off
  again, and so did every sector `BLOAD` / `BSAVE` moved
  ([readings](../../evidence/verbclock_after.out),
  [`BLOAD`/`BSAVE`](../../evidence/verbclock_bldi.out)).
  Text programs followed on 2026-11-06 (D-ASAVEDI): `SAVE "F",A` turned each line
  back into text with interrupts off, and `RUN "F"` / `MERGE "F"` of a text
  program opened and read the file with them off, so the clock lost up to 450 ms
  at a time where the CF-3300 loses at most 223. Now under 180 ms in every
  disk test program ([readings](../../evidence/asavedi_gate2.out)).
- **`SAVE` rewrote the FAT for every cluster it wrote** (fixed 2026-11-06,
  D-SAVEFAT). Both copies of the FAT sector went to the disk again after each
  cluster, and a sector written just after it was read waits a whole turn of
  the disk. Now a tokenised `SAVE` keeps the FAT sector in memory for the whole
  file and writes it once, before the directory entry is finished, as the
  CF-3300 commits its FAT at the end. A `SAVE` that fails part-way (disk full)
  leaves no half-linked clusters behind
  ([before / after](../../evidence/fdccmd_after.out)).
- **SHIFT at power-on did nothing here** (fixed 2026-10-10, D-BOOTKEYS, raised by
  Joost). Measured first on the CF-3300 — SHIFT: no Disk BASIC, `HIMEM`
  `&HF380`; CTRL: one drive. zerobas's disk ROM now reads the key before
  anything else and stays out, and BASIC treats the machine as diskless.
- **Every write error was swallowed** (fixed 2026-09-28, D-WPROTECT): one
  instruction in our driver cleared the carry on every failed write, so a
  protected disk "saved" silently — found with a read-only test disk.
- **Raw sectors and open files shared one buffer** (fixed 2026-09-23,
  D-ALIASWCELL): `DSKF`, `KILL`, `NAME`, `COPY`, `DSKI$`, `DSKO$` or `SAVE`
  damaged a file being written. The CF-3300 keeps a separate raw buffer, and
  so does zerobas now.
- **A FAT entry straddling a sector edge was written wrongly** (fixed
  2026-07-04): clusters 170, 341 and 682, which no small-disk test reaches. A
  host unit test found it; the fix was checked against the FATs of 101 real
  disks.
- **Over-long names are truncated, not refused** (D-FSPEC, 2026-09-04) —
  only a statement that writes shows it; `FILES` says `File not found` anyway.

## How zerobas does it

The disk ROM ([disk/disk.asm](../../disk/disk.asm)) is 16 KB in slot 3-1,
with the standard entries at `&H4010` (`DSKIO`, `DSKCHG`, `GETDPB`, `CHOICE`,
`DSKFMT`, `MTOFF`); routines MSX-DOS calls sit at fixed addresses, so its free
space lies in pads between them ([disk-rom-layout.md](../disk-rom-layout.md)).
Its `INIT` ([disk/init.asm](../../disk/init.asm)) installs `H.PHYD`, publishes
the BDOS entry at `&HF37D`, reserves the channel table under `HIMEM` and boots
MSX-DOS from a system disk ([MSX-DOS](msx-dos.md));
[disk/driver.asm](../../disk/driver.asm) drives the controller.

The statements are parsed in the main ROM
([basic/filestmt.asm](../../basic/filestmt.asm) and [basic/files.asm](../../basic/files.asm); names in
[basic/filename.asm](../../basic/filename.asm)). The FAT12 engine
([basic/fat-prim-body.inc](../../basic/fat-prim-body.inc)) runs over `DSKIO`. `FILES`, `KILL`, `NAME`, `COPY` and `DSKF` cross to the
disk ROM through hooks (`H_FILE` … `H_DSKF`) answered by `hk_files` …
`hk_dskf` in [disk/kernel.asm](../../disk/kernel.asm); raw sectors move in
`sub/dirverb.asm` (deleted by 347452e0; now [`hk_dski` / `hk_dsko`](../../disk/kernel.asm)). Of the error texts,
[basic/errtext.asm](../../basic/errtext.asm) has 50–59; 60–71 are in the disk
ROM's `hk_errp`, reached through `H.ERRP`.

## Related pages

The keyword pages in the table above; [MSX-DOS](msx-dos.md),
[files and devices](files-and-devices.md), [errors](errors.md),
[memory map](memory-map.md), [ROM layout](rom-layout.md),
[cassette](cassette.md); for writing a disk ROM, the measured hook contract
[disk-basic-hooks.md](../archive/disk/disk-basic-hooks.md); design notes
[spec-basic-diskerr.md](../spec-basic-diskerr.md) and
[spec-basic-dskio.md](../spec-basic-dskio.md).
- More keywords: [`DSKI$`](../keywords/DSKI$.md), [`DSKO$`](../keywords/DSKO$.md), [`KILL`](../keywords/KILL.md), [`NAME`](../keywords/NAME.md), [`LFILES`](../keywords/LFILES.md).

## Tests that cover it

- `make boot5e10-acceptance` — our own disk, whose boot code calls `&H5E10`
  and whose `AUTOEXEC.BAS` prints a line, against the VG-8020 with an
  NMS 1200.
- `make dskib-acceptance` — the drive-B: prompt for `DSKF`, `DSKI$`,
  `DSKO$`, `FILES`, `SAVE` and `LOAD`, from a fresh line, against the CF-3300.
- `make bootkeys-acceptance` — a plain boot, SHIFT held and CTRL held from
  power-on: whether Disk BASIC is there, and that CTRL leaves one drive
  (row `ctrlb`) and the CF-3300's free RAM (row `ctrlram`), against the CF-3300.
- `make diskbasic-acceptance` — the statements against the CF-3300, by screen
  and by the disk image they leave; `make kwsweep` — every disk keyword's rows.
- `make copy-acceptance`, `dskio-acceptance`, `savedate-acceptance`,
  `namspc-acceptance` — `COPY`, raw sectors, date stamps, file names.
- `make wprotect-acceptance`, `diskfull-acceptance`, `nodiskerr-acceptance`
  — errors 68, 66 and 70; `make nodisk-acceptance` — error 5 without a disk.
- `make chancost-characterize` — channel cost; `make unit-test` — FAT12 on
  the host, and (`tests/test_bootdate.py`, `tests/test_ramad.py`) the date
  question, the restart from a program and the work-area cells.
