<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# How the ROMs fit together

On an MSX1 the BIOS and BASIC share one ROM of 32 KB in slot 0, and a disk drive brings its own ROM with Disk BASIC. zerobas has the same parts:

- **The main ROM**, `$0000`–`$7FFF` in slot 0: C-BIOS in the first part, BASIC in the rest.
- **The disk ROM**, on machines with a drive.
- **From the MSX2 on, the sub-ROM**: more BIOS calls, and the BASIC statements that came with the MSX2.
- On MSX2+ and turbo R, ROMs for [FM music](fm-music.md) and [kanji](kanji.md), and on the turbo R one for MSX-DOS 2.

[This table](../variants.md#slot-maps) says which slot each is in on each machine. A machine with a drive has the same main ROM as one without.

## The main ROM

C-BIOS's own code comes first. BASIC goes from `$2B5C` (MSX1; a little higher on later machines) to `$7FFF`, and also fills three holes in C-BIOS's part.
It has no `AB` header at `$4000`: that is for cartridges and disk ROMs. The source is one program: [cbios/src/main.asm](../../cbios/src/main.asm) includes [basic/main.asm](../../basic/main.asm).
[Where BASIC sits](../basic-placement.md) has the sizes.

## Starting up

1. The BIOS sets up the hardware, shows the logo and starts BASIC.
2. BASIC sets up its memory, and then looks in every slot for ROMs that begin with `AB`. It calls the start address in their header, so cartridges and the disk ROM
   can put themselves on [hooks](extension-hooks.md) ([basic/initext.asm](../../basic/initext.asm)).
3. A disk that starts by itself gets its turn, or a BASIC program in a cartridge.
4. Otherwise BASIC shows its start-up text and `Ok`.

A reset does the same. What was in RAM is still there, but BASIC does not use it.

## Published addresses

A program may count on three things, and zerobas has them where every MSX has them: [the BIOS calls](../bios/index.md), [the work area](memory-map.md) and
[the hooks](extension-hooks.md). A BIOS call also returns the same registers as on the original, as far as they are documented or a program is known to need them.

Some programs also call addresses inside the original ROMs that were never published. zerobas has some of those. For example, `$0D12` reads the keyboard once, which two
tape games need. [This list](../game-internal-addresses.md) has the programs and the addresses.

## How Disk BASIC is connected

The main ROM knows the words of Disk BASIC, such as `FILES`, on every machine. When it meets one it calls a hook. The disk ROM has put a jump to its own code there. Without a disk ROM the
hook does nothing, and BASIC gives `Illegal function call`.

A jump on a hook is `F7`, the slot, the address (low byte first) and `C9`. Some of the hooks the disk ROM uses:

| Hook | Address | For |
|---|---|---|
| `H.DSKO`, `H.DSKF`, `H.DSKI` | `$FDEF`, `$FE12`, `$FE17` | `DSKO$`, `DSKF`, `DSKI$` |
| `H.NAME`, `H.KILL`, `H.COPY` | `$FDF9`, `$FDFE`, `$FE08` | `NAME`, `KILL`, `COPY` |
| `H.LSET`, `H.RSET`, `H.FIEL` | `$FE21`, `$FE26`, `$FE2B` | `LSET`, `RSET`, `FIELD` |
| `H.MKI$` to `H.CVD` | `$FE30`–`$FE49` | `MKI$`, `MKS$`, `MKD$`, `CVI`, `CVS`, `CVD` |
| `H.FILE` | `$FE7B` | `FILES`, `LFILES` |
| `H.ERRP` | `$FEFD` | the texts of errors 60 to 71 |
| `H.PHYD`, `H.FORM` | `$FFA7`, `$FFAC` | reading and writing sectors, formatting |

[The disk ROM's pages](../../disk/docs/README.md) have all of them. BASIC itself uses no hook: `PLAY` and the `ON ... GOSUB` traps are part of the BIOS's interrupt.

The disk ROM also has fixed addresses: the disk calls from `$4010`, "start BASIC" at `$4022`, and the ones that MSX-DOS calls.

## Differences from the reference

- Addresses inside the original ROMs that were never published: [some are there, most are not](../known-differences.md).
- Registers that a BIOS call is not documented to return can hold something else. No program is known to need them.

See also [the memory map](memory-map.md), [disk](disk.md) and [MSX-DOS](msx-dos.md).
