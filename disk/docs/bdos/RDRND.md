<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# RDRND ($21) — read a record by number

Reads the record the FCB's random record names into the DTA.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $21.

## In / Out

| | In | Out |
|---|---|---|
| C | $21 | — |
| DE | an open [FCB](../overview/fcb.md); the record number at +33..+35 | kept |
| A | — | 0 read · 1 past the end |
| the [DTA](../overview/fcb.md#the-dta) | — | the record's 128 bytes |

## Behaviour

RDRND reads record +33 and sets the current record (+32) and the extent (+12 the low byte, +14 the high byte) to it, so a [RDSEQ](RDSEQ.md) after it continues
from there. The record number has three bytes, +33 to +35; +36 is not looked at. The random record itself is not advanced. A record inside the file that was never written reads
back whatever the disk held.

## Errors

| Condition | A | DTA | Current record |
|---|---|---|---|
| the record lies past the end of the file | 1 | left | set to the record anyway, and the extent (record 65537: +32 = 1, +12 = 0, +14 = 2; [measured on six machines](https://github.com/andete/zerobas/blob/f69a29d79de6/evidence/fcbcall_probe.out)) |

## Our implementation

`rdrnd_body`, reached through `bdos_tab` in [disk/kernel-console.asm](../../kernel-console.asm).

**Kernel entry:** $4788, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the NMS 1200 and the CF-3300; holds on both, and on ours. Gated under MSX-DOS by DOSL-D6 and
DOSL-D7 (`make bdos-acceptance`).

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, HL, the FCB, the DTA bytes the call touched), the reference's line first; the record layout is in the probe's header comment.
- Records 0, 5 and a never-written 3: [NMS 1200](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbrec1.asm)
- Past the end: records 6 and 20: [NMS 1200](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbrec2.asm)

Records past 255 (32 KB) are their own records, read and written back as such:
[NMS 1200](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XRRND1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/02edbcd072ee/scratchpad/XRRND1_run2.out) ·
[probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xrrnd1.asm).

**See also:** [The FCB, the DTA and the extent](../overview/fcb.md) · [RDRND](RDRND.md) · [WRRND](WRRND.md) · [SETRND](SETRND.md) · [FSIZE](FSIZE.md)
