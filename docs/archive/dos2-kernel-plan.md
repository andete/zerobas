<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The MSX-DOS 2 kernel ROM: plan

Steps 1 to 9 of the [order of work](#order-of-work) are done and in main; it is part of the first BASIC release.

zerobas writes the **kernel ROM**. [zerobas-dos](https://github.com/andete/zerobas-dos) writes the two files on the disk,
MSXDOS2.SYS and COMMAND2.COM.

## Decided (Joost, 2026-12-26)

- The kernel may be started now, beside the BASIC release.
- References: kernel 2.20 (ASCII's cartridge) first, because the published specifications describe it; then 2.30 (FS-A1ST) and
  2.31 (FS-A1GT).
- It needs an MSX2 or later with at least 128 KB of mapped RAM.
- Not in scope: FAT16, hard disks, other floppy controllers than the ones we have.
- What the kernel and MSXDOS2.SYS ask of each other is measured by zerobas-dos. Its results are used here, not measured again.
- **ROM**: 64 KB, 16 KB banks in page 1, switched at `$7FF0`.
- **Machines**: a separate DOS 2 ROM without a floppy driver beside the present `disk.rom`, as a cartridge on MSX2 and MSX2+, built in on the turbo R.
- **Memory**: our buffers and work area in page 3 lie where the reference has them.
- **`disk.rom`** is also a second disk ROM: behind an MSX-DOS 2 kernel, and behind another disk ROM of version 1.
- **System Specification 2.00** is an allowed source ([allowed-sources.md](../allowed-sources.md)).
- **Full compatibility from the start**: ASCII's own MSXDOS2.SYS and COMMAND2.COM must run on our kernel, not only zerobas-dos's files.

## Sources

| Short name | What | Used for |
|---|---|---|
| **Functions** | MSX-DOS 2.20 Function Specification | every call 00h to 70h |
| **Program** | MSX-DOS 2.20 Program Interface Specification | page 0, mapper routines, file handles, FIB, FCB, environment items, error codes |
| **System** | MSX-DOS 2 System Specification **2.00** (ASCII, 1986) | start-up, the two environments, disk errors, the driver interface, the boot sector |
| **Commands** | MSX-DOS 2.20 Command Specification | valid file name characters, `BASIC`, `RAMDISK`, chapter 10: Disk BASIC 2.0 |
| ECMA-107 | FAT12 | the disk |
| measuring | published calls, cells and screens on the three kernels | everything else |

No source code or disassembly of the kernel, of COMMAND2 or of Nextor is used, and none is opened. In DOS 2 part of the system runs from RAM,
so a probe checks the mapper segment as well as the slot before it reads memory.

System is older than any kernel we compare with. **Two of its statements already differ from what we measured** (section c), so each
statement taken from it gets a check on 2.20.

## First measurements

[dos2k_start_probe.out](../../evidence/dos2k_start_probe.out), made by [dos2k_start_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/dos2k_start_probe.py): typed lines in,
the text screen out; two runs were identical.

| Kernel and machine | In the drive | What starts |
|---|---|---|
| 2.20 beside the Sony HB-F700P's or the NMS 8250's own DOS 1 disk ROM | nothing, or an empty disk | Disk BASIC 2.01, with `CALL RAMDISK`, drive H: and files on A: |
| 2.20, NMS 8250 | an MSX-DOS 1 disk (zerobas-dos 1.0.x) | MSXDOS.SYS prints its line, then nothing more by the last look, 33 s after power-on |
| 2.30 and 2.31, turbo R | nothing | Disk BASIC **2.01** |
| 2.30 and 2.31, turbo R | an empty disk, also with `VOL_ID` at offset 40h of its boot sector | Disk BASIC **1.0**: no `CALL RAMDISK`, no drive H: |
| 2.30 and 2.31, turbo R | the MSX-DOS 1 disk | MSX-DOS 1, up to `A>` |
| 2.20, zerobas's MSX2 without a disk ROM | nothing | Disk BASIC 2.01, and `CALL RAMDISK` works |
| 2.20, zerobas's MSX2 with our `disk.rom` | an empty disk | before step 5 **our** Disk BASIC 1.0, the cartridge pushed aside; now Disk BASIC 2.01 |

What follows from it:

1. The turbo R chooses between DOS 2 and DOS 1 at start-up, and the disk in the drive matters: `VOL_ID` at offset 20h decides (section (e)).
2. Our BASIC can already carry a Disk BASIC 2 as far as this shows: ASCII's cartridge starts on it.
3. A DOS 1 disk ROM steps back when the cartridge came first, as System 2.1 says old ROMs do. `disk.rom` does so since step 5.

## What the kernel must offer

### (a) The function calls

92 functions: 43 old ones (00h to 1Bh, 21h to 24h, 26h to 28h, 2Ah to 31h) and 49 new ones (40h to 70h). Two entries: `$F37D` in the Disk BASIC
environment, from the ROM; `$0005` under MSX-DOS 2, from MSXDOS2.SYS.

| Group | Functions | Published | To measure |
|---|---|---|---|
| Console and devices | 01h-0Bh, 4Bh, 70h | registers, control keys, redirection | exact echo, the line editor and its 256-byte history, CON in binary mode |
| System | 00h, 0Ch, 0Dh, 57h, 58h, 5Fh, 62h, 65h, 66h, 69h, 6Eh, 6Fh | registers, error codes, messages | what the calls leave in the other registers; buffer counts |
| Drives and sectors | 0Eh, 18h, 19h, 1Ah, 1Bh, 2Eh-31h, 67h, 6Ah | registers, the 32-byte parameter block | 1Bh's pointers; formatting texts; ASSIGN's edge cases |
| FCB files | 0Fh-17h, 21h-24h, 26h-28h | the FCB, with its volume id at +14h | the eight internal bytes (+18h); error order |
| Date and time | 2Ah-2Dh | all | behaviour without a clock chip |
| Handles | 43h-4Ah, 4Ch, 52h-56h | registers, modes, errors | error order when two apply; short reads |
| Directories and names | 40h-42h, 4Dh-51h, 59h-5Eh | FIB bytes 0 to 25, attributes, parse flags | wildcard edge cases, order of entries, 5Eh after other calls |
| Processes | 60h, 61h, 63h, 64h | registers, error codes | process numbers. 63h and 64h exist at `$0005` only |
| Environment | 6Bh-6Dh | names, lengths, errors | names in capitals, order, room for how many |
| RAM disk | 68h | sizes, errors | geometry: free space for each size |

Rules for a call at `$F37D` (System 2.3.1), which our tests must keep as well:

- no parameter and no stack in page 1; a disk transfer address or an environment string is always taken from mapped RAM;
- a `DISKVECT` routine must exist before any call that can reach a disk;
- System says every register is lost. Program says for `$0005` that the alternate registers and usually IX and IY survive. We measure
  `$F37D`, and give the same.

### (b) Mapper support

| | |
|---|---|
| Published (Program 5) | `HOKVLD` `$FB20` bit 0; `EXTBIO` `$FFCA` with D = 4, E = 1 (the variable table) and E = 2 (the jump table); the 8-byte table entries; 16 routines with their registers; which mapper becomes the primary one; user segments from the bottom, system segments from the top |
| Measured by zerobas-dos | the jump table is at `$F200` on all three kernels; the variable table moves (`$EF78`, `$EF66`, ...); 6 segments kept on 2.20, 10 on the turbo Rs |
| Recorded | 83 calls of the 16 routines and `EXTBIO`, by [dos2map.py](../../probes/dos2/dos2map.py): [2.20](../../evidence/dos2k_map_220.out), [2.30](../../evidence/dos2k_map_230.out), [2.31](../../evidence/dos2k_map_231.out), and [2.20](../../evidence/dos2k_map_220_two.out) and [2.30](../../evidence/dos2k_map_230_two.out) with a 1 MB mapper in a cartridge slot |

What the records add to the published text:

- **Primary mapper:** on the NMS 8250 the larger cartridge becomes the primary one; the FS-A1ST keeps its internal mapper although the cartridge is larger.
- **Interrupts:** `RD_SEG`, `WR_SEG` and `EXTBIO` return with interrupts off; `ALL_SEG` and `FRE_SEG` with interrupts on, also when they were off; the others leave them alone.
- **Segments:** user segments come from the bottom, system segments from the top. `A` = 2 counts as a system segment. `FRE_SEG` also frees segments of the basic 64 KB.
- **Errors:** carry on a full mapper, a slot without a mapper, a segment that is free or not there. `PUT_Pn` checks nothing and `GET_Pn` gives back what was put.

This part needs no disk and no BASIC, so it is a good early piece with a complete test.

### (c) Start-up and MSXDOS2.SYS

| | |
|---|---|
| Published (System 2.1, 2.2) | the first disk ROM becomes the master, the others are used for their drivers only; memory is claimed by lowering `HIMEM`; two segments for the kernel; the boot sector is copied to `$C000` and called at `$C01E` with carry clear if its first byte is EBh or E9h; MSXDOS2.SYS is looked for on the boot drive, then on every drive, loaded at `$0100` and jumped to |
| Measured by zerobas-dos | everything MSXDOS2.SYS finds: registers, SP = `$C1F8`, segments 3, 2, 1, 0, page 0's six entries, `HIMEM` |
| Recorded | [dos2k_boot_probe.out](../../evidence/dos2k_boot_probe.out), by [dos2k_boot_probe.py](../../evidence/dos2k_boot_probe.py): one change at a time to an empty disk, and keys held |
| To measure | how a second disk ROM knows it is second; what happens with a cartridge that has set `H.STKE` or holds a BASIC program |

Where a measurement differs from System 2.00:

- **The boot sector is called twice**, on all three kernels: with carry clear, and, when no MSXDOS2.SYS was started, again with carry set. System 2.00 says
  never with carry set. That second call is how an MSX-DOS 1 disk gets started. At both calls DE = `$F368`, HL = `$F323`; SP = `$C1FC`, then `$C1FE`.
- **MSXDOS2.SYS is looked for on the first drive of each disk ROM only** ([dos2k_startdrive_220.out](../../evidence/dos2k_startdrive_220.out)). With the file on B: alone, a
  two-drive machine with 2.20 starts Disk BASIC, with an empty disk in A: and with none; `FILES"B:"` shows the file. System 2.00 says every drive is tried.
- **`VOL_ID` counts at offset 20h**, not at 40h as in System 3.7 (section (e)).
- A disk whose first byte is not `$EB` does not start MSXDOS2.SYS either; it starts Disk BASIC 2.01. (`$E9` was not tried.)
- Keys: SHIFT leaves out all disk ROMs. CTRL starts normally, with 21 bytes more free on the turbo R.
- It describes no DOS 1 mode. The turbo Rs have one.

**What makes a stand-in MSXDOS2.SYS and the original COMMAND2.COM run is published**: zerobas-dos ran them on all three kernels through
`$F37D`, `EXTBIO`, `DISKVECT` (`$F323`) and `BREAKVECT` (`$F325`) only. The original MSXDOS2.SYS also calls the kernel at entries that no
document names (`KDSK_VECT` and `KAB_VECT` are named, without an address). Ours must have them too, so their addresses and registers are needed before the
kernel's memory layout is fixed. zerobas-dos did not need them; Joost let us measure them here ("Yes, measure it", 2026-12-26: the address and the registers of
each entry). [dos2k_entry.out](../../evidence/dos2k_entry.out), by [dos2entry.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/probes/dos2/dos2entry.py): the original pairs 2.20 / 2.20, 2.30 / 2.30 and
2.30 / 2.31 (MSXDOS2.SYS / COMMAND2.COM) on each of the three kernels, two runs the same.

| Address | When | Registers |
|---|---|---|
| `$F37D` | while MSXDOS2.SYS starts: 02h and 6Fh | C = the function |
| `$F36B` | once at the start and once after our test program ended, from the same place | at the start page 1 is not RAM yet on the 2.20 machine |
| `$F37A` | **every function call seen after that** (62 to 63 different ones) | C = the function, the others as the call has them; strings already in a page-3 buffer; pages 0-3 are the program's own segments, all four in RAM; the stack is above HIMEM (`$EB19`-`$EB23` on 2.20) |
| `$FFCA` (EXTBIO) | after a disk error | D = `$11`, E = 0 |
| `$F1FA` | at a program's end and at a disk error, with the **kernel's** segment in page 0; HL = the return address | HL is what MSXDOS2.SYS put in `$F302` or `$F300` (below), so most likely the kernel on its way into it, not an entry |

- The addresses are the same on the three kernels and for all the pairs. MSXDOS2.SYS never writes page 0's mapper port itself: `$F37A` is where the paging happens.
- `$F36B` and `$F37A` are in the table that ends at `$F37D`, of which our DOS 1 ROM already fills `$F368` and `$F36B`.
- **The two vectors are words, at `$F300` and `$F302`.** MSXDOS2.SYS writes nine cells above HIMEM, and no others in these runs, the same on the three kernels
  ([dos2k_vect.out](../../evidence/dos2k_vect.out), by [dos2vect.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/probes/dos2/dos2vect.py); Joost, 2026-12-26: "Yes, record them"):

  | Cells | MSXDOS2.SYS 2.20 | 2.30 | |
  |---|---|---|---|
  | `$F300` | `$E3D4` | `$E307` | the return address seen at a disk error: `KDSK_VECT` |
  | `$F302` | `$E3BA` | `$E2ED` | the return address seen at a program's end and after "Abort": `KAB_VECT` |
  | `$F323` | `$DC09` | `$DB09` | `DISKVECT` |
  | `$F325` | `$DC0B` | `$DB0B` | `BREAKVECT` |
  | `$F340` | `$F3` | `$F3` | one byte; its meaning is open |

  Which vector is which follows from those return addresses; the kernel's own values for Disk BASIC are not measured.
- The registers of the routine behind `$F300`, and what `$F37A` gives back, are on [msx-dos.md](../../disk2/docs/msx-dos.md). Open: whether there are more entries. The addresses in the table were looked
  for with the 2.20 pair on 2.20 only.

### (d) Disk BASIC 2

| | |
|---|---|
| Published | a short chapter (Commands 10): `CALL CHDIR`, `CHDRV`, `MKDIR`, `RMDIR`, `RAMDISK`, `SYSTEM("command")` and `FILES "name",L`, each with its form and purpose, no error codes. Also `BASIC program` from DOS, and AUTOEXEC.BAS only at the first start (System 2.2) |
| Measured | `CALL RAMDISK`, `CHDRV`, `MKDIR`, `CHDIR`, `RMDIR` and drive H: on both turbo Rs ([diskbasic2_probe.out](../../evidence/diskbasic2_probe.out)) and, for `CALL RAMDISK` and H:, on 2.20 |
| To measure | every disk statement of Disk BASIC 1 again, now with paths; error codes and texts; `FILES`' layout (it prints the directory first) and its `,L` form; memory free |

The statements hang on the same hooks as Disk BASIC 1's, which are documented in [disk/docs](../../disk/docs/README.md). This is the largest part, and the last.

### (e) DOS 1 mode

| | |
|---|---|
| Published | under 128 KB of mapped RAM DOS 2 does not start (Program 5.1). A DOS 1 ROM works beside a DOS 2 ROM as a driver (System 2.1). Nothing about a DOS 1 mode |
| Measured | 2.20 has none: neither a disk nor the key 1 brings it. **2.30 and 2.31 go into DOS 1 mode in two cases: the key 1 is held at start-up, or the disk in the drive has a valid boot sector without `VOL_ID` at offset 20h**, also if MSXDOS2.SYS is on it. No disk, an unformatted disk, or a first byte of 0 gives DOS 2 ([dos2k_boot_probe.out](../../evidence/dos2k_boot_probe.out)) |
| Also measured | the first byte `$E9` counts as `$EB` does; `VOL_ID` with one other letter is no `VOL_ID` |
| To measure | 2.20 on a machine with 64 KB (on the NMS 8220 no text screen had appeared after 25 s) |

## The acceptance bar, before any kernel code

A program of our own, [dos2calls.asm](../../probes/dos2/dos2calls.asm), loaded from Disk BASIC 2 by [dos2calls.py](../../probes/dos2/dos2calls.py). It makes one
published call per row at `$F37D` and stores the registers and its own buffers. The answers are recorded:
[2.20](../../evidence/dos2k_calls_220.out), [2.30](../../evidence/dos2k_calls_230.out), [2.31](../../evidence/dos2k_calls_231.out). Our kernel is compared with those files,
so that needs no original ROM. Before the bar in a row stands what the specification promises, which must be equal; behind it stand the other registers.

1. Order: version (6Fh, 0Ch, 65h, 66h), handles (43h-4Ch), names and paths (5Bh-5Eh), directories (40h-42h, 59h, 5Ah), environment (6Bh-6Dh).
2. Kernels 2.20 and 2.31. Where they differ, both answers are kept and 2.30 is asked too.
3. On the turbo R the machine starts **without a disk**, and the disk goes in afterwards: ours has no `VOL_ID`, so with it in the drive Disk BASIC 1.0 would start.
4. The program sets `DISKVECT` and `BREAKVECT` first, and keeps its stack, parameters and buffers above `$8000`.
5. The mapper routines have a program of their own, [dos2map.asm](../../probes/dos2/dos2map.asm).
6. Every row must be able to fail: the suite is also run once against our DOS 1 `disk.rom`, where the new calls have to come out different.

The first 229 rows are recorded: version, errors, state, names, environment, handles, directories, fork / join, program end and one disk error. Two runs were
the same on each kernel. Against our DOS 1 `disk.rom` the suite fails, as it must.

7. Push, and GitHub runs the disk suites and the unit tests with `disk.rom` as the first disk ROM. Run here only what needs the real machines' ROMs: `make dos2-check`, which has it as the second one, and the MSX-DOS 1 suites of
   [local-suites.txt](../../tests/local-suites.txt).

What the kernels answer differently, in the promised part:

| | 2.20 | 2.30 | 2.31 |
|---|---|---|---|
| `GETVFY` (58h) at the start | off | on | on |
| `CHKCHR` (5Dh) of `$81`, flags 0 | `$9A`, flags 0 | `$81`, flags 0 | `$81`, flags 2 (first byte of a 16-bit character) |
| `IOCTL` (4Bh) screen size, on the machine used | 23 x 37 | 23 x 29 | 23 x 29 |
| Disk transfer address (57h) at the start | `$EF82` | `$EF70` | `$EF6B` |
| Stack pointer inside `DISKVECT` | `$EAF3` | `$EAB8` | `$EAB3` |

The screen size is the machine's own (NMS 8250 against a Japanese turbo R), not the kernel's.

Still to record: the FCB calls (0Fh-28h), absolute sectors (2Fh, 30h), formatting (67h), creating a RAM disk (68h), assigning drives (6Ah), 54h, console and printer
calls. `zerobas_MSX2_EU` has no drive to load the program from, so for step 4 the probe has to put it into RAM itself.

## What can be shared with the DOS 1 ROM

61 addresses in `disk.rom` are fixed, and its routines lie where their bytes happened to fit. So
its files cannot be included as they are. What is reusable:

| Part | Size there | Verdict |
|---|---|---|
| The floppy driver (DSKIO, DSKCHG, DSKFMT, ...) | 226 B for one sector's read / write set-up, 118 B for the transfer, plus formatting | **used as it is, not copied**: the kernel calls it through the published entries at `$4010` to `$401F`, as DOS 2 does with any DOS 1 ROM |
| FAT12 primitives ([fat-prim-body.inc](../../basic/fat-prim-body.inc)) | 847 B | **ideas and tests only**. It keeps the whole FAT in RAM, takes the geometry from the media byte and knows the root directory only. DOS 2 has sector buffers, reads the boot sector's parameter block and has subdirectories |
| BDOS 00h-30h | most of the ROM | **the knowledge**: 42 pages in [disk/docs/bdos](../../disk/docs/bdos/) and their test programs. The code writes DOS 1's fixed cells, and DOS 2's FCB differs inside |
| Clock chip, date checks, console output, name parsing | small | **copied** into the new ROM and adapted |
| Test programs in `probes/disk` | | **reused** to compare 00h-30h with 2.20 |

New code goes in `disk2/`, with its own build rule and its own pages.

## ROM and machines

Decided (above); the bank contents are a proposal.

**The kernel is a ROM of its own, without a floppy driver, next to the present `disk.rom`.** The rule "one disk ROM for every generation" then stays
true as it is; the DOS 2 ROM is an addition.

| Machine | `disk.rom` | DOS 2 ROM |
|---|---|---|
| MSX1 | yes | no: no mapper |
| MSX2, MSX2+ | yes | as a cartridge (an openMSX extension), as ASCII sold it |
| turbo R | yes | built in, in an earlier slot than `disk.rom` |

- For: the driver exists once. DOS 1 mode is simply `disk.rom`. The same DOS 2 ROM works beside other makers' DOS 1 disk ROMs.
- Against: a real turbo R has both in one ROM, in slot 3-2. Ours would take one more slot there.
- openMSX pushes the same way: our controller (the National type) brings a ROM of one fixed 16 KB bank, so in openMSX a bank-switched ROM cannot share its slot.
- `disk.rom` sees in INIT that a disk ROM came earlier, and then offers its driver only (step 5).

**Size and bank switching: 64 KB, in 16 KB banks that all appear in page 1, switched by a write to `$7FF0`.** That is how openMSX models both ASCII's
cartridge and the turbo R's disk ROM slot. The kernel's code is copied to RAM at start-up, so no bank has to stay visible.

| Bank | Content |
|---|---|
| 0 | header, INIT, start-up, mapper routines, the `$F37D` entry |
| 1 | the kernel (copied to its segment, runs in page 0) |
| 2 | Disk BASIC 2, the RAM disk's driver |
| 3 | messages; room |

The other candidate is the ASCII 16 KB type (`$6000` and `$7000`), which more flash cartridges know, I believe; that is not checked. If the switch stays one routine
and one constant, a second build for it is cheap later. In openMSX, the cartridge type reads the byte at offset 94h of the ROM to choose the switch address: it must be 0.

## Memory

- Cells that are published, or that the DOS 1 references use for the same purpose, keep that purpose: `$F323`, `$F325`, `$F341`-`$F344`, `$F37D`, `$FB20`, `$FB21`, `$FFCA`.
- The jump table goes to `$F200`, as on all three kernels.
- Our page-3 buffers and stacks lie where the reference has them. Each place is measured before it is used, from what our own code may see: the stack
  pointer inside our `DISKVECT` routine, the addresses and buffers that published calls return, `HIMEM`. System code in RAM is not read.
- `HIMEM` equals the reference's: `$E7F5` on 2.20 in an NMS 8250, as measured when MSXDOS2.SYS starts.
- What lies in the kernel's own data segment is seen by no program, so its layout there is ours.
- Where a place cannot be measured, or the kernels differ, Joost is asked first.

## Order of work

| | Step | Ready when |
|---|---|---|
| 1 | The questions of 2026-12-26 | answered |
| 2 | The acceptance bar for the first groups of calls, and for the mapper routines (both done) | recorded on 2.20 and 2.31 |
| 3 | The start-up measurements of (c) and (e) (main rules done) | a page with the answers |
| 3a | The kernel entries ASCII's MSXDOS2.SYS uses (calls and vectors measured; results open) | their addresses and registers are known, on 2.20 at least |
| 4 | The smallest kernel ([disk2/](../../disk2/docs/README.md), done): starts on `zerobas_MSX2_EU`, which has no disk ROM, makes the mapper tables, answers 6Fh and the handle calls on the devices CON, NUL and PRN | those rows equal 2.20's: `make dos2-check` |
| 5 | Files, directories, find first / next ([files.md](../../disk2/docs/files.md), done); `disk.rom` as [a second disk ROM](../../disk/docs/overview/boot-and-init.md#as-the-second-disk-rom) (done) | the same on the NMS 8250, the HB-F700P and `zerobas_MSX2_EU_DISK`: `make dos2-check` |
| 6 | The [start of MSXDOS2.SYS](../../disk2/docs/msx-dos.md): zerobas-dos's stand-in and ASCII's original, each with COMMAND2.COM (done) | `A>` with both, and the typed sessions show the same: `make dos2-check` |
| 7 | The remaining calls: [file control blocks](../../disk2/docs/fcb.md), [formatting, the RAM disk, drive letters](../../disk2/docs/drives.md) (done) | all rows: `make dos2-check` |
| 8 | [Disk BASIC 2](../../disk2/docs/disk-basic.md) (done) | the typed sessions equal 2.20's on the same machine: `make dos2-check` |
| 9 | [DOS 1 mode and the processor](../../disk2/docs/start.md#on-a-turbo-r), the turbo R machines, double-byte names (done) | the start-up table above, on ours: `make dos2-check-turbor`, `dos2-check-kanji` |
| 10 | Several disk interfaces together, two real drives on our MSX2 machines, and a disk cartridge with two drives (D-DOS2KDRIVES) | the combinations of [dos2drives.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/probes/dos2/dos2drives.py) equal the real machines' |

Every step ends with its documentation pages, in the format of [disk/docs](../../disk/docs/README.md).

### What step 4 found, and leaves for later

Evidence: [dos2k_devices_220.out](../../evidence/dos2k_devices_220.out), [dos2k_map_220_zb.out](../../evidence/dos2k_map_220_zb.out), both on `zerobas_MSX2_EU`.

- 2.20 starts in two parts. In the ROM scan it lowers `HIMEM` to `$F1C9`, makes `EXTBIO` valid and claims `H.RUNC`; the kernel is set up at the first `H.RUNC`. Ours does the
  same, but takes all its memory (`$E61A`) in the ROM scan.
- 2.20 then starts Disk BASIC itself, so a turbo R stays on the Z80. Ours returns to BASIC, which goes on in the R800's DRAM mode; there the last four segments stand in for the
  ROMs. On a turbo R ours keeps them, and has 10 system segments, as 2.31.
- After "no key" the call "input ready" answers "no" until the next timer interrupt, without looking. Ours does the same.
- 2.20 makes the largest mapper the primary one, and so does ours (evidence/dos2k_primary_220.out); up to three others are used. Not tested: a mapper in the main ROM's own slot (no machine here that can).

### What step 5 found, and leaves for later

Evidence: [dos2k_files_220.out](../../evidence/dos2k_files_220.out), [dos2k_calls_220.out](../../evidence/dos2k_calls_220.out), [dos2k_drv_220.out](../../evidence/dos2k_drv_220.out).

- **`disk.rom` as a second disk ROM** took about 330 bytes, not the 230 expected. They came from code that did the same thing twice; no fixed address moved.
  Beside kernel 2.20 it does what the HB-F700P's own ROM does:
  [dos2k_second_hbf700p.out](../../evidence/dos2k_second_hbf700p.out).
- The driver ROMs of the NMS 8250 and the HB-F700P work with ours. About as fast as 2.20 on both, by the emulated clock: `dos2calls.py --sets --time`.
- **Step 9:** double-byte characters in names, on Japanese machines.

### What step 6 found, and leaves for later

Evidence: [dos2k_console_220.out](../../evidence/dos2k_console_220.out), [dos2k_f37a_220.out](../../evidence/dos2k_f37a_220.out), [dos2k_cells.out](../../evidence/dos2k_cells.out);
the pages [msx-dos.md](../../disk2/docs/msx-dos.md) and [console.md](../../disk2/docs/console.md).

- Both pairs start: zerobas-dos's, and ASCII's MSXDOS2.SYS with COMMAND2.COM. The bar is zerobas-dos's recorded sessions, typed at the prompt; `make dos2-check-sessions` runs
  them, but for the one with `CALL KANJI`. It needs private system files, and is skipped without them.
- Changes wait in the sector buffers as long as on 2.20, and whole sectors go straight to the caller's memory. The usual file calls take no longer than on 2.20.
- The order and the moment of every write are 2.20's: the user sees them when a disk is write-protected ([dos2k_order_220.out](../../evidence/dos2k_order_220.out)).
- UNDEL.COM and `VER` take things from the kernel that no document promises: two fields of a file info block, and a text by its address at `$4038`.
- ASCII's MSXDOS2.SYS calls `$F37A`, where some functions answer differently from `$F37D`.

### What step 7 found, and leaves for later

Evidence: [dos2k_fcb_220.out](../../evidence/dos2k_fcb_220.out), [dos2k_format_220.out](../../evidence/dos2k_format_220.out), [dos2k_ramdisk_220.out](../../evidence/dos2k_ramdisk_220.out);
the pages [fcb.md](../../disk2/docs/fcb.md) and [drives.md](../../disk2/docs/drives.md).

- More sector buffers and deeper FORK needed no segment of their own. 2.20 has them in the data segment too, together with the environment.
- `disk.rom` formats as the second disk ROM as well. Its GETDPB now builds the block from the media byte alone, as the references do, for both roles; that took less room than
  the old one.
- After every failed call from CP/M, function 65h has the real error. COMMAND2.COM needs it for `Z:`.
- The kernel's segment is full: 13 bytes are left. Texts, the clock, the RAM disk's layout and the boot program are in bank 0 of the ROM. What step 8 and 9 add must go there, or
  make room first.
- Two bugs of 2.20 are not copied: [a rename after a new directory](../../disk2/docs/fcb.md#what-each-call-does), and [the sector number beyond a RAM disk's end](../../disk2/docs/drives.md#the-ram-disk-68h).

### What step 8 found, and leaves for later

Evidence: [dos2k_basic_220.out](../../evidence/dos2k_basic_220.out); the page [disk-basic.md](../../disk2/docs/disk-basic.md).

- Disk BASIC is a program on the kernel: it uses only published calls, and is in a bank of its own. The kernel's bank has about 20 bytes left.
- The bar is typed sessions on an NMS 8250, so with Microsoft's BASIC on both sides. On `zerobas_MSX2_EU_DISK` the same sessions run on zerobas's own BASIC; free memory, the
  driver's FORMAT menu and the driver's error numbers differ there.
- Two diskettes in one drive showed two rules for calling a driver: interrupts off, and `SLTTBL` always right ([start.md](../../disk2/docs/start.md#beside-other-disk-roms)).
- A call on a handle keeps all sector buffers after a change of disk; a call with a path forgets the clean ones ([files.md](../../disk2/docs/files.md#is-it-still-the-same-disk)).
- ASCII's own files found three more differences, now repaired: the stack an interrupt uses, the flag for a volume name in function 5Bh, and open before read only.
  They run every session of zerobas-dos: `make dos2-check-original`.
- MS-BASIC 2.0 and later do not tell GET from PUT in register C ([disk-basic.md](../../disk2/docs/disk-basic.md#basic-1-and-the-later-ones)). The word on the stack above the text does, on every generation; `disk.rom` goes by it too.

### What step 9 found, and leaves for later

Evidence: [dos2k_boot_probe.out](../../evidence/dos2k_boot_probe.out), [trbasiccpu.out](../../evidence/trbasiccpu.out), [dos2k_kanji.out](../../evidence/dos2k_kanji.out).

- The turbo R machines with a drive have the DOS 2 ROM in slot 3-2 and `disk.rom` in 3-3. In DOS 1 mode the first one gives its memory back and starts the second one as the
  only disk ROM. What it then shows and how much memory is free is what `disk.rom` alone gives.
- 2.30 and 2.31 run on the R800 and call the floppy driver on the Z80; DOS 1 mode stays on the Z80. Ours does the same. `disk.rom` no longer chooses a processor.
- A BASIC program in a cartridge starts in DOS 1 mode too.
- SHIFT held: no disk ROM takes part, on 2.20 as well.
- Only 2.31 knows characters of two bytes in names. 2.20 and 2.30 take them as two letters, on a Japanese machine too.
- The image of the page-3 part covered the end of the mapper variable table in the kernel's data segment when that part grew; ASCII's MSXDOS2.SYS then hung. The image now moves
  out of the way before the table is made.
- With another maker's BASIC, `disk.rom` took PUT for GET from the MSX2 on, and gave a wrong number for `MKS$` and `MKD$` of an integer. Both are repaired; the DOS 2 ROM
  lost the sign of a negative integer there.
- A boot sector that goes back to BASIC restarts the ROM scan with the old timer hook and the stack far down. INIT and DOS 1 mode allow for both.
- **Later:** 71 bytes of BASIC's memory (D-DOS2KTXTMAX).
- MSX-DOS 1 on this kernel: MSXDOS.SYS 1.03 calls fixed addresses in the disk ROM instead of `$F37D`; on 2.20 each does what `$F37D` does for its function. It announces each call in
  `$F306`, and the ROM must clear that cell, or a program gets B and A in place of HL.
