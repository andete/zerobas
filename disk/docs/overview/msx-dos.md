<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# MSX-DOS: the disk ROM under DOS

MSX-DOS 1 lives on the disk, not in the ROM: MSXDOS.SYS is the kernel, COMMAND.COM the shell with the `A>`
prompt. The disk ROM is what they run on: it boots them, answers their calls, and lets the user go back and
forth to BASIC.

```mermaid
flowchart LR
    P[power-on] --> BS["boot sector, carry set"]
    BS --> SYS[MSXDOS.SYS] --> CC["COMMAND.COM: A>"]
    CC -- "BASIC" --> BB["$4022 BASENT: Disk BASIC"]
    BB -- "CALL SYSTEM" --> SYS
    CC -- "a program: CALL 5" --> K["the kernel in RAM"]
    K -- "a fixed page-1 entry per function" --> ROM[the disk ROM]
```

## The boot

The boot sector's program is called at $C01E the second time with the carry set, with DE = $F368 and HL =
$F323. On a system disk it opens MSXDOS.SYS through the BDOS (C = $0F at $F37D), loads it, and never returns.
MSXDOS.SYS calls [$4030](../fixed/4030.md) for the work area, which decides where it puts its kernel in RAM
($D606 on the CF-3300), then loads COMMAND.COM. COMMAND.COM prints its banner and asks the date, or runs
AUTOEXEC.BAT if the disk has one. The disk ROM clears $F340 so that COMMAND.COM sees a cold start.

$F340 is 0 until BASIC starts and $F3 from then on. So `CALL SYSTEM` typed in BASIC comes back to MSX-DOS without the
banner, the date question and AUTOEXEC.BAT. A boot sector may call BASIC too, before it has started: the system disk of
the FS-A1GT lets it run `CALL KANJI0` and then `CALL SYSTEM`, and that is a cold start with all three (probes/start/bootcall_probe.py).
BASIC closes its files at `CALL SYSTEM`, so the file blocks below HIMEM say "closed" when the boot sector is called.

## The BDOS

A program calls `CALL 5` with the function number in C. The kernel in RAM handles the call and, for most
functions, calls a page-1 routine of the disk ROM at a fixed address: those addresses are the BDOS rows of the
[index by address](../index-by-address.md). Every function has its own page in [bdos/](../bdos/).

From BASIC, machine code reaches the same functions through **$F37D**: a jump to a 5-byte inter-slot call to the
disk ROM's own dispatcher, so the disk ROM need not be switched in.

## What a DOS program sees

- **RAM in page 1.** MSX-DOS runs a program with RAM in $4000–$7FFF, and switches the disk ROM in around its
  own calls only. $F368 and $F36B switch the disk ROM or RAM into page 1 for a program, through page 0's ENASLT
  ($0024, MSX-DOS's own service) as the CF-3300's do ([PG0SVC_run.out](https://github.com/andete/zerobas/blob/d2a2e7fc2587/evidence/PG0SVC_run.out)).
- **The slot routines in page 0.** RDSLT ($000C), WRSLT ($0014), CALSLT ($001C), ENASLT ($0024) and the
  `RST $30` call answer as on the CF-3300; ours hand each call to the main BIOS's own routine.
- **Interrupts on any stack.** Page 0's $0038 jumps to the disk ROM's handler, copied to $DDAE, or as much lower as the reserved top ($F349) is
  when MSX-DOS starts. It saves the program's SP and runs on its own stack, growing down from there into the work area [$4030](../fixed/4030.md)
  returns: the range the CF-3300 and the VG-8020 + HBD-F1 write there while MSX-DOS runs ([RAM atlas](https://github.com/andete/zerobas/blob/ec4471b0842e/docs/ram-atlas.md)). A program may keep its stack in page 0 or 1,
  which the handler pages away: the main BIOS into page 0 for KEYINT, the disk ROM into page 1 for H.TIMI (the bdos suite's LOWSTK row). zerobas-dos's MSXDOS.SYS
  installs its own handler, so this one serves programs that a disk's boot sector starts.
- **Reserved memory.** What takes memory below HIMEM under BASIC and lowers the reserved top to it keeps that memory in MSX-DOS: `CALL KANJI`,
  `CALL MUSIC`, MemMan. MSX-DOS ends below it, and no byte of it changes, as on four reference machines (probes/disk/dosmem_probe.py).
- **Interrupts inside an interrupt.** Such a program's timer hook may put its RAM back into page 0 and let interrupts in, as a music
  player does. The handler is then entered again and goes on below itself on the same stack. An interrupt takes 6 bytes of the program's
  own stack; the reference machines take 18 (probes/bios/intnest_probe.py).
- **The slot routines after a start into BASIC.** They stay in RAM. A program loaded from BASIC that puts RAM into page 0 can use RDSLT,
  WRSLT, and CALSLT and `RST $30` to a BIOS entry, as on six reference machines (probes/bios/page0basic_probe.py): on ours they lie from
  $DDAE to $DE8F, below the file blocks. A call into page 1 or 2, such as $F37D's to the disk ROM, goes through the BIOS there: it works,
  but page 0 is the BIOS until it comes back, so a disk read into page 0 is lost. On the VG-8020 with an HBD-F1 page 0 stays the
  program's RAM; five other reference machines hang at such a call. ENASLT is overwritten by BASIC. A program that fills the memory up to
  $DE77 overwrites all of them, there as here.
- **Drive B: on a machine with one drive.** The first access with the other letter asks `Insert diskette for drive B:` /
  `and strike a key when ready`; further accesses with that letter do not ask, and going back to A: asks for A:'s disk. The key
  has to be typed after the question: what was typed before is thrown away, also a key that the console holds already, such as the Enter behind the `Y` of
  `Are you sure (Y/N)?` ([swapkey_probe.out](https://github.com/andete/zerobas/blob/c52f9682b2d2/evidence/swapkey_probe.out)). COMMAND.COM looks
  for a program on the current drive, so a command it does not know can bring the question too (six machines:
  [diskphys_probe.py](https://github.com/andete/zerobas/blob/326449087ba2/evidence/diskphys_probe.py)).
- **A sector for page 1.** A read whose destination is in page 1 lands in the RAM there, not in the ROM
  ([the driver](hardware-and-driver.md#a-destination-in-page-1)).

## Back and forth with BASIC

| From | To | How | What happens |
|---|---|---|---|
| `A>` | Disk BASIC | `BASIC`, or `BASIC PROGRAM.BAS` | [$4022 BASENT](../fixed/4022.md): BASIC starts, no date question, the DOS date kept for SAVE |
| Disk BASIC | `A>` | `CALL SYSTEM` | closes every open file, reloads MSXDOS.SYS and COMMAND.COM, straight to `A>`: no banner, no date, no AUTOEXEC.BAT |

CALL SYSTEM works only when MSX-DOS ran before: it reads $F346 (0 after a data-disk boot, 255 once MSX-DOS
ran). After a data-disk boot it is Illegal function call, also when an MSX-DOS disk has been put in the drive
since; the program stays in memory. Anything after the name is Syntax error, and so is CALL SYSTEM when the
MSX-DOS disk has been replaced by a data disk (six machines:
[systemswap_probe.out](https://github.com/andete/zerobas/blob/e144f66f17ac/evidence/systemswap_probe.out)).

## AUTOEXEC

- **AUTOEXEC.BAT** is COMMAND.COM's: it runs it at a cold start.
- **AUTOEXEC.BAS** is Disk BASIC's: it runs when BASIC starts and MSX-DOS did not. On a system disk DOS boots
  and AUTOEXEC.BAS does not run, also not after `A>BASIC` ([$4022](../fixed/4022.md)).

## Evidence

- The boot, the BDOS and the way back: the `bdos-acceptance` and `dosboot` gates; [$F346](https://github.com/andete/zerobas/blob/e9a472a91345/scratchpad/f346_run.out);
  [HIMEM when MSX-DOS starts](https://github.com/andete/zerobas/blob/0f5e72f1ff87/scratchpad/AE_c_dosstart.out).


**See also:** [Boot and INIT](boot-and-init.md) · [The FCB](fcb.md) · [The work area](work-area.md) · [Index by address](../index-by-address.md)
