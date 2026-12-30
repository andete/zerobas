<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# WRSEQ ($15) — write the next record

Writes the DTA's 128 bytes at the FCB's current record, and moves on to the next.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $15.

## In / Out

| | In | Out |
|---|---|---|
| C | $15 | — |
| DE | an open [FCB](../overview/fcb.md) | kept |
| the [DTA](../overview/fcb.md#the-dta) | 128 bytes to write | left |
| A | — | 0 written · 1 not written |

## Behaviour

The record goes to position +32 (the current record, modulo 128) of the extent; +32 then counts up. The file grows
when the record lies past its end, also when it lies far past it: the records in between are not written and hold
whatever the disk held, as after [WRRND](WRRND.md). The extent has 16 bits, +12 the low and +14 the high byte, so a
block function's record size left at +14 makes the position one that no disk has. The first write after FOPEN or FMAKE clears bit 6 of +24 and sets the cluster
words (+26, +28). The random record (+33) is left alone. A record written inside
the file leaves its size as it was ([measured on six machines](https://github.com/andete/zerobas/blob/7b7b9cd1badd/evidence/fcbcall_probe.out)).

**The write is held.** The 128 bytes go into the disk ROM's one data buffer. The sector reaches the disk
only when a later WRSEQ moves on to another sector (of any file), or at [FCLOSE](FCLOSE.md), DSKRST, or a
block write of that sector. Reads, FOPEN and SFIRST leave it held. A program that never closes its file
loses the last sector.

```mermaid
sequenceDiagram
    participant P as program
    participant B as data buffer
    participant D as disk
    P->>B: WRSEQ record 0
    P->>B: WRSEQ record 1 (same sector)
    P->>B: WRSEQ record 4 (next sector)
    B->>D: the first sector, records 0..3
    P->>B: FCLOSE
    B->>D: the last sector, then the directory entry
```

## Errors

| Condition | What happens |
|---|---|
| the high byte of the extent, +14, is not 0 | A = 1, nothing written |
| the disk has no room up to the record (for instance +12 = $FF: 4 MB) | A = 1, nothing written |
| the disk is write-protected | nothing while the records stay in one sector; the error comes when the held sector is written: at the first WRSEQ in another sector, or at FCLOSE. [When the disk fails](../overview/fcb.md#when-the-disk-fails) |
| no such drive (the drive byte) | A = 1 |

## Our implementation

**Device names** (CON, AUX, NUL, LST, PRN) are answered without the disk: see [Device names in FCB calls](../overview/devices.md).

`wrseq_body`, reached through `bdos_tab` in [disk/kernel-console.asm](../../kernel-console.asm).

**Kernel entry:** $477D, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Differences from the reference

None known.

## Evidence

Measured on the NMS 1200 and the CF-3300; every rule above holds on both. Gated rows of `make bdos-acceptance`,
against the CF-3300: BDOSX8 (twelve writes across a cluster boundary), BDOSX4 (a full disk), BDOSXW (write
protect: [which call makes which write](https://github.com/andete/zerobas/blob/90858b699f51/scratchpad/AE_wps4v_steps.out)), DOSL-D3 (a COPY).

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, HL, the FCB, the DTA bytes the call touched), the reference's line first; the record layout is in the probe's header comment.
- Write, read back: [NMS 1200](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbrec1.asm)
- Bytes in order: [NMS 1200](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbrec2.asm)

**See also:** [The FCB, the DTA and the extent](../overview/fcb.md) · [RDSEQ](RDSEQ.md) · [WRSEQ](WRSEQ.md) · [FCLOSE](FCLOSE.md)
