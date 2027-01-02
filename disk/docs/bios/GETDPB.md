<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# GETDPB ($4016) — get a drive parameter block

Fills a DPB, the table a DOS needs to use a disk, for a media byte.

**Called by:** MSX-DOS and programs, with an inter-slot call (CALSLT) into the disk interface's slot. The slot is in DRVTBL at $FB22; $FB21 holds the number of drives, 0 when there is no interface.

## In / Out

| | In | Out |
|---|---|---|
| A | the drive: 0 = A: | the format's index |
| B | the media byte | — |
| HL | the DPB; HL + 0 is its drive byte | — |
| carry | — | clear |
| DE | — | HL + 19, the end of the block |

## Behaviour

GETDPB writes the 18 bytes after the drive byte (HL + 1 .. HL + 18) for the **standard format of the media
byte in B**. It does not read the disk.

| DPB bytes | Field |
|---|---|
| +1 | media byte |
| +2, +3 | sector size (512) |
| +4, +5 | directory mask and shift ($0F, 4) |
| +6, +7 | cluster mask and shift |
| +8, +9 | first FAT sector (1) |
| +10 | number of FATs (2) |
| +11 | root directory entries |
| +12, +13 | first data sector |
| +14, +15 | clusters + 1 |
| +16 | sectors per FAT |
| +17, +18 | first root directory sector |

Every interface takes $F8 to $FB. $FC to $FF, the 40-track formats, are the interface's:

| Interface | $FC–$FF |
|---|---|
| CF-3300, FS-A1WSX, FS-A1GT, and ours | the format's DPB |
| NMS 8250 | refused |
| HBD-F1, HB-F700P | no error, but the block then holds bytes that are no DPB |

$FB's number of root directory entries also differs: 192 on the CF-3300 and ours, 160 on the HBD-F1 and the HB-F700P.

## Errors

A media byte that is not taken, everything below $F8 included: the carry set and nothing written (ours: A = 12).

## Our implementation

`gdp_ext` in [disk/fat.asm](../../fat.asm). It takes $F8 to $FF, as the NMS 1200 does. It uses no memory of its own, so it also works [as the second disk ROM](../overview/boot-and-init.md#as-the-second-disk-rom).

## Differences from the reference

A, C and HL come back with other values. No program is known that reads them.

## Evidence

Raw logs: one hex record per case (the registers after the call and the buffer bytes it touched); the cases are listed in the probe's header comment.
- $F9: [NMS 1200](https://github.com/andete/zerobas/blob/820331d06e5c/scratchpad/XDENT1_run1.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xdent1.asm)
- $F9 with C $F8, and again after 3.5 s idle (cases 1 and 6; the other cases are DSKCHG's): [CF-3300](https://github.com/andete/zerobas/blob/34fb3e91a140/scratchpad/XDENT3_cf3300_gdp.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xdent3.asm)
- Every media byte $F8–$FF: [NMS 1200](https://github.com/andete/zerobas/blob/820331d06e5c/scratchpad/XDENT2_run1.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xdent2.asm)
- The media bytes, on six original machines: [diskentry_probe.py](https://github.com/andete/zerobas/blob/a7614a634475/evidence/diskentry_probe.py).

## Not yet measured

Nothing.

**See also:** [DSKIO](DSKIO.md) · [DSKCHG](DSKCHG.md) · [GETDPB](GETDPB.md) · [CHOICE](CHOICE.md) · [DSKFMT](DSKFMT.md) · [MTOFF](MTOFF.md)
