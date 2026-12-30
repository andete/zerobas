<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# RDSEQ ($14) — read the next record

Reads the record at the FCB's current record into the DTA, and moves on to the next.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $14.

## In / Out

| | In | Out |
|---|---|---|
| C | $14 | — |
| DE | an open [FCB](../overview/fcb.md) | kept |
| A | — | 0 read · 1 end of file |
| the [DTA](../overview/fcb.md#the-dta) | — | the record's 128 bytes |

## Behaviour

RDSEQ reads record +32 (modulo 128) of the extent, then +32 counts up. The extent has 16 bits, +12 the low and +14 the
high byte. The end of the file is the size in the FCB
(+16), not the record count at +15: a file grown by a random write reads to its new end. A record inside the
file that was never written reads back whatever the disk held.

When the file ends inside a record, the rest of the DTA is zero. After record 127 comes record 0 of the next extent: +12
counts up and +32 is 0 ([measured on six machines](https://github.com/andete/zerobas/blob/f69a29d79de6/evidence/fcbcall_probe.out)).

## Errors

| Condition | A | DTA, current record |
|---|---|---|
| the record lies past the end of the file, or +14 is not 0 | 1 | both left (+32 modulo 128) |

## Our implementation

`wrseq_rd`, reached through `bdos_tab` in [disk/kernel-console.asm](../../kernel-console.asm).

**Kernel entry:** $4775, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the NMS 1200 and the CF-3300; every rule above holds on both, and on ours. Gated rows of
`make bdos-acceptance`, against the CF-3300: DOSL-D2 (a TYPE of COMMAND.COM to its end), DOSL-D3 (a COPY).

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, HL, the FCB, the DTA bytes the call touched), the reference's line first; the record layout is in the probe's header comment.
- Read to the end: [NMS 1200](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbrec1.asm)
- The end is the size, not +15: [NMS 1200](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbrec2.asm)
- Past the end at record 10: [NMS 1200](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbrec3.asm)

**See also:** [The FCB, the DTA and the extent](../overview/fcb.md) · [RDSEQ](RDSEQ.md) · [WRSEQ](WRSEQ.md) · [FCLOSE](FCLOSE.md)
