<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# SETRND ($24) — set the random record

In CP/M, SETRND turns the sequential position into a random record number. MSX-DOS 1's does not.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $24.

## In / Out

| | In | Out |
|---|---|---|
| C | $24 | — |
| DE | an open [FCB](../overview/fcb.md) | 0 |
| FCB +33..+35 | — | 1 + (record size ÷ 2) × 65536 |
| FCB +36 | — | left |
| A | — | $12 (from $F37D); at the kernel entry, as it came in |
| BC, HL, F | — | at the kernel entry: 2, 1, 0 |
| $F306 | — | left as it is |

## Behaviour

With the record size at +14 left 0, as FOPEN leaves it, SETRND sets the random record to **1**, whatever the
current record and whatever the size of the file: after FOPEN, after two writes, after a read to the end, on
an empty file, on a 6-record one and past the first extent ([measured on six machines](https://github.com/andete/zerobas/blob/f69a29d79de6/evidence/fcbcall_probe.out)). A program that uses SETRND the CP/M way, to continue randomly where it
was reading sequentially, gets record 1.

The DTA is left alone.

At the kernel entry ($50C8) SETRND keeps A as the DOS passed it in, and it leaves $F306 (the DOS's
"function still running" flag) set. A DOS that finds the flag still set hands the program HL = B, A, so a
program sees L = A: $25 under Microsoft's MSXDOS.SYS, whose dispatcher enters with A = $25, and 0 under
zerobas-dos's (evidence/SETRND_exit.out, measured on the CF-3300 under both).

## Errors

None measured.

## Our implementation

`bb_setrnd`, reached through `bdos_tab` in [disk/kernel-console.asm](../../kernel-console.asm). It gives the
same answer as the references, not CP/M's.

**Kernel entry:** $50C8, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the NMS 1200 and the CF-3300; holds on both, and on ours. Gated under MSX-DOS by DOSL-D6
(`make bdos-acceptance`), where the record size is 64.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, HL, the FCB, the DTA bytes the call touched), the reference's line first; the record layout is in the probe's header comment.
- After a read to the end: [NMS 1200](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbrec1.asm)
- After writes, after FOPEN, after a read: [NMS 1200](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbrec2.asm)
- Empty and 6-record files; +36: [NMS 1200](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/ec466d25aa07/scratchpad/XBREC3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbrec3.asm)

**See also:** [The FCB, the DTA and the extent](../overview/fcb.md) · [RDRND](RDRND.md) · [WRRND](WRRND.md) · [SETRND](SETRND.md) · [FSIZE](FSIZE.md)
