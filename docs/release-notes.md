<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: verify=no reason="no example" -->

# C-BIOS with BASIC: release notes

C-BIOS now has BASIC. Start any of its machines without a cartridge and it says:

    C-BIOS BASIC version 2.0
    Free software, BSD licence
    23430 Bytes free
    Disk BASIC version 1.0
    Ok

It is a new MSX BASIC, written from published documentation and from watching what real machines do. No original ROM was read or disassembled for
it ([how we worked](clean-room.md)). BIOS and BASIC together fit in the same 32 KB as on a real MSX, and a program has the same memory: 28815 bytes
without a disk drive, 23430 with one.

## Four generations

| Machine | BASIC | Among other things |
|---|---|---|
| MSX1 | 1.0 | everything in MSX BASIC, tape included |
| MSX2 | 2.0 | `SCREEN 4` to `8`, `COPY` with pictures, the clock, the RAM disk `MEM:` |
| MSX2+ | 3.0 | `SCREEN 10` to `12`, `SET SCROLL`, `CALL KANJI`, `CALL MUSIC` |
| MSX turbo R | 4.0 | the R800, `CALL PCMREC` and `PCMPLAY`, MSX-DOS 2 with Disk BASIC 2 |

Each comes for Europe, Japan and Brazil and in an international version. That includes machines nobody ever sold: a Brazilian turbo R, or a European
MSX2+ with a kanji text screen.

## Mix your disk interfaces

The disk ROM works next to those of other makers, before or after them. The drives get the letters they would have on a real machine. These sets were
tried with the makers' own ROMs, copying files from one interface to another:

| Machine | Plugged in | Result |
|---|---|---|
| MSX1 with a drive | Philips NMS 1200, Sony HBD-F1 | MSX-DOS 1; A: is the Philips, C: the Sony, E: the drive inside |
| MSX1 without a drive | the same two | MSX-DOS 1 without C-BIOS's disk ROM: A: and C: |
| MSX2 with a drive | C-BIOS's MSX-DOS 2, Sony HBD-F1 | MSX-DOS 2; A: is the drive inside, C: the Sony |
| turbo R | Philips NMS 1200, Sony HBD-F1 | MSX-DOS 2 with six drive letters, as on a Panasonic FS-A1GT; with an MSX-DOS 1 disk it steps back to DOS 1, all drives included |

- **MSX-DOS 2 works in both directions.** ASCII's own cartridge (2.20) takes C-BIOS's disk ROM as its driver, and C-BIOS's MSX-DOS 2 takes the ones of
  a Philips NMS 8250 or a Sony HB-F700P.
- ASCII's `MSXDOS2.SYS` and `COMMAND2.COM` run on it, and so does MSX-DOS 1.
- `CALL FORMAT` shows the menu of the interface that the drive belongs to.
- CTRL held at the start gives each drive one letter instead of two, as it should.
- No Microsoft or ASCII disk at hand? With the free [zerobas-dos](https://github.com/andete/zerobas-dos) an MSX goes from power-on to `A>` on
  free software only.

## Small print that games read

- **Addresses nobody published.** Some games jump into the middle of the original BASIC ROM. Punch & Judy, Harry Fox, Demonia, A View to a Kill and
  Head over Heels find what they expect there. Color Tochika looks up the address of `PLAY` in BASIC's own table of statements; that works too.
- **1942** calls an MSX2 routine on an MSX1 and gets away with it on a real one. Now also here.
- **Gakuen Monogatari** keeps its code right below a very small stack: 8 bytes more in an interrupt, and it crashed.
- **The moment counts.** A cartridge starts with the stack, the interrupt mode and the point in the frame of a real machine, and memory holds what it
  holds after power-on. Some games stopped without that.
- **`PRINT USING`** has the signs of the country, as the originals: a text is `\  \` in Europe and `&  &` in Japan.
- **`PRINT 2/1.4142135623731#`** ends in 31, not in 29. That is the right answer; the original is a little off.

## For those who write extensions

- The hooks of BASIC are called [where the original calls them](concepts/extension-hooks.md), so a cartridge can add its own words. `CMD` and
  `IPL` wait for one, as ever.
- Every [statement and function](keywords/README.md), [BIOS call](bios/index.md) and [disk hook](../disk/docs/README.md) has a page that says
  what it does, down to the odd cases.

## Known limits

- **MSX-DOS's own files are not included.** Bring a disk, or use zerobas-dos.
- **Kanji cannot be typed by their sound** yet. Showing, printing and editing them works.
- **Other programs that jump into the original ROM** may fail; [this list](game-internal-addresses.md) has the ones we know.
- **Tried in openMSX, not on real hardware**: 1,076 tapes, 145 disks and 843 cartridge images. Of the tapes 1,053 did the same as on a Philips VG-8020.
- What else differs from a real MSX is on [one page](known-differences.md), with the reason. Anything not on it is a fault:
  [please report it](https://github.com/andete/zerobas/issues), with the machine and the program.

## Coming from 0.36

- A machine without a cartridge starts BASIC instead of saying that there is none.
- Copy all ROM files and machine files again: there is one main ROM for each generation and country, and `cbios_dos2.rom` and `cbios_kanji_driver.rom` are new.
- New for openMSX: turbo R machines for Europe and Brazil and an international one, and the extensions `C-BIOS_MSX-DOS2` and `C-BIOS_Disk_2drives`.
