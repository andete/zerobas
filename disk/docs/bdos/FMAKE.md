<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# FMAKE ($16) — create a file

Creates the file named in the FCB, empty, and fills the FCB as [FOPEN](FOPEN.md) would, ready to write.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $16.

## In / Out

| | In | Out |
|---|---|---|
| C | $16 | — |
| DE | the [FCB](../overview/fcb.md): drive and name | kept |
| A | — | 0 created · $FF not created |

**The FCB after FMAKE:**

| Offset | Value |
|---|---|
| +12, +13 | as entered |
| +14..+19 | 0 (record size, file size) |
| +20 | today's date (the date after start-up, 1984-01-01, is $0821) |
| +22 | time 0 |
| +24 | $40 |
| +25 | the new entry's index in the directory |
| +26..+31 | 0 |
| +32..+36 | as entered |

## Behaviour

A name with a `?` in it makes no file: FMAKE answers $FF and the disk stays as it was ([measured on six machines](https://github.com/andete/zerobas/blob/f60b1db3395a/probes/basic/answers/fcbnames.out)).

The new file takes the **first free** directory entry: after the file in entry 0 is deleted, the next new
name gets index 0. A name that already exists is made again in its own entry: FMAKE answers 0, with today's
date, and the old file's clusters are freed (the free space is the same as before). The freed FAT is written
first, before the directory: on a write-protected disk that FAT write is the one refused, and after Abort
nothing is left to write ([$50A9](../fixed/50A9.md) asks nothing more). No data cluster is taken
until the first write, so an empty file uses none. The directory entry's attribute byte is 0, a read-only file's
too ([measured](https://github.com/andete/zerobas/blob/c8fef5d8f938/evidence/AE_rowrite.out)).

With drive byte 0..2 an existing hidden, system or directory entry of the name is not seen: FMAKE makes a second entry beside it ([the rule](../overview/fcb.md#hidden-system-and-directory-entries)).

## Errors

| Condition | What happens |
|---|---|
| no such drive (the drive byte) | A = $FF |
| the directory is full | A = $FF; no sector of the disk changes |
| the disk is write-protected | the disk-error handler is called (A = 0 the drive, C = $01 write / write-protect, B = 1), twice, for the directory write; after Ignore, FMAKE answers A = 0 |

On a write-protected disk the program's handler decides: see [When the disk fails](../overview/fcb.md#when-the-disk-fails).
Measured on the CF-3300; ours matches both rows byte for byte.

## Our implementation

**Device names** (CON, AUX, NUL, LST, PRN) are answered without the disk: see [Device names in FCB calls](../overview/devices.md).

`bdos_create_body` in [disk/driver.asm](../../driver.asm), pinned at the CF-3300's $461D. One walk of the root finds
an old file of the name and notes the first free slot on the way; the entry is written there, or in the old file's
own slot, without a second walk, as both references ([the reads and writes, three machines](https://github.com/andete/zerobas/blob/f85ea3b6d9a6/evidence/AE_doswalks.out)).

**Kernel entry:** $461D, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

- A Retry answer to the disk-error handler repeats the directory write, so it can succeed; on the
  references it never does ([WRABS, Retry](WRABS.md#retry)). A deliberate difference.

## Evidence

Measured on the NMS 1200 and the CF-3300; every rule above holds on both, and on ours.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, the FCB, the DTA's first
13 bytes), the reference's line first; the record layout is in the probe's header comment.
- Make, close, open: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbfile1.asm)
- Make over a pre-filled FCB, make again: [NMS 1200](https://github.com/andete/zerobas/blob/c8a043d86983/scratchpad/XBFILE2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/c8a043d86983/scratchpad/XBFILE2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbfile2.asm)
- The first free entry: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE4_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE4_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbfile4.asm)

Gated rows of `make bdos-acceptance`, each comparing ours with the CF-3300 byte for byte:
- BDOSX5, a full directory ([the disk images after it](https://github.com/andete/zerobas/blob/be1e2b6cf785/scratchpad/AE_g8_x5_img.out): no sector changed on either).
- BDOSXE and BDOSXE-R, a write-protected disk with the handler answering Ignore, or Retry first.

COPY over an existing 3000-byte file on a write-protected disk, answered Abort: the FAT write first, one question
on both: [both machines](https://github.com/andete/zerobas/blob/a6fc3feb2006/evidence/AE_wpover.out) · [probe](https://github.com/andete/zerobas/blob/a6fc3feb2006/evidence/wpabort_probe.py) (`--over`)

## Not yet measured

Nothing.

**See also:** [FOPEN](FOPEN.md) · [FCLOSE](FCLOSE.md) · [FDEL](FDEL.md) · [The FCB](../overview/fcb.md)
