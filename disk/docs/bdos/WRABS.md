<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# WRABS ($30) — write sectors

Writes whole sectors, by number, from the DTA.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $30.

## In / Out

| | In | Out |
|---|---|---|
| C | $30 | — |
| DE | the first logical sector | — |
| H | the number of sectors | — |
| L | the drive: 0 = A: | — |
| A | — | 0 written · $FF not |
| HL | — | 0 |

## Behaviour

WRABS writes H × 512 bytes from the DTA to logical sectors DE onward, and no other sector: the BIOS's own
PHYDIO reads them back as written, and the sectors around them keep their bytes. The DTA is left as it was.

## Errors

| Condition | What happens |
|---|---|
| the disk is write-protected | the disk-error handler is called (A = 0 the drive, C = $01 write / write-protect); after Ignore, WRABS answers A = $FF |

## Our implementation

`wrabs_body` in [disk/fat.asm](../../fat.asm).

**Kernel entry:** $4720, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- Write, read back with RDABS: [NMS 1200](https://github.com/andete/zerobas/blob/0bdee5525aa9/scratchpad/XBABS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/0bdee5525aa9/scratchpad/XBABS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbabs1.asm)
- On the medium: read back with PHYDIO; the neighbours untouched: [NMS 1200](https://github.com/andete/zerobas/blob/95fa33d6cec5/scratchpad/XBABS2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95fa33d6cec5/scratchpad/XBABS2_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbabs2.asm)
- Gated: `make bdos-acceptance` (BDOSXE, BDOSXE-R: write protect with Ignore, and Retry first).

## Not yet measured

- A sector number past the end of the disk.

**See also:** [RDABS](RDABS.md) · [WRABS](WRABS.md) · [VERIFY](VERIFY.md) · [SETDTA](SETDTA.md)
