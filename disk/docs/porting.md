<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Carrying this disk ROM in C-BIOS

What you need to build the disk ROM, put it in a machine, and boot MSX-DOS from it.

## What it is

`disk.rom` is a 16 KB disk-interface ROM (an "AB" cartridge header) for page 1, $4000–$7FFF. It drives a
**WD2793** floppy controller wired the National way: its registers at $7FB8–$7FBF, mirrored across
$7F80–$7FBF, as on the National CF-3300 (openMSX calls this `NationalFDC`). It gives the machine:

- the BIOS disk entries: [DSKIO](bios/DSKIO.md), [DSKCHG](bios/DSKCHG.md), [GETDPB](bios/GETDPB.md),
  [CHOICE](bios/CHOICE.md), [DSKFMT](bios/DSKFMT.md), [MTOFF](bios/MTOFF.md);
- the MSX-DOS 1 BDOS, through $F37D and MSX-DOS's $0005 ([MSX-DOS](overview/msx-dos.md));
- the boot of MSX-DOS 1 from a disk ([Boot and INIT](overview/boot-and-init.md));
- Disk BASIC, through BASIC's hooks ([the hooks](overview/basic-hooks.md)).

It behaves as the National CF-3300's disk ROM does, measured call by call; where it does not, it says so
([differences](overview/differences.md)).

## Building it

```bash
pasmo -I disk --bin disk/disk.asm disk.rom
```

pasmo 0.5.3 or later. The result is exactly 16,384 bytes. It needs 19 files and nothing else of zerobas's build:

| Files | What they are |
|---|---|
| `disk/disk.asm` and its parts in `disk/` | the ROM's source |
| `basic/fat-prim-body.inc`, `basic/fat-delete-body.inc` | the FAT engine ([The FAT engine](overview/fat-engine.md)); they live under `basic/` but are assembled only into this ROM |
| `disk/basic-resident-abi.inc` | the addresses of zerobas BASIC's routines and cells the disk ROM may use; take the committed copy as it is |

## The slot

One image serves every C-BIOS machine. Put the WD2793 block in a free subslot of slot 3:

| Machines | The disk in | Why there |
|---|---|---|
| MSX1 (international, EU, JP, BR) | 3-1 | RAM is in 3-0 |
| MSX2 | 3-1 | 3-0 is the sub ROM, 3-2 the RAM |
| MSX2+ | 3-3 | 3-1 is the music ROM |

It also works as a cartridge in a primary slot of its own, not expanded (openMSX's disk extension puts it in
slot 1). It finds its own slot in A at INIT and the RAM's from page 3, and publishes its slot in DRVTBL and
SLTWRK. One disk interface is supported: a second one, initialised before it, is not handled.

## What the host must provide

| | The host must | Why |
|---|---|---|
| 1 | call INIT on a stack **below** the RAM the disk ROM will claim | INIT lowers HIMEM and sets up the RAM it claimed; a stack inside it is overwritten |
| 2 | have MS-BASIC's memory-layout cells in place when INIT runs | the disk ROM rebuilds that layout under its new HIMEM |
| 3 | call **H.RUNC** ($FECB) once after the cartridge scan | the disk ROM finishes its set-up there and boots MSX-DOS |
| 4 | have a routine at the main-ROM word **$7D2F** | the disk ROM calls it from H.RUNC to set up the text screen |
| 5 | pass the ROM's **slot byte in A** when calling INIT | the disk ROM reads it as its first instruction |

C-BIOS from 0.32 on meets all five. C-BIOS 0.29 (bundled with openMSX) does not, and reports "No cartridge
found". The detail of each step: [Boot and INIT](overview/boot-and-init.md).

## RAM

- **A fixed work area, $F1C9–$F37F**, as the reference disk ROMs have; programs of the time read it directly.
- **A claim from the top of memory**, taken by lowering HIMEM in two steps, one at INIT and one at H.RUNC, as the
  CF-3300 does. Every buffer and cell in it sits where the CF-3300 keeps the same thing:
  [The work area](overview/work-area.md).

A cartridge initialised before the disk ROM may have claimed N bytes below HIMEM already:

| N | What happens |
|---|---|
| up to 473 | the disk ROM installs; every address it publishes moves down by N, as on the CF-3300 |
| over 473 | it declines to install, as the CF-3300 does: no drive |

The drive-A DPB's address is published at $F355. With N > 0 the CF-3300 moves its DPB down by N and this ROM
does not; $F355 always says where it is.

## With and without BASIC

**C-BIOS without a BASIC.** MSX-DOS 1 boots and runs. The Disk BASIC hooks are installed but nothing calls them.
Typing `BASIC` at `A>` comes back to MSX-DOS. If no disk starts, H.RUNC returns after the date question; the ROM
tells the absence of a BASIC from TXTTAB ($F676) being 0. C-BIOS calls H.STKE before H.RUNC, so the disk ROM sets up its
drives already in INIT: a cartridge's H.STKE handler finds the disk, as it does with the CF-3300's ROM.

**With zerobas BASIC.** Disk BASIC works. zerobas BASIC marks itself before the cartridge scan with "ZB" at
$FD09–$FD0A, slot 0's own SLTWRK entry; the disk ROM checks it before handing the BIOS FORMAT routine ($0147) to
zerobas BASIC.

**With Microsoft's MSX BASIC.** Disk BASIC's statements are measured one by one on the Philips VG-8020's BASIC,
against the same machine with a Philips NMS 1200 drive; what still differs is listed under
[differences](overview/differences.md).

## A boot disk to test with

MSXDOS.SYS and COMMAND.COM are Microsoft's and do not come with the ROM. zerobas's
`tools/make_dos_boot_disk.py` builds a 720 KB boot disk from a copy you own (the two files, or a DOS disk to take
them from), around this ROM's own boot loader, the one its FORMAT writes. Booted, it shows MSX-DOS's version and
copyright lines, COMMAND.COM's, the date prompt, then `A>`.

## Known differences that a port meets

| What | On the CF-3300 | Here |
|---|---|---|
| the drive-A DPB after a cartridge claimed N > 0 bytes | at $F195 − N | at $F195 ($F355 says so) |
| a second disk interface | supported: its drives get the next letters | its drives stay unused under MSX-DOS 1; both work under an MSX-DOS 2 cartridge in a lower slot |

The full list, BASIC's included: [differences](overview/differences.md).

**See also:** [The disk ROM's documentation](README.md) · [Index by address](index-by-address.md)
