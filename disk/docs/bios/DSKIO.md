<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# DSKIO ($4010) — read or write sectors

Reads or writes whole sectors of a drive, by physical sector number. Every disk access ends up here: the
BIOS's PHYDIO goes through the hook H.PHYD to it, and the BDOS calls it for every file operation.

**Called by:** MSX-DOS and programs, with an inter-slot call (CALSLT) into the disk interface's slot. The slot is in DRVTBL at $FB22; $FB21 holds the number of drives, 0 when there is no interface.

## In / Out

| | In | Out |
|---|---|---|
| A | the drive: 0 = A:, 1 = B: | 0 done · an error code |
| carry | clear = read, set = write | clear done · set failed |
| B | the number of sectors (0 = 256) | the sectors **not** transferred (0 when all were) |
| C | the media byte: the disk's format | $3C done · 0 failed (the NMS 1200: $32 done) |
| DE | the first sector | the entry A and F |
| HL | the buffer | the address the last sector attempted went to (see below) |

## Behaviour

The media byte in C names the geometry; a sector number is a place on that disk: track = sector ÷ (sides ×
sectors per track), then the side, then the sector.

| Media | Sides × sectors × tracks |
|---|---|
| $F8 | 1 × 9 × 80 |
| $F9 | 2 × 9 × 80 (720 KB) |
| $FA | 1 × 8 × 80 |
| $FC | 1 × 9 × 40 |
| $FD | 2 × 9 × 40 |
| $FE | 1 × 8 × 40 |
| $FF | 2 × 8 × 40 (80 on the CF-3300, and ours) |

Sectors go in order across sides and tracks. A called directly, DSKIO answers exactly as PHYDIO does on the
same machine, but for HL: DSKIO returns the buffer + 512 × (sectors attempted − 1), a failed sector
counting, where PHYDIO returns HL as entered; a write the same. Interrupts are off after the call.

The buffer may be anywhere in RAM, in page 1 (where the disk ROM itself sits) and across a page boundary too.

On a machine with one drive, A: and B: are two disks in the same drive. A call for the one the drive does not hold
prints "Insert diskette for drive B:" and "and strike a key when ready", waits for a key typed from then on, and
carries on; the same drive again is silent. Evidence: [phydrv.out](https://github.com/andete/zerobas/blob/57da02e4e87e/evidence/phydrv.out),
[AE_xdrvb.out](https://github.com/andete/zerobas/blob/e8fc197b0be7/evidence/AE_xdrvb.out).

## Errors

The carry is set, A holds the code, B the sectors not transferred, and F is set by the code: $41 for 2, $11 for 8,
$89 for 12. A good transfer leaves F $42.

| Code | Meaning | When |
|---|---|---|
| 0 | write-protected | a write to a protected disk; nothing written |
| 2 | not ready | no disk; a **read** of a sector that is not on the disk (past the end, or not found on its track: measured on the CF-3300) |
| 4 | data error | the sector's CRC does not match |
| 8 | record not found | a **write** of a sector that is not on the disk; the sectors before it are written (the CF-3300 then leaves B the count as asked, the NMS 1200 the sectors not written) |
| 12 | other | a media byte below $F8; refused before any sector |

Under an MSX-DOS 2 kernel in an earlier slot the entry answers as the HB-F700P's: a sector that is not on the disk gives 8 for a read too,
and B is always the sectors not done ([dos2k_past_end.out](https://github.com/andete/zerobas/blob/c59c93bf3221/evidence/dos2k_past_end.out)).

A drive the machine does not have is refused with code 12 before any sector, B as asked.

A transfer whose last sector does not fit in 16 bits is refused before any sector with code 2, B as asked:
2 sectors from $FFFF are refused, 1 from $FFFF is read.

Under MSX-DOS these reach the program's disk-error handler (DISKVE).

## Our implementation

`dskio_phy` in [disk/kernel-errtext.asm](../../kernel-errtext.asm) (the $4010 entry: the registers on the way out,
with `dp_out` in [disk/kernel-errtext.asm](../../kernel-errtext.asm) and `dp_err` in
[disk/runtime.asm](../../runtime.asm)) calls `dskio_ext` (the media and 16-bit checks; B 0 as two runs of
128, `dxe_go` in [disk/runtime.asm](../../runtime.asm)) and the driver in [disk/driver.asm](../../driver.asm):
`dskio_next` per sector, `dr_err` for the error codes. C-BIOS's PHYDIO keeps HL around the hook (a repack patch).

## Differences from the reference

None: ours answers as the CF-3300's does in every measured case, registers included.

## Evidence

Measured on the NMS 1200 and the CF-3300, against each machine's own PHYDIO. Errors on a faulty disk were
measured with DMK disk images, which can carry a bad CRC, a missing sector or a wrong cylinder
([the run](https://github.com/andete/zerobas/blob/3d259b85c042/scratchpad/AE_dmkerr.out)).

Raw logs: one hex record per case (the registers after the call and the buffer bytes it touched); the cases are listed in the probe's header comment.
- Direct calls against PHYDIO: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XDSKIO1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/58f9bf139587/scratchpad/XDSKIO1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xdskio1.asm)
- Multi-sector and failing transfers: [NMS 1200](https://github.com/andete/zerobas/blob/cac1876a3bf7/scratchpad/XDSKIO2_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/474edce9e86d/scratchpad/XDSKIO2_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xdskio2.asm)
- Buffers in every page: [diskphys_probe.py](https://github.com/andete/zerobas/blob/05fe06ab2284/evidence/diskphys_probe.py), six original machines alike.

## Not yet measured

Nothing.

**See also:** [DSKIO](DSKIO.md) · [DSKCHG](DSKCHG.md) · [GETDPB](GETDPB.md) · [CHOICE](CHOICE.md) · [DSKFMT](DSKFMT.md) · [MTOFF](MTOFF.md)
