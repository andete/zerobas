<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Starting MSX-DOS 2

When the kernel is in place and there is a drive, [boot.asm](../boot.asm) looks for a system on A: before BASIC goes on.

```mermaid
flowchart TD
    A["sector 0 of A: to $C000"] --> B{"read, and first byte<br>EBh or E9h?"}
    B -- no --> Z["Disk BASIC"]
    B -- yes --> C["call $C01E, carry clear"]
    C --> D["our RAM in page 0"]
    D --> E{"A:\MSXDOS2.SYS?"}
    E -- yes --> F["loaded at $0100, jump there"]
    E -- no --> G["call $C01E, carry set:<br>an MSX-DOS 1 disk starts here"]
    G -- returns --> Z
```

Only the root of A: is looked at, as kernel 2.20 does ([dos2k_boot_probe.out](../../evidence/dos2k_boot_probe.out)). At both calls A = 0, DE = `$F368` and HL = `$F323`.
`HIMEM` is the kernel's lowest address during all this, and is put back for BASIC. `$F349` holds that address too: MSXDOS2.SYS places itself below it.

## What MSXDOS2.SYS finds

| | |
|---|---|
| Stack pointer | `$C1F8`, interrupts on |
| Segments | 3, 2, 1, 0 in pages 0 to 3; page 1 holds this ROM until `$F36B` is called |
| Page 0 | zeros, and the jumps below |
| `$F340` | 0 at the first start |
| `$F2FD` | the drive it was started from, 1 = A: |
| `$F2FE` | the address of the kernel's stack top; it calls `$F37A` with its stack there |
| `$F34B` | the kernel's lowest address: ASCII's file places itself by this cell, zerobas-dos's by `$F349`. This one is 0 until a disk is started, then both hold the same |
| `$F30E` | how the machine's country writes dates: bits 4-6 of `$002B` |

| Page 0 | Routine |
|---|---|
| `$000C`, `$0014` | RDSLT, WRSLT |
| `$001C`, `$0030` | CALSLT, CALLF |
| `$0024` | ENASLT |
| `$0038` | the interrupt: the main ROM's handler, with that ROM in page 0 |
| `$0040` | a few instructions that change the secondary slot register of a slot that is not in page 3 |

The routines behind the jumps are in page 3 ([slots.asm](../slots.asm), [resident.asm](../resident.asm)), so they can switch the other pages. An interrupt takes 8 bytes of the
program's stack, as on 2.20, and the end of the kernel's stack for the rest. ASCII's CHKDSK leaves little more room than that.

## The entries MSXDOS2.SYS uses

| Address | What it does |
|---|---|
| `$F37D` | a function call, as from Disk BASIC |
| `$F37A` | the same, for the calls a program makes at `$0005`. A program's end then goes to the routine whose address is in `$F302`, a disk error to the one in `$F300` |
| `$F36B` | RAM in page 1 |
| `$F368` | this ROM in page 1 |
| `$F371`, `$F374` | a character from and to the serial port; without a driver Ctrl-Z, and nothing |

### What is different at `$F37A`

A is always the error, also for the functions from CP/M, which at `$F37D` give their result there. Measured with a program of ours that makes the same calls at both
([dos2k_f37a_220.out](../../evidence/dos2k_f37a_220.out)):

| C | At `$F37A` | At `$F37D` |
|---|---|---|
| 0Eh | A = DBh when there is no such drive | A = the number of drives |
| 1Bh | C = the sectors of a cluster; A = DBh when there is no such drive | A = that number, or FFh; BC = 512 |
| 2Ah | C = the day of the week | A = the day |
| 2Bh, 2Dh | A = BEh or BDh for a bad date or time, and C = FFh | A = FFh |
| other functions below 2Fh | A = 0 | A = L |

MSXDOS2.SYS makes the published answers of `$0005` out of these. The functions 02h, 04h, 05h, 0Ah, 0Dh, 1Ah and 2Eh have no result; they leave HL = 0 at both.

### The disk error routine

The routine whose address is in `$F300` gets the same as [the published one](files.md#disk-errors), in other registers ([dos2k_f300_220.out](../../evidence/dos2k_f300_220.out)):

| Register | In |
|---|---|
| A | the error |
| A' | the DOS 1 code, odd when writing |
| B | the drive, 1 = A: |
| C | the flags: bit 0 writing, 1 better not ignored, 2 abort recommended, 3 DE is the sector |
| DE | the sector, or FFFFh |

It answers with C: 0 ignore, 1 try again, 2 abort.

### The version

COMMAND2.COM's `VER` reads the address of a text at `$4038` of this ROM. The text is `MSX-DOS kernel version 2.20` and a 0, or 2.31 on the turbo R ([versions.md](versions.md)).

The cells `$F2FD`, `$F2FE` and `$F34B` were found by changing them on our own kernel and looking where ASCII's file then goes ([dos2k_cells.out](../../evidence/dos2k_cells.out)).
`$F37A`, `$F300` and `$F302` are in no published document. Their addresses are measured ([dos2k_entry.out](../../evidence/dos2k_entry.out), [dos2k_vect.out](../../evidence/dos2k_vect.out)).

The command `BASIC` starts [Disk BASIC](disk-basic.md#the-start-and-the-way-to-msx-dos-and-back).

## Programs in programs

FORK keeps the handles of the parent. 2.20 goes 67 deep before its memory is full, and ours at most three less.

## Not there yet

- An AUX driver.

## MSX-DOS 1 on this kernel

A disk without MSXDOS2.SYS is started by its own boot sector: MSXDOS.SYS 1 and COMMAND.COM 1 run here as on kernel 2.20. MSXDOS.SYS 1 does not use `$F37D`. It puts this ROM in page 1
and calls a fixed address for each function ([the list](../../disk/docs/index-by-address.md)). Bank 3 of the ROM has them ([dos1sys.asm](../dos1sys.asm)), and it is in page 1 while the boot
sector's program runs.

| Address | What it does |
|---|---|
| one per function | what `$F37D` does with that function's number, and `$F306` = 0 |
| `$4030` | HL = the kernel's lowest address: MSXDOS.SYS places itself below it |
| `$402D` | A = this ROM's slot |
| `$4029` | the motors of every disk interface off: MTOFF in each slot of DRVTBL. Not for MSXDOS.SYS: programs call it, in the slot at `$F348`. A = 0, HL = `$FB29` ([dos2k_motor_220.out](../../evidence/dos2k_motor_220.out)) |
| `$4022` | the command `BASIC`: Disk BASIC 2, with the program that was named |
| `$4025` | the command `FORMAT`, with the questions of `CALL FORMAT` |
| `$50A9` | what is in the sector buffers goes to the disk; before every `A>` |
| `$535D` | the words for a program that was broken off: "*** Ctrl-C pressed", "*** Ctrl-STOP pressed", "*** Disk operation aborted" |
| `$F1C9` | in RAM: prints the text at DE, up to a `$` |

MSXDOS.SYS sets `$F306` before a call. A ROM that leaves it set makes a program get B and A in place of HL, so every entry with an answer in HL clears it; `$4030` and `$402D` do not.

One thing looks like a fault and is not, for 2.20 and 2.31 do it too: `COPY CON file` ends with "Disk error reading drive A" when the new file is closed. COMMAND.COM's file control block does
not have the disk's volume id then, and the kernel takes it for another disk. Ignore is the right answer.

Evidence: [the addresses](../../evidence/dos2k_entries_220.out), [the words for a break](../../evidence/dos2k_break_220.out), [the screen and the cells at the boot sector](../../evidence/dos2k_bootscr.out).
`make dos2-check-dos1` runs MSX-DOS 1 on 2.20 and on ours side by side.
