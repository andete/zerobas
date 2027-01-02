<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: verify=no reason="no example" -->

# C-BIOS with BASIC: release notes

> The notes of the first C-BIOS release with BASIC, 0.37. For later ones see [C-BIOS's changelog](../../cbios/CHANGELOG.md).

This release adds BASIC to C-BIOS, on MSX1, MSX2, MSX2+ and turbo R. A machine without a cartridge now starts like this:

    C-BIOS BASIC version 1.0
    Free software, BSD licence
    23430 Bytes free
    Disk BASIC version 1.0
    Ok

MSX1 gets version 1.0, MSX2 2.0, MSX2+ 3.0 and turbo R 4.0. Each has all the statements and functions of the MSX BASIC with that number. BIOS and BASIC
fit together in the usual 32 KB ROM. You also get the same amount of free memory: 28815 bytes without a disk drive, 23430 with one. (The European MSX2 leaves out the line with the free memory, as the
original machines do.)

BASIC and the disk ROMs come from [zerobas](https://github.com/andete/zerobas). They were written from published documentation, and by running the original
machines in openMSX and watching what they do. The original ROMs were not read or disassembled ([details](../clean-room.md)).

## Disk BASIC and MSX-DOS

The machines with a disk drive have Disk BASIC 1.0 and start MSX-DOS 1. The turbo R also has an MSX-DOS 2 kernel with Disk BASIC 2, with directories, the RAM disk H: and
memory mapper support. For MSX2 and MSX2+ the same kernel is available as a cartridge.

The files on the MSX-DOS disk (`MSXDOS.SYS`, `COMMAND.COM` and their MSX-DOS 2 versions) are not in this package. You can get free ones from
[zerobas-dos](https://github.com/andete/zerobas-dos/releases), which has ready-made disks for both MSX-DOS 1 and 2. The original disks work as well.

## Several disk interfaces in one machine

You can plug in more disk interfaces, C-BIOS's own or those of other makers, in any order. For those who wonder how that works:

- The BIOS starts the ROMs in the order of the slots. The first disk ROM becomes the master and provides the file system and Disk BASIC. It sets the byte
  `DEVICE` (`$FD99`), so the next disk ROMs know that they are not the first.
- Those only provide their floppy driver. They add their slot and number of drives to the table `DRVTBL` (`$FB21`) and lower `HIMEM` for some memory of their own. For a file on
  C: the master's file system calls the driver in the other ROM.
- The order in `DRVTBL` gives the drive letters. An interface with one drive still gets two letters: you can use the drive as A: and as B:, and it asks you to change the
  disk. That is why the second interface normally starts at C:. With CTRL held at power-on every drive has one letter. The table has room for four disk ROMs, or eight drives.
- Disk ROMs keep some of their variables at fixed addresses, so two of them would overwrite each other's. When C-BIOS's disk ROM is not the master, it swaps in
  its own values before each call and puts the master's back afterwards.
- An MSX-DOS 2 ROM has no drives. When a DOS 1 disk ROM comes before it, it takes over as the master and uses that ROM as a driver. This works with ASCII's
  MSX-DOS 2 cartridge and C-BIOS's disk ROM, and with C-BIOS's MSX-DOS 2 and the ROMs of a Philips NMS 8250 or a Sony HB-F700P.
- On a turbo R, MSX-DOS 2 runs on the R800 and switches to the Z80 for each call to a floppy driver. If the start disk is an MSX-DOS 1 disk, the MSX-DOS 2 ROM
  does nothing, and you get Disk BASIC 1.0 or MSX-DOS 1.

In openMSX, plug a Philips NMS 1200 and a Sony HBD-F1 into the C-BIOS turbo R: the Philips becomes A:, the Sony C: and the built-in drive E:. The emulated
Panasonic FS-A1GT gives them the same letters. The full description, with all the memory cells, is [here](../../disk2/docs/start.md#beside-other-disk-roms).

## Sound

- MSX-MUSIC has its BASIC statements: `CALL MUSIC`, `CALL VOICE`, `PLAY #2` and the others, with 9 FM channels, or 6 and drums, next to the PSG. MSX2+ and
  turbo R have it built in; for other machines there is the C-BIOS_MSX-MUSIC cartridge. The 64 voices are C-BIOS's own, so most sound a bit different from Panasonic's. You can
  also define your own with `CALL VOICE COPY` ([FM music](../concepts/fm-music.md)).
- The turbo R has `CALL PCMREC` and `CALL PCMPLAY`, to record from the microphone and play samples, with the data in an array, in memory or in VRAM
  ([turbo R statements](../concepts/turbor-statements.md)).
- All turbo R machines have MSX-MIDI. The BIOS calls the MIDI interrupt hooks. There are no MIDI statements in BASIC.

## Other things

- `CALL KANJI` switches to a kanji text screen on every MSX2+ and turbo R. It doesn't have to be a Japanese one. `PRINT`, `LIST` and the screen editor work in it, with up to 80 columns and
  24 lines ([kanji](../concepts/kanji.md)).
- The turbo R runs BASIC on the R800, or on the Z80 when it was started with an MSX-DOS 1 disk.
- MSX2 and up have the RAM disk `MEM:`, which uses the 32 KB that BASIC leaves free.
- Besides the Japanese turbo R there is now one for Europe, one for Brazil and an international one.
- The hooks of BASIC are supported, so a cartridge can add statements ([list](../concepts/extension-hooks.md)).

## Known limits

- C-BIOS 0.37 has a bug with disk files `#7` and higher: with another file open on drive B:, the machine can restart and the disk in B: can become unreadable.
  C-BIOS 0.38 repairs it, so take that one.
- `BASIC PROGRAM.BAS` typed in MSX-DOS starts BASIC, but not the program. If the disk has an `AUTOEXEC.BAS`, that runs instead.
- Kanji can't be typed by their sound (yet).
- Programs that jump to undocumented addresses in the original BASIC ROM may not work ([known cases](../game-internal-addresses.md)).
- Everything was tested in openMSX only, nothing on real hardware yet.
- Other differences with a real MSX are listed [here](../known-differences.md). If you find one that isn't, please [report it](https://github.com/andete/zerobas/issues).

## Updating from 0.36

Replace all ROM files and machine files. `cbios_dos2.rom` and `cbios_kanji_driver.rom` are new, and so are the ROMs of the extra turbo R machines; `cbios_basic.rom` is gone. There are two new openMSX
extensions: `C-BIOS_MSX-DOS2`, and `C-BIOS_Disk_2drives` for two drives. `C-BIOS_Disk` can now also be used in a machine that has a disk drive.
