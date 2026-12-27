<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: verify=no reason="no example" -->

# C-BIOS with BASIC: release notes

C-BIOS now has BASIC, on MSX1, MSX2, MSX2+ and turbo R. Start a machine without a cartridge and there it is:

    C-BIOS BASIC version 2.0
    Free software, BSD licence
    23430 Bytes free
    Disk BASIC version 1.0
    Ok

It is a new MSX BASIC, complete for each generation, written from published documentation and from watching what real machines do. No original ROM
was read or disassembled for it ([how we worked](clean-room.md)). BIOS and BASIC fit in the same 32 KB as on a real MSX, and leave a program the same
memory: 28815 bytes without a disk drive, 23430 with one.

## Sound

- **MSX-MUSIC from BASIC**, on MSX2+ and turbo R, and on any other machine with the MSX-MUSIC cartridge that comes with C-BIOS. `CALL MUSIC` gives you nine
  FM channels, or six and drums, next to the three of the PSG, all from one `PLAY #2`. There are 64 voices, you can make your own with
  `CALL VOICE COPY`, and retune the whole band with `CALL PITCH`, `TRANSPOSE` and `TEMPER` ([FM music](concepts/fm-music.md)).
- **PCM on the turbo R**: `CALL PCMREC` records from the microphone and `CALL PCMPLAY` plays it back, from an array, from memory or from video memory, at up
  to 15750 samples a second. Recording can wait for the first loud sound, and squeeze silences to two bytes ([turbo R](concepts/turbor-statements.md)).
- **MSX-MIDI on every turbo R machine.** The BIOS calls the hooks for a received byte and for the MIDI timer, for software that brings its own MIDI
  routines. BASIC has no MIDI statements.

## How the disk ROMs share a machine

An MSX can hold several disk interfaces, each with a complete disk system in its ROM, and all of them want to be in charge. C-BIOS's disk ROM can lead
or follow, next to those of other makers. It works like this:

1. **The first ROM leads.** At power-on the BIOS starts the ROMs slot by slot. The first disk ROM becomes the master: it has the file system
   and Disk BASIC. It counts in one byte of RAM, `DEVICE`, that it was there.
2. **The next ones only lend their driver.** They see that count, add their slot and number of drives to a table, `DRVTBL`, and take a little memory from the top of BASIC's. A
   file on `C:` is then the master's file system calling the driver in another maker's ROM.
3. **Drive letters follow the table.** An interface with one drive still takes two letters, because one drive can act as `A:` and `B:` and ask you to change the
   disk. So the second interface starts at `C:`. Hold CTRL at power-on and each drive gets one letter. Four disk ROMs fit, or eight letters.
4. **Same address, different owner.** Each ROM was written as if it were alone, and keeps its motor timer and drive state in the same few bytes.
   When C-BIOS's follows, it swaps its own values in for the length of a call and puts the master's back.
5. **MSX-DOS 2 leads from any slot.** Its ROM has no drives at all. When a DOS 1 disk ROM came first, it takes the lead and keeps the other as a driver, with its
   `A:` and `B:`. That goes both ways: ASCII's MSX-DOS 2 cartridge drives C-BIOS's disk ROM, and C-BIOS's MSX-DOS 2 drives a Philips or a Sony one.
6. **The turbo R adds a twist.** MSX-DOS 2 runs on the R800 there, but a floppy driver counts on the Z80's timing. So the kernel changes processor for every
   disk call, and back. Put in a disk made for MSX-DOS 1 and it steps aside altogether: the disk ROMs start again as if it had never been there.

A turbo R with a Philips NMS 1200 and a Sony HBD-F1 plugged in has the Philips as `A:`, the Sony as `C:` and its own drive as `E:`, and copies files between
them, under MSX-DOS 1 and 2. A Panasonic FS-A1GT gives them the same letters. More in [disk ROMs together](../disk2/docs/start.md#beside-other-disk-roms).

## Also new

- **MSX-DOS 2 with Disk BASIC 2**: directories, the RAM disk `H:` and memory above 64 KB. Built into the turbo R, and a cartridge for MSX2 and MSX2+.
- **A kanji text screen** on every MSX2+ and turbo R, also outside Japan. After `CALL KANJI`, `PRINT`, `LIST` and the line editor all know kanji, in up to
  80 columns and 24 rows ([kanji](concepts/kanji.md)).
- **The R800 for BASIC.** A turbo R runs BASIC on it from RAM, and on the Z80 with an older disk, so that older programs keep their speed. That is how Panasonic's do it.
- **The RAM disk `MEM:`** on MSX2 and up: 32 KB that BASIC cannot reach otherwise.
- **Machines nobody ever sold**, such as a Brazilian turbo R or a European MSX2+ with kanji. Each generation comes for Europe, Japan, Brazil and in an
  international version.
- **Hooks for your own statements**: a cartridge can add words to BASIC, [as on the original](concepts/extension-hooks.md).
- **A free MSX from power-on to `A>`**: put in a disk with [zerobas-dos](https://github.com/andete/zerobas-dos), and nothing on the machine comes from Microsoft
  or ASCII. Their own MSX-DOS disks work too.

## Known limits

- MSX-DOS's own files are not included.
- Kanji cannot be typed by their sound yet.
- The FM voices are C-BIOS's own. They sound like their names, not exactly like Panasonic's.
- Programs that jump into the middle of the original ROM may fail; [these are the ones we know](game-internal-addresses.md).
- All of this was tested in openMSX, with a large collection of tapes, disks and cartridges, but not on real hardware.
- [Everything else that differs from a real MSX](known-differences.md), with the reason. What is not on that page is a fault:
  [please report it](https://github.com/andete/zerobas/issues).

## Coming from 0.36

- Copy all ROM and machine files again: there is now a main ROM for each generation and country, and `cbios_dos2.rom` and `cbios_kanji_driver.rom` are new.
- New for openMSX: turbo R machines for Europe and Brazil and an international one, and the extensions `C-BIOS_MSX-DOS2` and `C-BIOS_Disk_2drives`.
