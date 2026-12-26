<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->
<!-- example: verify=no reason="no example: MSX-DOS needs a system disk the example checker does not mount; the BDOS gates below cover it" -->

# MSX-DOS — booting DOS, the BDOS, and the way back to BASIC

> **Status (2026-10-21):** zerobas's disk ROM boots MSX-DOS 1 from a system
> disk and services the BDOS functions DOS 1 programs use, compared with the
> CF-3300 by standing gates; `A>BASIC` returns to Disk BASIC (since
> 2026-10-02), and `CALL SYSTEM` goes back to DOS (since 2026-10-09). Not
> there: BDOS calls through `&HF37D` answer a subset of the functions only.
> Speed is deliberately left out of these docs until on-par speed is
> established for every keyword.

## Summary

MSX-DOS 1 is the disk operating system of a disk MSX1. It lives on the disk,
not in ROM: `MSXDOS.SYS` is the kernel and `COMMAND.COM` the shell that shows
the `A>` prompt. zerobas does not include either file; it provides the **disk
ROM** they run on. Insert an MSX-DOS 1 system disk and power on, and the
disk ROM loads DOS instead of starting BASIC.

A program running under MSX-DOS asks for services — print a character, open
a file, read a record — by calling address `&H0005` with a function number
in register C: the BDOS, the CP/M-style interface MSX-DOS publishes. Much of
the work behind those calls is done by routines in the disk ROM, at addresses
`MSXDOS.SYS` expects. zerobas implements those routines with its own code,
and checks them by running the same test programs under the stock CF-3300
and under zerobas's disk ROM.

## How it works

### Booting a DOS disk

At power-on the disk ROM's `INIT` reads sector 0 of the disk to `&HC000`. If
its first byte is `&HEB` or `&HE9` (a boot sector), it calls the boot program
at `&HC01E` twice: first with the carry clear, then — after switching RAM
into page 0 and laying out the page-0 environment DOS needs — with the carry
set, which on a system disk loads `MSXDOS.SYS` and never returns. A data disk
returns, and BASIC starts as usual (MSX2 Technical Handbook, chapter 3; the
contracts are in [spec-diskrom-kernel.md](../archive/disk/spec-diskrom-kernel.md)).

What the boot program finds at that second call matters to custom boot code,
and zerobas matches the CF-3300 there since 2026-10-23 (D-BOOTREGS). It is entered
with `DE=&HF368` and `HL=&HF323`. A jump to `&H0000` goes on into the disk
system's BDOS with the program's `C` unchanged. The BDOS (through `&H0005` or
`&HF37D`) answers even after the program has switched RAM into page 1. And an
inter-slot call (`RST &H30`) to a slot number marked "expanded" whose slot is not
expanded runs the code where it is, without switching slots.

`MSXDOS.SYS` then loads `COMMAND.COM`, which prints, in order,
`MSX-DOS version 1.03`, `Copyright 1984 by Microsoft`,
`COMMAND version 1.08` (on the gates' DOS disk), `Current date is Sun 84-01-01` and
`Enter new date:`, and after the date the `A>` prompt. With an
`AUTOEXEC.BAT` on the disk it runs that file instead of asking for the date.

DOS reads a work area at `&HF100`–`&HF3FF` (drive parameter blocks, the
drive table, small resident routines) that the disk ROM lays out, and calls
the disk ROM at fixed addresses; the full list is in
[spec-diskrom-kernel.md](../archive/disk/spec-diskrom-kernel.md) §1–§7. One
example: `&H4030` returns the work-area pointer, `&HDD0E` as on the CF-3300,
and that value decides where DOS puts its kernel in RAM (`&HD606`).

### The BDOS: functions through `&H0005`

C holds the function number; DE points at a file control block (FCB), a
buffer or a string; the answer comes back in A (and HL, BC for some). These
are the MSX-DOS 1 functions; zerobas implements all of them except the two
in the last row, and each was compared with the CF-3300, by the exercisers
below or by the boot and `DIR` themselves.

| group | functions (`C`) |
|---|---|
| console | `&H00` end program, `&H01` read a key with echo, `&H02` print a character (in E), `&H06` direct console I/O, `&H07` / `&H08` read a key without echo, `&H09` print a `$`-terminated string, `&H0A` read a line, `&H0B` is a key waiting, `&H0C` version (`A=&H22`) |
| printer | `&H05` print a character on the printer (through the BIOS printer routine) |
| drives | `&H0D` reset (the transfer address back to `&H0080`), `&H0E` select a drive, `&H18` logged-in drives, `&H19` current drive, `&H1A` set the transfer address, `&H1B` free space, `&H2E` verify flag |
| files | `&H0F` open, `&H10` close, `&H11` / `&H12` search the directory, `&H13` delete, `&H14` / `&H15` read / write the next record, `&H16` create, `&H17` rename, `&H21` / `&H22` read / write a random record, `&H23` file size, `&H24` set the random record, `&H26` / `&H27` write / read a block of records |
| sectors | `&H2F` / `&H30` read / write absolute sectors |
| date and time | `&H2A` / `&H2B` get / set the date, `&H2C` / `&H2D` get / set the time |
| not on this machine | `&H03` / `&H04` auxiliary in and out (no serial device) |

Some details a program can see:

- **The date** is kept as a day count since 1980-01-01 at `&HF33B`: 1461
  (1984-01-01) from power-on, as on the CF-3300. `&H2B` checks the date (an
  impossible one returns `A=&HFF` and changes nothing; years 1980–2099 are
  accepted); `&H2A` also returns the day of the week; every file written
  under DOS is stamped with it, and `&H10` re-dates a file that was written
  while open.
- **The time**: `&H2C` returns a time of zero and `&H2D` does not change it.
  This matched the CF-3300 in the `BDOSX2` exerciser, whose comparison lets
  the seconds differ by one.
- **The verify flag** is stored and has no effect on writes — on the CF-3300
  neither.
- **The free space** of `&H1B` is what `DIR` prints at the end of a listing,
  identical on both machines.

### MSX-DOS from BASIC: `&HF37D`

On a disk MSX the work-area cell `&HF37D` holds a jump to the disk system's
BDOS entry, so machine code called from Disk BASIC can make BDOS calls too.
zerobas puts a jump to its own small dispatcher there. It answers console
output, direct console input, console status, string output, the version
(`&H22`, DOS 1), disk reset, select drive, open, close, search first and next,
delete, read and write the next record, create, rename, the logged-in drives, the current
drive, set the transfer address, the allocation figures, read a block, the
date, the time (always 0:00, there is no clock), the verify switch, and
reading or writing whole disk sectors (`&H02`, `&H06`, `&H09`,
`&H0B`-`&H1B`, `&H27`, `&H2A`, `&H2C`, `&H2E`-`&H30`), and returns `A=&HFF`
for anything else. Setting the transfer address also stores it in `&HF23D`,
the work-area cell the CF-3300 keeps it in.

A disk's own boot loader is the usual caller: it runs while the disk system is
switched in, prints a title, finds and opens its file, and reads it in one
block. The CF-3300 answers that whole sequence and so does zerobas since
2026-10-21. Some loaders read sectors directly instead (function `&H2F`);
zerobas answers that since 2026-10-22. A loader may also switch RAM into the
memory range the disk system occupies and read its program there; the data
then has to land in that RAM, not in the disk ROM. zerobas does so since
2026-10-22, for a boot loader and for an MSX-DOS program alike: reading a
block (`&H27`) or a record (`&H14`), or the entry a file search (`&H11`)
returns -- the search entry byte for byte, in both of the reference's forms
(the FCB form elsewhere, the raw directory entry at +1 in that range).

An MSX-DOS program itself runs with RAM in `&H4000`-`&H7FFF`, as on the CF-3300:
MSX-DOS switches the disk system in around each of its own calls and RAM back
after. Before 2026-10-23 zerobas left the disk ROM there, so a program's own
stores to that range were lost (D-TPAP1). The program can also call the
standard slot routines at the bottom of memory -- read or write a byte in
another slot (`&H000C`, `&H0014`), call into one (`&H001C`, and the `RST &H30`
form), or switch one in (`&H0024`) -- and they answer as on the CF-3300. Before
the same fix, zerobas ignored the slot asked for and the `RST &H30` call never
returned; now they hand the call to the BIOS's own routines. A program that calls the disk
system through `&HF37D` instead of `&H0005` gets the same answer as through
`&H0005`, as on the CF-3300 (also 2026-10-23).

Machine code called from a BASIC program (with `USR`) reaches the
same functions: there the disk system is not switched in, so zerobas's jump
leads to a small routine in RAM that calls it across the slots and comes back.
A search for a file from a `USR` routine answers `A=0` and fills the transfer
area on both machines.

### From BASIC to DOS and back

- **`CALL SYSTEM`** (or `_SYSTEM`) leaves Disk BASIC for MSX-DOS, as on the
  CF-3300 (since 2026-10-09, D-CALLSYSTEM). It works only when the machine
  booted into MSX-DOS first; after a boot from a data disk it is `Illegal
  function call`. What it looks at is the work-area byte `&HF346`: 0 after a
  data-disk boot, 255 once MSX-DOS has run (and still after `A>BASIC`). So
  after booting straight into BASIC, `POKE &HF346,1` with a system disk in the
  drive makes `CALL SYSTEM` start DOS, and `POKE &HF346,0` after a DOS boot
  makes it `Illegal function call` (zerobas since 2026-10-23, D-F346). It
  closes every open file, removes the function-key row,
  and starts DOS again *warm*: straight to `A>`, with no banner, no date
  question and no `AUTOEXEC.BAT`, and the screen as it was. `MSXDOS.SYS` and
  `COMMAND.COM` are read from the disk again, so the system disk must be in
  the drive; a disk that does not boot gives `Syntax error`, and without
  `COMMAND.COM` DOS asks for the DOS disk. It takes nothing after the name:
  `CALL SYSTEM("DIR")` is a `Syntax error`. Under another BASIC (the disk ROM
  in a VG-8020) `CALL SYSTEM` reaches the disk ROM through the cartridge
  header's statement entry and behaves the same; files opened there are not
  closed first, because that BASIC cannot open a disk file yet.
- **`A>BASIC`** (COMMAND.COM's `BASIC` command) calls the disk ROM's standard
  entry at `&H4022`, "start BASIC". zerobas has it since 2026-10-02
  (D-DOSBASIC): Disk BASIC starts as at power-on, but without booting DOS
  again and keeping the DOS date, so a program `SAVE`d there carries the date
  typed in DOS — `&H279F` = 1999-12-31 in the test, as on the CF-3300.
  Whether `AUTOEXEC.BAS` runs after `A>BASIC` has not been measured. Under
  another BASIC (the disk ROM in a VG-8020) the restart is that machine's own
  reset: its BIOS runs every cartridge's start-up again, and the disk ROM, which
  finds its mark kept, skips the DOS boot and the date question.
- **`&HF368` and `&HF36B` are inert in BASIC.** Under DOS they switch the disk
  ROM or RAM into page 1 for a program. A machine-code routine that `CALL`s
  either one from BASIC gets the slots back exactly as they were, on the
  CF-3300 both before any DOS session and after `A>BASIC`, and on zerobas
  since 2026-10-23 (D-TPAPTAIL (c)).

### `AUTOEXEC.BAT` and `AUTOEXEC.BAS`

- **`AUTOEXEC.BAT`** is run by `COMMAND.COM` itself when DOS starts cold. The
  disk ROM's part is to clear the cell DOS reads to tell a cold start from a
  warm one (`&HF340`). The standing BDOS gates start every test program this
  way, with no keys typed.
- **`AUTOEXEC.BAS`** is run by Disk BASIC when it starts and MSX-DOS does not
  (MSX2 Technical Handbook, chapter 3). Measured on the CF-3300 and matched
  since 2026-07-05: exactly that name, anywhere in the directory; loaded and
  run after the banner, before the first prompt; nothing at all if it is
  absent or empty. On a system disk DOS boots, and `AUTOEXEC.BAS` is not
  run (the Handbook's rule; `AUTOEXEC.BAT` is DOS's counterpart).

### Out of scope

- **MSX-DOS 2** and its functions: MSX-DOS 1 is the target.
- **A second physical drive.** DOS sees drives A: and B: on the one drive,
  as on the CF-3300; how zerobas behaves when DOS addresses B: has not been
  measured, and the swap prompt is still to be built
  ([disk](disk.md), D-DSKIB).
- **Formatting from DOS.** `FORMAT` asks for the drive and one of the
  CF-3300's four layouts, as there, and leaves the same disk: the two images
  agree byte for byte except the boot code, which is zerobas's own and boots
  MSX-DOS ([gate](../../probes/disk/fmtdos_acceptance.py)). `CALL FORMAT` in
  BASIC runs the same dialogue ([disk](disk.md)).
- **Memory mappers.** The CF-3300 is a plain 64 KB machine; the DOS hooks for
  switching memory segments are empty, as on the reference.

## Differences from the reference

- **`CALL SYSTEM` with `MSXDOS.SYS` deleted**: the CF-3300 repeats `Boot
  error` / `Press any key for retry`; zerobas restarts Disk BASIC with its
  banner (TODO.md D-SYSBOOTERR).
- **`CALL SYSTEM` after a data-disk start with the DOS disk put in later**: the
  CF-3300 restarts Disk BASIC; zerobas answers `Illegal function call`
  (D-SYSLATE).
- **BDOS through `&HF37D`** does not yet answer the random record functions,
  file size and the block write (`&H21`-`&H24`, `&H26`, `&H28`), which both
  references answer from BASIC; a rename's `?` in the new name is taken
  literally (unmeasured on the references); and
  three it answers come out differently there — closing a file that was never
  opened, a sequential read from one, and the block read's counts
  ([`bdosset_run.out`](../../evidence/bdosset_run.out)). It also uses the sector buffers BASIC's open
  files use, without saving them: the buffer audit of 2026-09-24 (TODO.md)
  names it as the one crossing that cannot be guarded, because the caller is
  the user's machine code.
- **A block write of zero records before the end of a file** (`&H26` with
  HL=0, which shrinks it): zerobas sets the new size and frees the rest of
  the chain, so the following close succeeds; the CF-3300 leaves the chain
  allocated and its close fails. A deliberate, signed-off difference.
- **Set random record** (`&H24`): zerobas computes the CP/M record position
  from the FCB; the CF-3300 sets the field to 1. Deliberate; the gate excuses
  those bytes.
- **After `A>BASIC`** the CF-3300 shows its BASIC banner, 23430 bytes free and
  `Disk BASIC version 1.0`; zerobas shows its own banner and its `ZB` prompt.

## What we found, and how

- **`CALL SYSTEM` did not go by `&HF346`** (fixed 2026-10-23, D-F346, from
  Joost's memory of real machines: *"if you boot into basic and not into dos
  first, if you do poke &hf346,1 you can do call system"*). Measured with a
  disk swapped in mid-session: on the CF-3300 the cell reads 0 after a data
  disk and 255 after DOS, `POKE &HF346,1` then `CALL SYSTEM` reached `A>`, and
  `POKE &HF346,0` after DOS gave `Illegal function call`. zerobas kept its own
  record of whether DOS had booted, so both POKEs did nothing
  ([before and the CF-3300](../../evidence/f346_run.out),
  [after](../../evidence/f346_after.out)). The VG-8020 with an NMS 1200 agrees
  where it could be read (0 after a data disk, `Illegal function call` without
  the POKE); its rows after a DOS boot came back blank to the text capture.
- **The two page-1 switches stayed live after `A>BASIC`** (fixed 2026-10-23,
  D-TPAPTAIL (c)). A small routine of our own, run from a `T.BAS` file, called
  `&HF368` and `&HF36B` and recorded the slot registers before and after. On the
  CF-3300 nothing changed, before a DOS session and after one. zerobas, after
  `A>BASIC`, rewrote slot 3's subslot register, because both entries still
  pointed at their DOS bodies
  ([before](../../evidence/f368use_run.out),
  [after](../../evidence/f368use_after.out)). Starting BASIC from DOS now
  turns them back into plain returns, as they are before any DOS session.
  Typing the routine in line by line had not worked: the lines landed in the
  CF-3300's date question ([`f368bas_nodos.out`](../../evidence/f368bas_nodos.out)).
- **A disk's boot code took another road after D-TPAP1** (fixed 2026-10-23,
  D-BOOTREGS). Re-running the disk collection after the page-1 fix showed four
  `fray` disks stuck where they used to reach their menu. Breakpoints on our own
  observed addresses, reading only registers and RAM data, found four
  differences from the CF-3300 in what the boot code finds
  ([`fray_c01e.out`](../../evidence/fray_c01e.out),
  [`wboot_run.out`](../../evidence/wboot_run.out),
  [`bootcallf_run.out`](../../evidence/bootcallf_run.out)): the two
  registers, the jump at `&H0000`, the BDOS with RAM in page 1, and the
  inter-slot call to a mis-marked slot. The boot code's `RST &H30` to "slot
  `&H80`" is answered from RAM on the CF-3300 and by the BIOS on every other
  reference, MSX2 and up included
  ([`bootcallf_gen.out`](../../evidence/bootcallf_gen.out)); zerobas hands it to
  the BIOS, which the `fray` disks need on an MSX2.
- **A game's boot loader could not find its own file** (2026-10-21,
  D-BDOSBASIC slice 1). A disk of the collection prints its title, then asks
  the disk system to search for its program, open it and read it; on zerobas
  the search was not answered and the machine fell back to BASIC. A breakpoint
  on `&HF37D`, reading only registers, showed the CF-3300 answering all five
  calls ([`bootpath_robocop_bdos.out`](../../evidence/bootpath_robocop_bdos.out));
  zerobas now answers them with the same results
  ([`bdosb_robocop_ret.out`](../../evidence/bdosb_robocop_ret.out)). The game
  itself then still behaves differently on the two machines.
- **From a BASIC program the BDOS door led into BASIC** (fixed 2026-10-21,
  D-BDOSBASIC slice 2). A `USR` routine asking for a file search got a
  meaningless answer on zerobas and `A=0` with the file's entry on the CF-3300
  ([`bdos_sfirst.out`](../../evidence/bdos_sfirst.out)): the jump at
  `&HF37D` pointed into the disk system, which is not switched in while BASIC
  runs. It now goes through a routine that switches it in
  ([`bdosb2_sfirst_zb.out`](../../evidence/bdosb2_sfirst_zb.out)).

- **The character to print is in register E, not A** (2026-06-30). Reading A
  worked for the first lines of the boot and printed garbage for everything
  after.
- **A value returned in HL is overwritten** by DOS's common exit unless the
  handler clears a flag cell first (`&HF306`, 2026-07-02). Found on `DIR`'s
  `bytes free` footer; every handler that returns HL now clears it.
- **On zerobas's C-BIOS machine, cells set "only if empty" were never set.**
  The disk ROM builds the DOS work area only when RAM reads `&HFF`, as on the
  CF-3300; C-BIOS fills that RAM with `&HC9`. Three times this hid a fault the
  CF-3300 test machine could not show: DOS warm-started with no banner and no
  `AUTOEXEC.BAT` (`&HF340`, 2026-07-07), function `&H18` reported eight drives
  (2026-07-07), and `&H09` printed nothing (D-STROUT, 2026-10-02). Such cells
  are now set before the check, and `make bdos-cbios-selfcheck` runs the
  exercisers on the C-BIOS machine.
- **`MODE 40` and `MODE 32` at `A>` did not change the screen** (fixed
  2026-10-10, D-DOSMODE40). `COMMAND.COM` stores the new width and then asks
  the BIOS to set the screen up again (`INITXT` / `INIT32`) through the
  standard inter-slot call. While DOS runs, page 0 is RAM, and zerobas's
  inter-slot call jumped to the BIOS address in that RAM instead of switching
  the BIOS in, so only the width cell changed and the following lines came out
  at odd columns. It now pages the BIOS in for the call; the console cells and
  the screen after `MODE 40`, `DIR` and `MODE 32` match the CF-3300.
- **Closing a file that was never opened damaged another file** (fixed
  2026-11-11, D-BDOSUNOP). The CF-3300 closes a file control block only if
  the directory entry it points at still carries its name; otherwise close
  answers `&HFF` and writes nothing. zerobas wrote that entry regardless, so
  closing a block for one file could zero the first cluster and size of
  another. Separating the two candidate rules needed a file that exists but
  was never opened. The gate written for it then found a second cause: after
  a cold boot zerobas believed a file was open for writing, so the very first
  close wrote a directory entry from leftover values. Reading the next record
  of a never-opened block now answers end of file, as there.
- **`CALL SYSTEM` was a `Syntax error`** (fixed 2026-10-09, D-CALLSYSTEM).
  Measured first, with and without a system disk and with disks swapped
  mid-session: the CF-3300 refuses with `Illegal function call` unless DOS
  was booted, and returns warm. The cell DOS reads for warm or cold
  (`&HF340`) turned out to hold the same value after both kinds of boot, so it
  cannot be the mark; zerobas keeps its own.
- **`CALL SYSTEM` under another BASIC was a `Syntax error`** (fixed
  2026-12-08, D-FOREIGNBASIC): the disk ROM's statement entry answered only
  `CALL FORMAT`.
- **`A>BASIC` under another BASIC lost the disk** (fixed 2026-12-08,
  D-FOREIGNBASIC): with the disk ROM in a VG-8020, every disk command after
  `A>BASIC` was `Illegal function call`. The restart went through the main
  ROM's cartridge start-up address, which only zerobas's main ROM has, so the
  disk ROM never set itself up again.
- **`A>BASIC` returned to `A>`** (fixed 2026-10-02, D-DOSBASIC): zerobas had
  put its own banner routine at `&H4022`, the standard "start BASIC" entry.
- **Set-date did nothing** (fixed 2026-10-01, D-DOSDATE): `&H2B` ran into the
  get-time routine and returned 0 by luck; the CF-3300 keeps the day count,
  and every stamp now reads it.
- **The first BDOS gate passed for the wrong reason** (2026-07-04): its
  comparison anchors were not armed, so it compared nothing. The same review
  found random-record reads and writes using the wrong record — their work
  cells were in ROM, so writes to them were lost — which no memory comparison
  could see; reading the disk image back did.

## How zerobas does it

The DOS boot is `boot_disk` in [disk/init.asm](../../disk/init.asm), with
`set_ramad` and `build_resident` laying out the work area and `dos_handoff`
in [disk/runtime.asm](../../disk/runtime.asm) setting the cells DOS reads at
its start. The BDOS handlers sit at the fixed addresses `MSXDOS.SYS` calls,
in [disk/kernel.asm](../../disk/kernel.asm),
[disk/fat.asm](../../disk/fat.asm) and
[disk/runtime.asm](../../disk/runtime.asm); `basent_body` is the
`A>BASIC` entry and `hk_system` in [disk/kernel.asm](../../disk/kernel.asm) is
`CALL SYSTEM`, reached from `ex_call` in [basic/format.asm](../../basic/format.asm)
through the hook cell `&HFDF4`. Because those addresses are fixed, the ROM's free space is in
pads between them ([disk-rom-layout.md](../disk-rom-layout.md)). The
`&HF37D` dispatcher is `bdos_entry` in [disk/driver.asm](../../disk/driver.asm).

The design follows two rules from
[spec-diskrom-kernel.md](../archive/disk/spec-diskrom-kernel.md) §8: toward
DOS, match the addresses and register contracts exactly; toward the BIOS,
use only documented entries and the slot work area, so the same ROM works on
C-BIOS and on the CF-3300's own BIOS. Everything was found black-box —
registers, memory and screens of the running machines; `MSXDOS.SYS`,
`COMMAND.COM` and the CF-3300's disk ROM are never disassembled. The history
is in [tier2-STATE.md](../archive/disk/tier2-STATE.md) and the per-function
evidence in [tier2-bdos-coverage.md](../archive/disk/tier2-bdos-coverage.md).

## Related pages

[Disk](disk.md), [files and devices](files-and-devices.md),
[ROM layout](rom-layout.md), [memory map](memory-map.md),
[errors](errors.md); keyword pages [`FILES`](../keywords/FILES.md),
[`SAVE`](../keywords/SAVE.md), [`DSKF`](../keywords/DSKF.md).

## Tests that cover it

- `make bdos-acceptance` — the exercisers `BDOSX`, `BDOSX0` and `BDOSX2` to
  `BDOSX8` (our own `.COM` programs, started from `AUTOEXEC.BAT`) on the stock
  CF-3300 and on the CF-3300 with zerobas's disk ROM; the memory they leave
  and the BDOS calls they make must match.
- `make bdos-cbios-selfcheck` — the same exercisers on zerobas's C-BIOS
  machine.
- `make dosbasic-acceptance` — `A>BASIC`, then `SAVE`, with the DOS date.
- `make dosmode-acceptance` — `MODE 40`, `DIR`, `MODE 32` at `A>`: the
  console cells and the screen after each, against the CF-3300.
- `make callsystem-acceptance` — `CALL SYSTEM` after a data-disk boot and
  after a DOS boot: the error, the warm return, a file left open, and a
  missing `COMMAND.COM`.
- `make dosdate-acceptance`, `make strout-acceptance` — dates and stamps;
  function `&H09`.
- `make wrblkalt-acceptance` — block reads and writes with two files open.
- `make bdosunop-acceptance` — close and read-next on blocks never opened:
  every answer, every block afterwards and the directory entries, against
  the CF-3300.
- `make diskbasic-acceptance` — its `AUTOEXEC` cell runs `AUTOEXEC.BAS`.
- `make unit-test` — host tests of the FAT and date routines.
