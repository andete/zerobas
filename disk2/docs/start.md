<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The start

The ROM needs a memory mapper of 128 KB or more, in any slot, and no disk ROM before it that wants to be alone. Otherwise it changes nothing.

## The primary mapper

The largest mapper becomes the primary one: the kernel is in it, and so are pages 0 to 3 from then on. Of two equally large ones it is the one in the lowest slot. The others are used as well, three of them at most, for programs and the RAM disk.

- When page 3 is in another slot at the start, pages 2 and 3 are copied to segments 1 and 0 of the primary mapper, the stack with them. A machine with 64 KB inside starts DOS 2 this way with a larger cartridge.
- Every mapper besides the primary one takes 8 bytes of page 3, for its entry in the [variable table](mapper-support.md). `HIMEM`, `$F349` and the free memory are lower by as much.
- On a turbo R the machine's own memory stays the primary one, however large the cartridge is. On an MSX1, where 2.20 does not run, it is the mapper that holds page 3.

Measured on 2.20 with 17 combinations of machine and cartridges ([dos2k_primary_220.out](../../evidence/dos2k_primary_220.out)); ours gives the same (`make dos2-check-primary`), and MSX-DOS 2's sessions run as recorded with the kernel moved (`make dos2-check-moved dos2-check-larger`). For the turbo R: [dos2k_map_230_two.out](../../evidence/dos2k_map_230_two.out).

```mermaid
flowchart TD
    A["ROM scan: INIT ($4002)"] --> B{"DEVICE below 80h and<br>a mapper with 8 segments or more?"}
    B -- no --> C["return: no DOS 2"]
    B -- yes --> D["DEVICE = 0: HIMEM down to $F1C9, DEVICE = 1<br>always: $F313 = 22h (23h in 2.31), $F318 = 0, EXTBIO valid (HOKVLD bit 0),<br>H.RUNC = ours"]
    D --> E["the other ROMs' INIT:<br>a disk ROM adds its drives to DRVTBL"]
    E --> F["BASIC's first H.RUNC"]
    F --> G["H.RUNC given back, DEVICE = 0, HIMEM down again<br>pages 2 and 3 to the largest mapper<br>page-3 part, jump table and variable table written<br>kernel copied to its segment"]
    G --> H["F37D, EXTBIO, DISKVECT, BREAKVECT, RAMAD0-3, MASTER set"]
    H --> I["the former H.RUNC, then BASIC"]
```

## On a turbo R

As kernels 2.30 and 2.31, ours has a DOS 1 mode there: it steps aside, and the disk ROM behind it starts as the only one, with Disk BASIC 1 or MSX-DOS 1. Without that mode an MSX-DOS 1 disk starts too, on this kernel: [msx-dos.md](msx-dos.md#msx-dos-1-on-this-kernel).

```mermaid
flowchart TD
    A["INIT"] --> K{"the key 1 held?"}
    K -- yes --> D1["DOS 1 mode, on the Z80"]
    K -- no --> S["the first H.RUNC"]
    S --> P{"a BASIC program<br>in a cartridge?"}
    P -- yes --> D1
    P -- no --> B{"a disk whose boot sector begins with<br>EBh or E9h, without VOL_ID at 20h?"}
    B -- yes --> D1
    B -- no --> D2["the R800 in DRAM mode, then DOS 2"]
```

- No disk, a disk that is not formatted, or a boot sector that begins with something else: DOS 2.
- To step aside after INIT, our ROM gives back `HIMEM`, the stack, `H.TIMI` and `DRVTBL`, and calls the INIT of every ROM with drives again, in the same order.
- With a disk interface in slot 1 or 2, that ROM comes before ours. Our INIT then looks at the disk itself, and for DOS 1 returns without having changed anything.
  All drives take part, as on an FS-A1GT: with a Philips NMS 1200 and a Sony HBD-F1 they are A:, C: and, inside, E:.
- Under DOS 2 every call that uses the disk runs on the Z80: the kernel's, a format, and BASIC's `PHYDIO`. The processor from before the call comes back after it; the turbo light does not change. On the R800 some drivers fail: a Philips NMS 1200 then answers "Disk offline".

- A boot sector may go back to BASIC through `$4022`. That runs the ROM scan again, with `H.TIMI` and the stack as they were. INIT then drops a timer hook of a ROM that
  comes later in the scan, and puts `STKTOP` just above the stack.

2.20 has no DOS 1 mode, and ours has none on an MSX2 or MSX2+.

Evidence: [dos2k_boot_probe.out](../../evidence/dos2k_boot_probe.out), [trbasiccpu.out](../../evidence/trbasiccpu.out); `make dos2-check-turbor` compares ours with them, looks at the processor at every driver call, and starts DOS 1 mode with more disk ROMs.

## Keys held at the start

| Key | |
|---|---|
| SHIFT | no disk ROM takes part: INIT stores FFh in DEVICE, and the ones after it stay out; a beep says that the key was seen |
| CTRL | one mechanism is one drive |
| 1 | DOS 1 mode, on a turbo R |

## Beside other disk ROMs

The MSX-DOS 2 ROM is the master, wherever it is; of two, [the one with the higher version](#beside-another-msx-dos-2-kernel). The others only lend their drivers. Without it the first disk ROM is the master. The cell DEVICE (`$FD99`) tells them apart, measured with a cartridge of our own that leaves
values behind ([dos2k_slave_which.out](../../evidence/dos2k_slave_which.out)):

| DEVICE when a disk ROM starts | The disk ROMs of the NMS 8250 and the HB-F700P |
|---|---|
| 0 | the ROM is the master and claims `H.RUNC` |
| 1-7Fh | it adds its drives and its slot to DRVTBL (`$FB21`), takes some memory below `HIMEM`, and adds 1 to DEVICE |
| 80h-FFh | it does nothing |

**Behind another disk ROM** kernel 2.20 takes over, and so does ours ([dos2k_slave_late_220.out](../../evidence/dos2k_slave_late_220.out)). At INIT it does not count
itself, takes no memory and leaves DRVTBL as it is, but it claims `H.RUNC`: the first ROM's own start never runs. That ROM keeps A: and B:. It stays out when DEVICE is 80h or
more, or when the first ROM is a kernel of its own version or a newer one. zerobas's `disk.rom` leaves 1 there, so behind it the kernel takes over as well.

DRVINT (`$FB29`) has three bytes per disk ROM: the slot and the address of the timer routine it found in `H.TIMI`. The ROMs count the kernel's as number 0 when it came first. At `H.RUNC`
the kernel then moves the table one entry down, so that its numbers are those of DRVTBL.

### Beside another MSX-DOS 2 kernel

A kernel writes its version to `$F313` at INIT: `22h` for 2.20 and `23h` for 2.31. A second one compares it with its own:

| `$F313` when the second kernel starts | 2.20 | 2.31 |
|---|---|---|
| below `22h` | takes over | takes over |
| `22h` | gives way | takes over |
| `23h` or higher | gives way | gives way |

Giving way means that it returns from INIT and changes nothing. Ours does the same ([kernelyield_probe.out](../../evidence/kernelyield_probe.out)). So an MSX-DOS 2 cartridge in a turbo R leaves the built-in kernel in charge, in either order of the slots.

Nextor works by the same rule. It writes `99h` to `$F313` and its own version to `$F318`, and as the second kernel it takes over when `$F318` holds less than `30h`. It also counts on zeros in other cells. With other values in `$F319`-`$F31C`, Nextor 3.0.1 hangs after "Driver initialization OK"; with other values in `$F2EF` and `$F2FD`, Nextor 2.1.1 goes to BASIC and does not start from the disk. So our kernel clears `$F2EF`-`$F31C` at INIT. Both versions then start beside it in either order, in openMSX.

**The limit is eight drives, A: to H:, from four disk ROMs** ([dos2k_eight_220.out](../../evidence/dos2k_eight_220.out), with two slot expanders). DRVTBL has room for
no more, and a fifth ROM is left out. With all eight letters in use H: is a disk drive: there is no RAM disk, and `CALL RAMDISK(100)` answers "RAM disk already exists". Without a DOS 2 ROM the memory is the
limit: the original disk ROMs keep more of it per drive, and with the fourth interface an NMS 8250 stops at "No enough memory" ([dos2k_eight_dos1.out](../../evidence/dos2k_eight_dos1.out)).

**The start drive** is the first drive of a disk ROM, in DRVTBL's order: the first of those with a readable disk whose boot sector begins with EBh or E9h, else A:
([dos2k_startdrive_220.out](../../evidence/dos2k_startdrive_220.out)). On an NMS 8255 with one more interface in a lower slot these are A: and C:.

**The screen.** Before the boot sector gets the machine, the kernel calls the main ROM's start-up screen, the routine whose address stands at `$7D2F` there. So MSX-DOS 2
starts in the screen that `SET SCREEN` has stored in the clock chip, with its width and colours: 80 columns, for example. A Japanese machine with nothing stored starts in
SCREEN 1. What the boot sector does to the screen stays for MSXDOS2.SYS, and `CALL SYSTEM` keeps the text screen that BASIC had
([dos2k_screen.out](../../evidence/dos2k_screen.out)).

What such a ROM expects from its master:

- `EXTBIO` and the two calls behind it, DISINT (`$FFCF`) and ENAINT (`$FFD4`), can be called: a RET each.
- `$F365` holds `IN A,($A8)` and `RET`.
- The stack lies just below `STKTOP`. The ROM moves the stack, with BASIC's file buffers and string space, when it lowers `HIMEM`; so does ours.
- The disk hooks `$F24F`-`$F2B7` hold RET. A driver calls `$F24F` for the prompt "Insert disk for drive B:". See [the prompt](drives.md#one-mechanism-two-letters).
- `$F34D` holds the address of a buffer of 512 bytes in page 3, `$F36E` a block copy with RAM in page 1, `$F36B` a routine that puts RAM there.
- `$F313` holds the kernel's version, `22h` or `23h`. `disk.rom` recognises a DOS 2 kernel by it: as the first disk ROM it puts 0 there itself.
- Every driver entry is called with interrupts off, DSKCHG with carry set. The NMS 8250's driver counts its motor down in the interrupt: with interrupts on, that can happen in the middle of a transfer.
- `SLTTBL` (`$FCC5`-`$FCC8`) always equals the secondary slot registers. That driver finds its memory by it.
- `$F33F` is not 0 when one mechanism may act as two drives. Ours stores 0 only while CTRL is held.

At `H.RUNC` our own page-3 part goes below what those ROMs took. Every address in it, except those from `$F1C9` up, is lower by the same amount; kernel 2.20 does the same
([dos2k_slave_hbf700p_220.out](../../evidence/dos2k_slave_hbf700p_220.out)). [build.py](../build.py) finds the words to adjust by assembling twice.

`disk.rom`, zerobas's own disk ROM, follows the same table: see [As the second disk ROM](../../disk/docs/overview/boot-and-init.md#as-the-second-disk-rom).

The kernel waits for `H.RUNC` because a ROM or the BIOS may still use the highest segments before it: a turbo R copies its ROMs there.

## The ROM

| Bank | Content | Source |
|---|---|---|
| 0 | header, INIT, start; the image of the page-3 part | [rom.asm](../rom.asm), [resident.asm](../resident.asm) |
| 1 | the kernel | [kernel.asm](../kernel.asm) and what it includes |
| 2 | Disk BASIC | [basic.asm](../basic.asm) and what it includes |
| 3 | the addresses that MSX-DOS 1 calls ([msx-dos.md](msx-dos.md#msx-dos-1-on-this-kernel)) | [dos1sys.asm](../dos1sys.asm) |

A write to `$7FF0` selects the bank in page 1. Bank 0 is there except while bank 1 is copied, while Disk BASIC works, and while a boot sector's program and MSX-DOS 1
run: that is bank 3. Banks 0, 2 and 3 begin with the same bytes ([common.asm](../common.asm)), so the entries of the disk ROM are there in each.

## Segments of the mapper

| Segment | Use |
|---|---|
| 0-3 | the basic 64 KB: pages 3, 2, 1, 0 |
| the highest | the kernel's code, in page 0 during a call |
| the one below | the kernel's data, in page 2 during a call |

On a turbo R the last four segments are left alone, and these two come below them.

## Page 3

When no other ROM took memory:

| Address | Content |
|---|---|
| `$E827` | the slot routines for MSX-DOS's page 0 |
| `$E980`-`$E9FF` | the buffer between the caller's memory and the kernel's |
| `$EA00`-`$EB62` | the kernel's stack |
| `$EB63` | the page-3 part: calls, interrupt, BIOS calls, mapper routines |
| `$EFAA` | the mapper variable table; it ends at `$EFB2` |
| `$EFB4` | the disk transfer area at the start |
| `$F200` | the mapper jump table |

`HIMEM`, the two tables and the transfer area and the stack are where kernel 2.20 has them
([dos2k_devices_220.out](../../evidence/dos2k_devices_220.out), [dos2k_map_220_zb.out](../../evidence/dos2k_map_220_zb.out)). What lies between is seen by no program. On an NMS 8250 all of
it lies 32h lower, below the memory of that machine's disk ROM.

## During a call

`$F37D` keeps the caller's slots, puts the two kernel segments in pages 0 and 2 and runs the kernel on its own stack. Every BIOS call, every interrupt and every copy from or to
the caller's memory first puts the caller's slots and segments back, so a program's interrupt hook sees its own memory. IX and IY are kept, the alternate registers too.
