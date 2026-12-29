<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The hardware and the driver

The National CF-3300's disk interface — the one this ROM follows — has a Fujitsu MB8877A floppy controller,
a WD179x-family chip (programmed as a WD2793), mapped into the disk ROM's own slot.

## The registers

The controller sits in the top of page 1, inside the disk ROM's address range:

| Address | Read | Write |
|---|---|---|
| $7FB8 | status | command |
| $7FB9 | track | track |
| $7FBA | sector | sector |
| $7FBB | data | data |
| $7FBC | bit 7 INTRQ, bit 6 DRQ (0 = active) | drive / side / motor latch |

The latch: bit 0 drive A, bit 1 drive B, bit 2 side 1, bit 3 motor on. The registers are mirrored all over
**$7F80–$7FBF**, so no code or data of the ROM may sit there: it would read back as register values. Our
ROM leaves that window empty and resumes at $7FC0.

## Commands used

| Command | Byte | Use |
|---|---|---|
| Restore | $0C | head to track 0, with head load and verify |
| Seek | $1C | head to the track in the data register |
| Read Sector | $80 | one sector |
| Write Sector | $A0 | one sector, a normal data mark |
| Force Interrupt | $D0 | stop |

## A sector transfer

```mermaid
flowchart TD
    A[DSKIO: logical sector] --> B["CHS: sector = LBA mod 9 + 1,<br/>side = LBA / 9 mod 2, track = LBA / 18"]
    B --> C["latch: drive, side, motor on"]
    C --> D[Seek]
    D --> E["Read / Write Sector command"]
    E --> F{"status bit 1 (DRQ)?"}
    F -- yes --> G[move one byte through $7FBB] --> F
    F -- "BUSY clear" --> H{status error bits?}
    H -- none --> I[next sector]
    H -- error --> J["restore, seek, retry once;<br/>then the DSKIO error code"]
```

The data moves byte by byte, each when the status register's DRQ bit is set; the interrupt lines are not
connected to the Z80, so the driver polls. The controller does not wait: a byte not taken in time is **lost
data**. So the transfer runs with interrupts off — the 50 Hz video interrupt that MSX-DOS runs with would
otherwise steal the time — and the caller's interrupt state is put back after the last sector.

A program may call the BDOS with interrupts off. The BDOS turns them on, as on the references: a program that keeps them off after the call as well would
meet the waiting interrupt later, in a place that does not expect it.

**Between two sectors there is little time.** On a 720 KB disk the next sector's data starts about 4.5 ms after the last byte of
the one before, and the command for it has to be out after about 3 ms. An interrupt takes up to 2.5 ms on an MSX2, where it reads the keyboard
every time, so one in between can cost a whole turn of the disk: 0.2 seconds. zerobas therefore keeps interrupts off over all sectors
of one transfer. Only a wait of more than 4.4 ms for a sector's first byte lets one in: on an MSX1 every 4.4 ms, on later machines once.
An interrupt that does meet the first byte loses the sector, which is read again a turn later; an MSX1 lets interrupts in during the first 140 ms of that turn.
That way a line typed while the disk works mostly arrives: of 22 characters 21 or 22 on our MSX1 (9 to 12 on the CF-3300) and 14 to 18 on
our MSX2 (14 to 21 on the NMS 8250). Measured: [the waits and the keys](https://github.com/andete/zerobas/blob/78ba40830142/evidence/diskwait_probe.out),
[the time of each disk statement](https://github.com/andete/zerobas/blob/df4f97075e47/evidence/diskstmtspeed_probe.out).

The motor stays on after a transfer: DSKIO's end starts a 2-second count that [H.TIMI](../hooks/H.TIMI.md) runs down,
so a file read sector by sector spins the drive up once, as on the CF-3300.

## Errors

| Status | DSKIO code |
|---|---|
| write protect / write fault | 0 (no retry) |
| not ready | 2 |
| CRC error | 4 |
| record not found | 8 (a read of a missing sector answers 2, as the CF-3300) |
| lost data, other | 12 |

## Geometry

The media byte in C (or the FAT's first byte) picks the layout: bit 0 set means two sides, bit 1 set means 8
sectors a track. See [FAT12](fat12.md) for the eight formats.

## A destination in page 1

Under MSX-DOS page 1 is the disk ROM while it runs, but a program may want the sector in the RAM behind it. The
driver reads such a sector into its own buffer first, then copies it with a small routine in page-3 RAM that
switches page 1 to RAM for the copy.

## Evidence

- The register map: openMSX's `NationalFDC.cc` and the WD2793 data sheet, as listed in
  [PROVENANCE.md](../../PROVENANCE.md).
- [The lost-data trace that led to the interrupt guard](https://github.com/andete/zerobas/blob/01503928f7c4/scratchpad/fdcgap_trace4.out).
- The DSKIO codes, measured: [DSKIO](../bios/DSKIO.md).

## Not yet measured

- Other interfaces' controllers (the NMS 1200's, the Sony HBD-F1's) as hardware; only their disk ROMs were
  measured.

**See also:** [DSKIO](../bios/DSKIO.md) · [DSKCHG](../bios/DSKCHG.md) · [DSKFMT](../bios/DSKFMT.md) · [FAT12](fat12.md)
