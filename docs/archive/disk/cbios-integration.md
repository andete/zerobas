<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Carrying zerobas's disk ROM in C-BIOS

> **Status:** ready for a C-BIOS with BASIC (Disk BASIC) and for MSX-DOS 1. It also works under MS-BASIC, since
> cbios-disk-rom-3 (the Philips VG-8020, the NMS 1200's machine), and as the driver of an MSX-DOS 2 kernel.
> The hand-off is a git TAG on the ready commit (Joost): `cbios-disk-rom-1`, `cbios-disk-rom-2`
>, `cbios-disk-rom-3` (2026-12-11, the changes under "Since cbios-disk-rom-2" below), then
> `cbios-disk-rom-4` (2026-12-12, "Since cbios-disk-rom-3"), then `cbios-disk-rom-5` (2026-12-19, "Since
> cbios-disk-rom-4"), then `cbios-disk-rom-6` (2026-12-20, "Since cbios-disk-rom-5"), then `cbios-disk-rom-7`
> (2026-12-20, "Since cbios-disk-rom-6"), then `cbios-disk-rom-8` (2026-12-23, "Since cbios-disk-rom-7"), then
> `cbios-disk-rom-9` (2026-12-23, "Since cbios-disk-rom-8"), then `cbios-disk-rom-10` (2026-12-27, "Since
> cbios-disk-rom-9"), the first with `dos2.rom`.
> That was the last tag for the disk ROMs alone. C-BIOS now takes the BIOS, BASIC and both disk ROMs together, so each hand-over has one
> tag for all of them, `cbios-handover-N` (Joost, 2026-12-27; [cbios_handover.py](../../../tools/cbios_handover.py)).
> Since 2026-11-27: the RAM layout is the CF-3300's (D-COPYSLOW), and Ctrl-C / Ctrl-S during output, WRBLK with a
> zero count, and a B: named at A> behave as on the CF-3300 (all gated). Upstream submission is Joost's call, made
> together, not this page's.

## What it is

`disk.rom` is a 16 KB "AB" disk-interface ROM for page 1 ($4000-$7FFF). It drives a **National-style memory-mapped
WD2793** whose registers sit at $7FB8-$7FBF and are mirrored across $7F80-$7FBF, like the National CF-3300's
(openMSX `NationalFDC`). It provides:

- the published disk-ROM entries: [DSKIO](../../disk/DSKIO.md), [DSKCHG](../../disk/DSKCHG.md), [GETDPB](../../disk/GETDPB.md), [CHOICE](../../disk/CHOICE.md),
  [DSKFMT](../../disk/DSKFMT.md) and MTOFF;
- the MSX-DOS 1 BDOS (through $F37D and MSX-DOS's $0005);
- the boot of MSX-DOS 1 from a disk;
- Disk BASIC's hooks, when zerobas BASIC is the host (see below).

The reference for its behaviour is the National CF-3300.

## What it promises a host

On C-BIOS, with zerobas's BASIC or with none (C-BIOS 0.36), the disk ROM:

| # | promise | gate |
|---|---|---|
| 1 | boots MSX-DOS 1 and runs MSX-DOS programs as the CF-3300 does, on every C-BIOS config | `make dosall-acceptance` (the typed session on all 16 machines with a drive), `make dossession-acceptance` |
| 2 | offers the published entries ([DSKIO](../../disk/DSKIO.md), [DSKCHG](../../disk/DSKCHG.md), [GETDPB](../../disk/GETDPB.md), [CHOICE](../../disk/CHOICE.md), [DSKFMT](../../disk/DSKFMT.md), MTOFF) and the MSX-DOS 1 BDOS with the CF-3300's observable behaviour | `make bdos-acceptance`, `make bdos-cbios-selfcheck` |
| 3 | depends on nothing of zerobas's main ROM under MSX-DOS: the six routines Disk BASIC names there are reached only from Disk BASIC's hooks | `make disk-standalone-check`; [evidence/AE_cbios_ext.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_cbios_ext.out) |
| 4 | uses only the RAM it claims (INIT, then H.RUNC, as the CF-3300), wherever the host put that claim, for a foreign claim of up to 473 B | `make diskguard-acceptance`; [disk-rom-host.md](../../concepts/disk-rom-host.md), [ram-atlas.md](../../ram-atlas.md) |
| 5 | builds on its own, from its sources and the committed ABI include | `make disk-standalone-check` |

What the host must provide in return is [below](#what-the-host-must-provide); where it still differs from the
CF-3300 is [Known differences](#known-differences-from-the-cf-3300).

## Slot

**One ROM image for every C-BIOS config** (D-DISKMSX2HOST): a config with a disk only adds the WD2793
block in a subslot of slot 3 it leaves free. Measured and gated on all 12 of C-BIOS's configs:

| family | configs | the disk in | gate |
|---|---|---|---|
| MSX1 | international, EU, JP, BR | 3-1 (slot 3 expanded; RAM in 3-0) | EU in the battery, all in the daily sweeps |
| MSX2 | international, EU, JP, BR | 3-1 (3-0 sub ROM, 3-2 RAM) | EU in the battery, all in the daily sweeps |
| MSX2+ | international, EU, JP, BR | 3-3 (3-1 is the music ROM) | EU in the battery, all in the daily sweeps |

The ROM takes its own slot byte from C at INIT (host item 5 below) and the RAM's subslot from page 3, and publishes
its slot (DRVTBL, SLTWRK). Before D-DISKMSX2HOST it assumed MSX1's layout (RAM in subslot 0, itself in subslot 1):
MSX2 restarted at MSX-DOS, MSX2+ never reached the BDOS.

**As a cartridge in a slot of its own** (D-P1NONEXP): openMSX's extension puts the ROM in slot 1, not
expanded (DRVTBL 02 01). Copies into page-1 RAM (a COPY's buffer past $4000) switched only page 3's expander, so
page 1 stayed this ROM and the bytes were lost: a 32 KB COPY got its 16 KB in page 1 wrong. When the ROM's primary
slot is not the RAM's, they now switch page 1's primary slot (port $A8) instead. Measured with
`evidence/xp1nonexp.py@75c35e018`: C-BIOS MSX1 EU (the repack) and the Philips VG-8020, each with the extension, and the
3-1 layout above, all byte-identical. Under MSX-DOS the RAM's own subslot in page 1 is left as the host set it.

**The interface in page 2 too** (since cbios-disk-rom-4): the WD2793's registers must also answer at $BFB8-$BFBF,
their mirror in page 2, as on both references. A sector read into or written from pages 0-1 goes with page 2 switched
to the disk's slot and page 1 to RAM, from code in page-3 RAM (the command / status and data registers at $BFB8 /
$BFBB), as the CF-3300 and the NMS 1200 do it; MSX-DOS's own load at $0100 is one. In openMSX: `<mem base="0x4000"
size="0x8000"/>` on the WD2793, as every C-BIOS _DISK config and its zerobas_Disk extension have it. With page 1
only (`size="0x4000"`) MSX-DOS never loads; cbios-disk-rom-3 worked there (evidence/AE_mirror_page2.out@a5bdd1314).

Only one disk interface is supported. A second one initialised before this one is not handled (Joost, 2026-11-26:
deferred, very low priority).

## Building it

The ROM assembles from 26 source files with pasmo 0.5.3 or later, without the rest of zerobas's build:

```bash
pasmo -I disk --bin disk/disk.asm disk.rom
```

The 26 files are:

- `disk/disk.asm` and its parts under `disk/`;
- the shared FAT / SAVE bodies under `basic/*.inc`. These are disk-ROM **sources**: one FAT engine, two ROMs;
- the **committed** `disk/basic-resident-abi.inc`.

The Makefile's `DISK_SRC` + `DISK_PARTS` lists them. The result must be exactly 16384 bytes.

The hand-off also carries `disk/docs/`. The product pages there state the contracts the source comments point at
(file and section), so a port that takes only these files can still follow every pointer.

`make disk-standalone-check` proves this in every battery. It copies only those files into an empty directory,
assembles there without make, `build/` or any main-ROM symbols, and requires an image byte-identical to the one the
battery tested.

`basic-resident-abi.inc` is generated from zerobas's main-ROM symbols. It changes only when zerobas BASIC moves, and
`make diskrom-abi-check` keeps it in step. A port takes the committed copy as it is.

## What the host must provide

All five items are measured; [disk-rom-host.md](../../concepts/disk-rom-host.md) gives the detail of 1-4.

1. The INIT runs on a stack **below** the RAM it will claim. The disk ROM lowers HIMEM ($FC4A).
2. MS-BASIC's memory-layout cells are in place when the INIT runs, because the disk ROM rebuilds that layout under
   its new HIMEM.
3. **H.RUNC ($FECB) is called** once, after the cartridge scan. The disk ROM finishes its set-up there: the second
   HIMEM step, the buffers and the MSX-DOS boot.
4. The main-ROM word at **$7D2F** is a routine the disk ROM CALSLTs from H.RUNC to set up the text screen.
5. The cartridge scan calls INIT with **the ROM's slot byte in C**, as every BIOS scan measured does (the CF-3300's
   passes C = $87 for 3-1; C-BIOS's leaves it in A, C and IYH alike). Before cbios-disk-rom-6 the disk ROM read A,
   which Microsoft's MSX2 BIOS leaves at $3F ("Since cbios-disk-rom-5").

A C-BIOS checkout from 0.32 on meets all five (gated at fac3f41). openMSX's bundled C-BIOS 0.29 does not: it
predates the disk-host work and reports "No cartridge found".

## RAM

The ROM uses two kinds of RAM:

- **A fixed work area at $F1C9-$F37F**, as the reference disk ROMs have, and below it the motor's count at $F1BF
  (the CF-3300's own count cell), the saved H.TIMI at $F1C0-$F1C4 and a word at $F1BD-$F1BE (the held write sector). Programs of the time address it directly,
  so it stays fixed (Joost).
- **A claim taken from the top, through HIMEM**, in two steps as the CF-3300 does it: one at INIT, one at H.RUNC.

It publishes its work-area base in its SLTWRK page-1 entry ($F1BF − N).

Inside them, since D-COPYSLOW (2026-11-28 to 2026-12-01), every cell sits at the CF-3300's place for the same kind
of state: the directory / FAT buffer at $EB95, the file-data buffer at $ED95, drive A's FAT image at $E595 (loaded at
a mount, written back as the CF-3300 writes it), the FCB slots, and the per-call cells in the CF-3300's kernel working
cells. The page with every row: [work-area.md](../../disk/work-area.md).

A cartridge initialised before the disk ROM may claim N bytes under HIMEM:

- **Up to 473 B:** the disk ROM installs, and every published number moves by N, as on the CF-3300 (473 is the
  CF-3300's own limit; D-CLAIM473, 2026-11-27 -- until then zerobas stopped at 439).
- **Over 473 B:** the disk ROM declines to install, as the CF-3300 does: no drive, and BASIC keeps all but the
  cartridge's claim (`make diskguard-acceptance`).
- The drive-A DPB's address is published at **$F355** ($F195 with no claim, as on the CF-3300). With a claim the
  CF-3300 moves its DPB down by N; zerobas keeps it at $F195 ($F194 at exactly 473), so at N > 0 the address differs
  -- $F355 always says where it is. Filed for later (D-CLAIM473, option 2).

## With and without BASIC

**On C-BIOS with no BASIC (the port):** MSX-DOS 1 boots and runs. The disk ROM installs its Disk BASIC hooks, but
nothing calls them, and no disk-ROM path enters zerobas's main ROM. Typing `BASIC` at A> has nothing to start, so it
comes back to MSX-DOS.

A cartridge on this host runs before the disk ROM's second phase: C-BIOS calls H.STKE before H.RUNC. The disk ROM
therefore sets up its drives in INIT (DRVINF at $FB21, DSKIO ready), so a cartridge's H.STKE handler finds the disk,
as it does with the CF-3300's disk ROM on the same host ([D-STKEDRV](../../../todo/done/D-STKEDRV.md)).
The BDOS ($F37D) is not there yet at that moment. On a machine with a BASIC the order is the other way round: H.RUNC's
handler does not return but starts BASIC, and BASIC calls H.STKE
([evidence/AE_xhookorder.out](../../../evidence/AE_xhookorder.out)). C-BIOS cannot copy that order: with no BASIC, nothing would call
H.STKE.

If no disk starts, the disk ROM asks the date and H.RUNC returns, because TXTTAB ($F676) is 0: no BASIC has set it. C-BIOS
then shows "No cartridge found."

zerobas's own machines all have BASIC since 2026-12-27, so no test here covers this case any more. The last measurements are in
[evidence/AE_cbios_ext.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_cbios_ext.out).

**With a BASIC:** Disk BASIC works, with zerobas BASIC and with Microsoft's. The disk ROM does the same with both and does not
look which one it is ([foreignbasic_acceptance.py](../../../probes/disk/foreignbasic_acceptance.py) runs it next to a VG-8020's BASIC).

## A boot disk to test with

MSXDOS.SYS and COMMAND.COM are Microsoft's and are in neither repository. `tools/make_dos_boot_disk.py` builds the
boot disk from a copy you own -- the two files (`--msxdos`, `--command`) or a DOS disk image to take them from
(`--from-disk`) -- around the disk ROM's OWN clean-room boot loader (read out of the given `disk.rom` / `disk.sym`,
the one its FORMAT writes) in a 720 KB FAT12 image (Joost, 2026-12-02: "Recipe, not the image"). Booted, it shows
`MSX-DOS version 1.03` / `Copyright 1984 by Microsoft` / `COMMAND version ...` / `Current date is ...` /
`Enter new date:` (the version lines are your files'; the date's format is the main ROM's country setting), then
`A>` -- on zerobas and on the CF-3300 alike (`make fmtdos-acceptance`'s boot row builds the same disk).

## Gates

| target | what it holds |
|---|---|
| `make dosall-acceptance` | An MSX-DOS session typed on every machine with a drive, four generations and four countries: it must read as on the CF-3300 |
| `make diskstart-acceptance` | Starting without a disk, with an empty one and with an MSX-DOS disk, on each generation |
| `make disk-standalone-check` | The standalone build above |
| `make bdos-acceptance`, `make bdos-cbios-selfcheck` | The BDOS surface |
| `make dossession-acceptance` | An MSX-DOS session against the CF-3300 |
| `make ctlout-acceptance` | Ctrl-C / Ctrl-S typed while MSX-DOS prints, against the CF-3300 |
| `make dosdrvbx-acceptance` | `DIR B:` / `DIR A:` at A> on one drive: the swap prompts, against the CF-3300 |
| `make diskguard-acceptance` | Foreign claims of 0-474 B |

## Since cbios-disk-rom-9

There is a second ROM now, `dos2.rom` (64 KB, `disk2/`): MSX-DOS 2 with Disk BASIC 2, built in on the turbo R and a cartridge on
the MSX2 and MSX2+. The turbo R has a build of its own, `dos2_msxtr.rom`. It has no floppy driver and uses `disk.rom`'s. What follows is `disk.rom`.

Drives:

- **Two real drives.** The drives are counted at the start; with two, nothing asks for a disk swap.
- **More than one disk interface**, C-BIOS's own or another maker's, in any order. The later one's drives come behind the first
  one's, for files, `COPY`, `CALL FORMAT` and MSX-DOS 1. With CTRL held at power-on each single drive has one letter.
- **MSX-DOS 2 beside it**, in an earlier or a later slot: the kernel takes over and this ROM is its driver.
- `COPY`, `FILES`, `NAME` and `KILL` know which drive a name is on. `NAME "B:X" AS "Y"` used to rename the file on A:.

Programs and boot disks:

- `$4029` stops the motors of every interface, as on every disk ROM measured. There was the middle of an instruction there; a demo disk that
  calls it restarted an MSX2 over and over.
- `$F313` is the version of an MSX-DOS 2 kernel, 0 without one. DSKIO's media byte was there, and programs read the cell to know whether they have MSX-DOS 2.
- The boot sector runs on the stack the CF-3300 gives it ($C1FC, then $C1FE), and `CALL SYSTEM` enters it once instead of twice.
- `$4022` keeps the memory a program reserved ($F349) and the hooks a boot loader planted: MemMan stays installed.
- VERIFY ($F30D), DSKCHG's countdown ($F1C0) and nine work cells of the kernel are where the CF-3300 has them, with its values.

Speed and the keyboard:

- Interrupts stay off over a whole transfer. `SAVE`, a new file and `BLOAD` used to lose turns of the disk when an interrupt came between two sectors.
- The date question at the start uses MSX-DOS's line editor: cursor left erases, ESC starts afresh, cursor down recalls.

Under Microsoft's BASIC `GET` and `PUT` work on every generation, and `MKS$` and `MKD$` of an integer are right.

What the host has to do: keep `$F300`-`$F37F` over a restart. The disk ROM has a mark there; without it a disk that goes to BASIC
starts for ever. C-BIOS does this since 0.36.

Known differences: [below](#known-differences-from-the-cf-3300). The tag's text names a fault as well, a drive letter that does not exist hanging the machine with
another maker's interface first. It was in zerobas's BASIC, not in the disk ROM, and is repaired there ([D-FOURDRIVEERR](../../../todo/done/D-FOURDRIVEERR.md)).

## Since cbios-disk-rom-8

Two fixes; use this one instead of cbios-disk-rom-8.

- INIT writes its hooks with interrupts off. A timer interrupt between the first and the last byte of H.TIMI's stub made the
  hook call an address made of the old bytes, and the machine hung before BASIC or MSX-DOS started. Whether it happened
  depended on the exact timing. Earlier versions, cbios-disk-rom-7 in C-BIOS 0.35 included, write that hook the same way.
- Under Microsoft's BASIC, OPEN, SAVE, LOAD, BSAVE and BLOAD refuse a malformed file name (`A+B`, `A B`) as Bad file name. OPEN and
  SAVE used to make such a file, which KILL and NAME then refused.

Known differences: as under cbios-disk-rom-4.

## Since cbios-disk-rom-7

For MSX-DOS on C-BIOS:

- On a machine with a clock chip (MSX2 and newer) date and time come from it, are set in it, and stamp the files; neither
  the disk ROM nor COMMAND.COM asks the date at start-up.
- With one drive, a sector call (PHYDIO, DSKIO), DSKCHG or DSKFMT for the drive that is not in asks for the disk swap,
  and a drive the machine does not have is refused. PHYDIO for drive C: used to write on the disk in the drive.
- A file open on A: stays on A:'s disk after B: was used; it used to be written on B:'s.
- Without a BASIC and without a disk to start, H.RUNC returns, and C-BIOS shows its "No cartridge found." It used to crash
  after the date question. The disk ROM takes TXTTAB = 0 as "no BASIC".
- The $0038 handler for programs in page 0 has a stack of its own: a program with its stack in page 0 or 1 lost its
  return address.
- DSKIO, PHYDIO and SETRND return the CF-3300's registers. DSKIO at $4010 returns HL advanced, so the host's PHYDIO has to keep HL
  (C-BIOS after 0.35 does).
- The DPBs name their FAT buffers, and a held write sector is described in the buffer's header, as on the CF-3300.
- INIT clears DISKVE and BREAKV first, so a machine whose RAM starts as $FF and has no disk in no longer resets in a loop.

Under a BASIC as well: CLOSE on a write-protected disk reports it and keeps the data for a second try; DSKF, DSKI$ and
DSKO$ refuse a drive that is not there; numbers above 65535 as arguments are Overflow with zerobas's BASIC.

Known differences: as under cbios-disk-rom-4.

## Since cbios-disk-rom-6

One fix, found by C-BIOS while accepting rom-6: under MS-BASIC, FILES and LFILES kept their selector in $FCAC and
their result in $FCAE, which Microsoft's BIOS owns as KANAST and FLBMEM. After FILES KANAST was 02, so on a
Japanese MSX2 (the Canon V-25) every typed key came out as kana. Both now live in the disk ROM's own claim
([D-FCACKANAST](../../../todo/done/D-FCACKANAST.md)). A write audit of every system-area cell the disk interface
writes during a Disk BASIC run, ours against the Sony HBD-F1 on the VG-8020 and the V-25
([AE_sysvarwrites.out](../../../evidence/AE_sysvarwrites.out)), found no other statement leaving a host cell
changed. Still written by ours alone: $FC9A (RTYCNT), the disk-error code ([D-RTYCNTERR](../../../todo/open/D-RTYCNTERR.md)).
Nothing changes on C-BIOS's own configs, which have no kana.

Known differences: as under cbios-disk-rom-4.

## Since cbios-disk-rom-5

One fix, for a host C-BIOS does not ship but its users run the ROM on: as a cartridge on an MSX2 with Microsoft's
BIOS (the Canon V-25, the Panasonic FS-A1, the Philips NMS 8220) the disk ROM took slot $3F and installed nothing.
Its INIT read the slot from A; those BIOSes leave A = $3F and the slot in C. Measured at the ROM's INIT entry on
eight hosts, C is the slot on every BIOS scan, neither A nor IYH is; the ROM now reads C
([D-INITSLOT](../../../todo/done/D-INITSLOT.md), [AE_initslot.out](../../../evidence/AE_initslot.out): the slot right in
DRVTBL and HIMEM $DF93 on all eight, MSX-DOS to A> on the V-25, FS-A1 and NMS 8220). C-BIOS's own scans pass the
slot in A, C and IYH alike, so nothing changes on C-BIOS's configs.

The companion DOS project's COMMAND.COM 1.11 run (its reference moved from 1.08 to Tim Paterson's 1.11) found no
disk-ROM difference.

Known differences: as under cbios-disk-rom-4.

## Since cbios-disk-rom-4

Each measured against the CF-3300 (or both references) and gated; the item files hold the evidence. The build is
25 files now: basic/fatio-body.inc is gone, its work done by the kernel's calls ([D-BASDUP](../../../todo/done/D-BASDUP.md)).
What a BASIC-less C-BIOS meets:

- **The host:** the WD2793 must answer in page 2 too ("Slot" above). Every C-BIOS _DISK config already maps it there.
- **RAM:** nothing new from the host. Drive B's FAT image has its own span, $DF94-$E593, inside the claim, as the
  CF-3300 ([D-DRVBIMAGE](../../../todo/done/D-DRVBIMAGE.md)); CONST's held key sits at $F336 / $F337 in the fixed work
  area, as the CF-3300 ([D-F37DCONHOLD](../../../todo/done/D-F37DCONHOLD.md)).
- **Speed:** whole-sector writes go out in runs, one DSKIO per run of sectors that follow each other on the disk
  ([D-COPYRUNWRITES](../../../todo/done/D-COPYRUNWRITES.md)), and the motor stays on between transfers until H.TIMI
  turns it off: COPY of a 32 KB file at A> takes 17.8 s, 16.8 s on C-BIOS MSX1 EU (the CF-3300 21.8 s)
  ([D-COPYMOTOR](../../../todo/done/D-COPYMOTOR.md), [AE_copy_close.out](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/copyruns/AE_copy_close.out)).
  RDBLK / WRBLK keep their last sector ([D-BLKSECCACHE](../../../todo/done/D-BLKSECCACHE.md)); the root sector a
  lookup ends in is kept from call to call ([D-DIRKEEP](../../../todo/done/D-DIRKEEP.md),
  [D-DIRKEEPDOS](../../../todo/done/D-DIRKEEPDOS.md)); SNEXT reads no sector it holds
  ([D-DIRSNEXT](../../../todo/done/D-DIRSNEXT.md)); FMAKE and FDEL walk the root once
  ([D-DOSWALKS](../../../todo/done/D-DOSWALKS.md)).
- **Console (BDOS):** BUFIN keeps the last line as a template and treats ^J as the references
  ([D-BUFINTEMPLATE](../../../todo/done/D-BUFINTEMPLATE.md), [D-BUFINCTLJ](../../../todo/done/D-BUFINCTLJ.md)); Ctrl-C
  breaks at CONIN and during 09h output, through BREAKV ([D-CONINCTLC](../../../todo/done/D-CONINCTLC.md),
  [D-OUTCTLC](../../../todo/done/D-OUTCTLC.md), [D-CTLCBREAKV](../../../todo/done/D-CTLCBREAKV.md)).
- **FCB calls:** CON / NUL / PRN and the other device names open the device ([D-FCBDEVNAMES](../../../todo/done/D-FCBDEVNAMES.md),
  [D-DEVPRNOUT](../../../todo/done/D-DEVPRNOUT.md), [D-DEVRECCOUNT](../../../todo/done/D-DEVRECCOUNT.md)); hidden and system
  files are skipped ([D-FCBHIDDEN](../../../todo/done/D-FCBHIDDEN.md)); FMAKE over an existing file frees its clusters
  ([D-FMAKEFREE](../../../todo/done/D-FMAKEFREE.md)); SFIRST's entry names the FCB's drive
  ([D-SFIRSTDRIVE](../../../todo/done/D-SFIRSTDRIVE.md)); a write past the file's end fills the new sector as the
  references ([D-WRBLKGAP](../../../todo/done/D-WRBLKGAP.md), [D-WRPASTEOF](../../../todo/done/D-WRPASTEOF.md)).
- **Disk errors:** the handler is entered through $F36B with page 1 on RAM and left through $F368, as the CF-3300,
  so a handler that switches page 1 itself comes back ([D-DISKVEWINDOW](../../../todo/done/D-DISKVEWINDOW.md));
  a retry's code and the blank line before a repeated question as the CF-3300
  ([D-DISKVERETRY](../../../todo/done/D-DISKVERETRY.md), [D-DISKVEBLANK](../../../todo/done/D-DISKVEBLANK.md)); Abort on a
  write-protected disk asks once ([D-WPABORT2](../../../todo/done/D-WPABORT2.md), [D-WPDEL](../../../todo/done/D-WPDEL.md),
  [D-WPFATONCE](../../../todo/done/D-WPFATONCE.md)); DIR on an all-zero disk raises the disk error
  ([D-DIRZERODOS](../../../todo/done/D-DIRZERODOS.md), [D-ZEROCMD](../../../todo/done/D-ZEROCMD.md)).
- **Entries:** $5604 and $402D, which MSXDOS.SYS calls, and ALLOC's IX / IY as the references
  ([D-DOSDEFACTO](../../../todo/done/D-DOSDEFACTO.md)); FORMAT's keys ([D-FMTKEYS](../../../todo/done/D-FMTKEYS.md),
  [D-FMTBADCHOICE](../../../todo/done/D-FMTBADCHOICE.md)).

What only Disk BASIC meets: every file statement runs on the kernel's FCB calls, as the CF-3300's Disk BASIC
([D-BASCHANBDOS](../../../todo/done/D-BASCHANBDOS.md), [D-BASDUP](../../../todo/done/D-BASDUP.md)); BLOAD and INPUT$
at the CF-3300's speed ([D-BLOADSPEED](../../../todo/done/D-BLOADSPEED.md),
[D-INPUTSPEED](../../../todo/done/D-INPUTSPEED.md)); CALL FORMAT writes ([D-CALLFORMAT](../../../todo/done/D-CALLFORMAT.md));
a full disk, an ejected disk and a one-drive `COPY "A:X" TO "B:Y"` as the CF-3300
([D-DISKFULLSTAMP](../../../todo/done/D-DISKFULLSTAMP.md), [D-EJECTOPEN](../../../todo/done/D-EJECTOPEN.md),
[D-DSKIBCOPY](../../../todo/done/D-DSKIBCOPY.md)).

Known differences: as under cbios-disk-rom-4. One BIOS-side gap is C-BIOS's own: CHGET draws no cursor while it
waits, so MSX-DOS's prompts show none ([D-DOSCURSOR](../../../todo/done/D-DOSCURSOR.md); fixed in zerobas's repack as
chget-cursor, now in C-BIOS).

## Since cbios-disk-rom-3

Each measured against the CF-3300 (or both references) and gated; the item files hold the evidence. What a
BASIC-less C-BIOS meets:

- **Speed:** a read of whole sectors goes to the drive as one DSKIO per run of consecutive sectors, and a transfer
  into pages 0-1 under MSX-DOS switches page 1 with ENASLT instead of bouncing every sector through page 3. COPY of a
  32 KB file at A> took 23.5 s at cbios-disk-rom-4 (the CF-3300 21.8 s; cbios-disk-rom-3 took 33.0 s).
- **RAM:** the transfer code is copied per call to $F0C5-$F154, inside the disk ROM's own claim; the page-1 mover
  (42 B) sits at $F1D9 in the fixed work area; one more fixed word, $F1BD-$F1BE, just below the motor's count.
- **BIOS entries:** the boot date question reads its line with INLIN ($00B1) into BUF ($F55E), as the BIOS's own
  screen editor; CTRL-STOP leaves the date as it is.

What only Disk BASIC meets: DSKI$ / DSKO$ take their arguments through MS-BASIC's FRMQNT, as the CF-3300 converts
them; CALL SYSTEM hides the function-key row through ERAFNK ($00CC) after setting CRTCNT to 24; the disk-swap prompt
is one text for BASIC and MSX-DOS.

Known differences: as under cbios-disk-rom-2, plus the boot date line's DEL, which C-BIOS's INLIN handles
differently from the VG-8020's ([D-DATEDEL](../../../todo/done/D-DATEDEL.md)).

## Since cbios-disk-rom-2

Each measured against the CF-3300 (or both references) and gated; the item files hold the evidence. What a
BASIC-less C-BIOS meets:

- **The drive motor** goes off 2.0 s after the last transfer, counted on **H.TIMI** ($FD9F) as on the CF-3300:
  INIT saves the hook's 5 bytes to $F1C0-$F1C4 and chains to them after its count ($F1BF). The host's interrupt
  routine must call H.TIMI on each VDP interrupt, as an MSX BIOS does; at 60 Hz the 100 frames are 1.67 s
  ([D-MOTORTIMI](../../../todo/done/D-MOTORTIMI.md), disk/docs/hooks/H.TIMI.md).
- **DSKIO:** a READ that finds no sector answers 2 (not ready), as the CF-3300's.
- **The FDC window:** no code lies in $7F80-$7FBF, where the WD2793's registers are mirrored; the build refuses any.
- **The sources:** disk/kernel.asm is now 13 consecutive pieces (the build's file list, 26 files), and disk/docs/
  ships with them: the product pages the source comments point at.

What only Disk BASIC meets (zerobas BASIC, or MS-BASIC on the VG-8020 and NMS 1200, through MS-BASIC's own hooks
and entries):

- every disk statement and function on MS-BASIC's hook convention (OPEN / CLOSE, PRINT # / INPUT #, GET / PUT,
  FIELD / LSET / RSET, LOAD / SAVE / MERGE, BSAVE / BLOAD, KILL / NAME / COPY, FILES, DSKF, DSKI$ / DSKO$, the
  disk error texts 60-71);
- CALL SYSTEM writes and closes the open files first; a channel writes each sector once, whole; LOAD and BLOAD
  read with the kernel's RDBLK, SAVE and BSAVE write with its WRBLK, and COPY runs on SFIRST / FOPEN / FMAKE /
  RDBLK / WRBLK / FCLOSE / SNEXT, as the CF-3300's Disk BASIC (each faster than the CF-3300's); a swap writes the
  held sector and the FAT before it changes $F33F, as the CF-3300.

## Since cbios-disk-rom-1

Each measured against the CF-3300 (or both references) and gated; the item files hold the evidence.

- **Drives:** every FCB function, SNEXT and GETALLOC select (and prompt for) their own drive ([D-DOSDRVBX2](../../../todo/done/D-DOSDRVBX2.md)); the swap
  prompt waits after "ready" and prints its CR LF after the key, under MSX-DOS and BASIC ([D-SWAPCRLF](../../../todo/done/D-SWAPCRLF.md)).
- **DSKIO / PHYDIO:** a media byte below $F8 is refused with 12; a write past the last cylinder answers 8, a read 2
  ([D-DSKIOCYLW](../../../todo/done/D-DSKIOCYLW.md)); a transfer whose last sector passes $FFFF is refused up front ([D-PHYDIOWRAP16](../../../todo/done/D-PHYDIOWRAP16.md)).
- **DSKCHG / GETDPB:** DSKCHG reads again 60 interrupts after its last read (the CF-3300's 57 .. 64); its reading
  answer returns the media byte, C as entered and B $FF on a mismatch ([D-DSKCHGFF](../../../todo/done/D-DSKCHGFF.md)); a GETDPB no longer
  restarts its count.
- **BDOS:** WRBLK holds a part-written sector and writes a whole one in the call (the 32 KB WSEEK write 0.6x the
  CF-3300's time, [D-BLKIOPERCALL](../../../todo/done/D-BLKIOPERCALL.md)); FOPEN refuses an extent the file lacks ([D-FCBEXTENT](../../../todo/done/D-FCBEXTENT.md)); WRRND / WRZER leave
  the references' FCB (+12, +32, +28..31, [D-WRZEREXT](../../../todo/done/D-WRZEREXT.md)); WRZER writes 128-byte records whatever the record
  size ([D-WRZERHL](../../../todo/done/D-WRZERHL.md)); the DTA cells start at $0000 and DSKRST resets them to $0080 ([D-F37DDTA](../../../todo/done/D-F37DDTA.md)).
- **Room:** five carve rounds (~140 B) paid for these; the ROM is near full again, so a further fix starts with a
  carve.

## Known differences from the CF-3300

| what | on the CF-3300 | here | item |
|---|---|---|---|
| the drive-A DPB with a foreign claim N > 0 | at $F195 − N | at $F195 ($F355 says so) | [D-CLAIM473](../../../todo/done/D-CLAIM473.md), option 2 later; not gated (diskguard reads no DPB address) |
| the date's format at COMMAND.COM's prompt | `84-01-01` | `1984-01-01` | the main ROM's country setting, not the disk ROM's |

The real-disk corpus (`probes/disk/diskcorpus_run.py`) is the broader check: 143 images, most of which run on both
zerobas and the CF-3300.
