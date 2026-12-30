<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# WRRND ($22) — write a record by number

Writes the DTA's 128 bytes at the record the FCB's random record names.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $22.

## In / Out

| | In | Out |
|---|---|---|
| C | $22 | — |
| DE | an open [FCB](../overview/fcb.md); the record number at +33..+35 | kept |
| the [DTA](../overview/fcb.md#the-dta) | 128 bytes to write | left |
| A | — | 0 written · 1 not written |

## Behaviour

Inside the file, WRRND overwrites the record and the size stays. In a last record that is only partly filled, the size grows to that record's end ([measured on six machines](https://github.com/andete/zerobas/blob/f60b1db3395a/probes/basic/answers/fcbrandom.out)). Past the end, the file grows to end with
that record; the records in between are not written and hold whatever the disk held (use [WRZER](WRZER.md)
to get zeros). The current record (+32) and the extent (+12, and 0 at +14)
are set to the record written, also when the write is refused; the random record is not advanced.
Like WRSEQ, the write clears bit 6 of +24. The cluster words +28 and +30 name the record's cluster, as after
every record call ([fcbcall_probe.out](https://github.com/andete/zerobas/blob/f69a29d79de6/evidence/fcbcall_probe.out)).

### When the record reaches the disk

WRRND does not write the disk itself. The record goes into the sector in the data buffer, and that sector is
written when another one is needed: the next WRRND, RDRND, WRSEQ or SEQREAD of another sector, or FCLOSE.
WRSEQ and WRBLK hold their sectors the same way. A program that ends without FCLOSE can leave the last
record unwritten, on the CF-3300 as on ours.

```mermaid
sequenceDiagram
    participant P as program
    participant B as data buffer
    participant D as disk
    P->>B: WRRND record 1 (its sector read in, the record put in)
    Note over D: nothing written
    P->>B: WRRND record 5 (another sector)
    B->>D: record 1's sector written
    P->>B: FCLOSE
    B->>D: record 5's sector written, then the directory
```

## Errors

| Condition | What happens |
|---|---|
| no such drive (the drive byte) | A = 1 |
| the disk is write-protected | nothing at the call itself; the error comes when the held sector is written (at FCLOSE): [When the disk fails](../overview/fcb.md#when-the-disk-fails) |
| the disk is full | the write is refused and no cluster is claimed: the disk image is the CF-3300's, byte for byte |

## Our implementation

**Device names** (CON, AUX, NUL, LST, PRN) are answered without the disk: see [Device names in FCB calls](../overview/devices.md).

`wrrnd_body`, reached through `bdos_tab` in [disk/kernel-console.asm](../../kernel-console.asm).

**Kernel entry:** $4793, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the NMS 1200 and the CF-3300; holds on both, and on ours. Gated rows of `make bdos-acceptance`,
against the CF-3300: BDOSX6 (past the end: the size in the FCB and on the disk), BDOSXG-WRRND (a full disk,
compared on the disk image too), DOSL-D6 and DOSL-D7.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, HL, the FCB, the DTA bytes the call touched), the reference's line first; the record layout is in the probe's header comment.
- Record 5 of a 2-record file: [NMS 1200](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbrec1.asm)
- Inside the file, and growing: [NMS 1200](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbrec2.asm)

When the record reaches the disk, every FDC command by the call that issued it:
[CF-3300 and ours](https://github.com/andete/zerobas/blob/40ad94a9ffc7/evidence/WRRND_fdc.out) · [probe](https://github.com/andete/zerobas/blob/d92ead8f1781/probes/disk/wrrndx.asm) ·
[tracer](https://github.com/andete/zerobas/blob/dcc8889702c2/evidence/wrrnd_fdc_trace.py).

Records past 255 (32 KB) are their own records, read and written back as such:
[NMS 1200](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XRRND1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XRRND1_run2.out) ·
[probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xrrnd1.asm).

## Not yet measured

Nothing.

**See also:** [The FCB, the DTA and the extent](../overview/fcb.md) · [RDRND](RDRND.md) · [WRRND](WRRND.md) · [SETRND](SETRND.md) · [FSIZE](FSIZE.md)
