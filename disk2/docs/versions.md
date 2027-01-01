<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The two versions: 2.20 and 2.31

The sources make two ROMs. Each does what the original kernel for its machines does.

| ROM | For | Does as | In the C-BIOS package |
|---|---|---|---|
| `build/dos2.rom` | a cartridge, for MSX2 and MSX2+ | kernel 2.20, ASCII's cartridge | `cbios_dos2.rom` |
| `build/dos2_msxtr.rom` | built in on the turbo R | kernel 2.31, in the FS-A1GT | `cbios_dos2_msxtr.rom` |

[build.py](../build.py) makes the second one with `--kernel 231`. In the sources that is `IF KERNEL = 0231h`.

## What differs

| | 2.20 | 2.31 |
|---|---|---|
| DOSVER (6Fh), and the text of `VER` | 2.20 | 2.31 |
| `$F313`, the version that a second kernel compares with its own | 22h | 23h |
| VERIFY at the start | off | on |
| Sectors (2Fh, 30h) of a disk no other call has looked at | the kernel looks at the disk first | read and written as on a disk of 720 KB, whatever it is |
| The same with no disk in the drive | the error routine gets "looking at the disk failed", without a sector | it gets the sector |
| A boot sector whose media byte is below F8h | its layout counts | the kernel asks the driver, by the media byte in the FAT |
| A new boot sector (67h) for the RAM disk | error FFh | done, with a new volume id when bit 0 of the code is set |
| `CALL RAMDISK(n)` | see [below](#the-size-of-the-ram-disk) | n is rounded up to 16 KB |
| `COPY` of a picture or an array to a file that cannot be made | always `Too many files` | the reason, as `Directory not found` |
| `COPY` of a picture or an array to or from a file with a directory in its name | `Too many files` or `File not found` | works, as in `COPY A% TO "PICS\CAT.PIC"` |

With VERIFY on, each write is read back from the disk: 16 KB takes about 1.7 seconds, and 0.9 with it off. `VERIFY OFF` in MSX-DOS turns it off.

What 2.31 answers: [dos231_probe.out](../../evidence/dos231_probe.out), [dos2k_calls_231.out](../../evidence/dos2k_calls_231.out) and [dos2k_map_231.out](../../evidence/dos2k_map_231.out).
`make dos2-check-tr` compares ours with all three. Names and paths for a picture:
[picname.msx2.bas](../../probes/basic/answers/picname.msx2.bas) and [picpath.tr.bas](../../probes/basic/answers/picpath.tr.bas).

## The size of the RAM disk

2.20 only takes a multiple of 16. With 1, 2, 4 and 8 there is no RAM disk, and any other number gives one of all the memory that is free. 2.31 rounds up, so `CALL RAMDISK(33)` makes one of 48 KB.

## What our turbo R does in another way

- BASIC has 62 bytes more free memory than on an FS-A1GT. The kernel takes the same amount; the rest is what the machine's disk driver takes.
- FORMAT's questions and some disk errors are the driver's, and ours is a driver for another disk chip.

A name in Japanese is read as 2.31 does it, in both ROMs: [files.md](files.md).
