<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Boot and INIT: from power-on to a prompt

A disk ROM starts twice: once in the BIOS's cartridge scan (**INIT**) and once when BASIC finishes its cold
start (**H.RUNC**). Between the two it claims RAM, claims hooks and sets up the drives; after the second it
either boots MSX-DOS or hands the screen back to BASIC.

```mermaid
sequenceDiagram
    participant BIOS as Main BIOS
    participant DR as Disk ROM
    participant BAS as MS-BASIC
    BIOS->>DR: INIT (cartridge scan, SP below the RAM it claims)
    Note over DR: HIMEM down (step 1), rebuild BASIC's layout,<br/>claim hooks, set up the drives
    DR-->>BIOS: return
    BIOS->>BAS: cold start
    BAS->>DR: H.RUNC
    Note over DR: HIMEM down (step 2), buffers, boot sector to $C000
    alt a DOS boot sector and MSXDOS.SYS
        DR->>DR: MSX-DOS (never returns)
    else no DOS
        DR->>BAS: banner, then jump into BASIC with RUN"AUTOEXEC.BAS
    end
```

## INIT

The BIOS finds the disk ROM by its `AB` header and calls its INIT. What a disk ROM may rely on there:

- **The stack lies below the RAM it is about to claim.** The VG-8020's scan runs at SP = $F08E, under the
  layout's STKTOP. A host that calls INIT on a stack inside the claimed RAM gets its stack overwritten.
- **MS-BASIC's memory layout is already in place**, so the disk ROM can rebuild it under a lower HIMEM:

| Cell | Rule |
|---|---|
| MEMSIZ ($F672) | HIMEM − $218 |
| STKTOP ($F674) | MEMSIZ − 200 |
| FILTAB ($F860) | MEMSIZ + 2 |
| SAVSTK ($F6B1) | STKTOP − 2 |
| TXTTAB / VARTAB / BOTTOM | unchanged ($8001 / $8003 / $8000) |

INIT is entered with the disk ROM's own slot in A (and C): $87, slot 3-1, on the CF-3300.

The keys are looked at first, then a short beep sounds (the BIOS's `BEEP`), once per start however many disk ROMs there are. A key that is down as the beep begins counts, also when it is let go
during it; one that is pressed during it does not. CTRL gives a single drive one letter, B: is then no second name for it
([startbeep_probe.out](https://github.com/andete/zerobas/blob/02db6c303428/evidence/startbeep_probe.out)).

SHIFT keeps the disk ROM out, and the ones after it too. DEVICE ($FD99) counts the disk ROMs during the start, and INIT goes by it:

| DEVICE at INIT | what the disk ROM does |
|---|---|
| 0: it is the first | looks at SHIFT. Held: it writes $FF into DEVICE and does nothing else. Not held: it starts |
| 1 to $7F | adds its drives to DRVTBL ($FB21) and counts DEVICE up. SHIFT makes no difference, the first disk ROM has decided |
| $80 to $FF | nothing at all |

Three machines of different makers do the same (`evidence/shiftstart_probe.out`).

In INIT the disk ROM:
1. lowers HIMEM ($FC4A) to its first value ($F195 on the CF-3300, through $F1BF) and rebuilds the layout under it;
2. writes its work area's base ($F1BF on the CF-3300) into SLTWRK for its own slot;
3. claims its hooks (see [How a hook works](basic-hooks.md)) — H.RUNC among them, and [H.PHYD](../hooks/H.PHYD.md),
   whose five bytes become `F7 <slot> $10 $40 C9`: an inter-slot call to its own DSKIO;
4. counts its drives: it selects the second one and steps its head outward until the drive reports track 0. No drive, no report. The answer goes to $F1C8;
5. sets up the drives: the number of letters, DRVINF ($FB21), the drive table, so that a later cartridge's code
   finds the disk system up;
6. closes BASIC's file 0 (its mode byte := 0), so that BASIC does not "close" garbage as a cassette file.

**RAMAD0–3** ($F341–$F344) hold the slot of the RAM in each page from the Disk BASIC prompt on, on both references. The
main BIOS leaves them alone, so the disk ROM fills them, and MSX-DOS reads them to put RAM in page 0. Pages 2 and 3 are the slots
the BIOS put there. For pages 0 and 1 it is the lowest slot, then the lowest subslot, with RAM in that page, also when page 3's RAM
is in another slot ([ramslots_ref.out](https://github.com/andete/zerobas/blob/5750a7980560/evidence/ramslots_ref.out)).

MSX-DOS needs RAM in all four pages. On a machine with less, a disk's boot sector is called once, with Cy = 0, and never a second
time with Cy = 1; Disk BASIC starts.

## H.RUNC: the second step

BASIC calls H.RUNC once in its cold start, after the cartridge scan (and again on NEW, RUN and each typed
program line, which the disk ROM ignores by putting the hook back to `ret`). In the first call the disk ROM:

1. lowers HIMEM the rest of the way ($DF93 on the CF-3300: the value MSX-DOS runs with) and rebuilds the layout;
2. returns at once when a cartridge is what the machine starts: one that has put something other than `ret` in H.STKE
   ($FEDA), or that holds a BASIC program. No boot sector is read, no date is asked, no banner is printed and no
   AUTOEXEC.BAS runs; BASIC sees to the cartridge;
3. calls the main ROM's start-up screen routine (the word at $7D2F, through RDSLT and CALSLT): TEXT1 with 37
   columns on the European MSX1 machines, SCREEN 1 on the Japanese ones, and from MSX2 on the screen the clock chip keeps;
4. reads the boot sector (logical sector 0) to $C000.

The turbo R's MSX-DOS 2 kernel makes the same test before its own start. It then takes its MSX-DOS 1 mode, so the
cartridge runs on the Z80, with the memory of Disk BASIC 1.0.

| | HIMEM at INIT | after H.RUNC | Disk BASIC | FRE(0) in Disk BASIC |
|---|---|---|---|---|
| National CF-3300 | $F195 | $DF93 | $DE77 | 23430 |
| ours | $F195 | $DF93 | $DE77 | 23430 |

## As the second disk ROM

The first disk ROM in the slot scan is the master of the disk system: a cartridge with MSX-DOS 2, or any maker's interface with Disk BASIC 1. The cell DEVICE ($FD99)
says so: it is 0 for the first disk ROM and counts the ones that started. A later disk ROM offers its driver only. It claims no hook but H.TIMI, and its H.RUNC never runs.

| In INIT | The references | Ours |
|---|---|---|
| DRVTBL ($FB21), the first free pair | its number of drives, its slot | the same; two letters with two drives, or with one drive unless $F33F is 0 |
| DEVICE | + 1 | + 1 |
| HIMEM, from $F1C9 under MSX-DOS 2 | $F196 (HB-F700P), $F197 (NMS 8250) | $F195 |
| HIMEM with CTRL held: one drive letter | 21 bytes higher | the same |
| DPBLIST ($F355), behind the earlier drives | the address of a drive parameter block for each letter | the same |
| Those blocks | a 720 KB disk's | the same |
| The stack | moved down with HIMEM | the same |

- **The blocks matter.** Kernel 2.20 sizes its sector buffer by them. **The stack matters too**: a stack left above the new STKTOP makes 2.20 start over without end.
- The kernel then calls DSKIO ($4010) and DSKCHG ($4013) through the slot in DRVTBL. When the drive letter is not the last one used, the driver first calls the
  prompt at $F24F with the letter in A. That call must sit in a routine of its own: 2.20 drops its return address and goes back one level up. It finds the driver's slot through [$402D](../fixed/402D.md).
- **During that prompt IX and IY have to be the ones the kernel called with.** With another value in IY the read after 2.20's prompt finds no file; with another one in IX the prompt comes back.
- **Ours keeps its cells where they are, for the time of a call.** Its memory below HIMEM is a drive parameter block for each letter and, at the top, ten bytes: the drives' cells, which
  change places with $F1BF-$F1C8 while the driver works. SLTWRK's word for the ROM's slot points to them. A transfer's own state is on the
  stack. The timer routine counts in the ten bytes themselves.
- A transfer to or from page 1 goes through the kernel's sector buffer (the word at $F34D) with its block copy at $F36E. Under Disk BASIC 2.20 leaves a RET there, so such a
  transfer moves nothing, with the HB-F700P's driver as with ours.

- GETDPB ($4016) and formatting (CHOICE $4019, DSKFMT $401C) work as they do for the first disk ROM. The cells of the kernel are back before the system area is written.

- **Under Disk BASIC 1** the drives are C: and D: behind a master with one drive, or B: alone when CTRL was held at power-on: the master then leaves 0 in $F33F.
  Two makers' interfaces do the same, and ours behind either of them answers as they do: files, copies both ways, `CALL FORMAT`, and MSX-DOS 1.

## As the first of several

The first disk ROM leads the later ones under MSX-DOS 1 too: an NMS 8250 with a Sony HBD-F1 in a slot has A: to D:, and so has a machine with our disk ROM and
another maker's interface in a later slot. With CTRL held at power-on each single drive has one letter, so B: is the second interface's.

| The first ROM | why |
|---|---|
| puts 1 in DEVICE at its INIT, 0 at H.RUNC | a later ROM counts itself in DEVICE and keeps the H.TIMI it finds at DRVINT ($FB29) + 3 × DEVICE |
| moves the stack down with each piece of RAM it claims | the later ROM claims below the new HIMEM: 8 bytes, and 21 for each drive |
| fills $F365–$F37C and $F24E–$F2B7 at its INIT | a later ROM calls into both from its own INIT |
| lays EXTBIO ($FFCA), DISINT ($FFCF) and ENAINT ($FFD4) as RETs, and sets bit 0 of HOKVLD ($FB20) | a driver calls DISINT and ENAINT around a transfer, and an MSX1 BIOS leaves the RAM there as it came up |
| names a buffer of 512 bytes at $F34D, and at $F36E a block copy with page 1 the RAM | a driver reads the boot sector there, and transfers to page 1 go through it |

**The calls.** For a drive of a later ROM the file system calls that ROM's DSKCHG ($4013), DSKIO ($4010) and GETDPB ($4016) through the slot in DRVTBL, with A = the
unit in that interface, interrupts off, and in IY's high byte the slot. That driver asks for a diskette itself when its one drive stands for two letters. `CALL FORMAT` offers every
drive, prints the text the later ROM's CHOICE ($4019) names (HL = 0: one format, no question), and calls its DSKFMT ($401C) with the unit in D.

- **Ours does not call the later GETDPB:** it fills the drive's parameter block itself after a mount.
- **A kernel of MSX-DOS 2 in a later slot takes over,** as it does behind another maker's disk ROM: the disk ROM before it is its driver then.

## The boot sector

If the boot sector starts with $EB or $E9, the disk ROM calls its boot program at $C01E twice: first with the
carry clear, then — with RAM in page 0 and the page-0 environment MSX-DOS needs — with the carry set. On a
system disk the second call loads MSXDOS.SYS and never returns (see [MSX-DOS](msx-dos.md)). A data disk's
boot code returns, and Disk BASIC starts. The BIOS is back in page 0 by then, but page 0's subslot stays the RAM's.

| | First call | Second call |
|---|---|---|
| Carry | clear | set |
| SP | $C1FC | $C1FE |
| DE, HL | $F368, $F323 | the same |
| Page 0 | the BIOS | RAM |

Only the first 256 bytes of the sector stay in place on the references: $C100-$C1FF is their stack and their own data. So a boot program
has to fit in $C01E-$C0FF. Ours has the same stack, and leaves the rest of the sector where it was read. `CALL SYSTEM` reads the
sector again and makes the second call only, on BASIC's stack.

## Starting Disk BASIC

When MSX-DOS does not start, the disk ROM asks the date (`Enter date`), unless the machine has a clock chip or the disk has an AUTOEXEC.BAS.
Bits 4-6 of the BIOS's byte `$002B` choose the order of the three numbers: 0 is the year first, 1 the month first, 2 the day first.

| Order | The question | The date |
|---|---|---|
| Month first | `Enter date (M-D-Y):` | The year may be left out: it is this year's |
| Day first | `Enter date (D-M-Y):` | The same |
| Year first | `Enter date (年-月-日):` | All three numbers are needed |

- The day and the month have one or two digits. The year has one, two or four: 80-99 is 19xx, 00-79 is 20xx.
- Between them stands `-`, `/` or `.`, both times the same one. With the year last, any other character after the second number ends the date.
- What is typed behind the third number does not count.
- RETURN alone keeps the date. Anything else prints `Invalid date` and asks again.

A turbo R then goes to the R800, unless there was a boot disk. The hand-over to BASIC is described on [H.RUNC](../hooks/H.RUNC.md): `RUN"AUTOEXEC.BAS` in BASIC's input
buffer, an empty program, its banner line under BASIC's, and a jump to $4173. The last piece of RAM, down to
HIMEM $DE77, is claimed only now.

## Evidence

- [BASIC's layout at INIT, both machines](https://github.com/andete/zerobas/blob/5281be5fc615/scratchpad/AE_nmshost_sysdata.out) · [when H.RUNC fires](https://github.com/andete/zerobas/blob/df172c9b2a63/scratchpad/AE_hrunc_when.out)
- [The stack at the boot sector](https://github.com/andete/zerobas/blob/6aa627f8bdc0/evidence/bootsp_ref.out) on four references, [the same on ours](https://github.com/andete/zerobas/blob/6aa627f8bdc0/evidence/bootsp_ours.out)
- [The two-step claim](https://github.com/andete/zerobas/blob/e581593062f2/scratchpad/AE_diskhost2_ref.out) · [HIMEM when MSX-DOS starts](https://github.com/andete/zerobas/blob/0f5e72f1ff87/scratchpad/AE_c_dosstart.out) · [FRE after BASIC](https://github.com/andete/zerobas/blob/0f5e72f1ff87/scratchpad/AE_c_fre.out)
- [File 0's mode byte and the 10 s cassette pause](https://github.com/andete/zerobas/blob/6ecf0d302546/scratchpad/AE_bootgap_ref.out) · [the drives up at INIT](https://github.com/andete/zerobas/blob/7f5dbf5b91ed/scratchpad/stkedrv_after.out)
- As the second disk ROM: [the HB-F700P](https://github.com/andete/zerobas/blob/d6729a8964e1/evidence/dos2k_slave_hbf700p_220.out), [the NMS 8250](https://github.com/andete/zerobas/blob/d6729a8964e1/evidence/dos2k_slave_nms8250_220.out),
  [ours](https://github.com/andete/zerobas/blob/e649d89df411/evidence/dos2k_slave_zerobas_220.out), all with kernel 2.20; [drive B:, a page-1 buffer, the motor](https://github.com/andete/zerobas/blob/e649d89df411/evidence/dos2k_second_hbf700p.out); [what DEVICE does](https://github.com/andete/zerobas/blob/d6729a8964e1/evidence/dos2k_slave_which.out)
- As the first of several: [two references with a Sony HBD-F1](https://github.com/andete/zerobas/blob/d89715893f29/evidence/fardrive_calls.out), the calls and the cells; [the VG-8020 with a driver of our own](https://github.com/andete/zerobas/blob/ec705673d0db/evidence/fardrive_ref.out), the screens,
  compared by `make fardrive-acceptance`
- As a later one under Disk BASIC 1: the VG-8020 with an NMS 1200 and an HBD-F1, compared by `make laterdrive-acceptance`
- [The date question and 98 typed dates](https://github.com/andete/zerobas/blob/02db6c303428/evidence/dateorder_probe.out) on seven originals, two or three for each order, compared by `make dateorder-acceptance`
- [The start-up screen on five MSX1 machines](https://github.com/andete/zerobas/blob/fdfdcc4c85cf/scratchpad/AE_dosref_msx1.out) · [the hand-back](https://github.com/andete/zerobas/blob/52b007d2e17e/scratchpad/AE_banner_handback_ref.out)

**See also:** [H.RUNC](../hooks/H.RUNC.md) · [MSX-DOS](msx-dos.md) · [The work area](work-area.md) · [$4030](../fixed/4030.md)
