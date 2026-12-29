<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# What a disk ROM expects from the machine

A disk interface is a cartridge with its own ROM. The machine starts it once, and from then on it works from inside BASIC's memory and hooks. It was written for the
original BASIC, so it expects certain things at certain addresses. This page lists them, for writers of a BIOS or a BASIC. It was measured from outside, with a Philips NMS 1200 and a Sony HBD-F1
on a VG-8020, a CF-3300 and other machines.

## 1. The stack is below the memory it takes

A disk ROM takes memory by lowering `HIMEM` (`$FC4A`), and fills what it took. The machine must call its start address with the stack below that. On the VG-8020 the stack is just
below `$F0A0`.

Another cartridge can take memory too. BASIC then moves its file buffers, and must not have its own stack in their way.

## 2. BASIC's memory is laid out before cartridges start

The disk ROM reads these cells and makes them again under the new `HIMEM`:

| cell | rule | with `HIMEM` `$F380` |
|---|---|---|
| `MEMSIZ` `$F672` | `HIMEM` − `$218` | `$F168` |
| `STKTOP` `$F674` | `MEMSIZ` − 200 | `$F0A0` |
| `FILTAB` `$F860` | `MEMSIZ` + 2 | `$F16A` |
| `$F862` | `MEMSIZ` + `$0F` | `$F177` |
| `SAVSTK` `$F6B1` | `STKTOP` − 2 | `$F09E` |
| `FRETOP` `$F69B` | `MEMSIZ` | `$F168` |

## 3. BASIC calls H.RUNC

The disk ROM puts itself on `H.RUNC` (`$FECB`) and does the rest of its work at the first call: it takes the rest of its memory, asks the date, and starts MSX-DOS when there is a system
disk. BASIC calls `H.RUNC` once at the start, right after the cartridges, and after that:

| action | calls |
|---|---|
| `NEW`, `RUN`, a typed program line, a `DELETE` that deletes something | 1 |
| `RUN n`, `CLEAR`, `MAXFILES=n`, a direct statement, an error | 0 |

`H.RUNC` comes before `H.STKE` when a statement calls both.

`HIMEM` goes down in steps:

| | when the ROM starts | at `H.RUNC` | when Disk BASIC starts |
|---|---|---|---|
| CF-3300, zerobas | `$F195` | `$DF93` | `$DE77` |
| HBD-F1 on a VG-8020 | `$F196` | `$DF94` | `$DE78` |

MSX-DOS runs with the second value. After each step the first byte of BASIC's file buffers must be 0. BASIC closes every file that looks open, and with rubbish there it "closes" two
tape files, which takes ten seconds.

The drives have to work as soon as the disk ROM has started: a cartridge can use `H.STKE` to begin when the disk system is ready, and C-BIOS without BASIC calls that one first.

A cartridge that has taken `H.STKE` when BASIC starts, or that holds a BASIC program, goes before the disk: the disk ROM then starts nothing from the disk and asks no date, and on a turbo R
the Z80 stays on.

## 4. A routine for the start-up screen

Before MSX-DOS or the date question the disk ROM wants a clean text screen. It reads a word at `$7D2F` in the main ROM and calls that address. The routine there sets up the machine's own
start-up screen: `SCREEN 0` with 37 columns on European MSX1 machines, `SCREEN 1` on Japanese ones, and on MSX2 and up the screen the clock chip remembers.

## 5. The way into Disk BASIC

When MSX-DOS does not start, the disk ROM does not simply return from `H.RUNC`. It:

1. puts `RUN"AUTOEXEC.BAS` at `BUF` + 10, or `RUN` when there is no such file;
2. empties the program: the first three bytes from `TXTTAB` − 1 are 0;
3. sets `CURLIN` to `$FFFF` and `CNSDFG` to `$FF`, and the stack to `STKTOP`;
4. clears the screen with `CHR$(12)` and calls `$7D31` in the main ROM, which prints BASIC's title and leaves the memory layout alone;
5. prints its own line, `Disk BASIC version 1.0`;
6. switches the main ROM in and jumps to `$4173` with HL = `BUF` + 9. BASIC then runs the line at `BUF` + 10. It may be as long as the buffer: MSX-DOS 2's is longer than `RUN"AUTOEXEC.BAS`.

`$7D31` and `$4173` were never published, but they are the same on every machine measured. zerobas's main ROM has both, so another maker's disk interface works with it, and its own disk ROM uses them, so
it works on another maker's machine.

## In zerobas

BASIC's side is in [basic/files.asm](../../basic/files.asm) (`hrunc`), [basic/initext.asm](../../basic/initext.asm) and [basic/main.asm](../../basic/main.asm) (`mem_layout`). The disk ROM's side is in
[disk/init.asm](../../disk/init.asm) and [disk/kernel-errtext.asm](../../disk/kernel-errtext.asm), and on [its pages](../../disk/docs/overview/boot-and-init.md).
[The high RAM atlas](../ram-atlas.md) shows who writes what above `$C000`, and when.

The measurements: [the cells at the start](../../evidence/AE_nmshost_sysdata.out), [when `H.RUNC` is called](../../evidence/AE_hrunc_when.out), [the steps of `HIMEM`](../../evidence/AE_diskhost2_ref.out),
[the start-up screen on five machines](../../evidence/AE_dosref_msx1.out) and [the way into BASIC](../../evidence/AE_banner_handback_ref.out),
and [a long line and the layout](../../evidence/handoverline_probe.out).

## Not measured

- Disk interfaces other than the two above and the ones built into the machines.
- Whether the date question should follow the country of the machine.
