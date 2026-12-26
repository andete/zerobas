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

Only the root of A: is looked at, as kernel 2.20 does ([dos2k_boot_probe.out](../../evidence/dos2k_boot_probe.out)). At both calls DE = `$F368` and HL = `$F323`.
`HIMEM` is the kernel's lowest address during all this, and is put back for BASIC. `$F349` holds that address too: MSXDOS2.SYS places itself below it.

## What MSXDOS2.SYS finds

| | |
|---|---|
| Stack pointer | `$C1F8`, interrupts on |
| Segments | 3, 2, 1, 0 in pages 0 to 3; page 1 holds this ROM until `$F36B` is called |
| Page 0 | zeros, and the jumps below |
| `$F340` | 0 at the first start |

| Page 0 | Routine |
|---|---|
| `$000C`, `$0014` | RDSLT, WRSLT |
| `$001C`, `$0030` | CALSLT, CALLF |
| `$0024` | ENASLT |
| `$0038` | the interrupt: the main ROM's handler, with that ROM in page 0 |
| `$0040` | a few instructions that change the secondary slot register of a slot that is not in page 3 |

The routines behind the jumps are in page 3 ([slots.asm](../slots.asm), [resident.asm](../resident.asm)), so they can switch the other pages. The interrupt takes the kernel's
stack when the program's own lies in page 0.

## The entries MSXDOS2.SYS uses

| Address | What it does |
|---|---|
| `$F37D` | a function call, as from Disk BASIC |
| `$F37A` | the same, for the calls a program makes at `$0005`. A program's end then goes to the routine whose address is in `$F302`, a disk error to the one in `$F300` |
| `$F36B` | RAM in page 1 |
| `$F368` | this ROM in page 1 |
| `$F371`, `$F374` | a character from and to the serial port; without a driver Ctrl-Z, and nothing |

`$F37A`, `$F300` and `$F302` are in no published document. Their addresses are measured ([dos2k_entry.out](../../evidence/dos2k_entry.out), [dos2k_vect.out](../../evidence/dos2k_vect.out)).

## Programs in programs

FORK keeps the handles of the parent. 2.20 goes 67 deep before its memory is full; ours goes 18 deep.

## Not there yet

- Back to BASIC: an MSX-DOS 1 disk that finds no system, and the command `BASIC`, start the machine again.
- An AUX driver, `$F24F`'s prompt for the second drive letter of one mechanism.
