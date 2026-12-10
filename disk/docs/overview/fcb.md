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
| +0 | 1 | drive: 0 = the current drive, 1 = A:, 2 = B: | the program |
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
| +28 | 2 | current cluster | the disk ROM |
| +30 | 2 | position in the current cluster (0 after FOPEN) | the disk ROM |
| +32 | 1 | current record within the extent | the sequential functions |
| +33 | 4 | random record number | the program, FSIZE, the random functions |

The fields from +12 on are the disk ROM's working state. A program fills in +0..+11 (and +12 and +32,
usually 0), and then leaves the rest alone.

## The extent

CP/M read a file in **extents** of 16384 bytes: 128 records of 128 bytes. +12 says which extent the FCB is
looking at and +32 the record inside it; the sequential calls step +32 and roll over into +12. The random
record number at +33 counts across the whole file instead, so most programs leave +12 at 0 and use that.

## The DTA

The **Disk Transfer Address** is the memory a call reads from or writes into: a record for the record
functions, a directory entry for [SFIRST](../bdos/SFIRST.md) / [SNEXT](../bdos/SNEXT.md). A program sets
it with SETDTA ($1A); as in CP/M, a program under MSX-DOS starts with it at $0080.

## Answers

Most file calls answer in A: 0 for done, $FF for not found or refused. The carry tells two kinds of $FF
apart: it is **set** when the name was not found, and **clear** when the file was found but the call
refused it (FREN onto a name that exists, FOPEN of an extent the file does not reach).
