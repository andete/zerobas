<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# FAT12: the disk's layout

A disk is a FAT12 volume. The standard 720 KB disk a CF-3300 formats as "2 sides, double track":

| Sectors | What |
|---|---|
| 0 | the boot sector: a jump, an 8-byte name, the parameter block (BPB), the boot program at +$1E |
| 1–3, 4–6 | two copies of the FAT |
| 7–13 | the root directory: 112 entries of 32 bytes |
| 14–1439 | the data, in clusters of 2 sectors (1 KB), numbered from 2 |

## The layout comes from the media byte

The FAT's first byte, the **media ID**, names one of eight formats, and the disk ROM lays the disk out by it.
The BPB is not read: a disk with a damaged BPB reads normally on both references. A first byte that is no
media ID (an unformatted disk's $00) fails every disk statement with 69 Disk I/O error after that one read,
even when the boot sector holds a good BPB ([unformatted disks](https://github.com/andete/zerobas/blob/e419a0370bc7/evidence/AE_zerodisk.out)). Under MSX-DOS the
disk-error handler is asked first, with C = 0Ah, B = the byte and A = the drive: COMMAND.COM prints "Unsupported
media type error reading drive A", as on the VG-8020 and the NMS 8250. The CF-3300 passes 0Ch, "Disk error" with
the Abort / Retry / Ignore question; where the references split, ours follows the VG-8020
([DIR on an all-zero disk](https://github.com/andete/zerobas/blob/afafe56aa432/evidence/AE_dirzerodos.out)).

| Media ID | Sides | Tracks | Sectors a track | Sectors a cluster | Sectors a FAT | Root entries |
|---|---|---|---|---|---|---|
| $F8 | 1 | 80 | 9 | 2 | 2 | 112 |
| $F9 | 2 | 80 | 9 | 2 | 3 | 112 |
| $FA | 1 | 80 | 8 | 2 | 1 | 112 |
| $FB | 2 | 80 | 8 | 2 | 2 | 112 |
| $FC | 1 | 40 | 9 | 1 | 2 | 64 |
| $FD | 2 | 40 | 9 | 2 | 2 | 112 |
| $FE | 1 | 40 | 8 | 1 | 1 | 64 |
| $FF | 2 | 40 | 8 | 2 | 1 | 112 |

A single-sided disk fills one side track after track; a double-sided one alternates sides. The layout becomes
a DPB, built by [GETDPB](../bios/GETDPB.md).

## The FAT

One 12-bit entry per cluster, two entries in three bytes:

```mermaid
flowchart LR
    A["byte 0"] --- B["byte 1"] --- C["byte 2"]
    A -.-> E0["entry n: byte 0 + low nibble of byte 1"]
    B -.-> E0
    B -.-> E1["entry n+1: high nibble of byte 1 + byte 2"]
    C -.-> E1
```

$000 is free, $FFF ends a chain, anything else is the next cluster of the same file. A file's new cluster is
the free one nearest to the file's last cluster, below or above it; the higher of two as near. A new file starts in the first free one.
With an MSX-DOS 2 kernel it is always the lowest free one. Seven original machines agree on this.

A damaged disk, or one with a hidden program, can link a file to 0 or 1. Those count as clusters too, lying in front of cluster 2: at 720 KB,
cluster 1 is sectors 12 and 13, the end of the directory, and cluster 0 is sectors 10 and 11. A read goes on there. But a file whose *current*
cluster is 0 has ended, so reading it record by record gives only the first sector of cluster 0; a block read in one call gives both.
Four original machines agree on this too.

## A directory entry (32 bytes)

| Offset | Content |
|---|---|
| 0–7 | the name, upper case, padded with spaces; $E5 in byte 0 marks a deleted entry |
| 8–10 | the extension |
| 11 | attributes |
| 22–23 | the time of the last write |
| 24–25 | the date: (year − 1980) × 512 + month × 32 + day |
| 26–27 | the first cluster |
| 28–31 | the size in bytes |

A file is stamped with the clock chip's date and time when the machine has one. Without one the time is 0, and
the date is 1984-01-01 ($0821) from BASIC, as on the CF-3300, and DOS's date under MSX-DOS.

## File names

8.3 and upper case on the disk, so `"hi.txt"` and `"HI.TXT"` are one file. A name past 8 characters is not an
error: the extension starts after the eighth (`TOOLONGNAME.BAS` is `TOOLONGN.AME`). An empty name, `.`, `..`,
`A.B.C`, a control character or one of `" + , / : ; = [ \ ]` is Bad file name (56), and so is
a name that begins with character 255. `?` and `*` are wildcards
for FILES, KILL and COPY; OPEN refuses them. For FILES and COPY a name of blanks alone is every file.

The drive in front is a letter and a `:`. `@:` is the default drive, a drive the machine does not have is Bad drive name (62),
and `::` is Bad file name.

## When the FAT is written

The disk ROM keeps the FAT in RAM ([the work area](work-area.md)) and writes it back at CLOSE, FCLOSE, KILL, the
end of a SAVE and once per WRBLK: the directory sector first, then each FAT copy in one disk call, read back when
VERIFY is on. A remount
within [DSKCHG's](../bios/DSKCHG.md) window reads nothing.

## Evidence

- Which free cluster a file gets: [the disk `near`](https://github.com/andete/zerobas/blob/main/evidence/disksweep_ref.out), and the gate `make allocorder-acceptance`.
- The name rules and the media-byte rule: the `FILES`, `SAVE` and `OPEN` keyword pages' measurements.

**See also:** [GETDPB](../bios/GETDPB.md) · [The FCB](fcb.md) · [The work area](work-area.md)
