<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: verify=no reason="no example: MSX-DOS needs a system disk the example checker does not mount; the BDOS gates below cover it" -->

# MSX-DOS — booting DOS, the BDOS, and the way back to BASIC

> **Compared with the real machines:** MSX-DOS 1 starts from a system disk and serves its programs as on the CF-3300. The differences are listed
> [below](#differences-from-the-reference).

## Summary

MSX-DOS is the operating system for MSX machines with a disk drive. It lives on the disk,
not in ROM: `MSXDOS.SYS` is the system and `COMMAND.COM` the program that shows
the `A>` prompt. Insert a system disk and power on, and the
disk ROM loads MSX-DOS instead of starting BASIC. zerobas has the disk ROM; the two files are Microsoft's and not included.
[zerobas-dos](https://github.com/andete/zerobas-dos) has free ones.

A program under MSX-DOS asks for services, such as printing a character or opening
a file, by calling address `&H0005` with a function number
in register C. This is the BDOS. Much of
the work behind those calls is done by routines in the disk ROM.

This page is about MSX-DOS 1. zerobas also has MSX-DOS 2: built into the turbo R machines, and as a cartridge for an MSX2 or MSX2+ with a disk drive and 128 KB. It has
[its own pages](../../disk2/docs/README.md).

## How it works

### Booting a DOS disk

At power-on the disk ROM's `INIT` reads sector 0 of the disk to `&HC000`. If
its first byte is `&HEB` or `&HE9` (a boot sector), it calls the boot program
at `&HC01E` twice: first with the carry clear, then — after switching RAM
into page 0 and laying out the page-0 environment DOS needs — with the carry
set, which on a system disk loads `MSXDOS.SYS` and never returns. A data disk
returns, and BASIC starts as usual (MSX2 Technical Handbook, chapter 3).

A boot program of your own is entered at that second call
with `DE=&HF368` and `HL=&HF323`. A jump to `&H0000` goes on into the disk
system's BDOS with the program's `C` unchanged. The BDOS (through `&H0005` or
`&HF37D`) answers even after the program has switched RAM into page 1. And an
inter-slot call (`RST &H30`) to a slot number marked "expanded" whose slot is not
expanded runs the code where it is, without switching slots.

`MSXDOS.SYS` then loads `COMMAND.COM`, which prints, in order,
`MSX-DOS version 1.03`, `Copyright 1984 by Microsoft`,
`COMMAND version 1.08` (or another version), `Current date is Sun 84-01-01` and
`Enter new date:`, and after the date the `A>` prompt. With an
`AUTOEXEC.BAT` on the disk it runs that file instead of asking for the date.

MSX-DOS uses a work area at `&HF100`–`&HF3FF` that the disk ROM fills, and calls
the disk ROM at fixed addresses. Both are described on [the disk ROM's pages](../../disk/docs/README.md).

### The BDOS: functions through `&H0005`

C holds the function number; DE points at a file control block (FCB), a
buffer or a string; the answer comes back in A (and HL, BC for some). These
are the functions of MSX-DOS 1. Each has [its own page](../../disk/docs/README.md).

| group | functions (`C`) |
|---|---|
| console | `&H00` end program, `&H01` read a key with echo, `&H02` print a character (in E), `&H06` direct console I/O, `&H07` / `&H08` read a key without echo, `&H09` print a `$`-terminated string, `&H0A` read a line, `&H0B` is a key waiting, `&H0C` version (`A=&H22`) |
| printer | `&H05` print a character on the printer (through the BIOS printer routine) |
| drives | `&H0D` reset (the transfer address back to `&H0080`), `&H0E` select a drive, `&H18` logged-in drives, `&H19` current drive, `&H1A` set the transfer address, `&H1B` free space, `&H2E` verify flag |
| files | `&H0F` open, `&H10` close, `&H11` / `&H12` search the directory, `&H13` delete, `&H14` / `&H15` read / write the next record, `&H16` create, `&H17` rename, `&H21` / `&H22` read / write a random record, `&H23` file size, `&H24` set the random record, `&H26` / `&H27` write / read a block of records |
| sectors | `&H2F` / `&H30` read / write absolute sectors |
| date and time | `&H2A` / `&H2B` get / set the date, `&H2C` / `&H2D` get / set the time |
| auxiliary | `&H03` / `&H04` in and out: nothing is connected |

Some details a program can see:

- **The date** is kept as a day count since 1980-01-01 at `&HF33B`: 1461
  (1984-01-01) from power-on without a clock chip. `&H2B` checks the date (an
  impossible one returns `A=&HFF` and changes nothing; years 1980–2099 are
  accepted); `&H2A` also returns the day of the week; every file written
  under DOS is stamped with it, and `&H10` re-dates a file that was written
  while open.
- **The time** is always zero on a machine without a clock chip, and `&H2D` does not change it there.
- **The verify flag** makes the disk ROM read back what it has written, and report an error when that fails. Writing then takes about twice as long. `VERIFY ON` and `VERIFY OFF` in MSX-DOS set it. It is on from the start on the MSX2+ and turbo R, off on the MSX1 and MSX2.
- **The free space** of `&H1B` is what `DIR` prints at the end of a listing.

### MSX-DOS from BASIC: `&HF37D`

The jump at `&HF37D` goes to the same functions, so machine code called from Disk BASIC can use them too, and so can the boot program of a disk. A routine called with `USR`
finds them the same way: the jump switches the disk ROM in and out again.

A program may switch RAM into `&H4000`–`&H7FFF`, where the disk ROM is, and have a file read into it. The bytes then go to that RAM. An MSX-DOS program always has RAM there: MSX-DOS
switches the disk ROM in for its own calls only.

The slot routines at the bottom of memory work under MSX-DOS as well: read or write a byte in
another slot (`&H000C`, `&H0014`), call into one (`&H001C`, and `RST &H30`), or switch one in (`&H0024`).

### From BASIC to DOS and back

- **`CALL SYSTEM`** (or `_SYSTEM`) leaves Disk BASIC for MSX-DOS. It closes every open file and goes
  straight to `A>`, with no banner, no date
  question and no `AUTOEXEC.BAT`. `MSXDOS.SYS` and
  `COMMAND.COM` are read from the disk again, so the system disk must be in
  the drive.

  It works only when the machine started MSX-DOS first; otherwise it is `Illegal
  function call`. The byte at `&HF346` says so: after starting straight into BASIC, `POKE &HF346,1` with a system disk in the
  drive makes `CALL SYSTEM` start MSX-DOS. Anything after the name is a `Syntax error`.
- **`A>BASIC`** starts Disk BASIC as at power-on, with the date that MSX-DOS had, so a program you `SAVE` carries it.
- **`&HF368` and `&HF36B`** switch the disk ROM or RAM into page 1 for an MSX-DOS program. In BASIC they do nothing.

### `AUTOEXEC.BAT` and `AUTOEXEC.BAS`

- **`AUTOEXEC.BAT`** is run by `COMMAND.COM` when MSX-DOS starts from power-on.
- **`AUTOEXEC.BAS`** is run by Disk BASIC when MSX-DOS does not start: exactly that name, anywhere in the directory. On a system disk it is not run.

## Differences from the reference

- **`CALL SYSTEM` with `MSXDOS.SYS` deleted**, on a disk that a CF-3300 formatted: that machine says `Boot
  error` / `Press any key for retry`, again and again; zerobas starts Disk BASIC again. With zerobas-dos's disk both say `Syntax error`.
- **`CALL SYSTEM` with no disk in the drive**: the originals start Disk BASIC again, and the program in memory is gone;
  zerobas answers `Syntax error` and keeps the program.
- **A block write of zero records before the end of a file** (`&H26` with
  HL=0, which shrinks it): zerobas frees the rest of
  the file and closes it; on the CF-3300 closing it fails.

What differs in a single function is on [that function's page](../../disk/docs/overview/differences.md).

Not measured: MSX-DOS using drive `B:` on a machine with one drive.

## In zerobas

The start is `boot_disk` in [disk/init.asm](../../disk/init.asm). The functions are in
[disk/kernel.asm](../../disk/kernel.asm) and the `disk/kernel-*.asm` files beside it,
[disk/fat.asm](../../disk/fat.asm) and
[disk/runtime.asm](../../disk/runtime.asm), many of them at a fixed address, because `MSXDOS.SYS` calls them there.

It was all found from outside, from the registers, the memory and the screens of the running machines. `MSXDOS.SYS`,
`COMMAND.COM` and the original disk ROMs were never disassembled.

The tests run programs of our own under MSX-DOS, on the CF-3300 with its own disk ROM and with ours: `make bdos-acceptance dosbasic-acceptance dosmode-acceptance callsystem-acceptance dosdate-acceptance strout-acceptance wrblkalt-acceptance
bdosunop-acceptance`.

## Related pages

[Disk](disk.md), [files and devices](files-and-devices.md),
[ROM layout](rom-layout.md), [memory map](memory-map.md),
[errors](errors.md); keyword pages [`FILES`](../keywords/FILES.md),
[`SAVE`](../keywords/SAVE.md), [`DSKF`](../keywords/DSKF.md).
