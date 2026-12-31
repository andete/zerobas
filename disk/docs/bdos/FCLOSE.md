<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# FCLOSE ($10) — close a file

Writes a file's directory entry back after it was written: its size, first cluster, date and time.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $10.

## In / Out

| | In | Out |
|---|---|---|
| C | $10 | — |
| DE | the [FCB](../overview/fcb.md) the file was opened or made with | kept |
| A | — | 0 |

The FCB itself is left as it was.

## Behaviour

If the file was **written** since FOPEN or FMAKE, FCLOSE writes the FCB's date (+20) and time (+22) into
the directory entry, whatever they hold. A write puts the current date there first, so normally that is
the date of the write; but a program may change them after its last write, and that date is the one kept.
COMMAND.COM's COPY does that, to give the copy the source's date.

If nothing was written, FCLOSE does not touch the drive. On a machine with one drive for A: and B: it does not
ask for the file's disk then.

It writes no date either: the directory entry keeps its own, whatever the FCB says.

```mermaid
flowchart LR
    A[FCLOSE] --> W{"written since opened?"}
    W -- yes --> D["entry := size, cluster, the FCB's date and time"]
    W -- no --> N[entry unchanged]
    D --> Z["A = 0"]
    N --> Z
```

## Errors

FCLOSE answers 0 in every case measured but a wrong drive and a file that is not open. After a write that failed, it answers 0 with the carry **set**.

| Condition | What happens |
|---|---|
| the disk is write-protected, nothing written | nothing: no write, no handler call |
| the disk is write-protected, the file written | the disk-error handler is called for each write FCLOSE makes: the data still held from the last sequential write, then the directory entry. After Ignore, A = 0 |
| the same from BASIC, without a handler | BASIC's error 68: [When the disk fails](../overview/fcb.md#when-the-disk-fails) |
| no such drive (the drive byte) | A = $FF |
| a file that was never opened, whether it exists or not | A = $FF, the FCB left ([measured on six machines](https://github.com/andete/zerobas/blob/f69a29d79de6/evidence/fcbcall_probe.out)) |
| the disk filled up during the writes | A = 0 |

## Our implementation

**Device names** (CON, AUX, NUL, LST, PRN) are answered without the disk: see [Device names in FCB calls](../overview/devices.md).

`bdos_close` in [disk/driver.asm](../../driver.asm), pinned at the CF-3300's $456F.

**Kernel entry:** $456F, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

A name with a `?` in it closes no written file: the answer is $FF and the entry stays as it was, also after an FOPEN that found a
file with that name ([measured on six machines](https://github.com/andete/zerobas/blob/ce98ca960bb0/probes/basic/answers/closewild.out)).

## Differences from the reference

The flags other than the carry (zero, sign, parity) differ after FCLOSE. Nothing known reads them.

## Evidence

Measured on the NMS 1200 and the CF-3300; the date rule holds on both, and on ours.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, the FCB, the DTA's first
13 bytes), the reference's line first; the record layout is in the probe's header comment.
- Close after make: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbfile1.asm)
- Close with and without a write: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE4_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE4_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbfile4.asm)
- Which date FCLOSE writes: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE5_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE5_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbfile5.asm)

Gated rows of `make bdos-acceptance`, each comparing ours with the CF-3300 byte for byte: BDOSXW (a
write-protected disk; [which call makes which write](https://github.com/andete/zerobas/blob/90858b699f51/scratchpad/AE_wps4v_steps.out)) and BDOSX4 (a full disk).

**See also:** [FOPEN](FOPEN.md) · [FMAKE](FMAKE.md) · [The FCB](../overview/fcb.md)
