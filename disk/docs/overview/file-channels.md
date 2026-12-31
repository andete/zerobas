<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# File channels: how BASIC's file statements reach the disk

The file numbers, PRINT # formatting, INPUT # parsing and CLOSE are BASIC's, the same for the disk, the cassette
and the screen. The disk ROM supplies the disk device's operations through the channel hooks.

## The file block

BASIC keeps one **file block** per open file, and PTRFIL ($F864) holds the address of the block in use, or 0
for the screen. [H.NULO](../hooks/H.NULO.md) receives a free block and fills it:

| Offset | Content |
|---|---|
| +0 | mode: 1 input, 2 output, 4 random, 8 append, $80 tokenised SAVE |
| +1, +2 | the disk ROM's own buffer for this file |
| +3 | the byte read ahead (the first data byte of an input file; $1A after an append) |
| +4 | the device (0 for the default drive) |
| +5 | not used: it keeps what the memory held |
| +6 | the position in the 256-byte record, one byte |
| +7 | $80 when NULO opened a tokenised file; BASIC's LOAD then calls BINL |

## Which hooks fire, in order

Every statement that names a file starts with PARD, NODE and its own verb hook, then NULO.

| Operation | Hooks, in order |
|---|---|
| OPEN FOR INPUT | PARD, NODE, NOFO (C = 1), NULO (E = 1) |
| INPUT$, LINE INPUT #, INPUT # | GETP, SETF, INDS once per byte; BAKU when a CR is not followed by LF |
| OPEN FOR OUTPUT | PARD, NODE, NOFO (C = 2), NULO (E = 2) |
| OPEN FOR APPEND | PARD, NODE, NOFO (C = 8), NULO (E = 8) |
| OPEN … AS 1 LEN=n (random) | PARD, NODE, NOFO (C = 4), NULO (E = 4) |
| FIELD | FIEL, GETP |
| PRINT # | GETP, SETF, FILO once per byte, CR and LF included |
| PUT, GET | GETP, SETF, DGET |
| EOF(n) | SAVD, GETP, EOF |
| LOC(n), LOF(n) | SAVD, GETP, LOC (or LOF), which calls GETP again |
| CLOSE | GETP, NTFL |
| SAVE (tokenised) | PARD, NODE, SAVE, NULO (E = $80), BINS, GETP, NTFL |
| SAVE ,A | PARD, NODE, SAVE, NULO (E = 2), FILO per byte of the listing, GETP, NTFL |
| LOAD (tokenised) | PARD, NODE, MERG, NULO (E = 1), BINL, GETP, NTFL |
| LOAD (ASCII) | PARD, NODE, MERG, NULO (E = 1), GETP, SETF, INDS per byte, GETP, NTFL |
| BSAVE, BLOAD | PARD, NODE, NULO, GETP, NTFL |
| KILL, NAME | PARD, NODE |

Six machines agree on each: [drivehook_probe.py](https://github.com/andete/zerobas/blob/05fe06ab2284/evidence/drivehook_probe.py). A name with a drive (`B:X`) goes past NODE, and NULO gets the drive in A.

SETF, SAVE, MERG and SAVD are BASIC's own: no disk ROM measured claims them.

## How a channel handler returns

Most channel handlers do not return to the instruction after BASIC's call. BASIC pushed the registers it
wants back before calling the hook; the handler drops part of BASIC's stack and returns further out, past
BASIC's own code for devices it knows (which has no case for a disk file).

| Hook | Bytes of BASIC's stack dropped | Registers BASIC gets back |
|---|---|---|
| GETP | 2 | HL = the word above the return |
| NULO, NTFL | 4 | HL |
| DGET | 4 | HL moved past the record number |
| INDS | 6 | BC, DE, HL |
| FILO | 8 | BC, DE, HL |
| PARD, NODE, NOFO | 0 | a plain return |
| EOF, LOC, LOF, BINS | 0, but the return word replaced | the result in DAC |

The drop is made under the inter-slot call's own frame, so the handler still leaves through that frame.

## How a channel writes and reads

The disk ROM keeps each disk channel as an MSX-DOS FCB with a record size of 1 (a random file's is its `LEN`, from OPEN on, and its
record number is the FCB's random record), and moves its data 256 bytes at a
time, as the CF-3300 does: the block's +9 onward is a 256-byte **record**, +6 the position in it. PRINT #'s bytes
([H.FILO](../hooks/H.FILO.md)) go into the record; when it is full it is written. The file's size (LOF) therefore
moves at byte 256, 512, ..., and a disk that runs out fails at the record that does not fit.

A full record goes out the way the CF-3300's Disk BASIC writes its buffer: through the MSX-DOS kernel's random block
write, [WRBLK](../bdos/WRBLK.md), with the record as the DTA, the channel's FCB, and a count of 256 (at CLOSE, the
bytes still in the record). WRBLK writes the bytes at the random record, advances it, raises the file's size to it
and allocates clusters as it goes; CLOSE then writes the directory entry and the FAT, the CF-3300's order. Disk
BASIC and MSX-DOS programs share the one writer.

OPEN and CLOSE are the kernel's too: OPEN makes the file with [FMAKE](../bdos/FMAKE.md) (output, SAVE, a new random
file) or opens it with [FOPEN](../bdos/FOPEN.md) (input, append, an existing random file), then sets the record size to
1, or to `LEN` for a random file; CLOSE ends with [FCLOSE](../bdos/FCLOSE.md). A device name (CON, NUL, ...) therefore opens the device, as on
both references.

```mermaid
flowchart LR
    A["record full"] --> B["DTA := the record"] --> C["WRBLK: FCB, 256"]
    E["CLOSE"] --> F["WRBLK: the rest"] --> G["FCLOSE: directory entry, FAT"]
```

Evidence: [AE_basbdos.out](https://github.com/andete/zerobas/blob/cbcbd13f1025/evidence/AE_basbdos.out) (the kernel entries the CF-3300's Disk BASIC enters),
[AE_basbdos_regs.out](https://github.com/andete/zerobas/blob/867ba1198182/evidence/AE_basbdos_regs.out) (their registers and the FCB), and
[AE_printspeed.out](https://github.com/andete/zerobas/blob/785358002b3b/evidence/AE_printspeed.out) (the times, against the CF-3300).

SAVE ([H.BINS](../hooks/H.BINS.md)) and BSAVE write as the CF-3300's Disk BASIC does: the marker (and BSAVE's
header) through the record in one WRBLK, then one WRBLK of the whole program or RAM straight from its place; BSAVE ,S
copies VRAM into the free RAM first. LOAD
([H.BINL](../hooks/H.BINL.md)) and BLOAD read as the CF-3300's Disk BASIC does: one RDBLK of the whole program or
body straight to its place in memory (BLOAD's header goes by way of the stack: file 0's buffer stays as a program has it); BLOAD ,S
reads into the free RAM and copies it to VRAM ([the kernel calls](https://github.com/andete/zerobas/blob/5379f3899cd6/evidence/AE_loadregs.out)).

| Operation (first FDC command to last) | Ours | CF-3300 |
|---|---|---|
| SAVE, a 3.5 KB program | 1.80 s | 3.60 s |
| 100 PRINT # of 18 bytes, then CLOSE | 2.3 s | 4.6 s |
| BSAVE, 4 KB | 2.26 s | 4.23 s |
| BSAVE ,S, 4 KB | 1.79 s | 4.00 s |
| BLOAD, 4 KB | 0.94 s | 0.94 s |
| BLOAD ,S, 4 KB | 1.00 s | 1.21 s |
| LOAD, a 3.5 KB program | 0.97 s | 1.18 - 1.38 s |

The CF-3300 boots with VERIFY on: what it writes is read back, a write's sectors together after the last of them.

## Evidence

- [The speeds, with every FDC command's time](https://github.com/andete/zerobas/blob/a9f0e3e80b29/scratchpad/AE_chanspeed.out);
  [LOAD and BLOAD's](https://github.com/andete/zerobas/blob/5379f3899cd6/evidence/AE_loadspeed.out),
  [SAVE and BSAVE's](https://github.com/andete/zerobas/blob/59b41eec9dc1/evidence/AE_savespeed.out).

- [Every operation's hooks, on the NMS 1200](https://github.com/andete/zerobas/blob/81153c8e3088/scratchpad/AE_chanall_ref.out), [an ASCII LOAD](https://github.com/andete/zerobas/blob/bc5848571f60/scratchpad/AE_chanload1.out).
- [The returns: the stack dropped, by slot index](https://github.com/andete/zerobas/blob/eeaeb8addf9f/scratchpad/AE_chanret_ref.out), [LOAD's exits](https://github.com/andete/zerobas/blob/273ca02d092a/scratchpad/AE_chanload_exits.out).

## When it goes wrong

| Case | Error |
|---|---|
| INPUT, or MERGE and LOAD, of a file that isn't there; APPEND too | 53 File not found |
| a file number that is open already | 54 File already open |
| a file number above MAXFILES, or 0; PRINT# to a file opened for input, INPUT# from one opened for output | 52 Bad file number |
| KILL or NAME of an open file; COPY of one | 64 File still open |
| GET, LOF, EOF or FIELD without an open file | 59 File not open |
| reading past the end | 55 Input past end |
| `LEN=0`, `LEN=257` | 5 Illegal function call |

A MERGE of an ASCII file in a program ends the program at `Ok` when it is done. Measured on six original machines, ours alike:
[the errors](https://github.com/andete/zerobas/blob/4cd99c9341b0/probes/basic/answers/fileerrors.bas), [MERGE](https://github.com/andete/zerobas/blob/4cd99c9341b0/probes/basic/answers/mergeascii.bas).


**See also:** [How a hook works](basic-hooks.md) · the hook pages in [hooks/](../hooks/)
