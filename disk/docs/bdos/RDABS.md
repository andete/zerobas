<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# RDABS ($2F) — read sectors

Reads whole sectors, by number, into the DTA.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $2F.

## In / Out

| | In | Out |
|---|---|---|
| C | $2F | — |
| DE | the first logical sector | — |
| H | the number of sectors | — |
| L | the drive: 0 = A:, 1 = B:, .. | — |
| A | — | 0 read |

## Behaviour

RDABS reads H × 512 bytes into the DTA, from logical sector DE on: no file system, no FCB. Sector 0 is the
boot sector; a 720 KB disk ends at sector 1439. A boot loader uses it before MSX-DOS is loaded.

It reads the disk, not the data buffer: a sector a [WRSEQ](WRSEQ.md) still holds reads back as the disk has
it.

With one drive, the prompt for B:'s diskette comes first when A:'s is in.

## Errors

A drive the machine does not have answers code 12 with the carry set, from BASIC error 69 (our own choice: the CF-3300 hangs).

A disk error goes to the disk-error handler (DISKVE) first; see [WRABS](WRABS.md) for the handler's answers.

From BASIC, through $F37D, a failed transfer is BASIC's error, for `ON ERROR` to catch: no disk 70, a bad sector 69,
a sector past the end of the disk 70 on the CF-3300, the NMS 8250 and ours, 69 on the other four ([diskphys_probe.py](https://github.com/andete/zerobas/blob/7b7b9cd1badd/evidence/diskphys_probe.py)).

## Our implementation

`rdabs_body` in [disk/fat.asm](../../fat.asm).

**Kernel entry:** $46BA, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Raw logs: one hex record per call (the registers after it, the work-area cells the case reads), the reference's line first; the cases are listed in the probe's header comment.
- Sector 0, and sectors read back: [NMS 1200](https://github.com/andete/zerobas/blob/0bdee5525aa9/scratchpad/XBABS1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/0bdee5525aa9/scratchpad/XBABS1_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbabs1.asm)
- [Each drive, and those of a second interface](https://github.com/andete/zerobas/blob/ec705673d0db/evidence/fardrive_ref.out), the VG-8020 with an NMS 1200. Gated: `make fardrive-acceptance`.
- Read back what WRABS wrote: [NMS 1200](https://github.com/andete/zerobas/blob/95fa33d6cec5/scratchpad/XBABS2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/95fa33d6cec5/scratchpad/XBABS2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbabs2.asm)
- Gated: `make bdos-acceptance` (BDOSXE: past the last cylinder, with the handler).

## Not yet measured

Nothing.

**See also:** [RDABS](RDABS.md) · [WRABS](WRABS.md) · [VERIFY](VERIFY.md) · [SETDTA](SETDTA.md)
