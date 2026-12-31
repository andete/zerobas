<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Formatting, the RAM disk, other drive letters, buffers

## Formatting (67h)

| A | What happens |
|---|---|
| 0 | B and HL: the slot and the address of the driver's text with the choices |
| 1-7Fh | the driver formats with that choice, then the disk gets a new boot sector |
| FFh | only a new boot sector, with a new volume id |
| FEh | the boot sector gets the layout again, without a volume id: as MSX-DOS 1 leaves it |

- The buffer (HL, DE) is given to the driver as far as it lies in one page: the largest part. It sees it in page 2.
- The choices belong to the drive's own ROM. The NMS 8250 has two, `disk.rom` four.
- An error comes back in A. The disk error routine is not called.
- The boot sector gets our own boot program. The rest of 2.20's was not looked at ([dos2k_format_220.out](../../evidence/dos2k_format_220.out)).

### A boot sector that makes no sense

The layout in the boot sector counts only when it has 512 bytes per sector, a power of two as sectors per cluster, 1 to 7 FATs and 1 to 12 sectors per FAT. Otherwise the kernel reads
the media byte in the FAT and asks the driver for that format (GETDPB). MSX-DOS 1 disks without a layout work that way. On the turbo R the media byte in the boot sector must be F8h or higher too.

## The RAM disk (68h)

Drive H: in segments of the memory mapper, 16 KB each. With eight disk drives H: is one of them, and there is no RAM disk ([more](start.md#beside-other-disk-roms)). B = 0 removes it, FFh asks for its size, any other number makes one of at most so many segments.

| Of n segments | Value |
|---|---|
| sectors | 32n + 1 |
| root directory | 4 + n / 4 sectors |
| sectors per cluster | 1, from 129 segments on 2 |
| media byte | FFh |

- It takes segments of every mapper in the machine, the primary one first. The kernel looks for up to three others at the start.
- The volume id is 01 02 03 04; on the turbo R function 67h can give it another. Two RAM disks one after the other are the same disk to an open handle.
- Closing a file of a RAM disk that is gone gives no error.

One difference: for a sector beyond its end 2.20 tells the disk error routine that number plus 1. Ours gives the number itself.

## Another drive for a letter (6Ah)

B = the letter, D = the drive that is used for it. The kernel looks the letter up in every call that names one. The file info block keeps the letter the user typed, and so does the text of an error.
Formatting asks for the letter too.

## One mechanism, two letters

A driver with one mechanism calls `$F24F` when the other letter's disk is needed. The kernel then prints, on a new line,

```
Insert disk for drive B:
and strike a key when ready
```

Keys typed before it do not count. Any key goes on, Ctrl-C as well.

## Sector buffers (69h)

B = the number, 0 or 1 only asks. Five at the start, 21 at most. They share the kernel's data segment with the environment and the processes that wait for a child
([dos2k_ramdisk_220.out](../../evidence/dos2k_ramdisk_220.out)):

```
16 KB data segment
| tables | states of the segments | buffer headers | environment > | waiting processes > |  free  | < sector buffers |
```

So with 21 buffers there is less room for the other two, on 2.20 as on ours.

## Our implementation

[format.asm](../format.asm), [ramdisk.asm](../ramdisk.asm) with the layout in [ramlay.asm](../ramlay.asm), [system.asm](../system.asm) for 6Ah, [disk.asm](../disk.asm) for the
buffers, [messages.asm](../messages.asm) for the prompt.
