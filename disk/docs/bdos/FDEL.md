<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# FDEL ($13) — delete files

Deletes every file matching the name in the FCB, and frees their clusters.

**Called by:** programs, through the BDOS: `CALL $0005` under MSX-DOS, `CALL $F37D` from BASIC, with C = $13.

## In / Out

| | In | Out |
|---|---|---|
| C | $13 | — |
| DE | an [FCB](../overview/fcb.md) holding the name; `?` matches any character | kept |
| A | — | 0 deleted · $FF none found |

The FCB is left as it was.

## Behaviour

Every match is deleted: `Z?.TMP` over Z1.TMP and Z2.TMP leaves neither. A deleted file's clusters are freed
in every copy of the FAT, and its directory entry is marked free ($E5 in its first byte), so the entry can
be taken by the next [FMAKE](FMAKE.md).

A directory sector is written once, however many of its files go, so on a write-protected disk the question comes once for each directory sector,
and not for each file ([killmany_probe.out](https://github.com/andete/zerobas/blob/d8fc7be15080/evidence/killmany_probe.out)). The directory is written first, the FAT after it. When the directory write fails (a write-protected disk,
answered Abort), the FAT is left as it was: nothing is pending, so the next warm start ([$50A9](../fixed/50A9.md))
has nothing to write and asks nothing more.

A hidden, system or directory entry is deleted only when the drive byte has bit 7 set; otherwise it stays (A = $FF when nothing else matched) ([the rule](../overview/fcb.md#hidden-system-and-directory-entries)).

## Errors

| Condition | A | Carry |
|---|---|---|
| no file matches | $FF | set |
| no such drive (the drive byte) | $FF | set |
| the disk is write-protected | [When the disk fails](../overview/fcb.md#when-the-disk-fails) | |

## Our implementation

`fdel_body` in [disk/driver.asm](../../driver.asm). It walks the root once, as the references do: the matching entries of a
directory sector are marked and their clusters freed in the RAM FAT image, and the sector is written once, before the next one is read;
the walk goes on to the end, and the FAT is written once after it ([the reads and writes, three machines](https://github.com/andete/zerobas/blob/f85ea3b6d9a6/evidence/AE_doswalks.out)). BASIC's KILL and COPY's removal of an old destination call it too,
as the CF-3300's Disk BASIC calls its FDEL ([the kernel calls per statement](https://github.com/andete/zerobas/blob/c7609149464b/evidence/AE_basdup.out)).

**Kernel entry:** $436C, the page-1 address the MSX-DOS kernel calls for this function; it stays fixed ([index by address](../index-by-address.md)).

## Evidence

Measured on the NMS 1200 and the CF-3300 (single names) and on the CF-3300 (wildcards); every rule
above holds on ours. The wildcard case is a gated row (DOSL-D5) of `make bdos-acceptance`.

Raw logs, for checking the tables above. Each holds one hex record per call (A, F, the FCB, the DTA's first
13 bytes), the reference's line first; the record layout is in the probe's header comment.
- DEL on a write-protected disk, answered Abort: one question on both, nothing written at the warm start: [both machines](https://github.com/andete/zerobas/blob/97eaf3dc7213/evidence/AE_wpdel.out) · [probe](https://github.com/andete/zerobas/blob/a6fc3feb2006/evidence/wpabort_probe.py) (`--del`)
- Delete after rename: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE1_run2.out) · [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/bios/spec/xbfile1.asm)
- A missing file: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE3_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE3_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbfile3.asm)
- The freed entry reused: [NMS 1200](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE4_run1.out) · [CF-3300](https://github.com/andete/zerobas/blob/f73a2d35808f/scratchpad/XBFILE4_run2.out) · [probe](https://github.com/andete/zerobas/blob/62bf6fe9a651/probes/bios/spec/xbfile4.asm)
- Wildcards, against the CF-3300: [probe](https://github.com/andete/zerobas/blob/22819fd86d83/probes/disk/dosl/d5rendel.asm).

## Not yet measured

Nothing.

**See also:** [FREN](FREN.md) · [FMAKE](FMAKE.md) · [The FCB](../overview/fcb.md)
