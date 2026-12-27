<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# Hosting a stock disk ROM — what the main BIOS and BASIC owe a disk interface cartridge

> **Status (2026-11-24, D-NMSHOST):** measured with the Philips NMS 1200 and Sony HBD-F1 disk cartridges on the
> Philips VG-8020 (the reference) and on zerobas without its own disk ROM (`zerobas_MSX1_EU`). Items 1-3
> met: the NMS 1200's INIT ends on zerobas byte-identical to the reference, and with the HBD-F1 zerobas boots
> MSX-DOS 1.03 to COMMAND.COM's date prompt as the VG-8020 does. Item 4 (the screen DOS starts on) met with a locale-driven pin.
> Not covered: what follows the NMS 1200's date prompt (Disk BASIC, which calls MS-BASIC internals). This page is the
> checklist C-BIOS will need once disk facilities are ported to it.

A disk interface on an MSX1 is a cartridge with its own ROM. At power-on the main BIOS finds it, calls its INIT, and
from then on the disk ROM lives inside BASIC's memory and hooks. It was written against MS-BASIC, so it assumes
MS-BASIC's state at fixed published addresses. Everything below is measured black box: work-area RAM, slot state,
the stack pointer, the page and slot executing -- never a byte of the reference's ROM or its RAM-resident code.

## 1. The INIT runs on a stack below the RAM it will claim [M]

The disk ROM claims RAM by lowering HIMEM ($FC4A) and initialises what it claimed (the NMS 1200 zeroes from its new
HIMEM up). The VG-8020's boot scan calls it with SP = $F08E, below that area. zerobas called it late, from BASIC's
start-up, on C-BIOS's boot stack at $F2DA -- inside the claimed RAM: the INIT overwrote its caller's stack and the
machine restarted in a loop.

Evidence: [AE_nmshost_step1_zb.out](../../evidence/AE_nmshost_step1_zb.out) (the restart),
[AE_nmshost_step2_zb.out](../../evidence/AE_nmshost_step2_zb.out) (the path to it), the item's step 3 (1,798 writes
by the cartridge into $F2C0-$F2EF).

**BASIC has the same problem behind the scan (2026-12-27).** After H.RUNC it lays out its memory again, because a cartridge may
have lowered HIMEM, and its file buffers can then fall on the stack it started with. When a cartridge kept 209 or 474 bytes (and a
few other amounts), clearing a buffer changed a return address and the machine started again and again. The stack is now in the line
buffer meanwhile, and every amount from 1 to 560 bytes starts. The CF-3300 itself starts again and again at exactly 209 and 474
bytes; the VG-8020, which keeps the first layout, does not
([test](../../probes/basic/basic_probe_cartclaim.py)).

## 2. MS-BASIC's memory layout is in place when the INIT runs [M]

At the INIT the reference already has BASIC's layout below HIMEM, and the disk ROM reads it to rebuild the layout
under the HIMEM it lowers. The rule holds at both HIMEMs measured ($F380 at the INIT, $DF95 after the disk ROM):

| cell | rule | at HIMEM $F380 | at HIMEM $DF95 |
|---|---|---|---|
| MEMSIZ $F672 | HIMEM − $218 | $F168 | $DD7D |
| STKTOP $F674 | MEMSIZ − 200 | $F0A0 | $DCB5 |
| FILTAB $F860 | MEMSIZ + 2 | $F16A | $DD7F |
| $F862 | MEMSIZ + $0F | $F177 | $DD8C |
| SAVSTK $F6B1 | STKTOP − 2 | $F09E | $DCB3 |
| FRETOP $F69B | MEMSIZ (at boot) | $F168 | -- |
| TXTTAB / VARTAB / BOTTOM | unchanged | $8001 / $8003 / $8000 | the same |

The boot scan's stack is STKTOP (the INIT's $F08E is just below $F0A0). On zerobas the cells held zeros, so the
disk ROM computed addresses from them and wrote over zerobas's own RAM.

Evidence: [AE_nmshost_sysdata.out](../../evidence/AE_nmshost_sysdata.out) (the cells at the INIT, both machines;
read only from $F39A-$FD99 -- never the inter-slot code at $F380-$F399 or the hooks), the item's step 6 and the
end-of-run read.

**zerobas:** `layout_from_himem` ([basic/files.asm](../../basic/files.asm)) fills the cells by the rule; `init`
([basic/interp.asm](../../basic/interp.asm)) calls it and moves SP to STKTOP before the scan, and after the scan
rebuilds them when HIMEM moved without the disk ROM doing so (zerobas's own disk ROM did that until D-DISKROMHOST step 2b; it now rebuilds them itself at each of its two claim steps, item 3).

## 3. BASIC calls H.RUNC ($FECB) [M]

The disk ROM patches H.RUNC in its INIT and does the rest of its set-up there: the second HIMEM step, the 512-byte
buffers, the rebuilt layout. MS-BASIC calls H.RUNC once in its cold start, right after the cartridge scan, and on

| action | H.RUNC calls |
|---|---|
| NEW | 1 |
| a typed program line | 1 |
| RUN | 1 |
| RUN n | 0 |
| DELETE that deletes something | 1 |
| CLEAR, CLEAR n | 0 |
| MAXFILES = n | 0 |
| a direct statement, a direct GOTO, a direct error | 0 |

(Unlike H.STKE: CLEAR, RUN n and an error call that one.) Where a statement calls both, H.RUNC comes first
([hookorder_probe.out](../../evidence/hookorder_probe.out), VG-8020, NMS 8250 and FS-A1WSX; `make hookorder-acceptance`).

With a cartridge that holds a BASIC program the disk ROM's handler does its set-up and returns; BASIC then runs that program on
the screen the handler left, without a title, the key line, AUTOEXEC.BAS or the date question. Without a disk ROM the program
starts on the BIOS's own screen: SCREEN 1, width 29 ([bootorder_probe.out](../../evidence/bootorder_probe.out), six machines;
`make bootorder-acceptance`).

Evidence: [AE_hrunc_when.out](../../evidence/AE_hrunc_when.out) (our own counting handler in the hook, VG-8020 and
zerobas before and after; [hrunc_when.py](../../evidence/hrunc_when.py)).

**zerobas:** `hrunc` ([basic/files.asm](../../basic/files.asm)) from NEW, a typed line, RUN and the cold start.

**zerobas's own disk ROM (D-DISKROMHOST step 2, 2026-11-24):** follows this item as the stock cartridges do. Its INIT
(phase 1) keeps its slot byte, lowers HIMEM and claims the hooks -- H.RUNC among them; the first H.RUNC call runs the
rest of its set-up and, with a DOS disk in, the MSX-DOS boot, which never returns. The handler first puts the hook
back to five RETs, which is how the CF-3300 and the VG-8020 + HBD-F1 leave it, so the later calls (NEW, a typed line,
RUN) find a RET. As a cartridge in the VG-8020 it boots MSX-DOS 1.03 to COMMAND.COM's date prompt from inside the cold
start's H.RUNC call (before the change it did so from INIT, in the boot scan):
[AE_diskhost_vg8020.out](../../evidence/AE_diskhost_vg8020.out), [diskhost_probe.py](../../evidence/diskhost_probe.py).

**BASIC's two FCBs are closed after each claim (2026-12-03) [M].** The layout a claim rebuilds puts FCB #0 and #1
in RAM that held whatever was there; their first byte is the file's mode, and MS-BASIC's start-up, once H.RUNC
returns, closes every FCB whose mode is not 0. With $FF there (the RAM's power-on fill) the VG-8020 "closed" both as
cassette files: about 5 s each, interrupts off, the cassette motor on -- 10 s before BASIC's banner. The NMS 1200
leaves both mode bytes 0 at each of its claims, and so does ours now: FCB #0 at every claim, FCB #1 at the H.RUNC
claims only (at the INIT's claim FCB #1 lies on the boot-scan stack). After the date, the VG-8020 with our disk ROM
then runs H.RUNC / H.CLEA / H.LOPD / H.STKE and its banner as it does with no disk ROM at all.
[AE_bootgap_vg.out](../../evidence/AE_bootgap_vg.out), [AE_bootgap_ref.out](../../evidence/AE_bootgap_ref.out),
[AE_bootfix_vg.out](../../evidence/AE_bootfix_vg.out), [AE_bootorder_bare.out](../../evidence/AE_bootorder_bare.out),
[xbanner.py](../../evidence/xbanner.py).

**The drives are up at INIT (D-STKEDRV, 2026-12-02) [M].** C-BIOS calls H.STKE *before* H.RUNC; MS-BASIC calls them
the other way round. A cartridge whose INIT points H.STKE at its own code -- the published way to run once the disk
system is up -- therefore ran, on C-BIOS, before our phase 2, and found DRVINF ($FB21-$FB22) 0 / 0: no disk. The
CF-3300's own disk ROM under the same C-BIOS has 2 / $87 there by then, as on the CF-3300 itself. Our INIT now also
runs the drive set-up (`set_ramad`: the drive count, DRVINF, DSKIO's seating, the RAMAD / DRVTBL cells); phase 2
runs it again. [stkedrv_before.out](../../evidence/stkedrv_before.out), [stkedrv_after.out](../../evidence/stkedrv_after.out),
[stkedrv_probe.py](../../evidence/stkedrv_probe.py).

**The claim, in two steps (D-DISKROMHOST step 2b, 2026-11-24) [M].** Both references lower HIMEM in their INIT to a
first value and in their H.RUNC handler to the rest, and rewrite MS-BASIC's layout (item 2's rule: MEMSIZ, STKTOP,
SAVSTK, FILTAB with its two table words, NULBUF; FRETOP is left to BASIC's next CLEAR) under each new HIMEM:

| | INIT | at H.RUNC entry (SP) | after H.RUNC | at MSX-DOS's entry | BASIC after the date prompt |
|---|---|---|---|---|---|
| National CF-3300 | $F1BF, then $F195 | $F195 ($EEAF) | $DF93 (5 steps) | $DF93 | $DE77, FRE(0) 23430 |
| VG-8020 + Sony HBD-F1 | $F1C0, then $F196 | $F196 ($EEB0) | $DF94 (5 steps) | $DF94 | $DE78, FRE(0) 23431 |
| VG-8020 + zerobas, before | $DE77, no rebuild | $DE77 ($F09A) | -- | $DE77 | $DE77, FRE(0) 28815 |
| VG-8020 + zerobas, step 2b | $F195 + rebuild | $F195 ($F09A) | $DE77 + rebuild | $DE77 | $DE77, FRE(0) 23430 |
| zerobas, step 4 (c) (2026-11-25) | $F195 + rebuild | $F195 | $DF93 + rebuild | $DF93 | $DE77 + rebuild, FRE(0) 23430 |

Since D-DISKROMHOST step 4 (c) zerobas's H.RUNC claim stops at $DF93 -- the HIMEM MSX-DOS runs with on the CF-3300 --
and the last piece, to $DE77, is taken only when Disk BASIC starts: when the boot comes back from its MSX-DOS attempt
(no disk, a data disk, the date prompt) or from MSX-DOS's `BASIC` command (BASENT). Measured on the DISK machine: MSX-DOS
starts with HIMEM $DF93 ([AE_c_dosstart.out](../../evidence/AE_c_dosstart.out)); after `BASIC` at A> HIMEM $DE77,
`FRE(0)` 23430, `FRE("")` 200, the CF-3300's three; a plain boot still equals the CF-3300 in HIMEM, FRE and the layout
cells ([AE_c_fre.out](../../evidence/AE_c_fre.out)). (CTRL held at power-on: the one-drive $E48D for Disk BASIC as
before; MSX-DOS with CTRL held is not measured on the CF-3300.)

The cartridge, not the host, moves SP: it is below the new STKTOP inside the INIT and in each H.RUNC step, and with
our cartridge (which moves none) the VG-8020 enters H.RUNC at SP $F09A with STKTOP at $EEB5. Each reference also
writes its work-area base ($F1BF / $F1C0) into SLTWRK for its own slot's page 1. Before its H.RUNC claim the stock
ROM calls item 4's routine; zerobas's does too now, so MSX-DOS starts on the VG-8020 + zerobas cartridge in SCREEN 0
with 37 columns and the VG-8020 + HBD-F1's VDP registers. On the zerobas DISK machine HIMEM, FRE(0), FRE(""),
MEMSIZ, STKTOP and FILTAB still equal the CF-3300's ([AE_diskhost_fre.out](../../evidence/AE_diskhost_fre.out)).
Evidence: [AE_diskhost2_ref.out](../../evidence/AE_diskhost2_ref.out), [diskhost2_ref.py](../../evidence/diskhost2_ref.py).

## 4. The main ROM word at $7D2F is a routine the disk ROM calls from H.RUNC [M]

In its H.RUNC handler the disk ROM reads two bytes from the main ROM (slot 0) at $7D2F-$7D30 with RDSLT and CALSLTs
the word they make. MS-BASIC keeps a routine's address there: on the reference the call sets up the text screen --
5 ms after H.RUNC is entered the VDP is in TEXT1, SCRMOD 0, LINLEN = LINL40 (37), the screen cleared, the cursor
home -- before the disk ROM reads the boot sector. zerobas has its own code at $7D2F (the bytes $23 $23), so the disk
ROM calls zerobas's $2323, the middle of an unrelated routine; it happens to return, and DOS then starts on C-BIOS's
SCREEN 1 start-up text with 29 columns.

From MSX2 on the routine sets up the screen the clock chip keeps, as the sub-ROM's SDFSCR ($0185) does: mode, width and
colours ([bootorder_probe.out](../../evidence/bootorder_probe.out)).

Measured with the Sony HBD-F1 (the cartridge with which the VG-8020 does boot MSX-DOS 1.03 here) and the Philips
NMS 1200. Experiment on a patched copy of zerobas's own ROM with $006C (INITXT, the published BIOS entry) at $7D2F:
the cartridge calls $006C, and at MSX-DOS's entry ($0100) SCRMOD, LINLEN, LINL40 / LINL32, CRTCNT, the cursor, VDP R#0
/ R#1 / R#2 / R#4 / R#7, HIMEM and the screen text are the reference's, row for row. With the NMS 1200 the patch gives
the reference's TEXT1 screen too. The reference's word itself is never read (it is a ROM byte); only the effect of the
call is matched.

Evidence: [AE_dosref_ifaces.out](../../evidence/AE_dosref_ifaces.out) (the VG-8020 boots DOS with the HBD-F1, not
with the NMS 1200), [AE_dosref_zb.out](../../evidence/AE_dosref_zb.out) (zerobas boots DOS with the HBD-F1),
[AE_dosref_state.out](../../evidence/AE_dosref_state.out) (the state at $0100, both),
[AE_dosref_allhooks.out](../../evidence/AE_dosref_allhooks.out) (no hook between H.RUNC and the TEXT1 switch),
[AE_dosref_zbcalls.out](../../evidence/AE_dosref_zbcalls.out) (the RDSLTs of $7D2F / $7D30 and the CALSLT, zerobas's
own addresses), [AE_dosref_patch.out](../../evidence/AE_dosref_patch.out) and
[AE_dosref_nms_patch.out](../../evidence/AE_dosref_nms_patch.out) (the patched copy);
[dosref_probe.py](../../evidence/dosref_probe.py).

What the reference's routine does, measured between H.RUNC's entry and the disk ROM's first H.PHYD on the
reference and on the patched copy ([snapdiff.py](../../evidence/snapdiff.py),
[AE_dosref_snapdiff.out](../../evidence/AE_dosref_snapdiff.out)): the same 30 published bytes change, to the same
values (SCRMOD / OLDSCR, LINLEN, CSRY, RG0SAV-RG7SAV, the layout the disk ROM rebuilds; beyond them only the timer
counters differ); both write VRAM 3,008 times -- the font and a cleared 40 x 24 name table -- and end with the same
name table and VDP registers. Differences: the glyphs (each machine's own font) and the order -- the reference loads
VRAM with the display off before it reprograms R#2-R#6. The effect is INITXT's.

**It is not INITXT: it is the machine's own start-up screen.** The same disk-ROM call on other MSX1 machines
([AE_dosref_msx1.out](../../evidence/AE_dosref_msx1.out), the HBD-F1 + the same DOS disk; the CF-3300 with its own
built-in disk ROM): the Goldstar FC-200 does exactly what the VG-8020 does (display off, 3,008 VRAM writes, then
TEXT1; SCREEN 0, LINLEN 37 at DOS's entry); the National CF-2700, CF-3000 and CF-3300 do 2,944 writes and come back
to Graphic 1 -- SCREEN 1, LINLEN 29 at DOS's entry. So the routine behind $7D2F re-initialises BASIC's start-up
screen, whatever that is on the machine: text on the European and Korean machines, SCREEN 1 on the Japanese ones.
The same routine on two manufacturers' ROMs and the same disk-ROM call site on three supports $7D2F being a fixed
MSX-BASIC 1.0 location. No admissible document names it (docs/allowed-sources.md: the MSX Technical Data Book lists
CALBAS and the hooks for disk-ROM writers, not $7D2F; the sources that would name it are disassemblies, forbidden).

**zerobas (met, 2026-11-24, Joost: "go ahead with the locale-driven pin for EU"):** main ROM $7D2F holds
`STARTUP_SCREEN` ([basic/sysvars.inc](../../basic/sysvars.inc)) -- a locale choice: this EU build's start-up screen is
INITXT with LINL40 = 37, a JP variant's would be INIT32. The word sits inside a loop of
[basic/program.asm](../../basic/program.asm), stepped over as the operand of a `ld de,nn` (3 B, no pad), and
`tools/pin_plan.py` checks it. After it, with the HBD-F1, every recorded field at DOS's entry equals the VG-8020's
and the screen is the same line for line; the NMS 1200's date prompt stands alone on a cleared 40-column screen, as
on the reference ([AE_pin7d2f_after.out](../../evidence/AE_pin7d2f_after.out)).
zerobas's own disk ROM calls the routine as well since D-DISKROMHOST step 2b (its H.RUNC handler: RDSLT of $7D2F /
$7D30 in EXPTBL's slot, CALSLT there): it reads the word of whatever main ROM hosts it, so on the VG-8020 it calls
the VG-8020's routine and on the zerobas DISK machine STARTUP_SCREEN (item 3's table).
Its date prompt asks in that screen, cleared with CHR$(12) and nothing else (2026-12-04, Joost: "ask in the host
start-up screen makes total sense"): 37 columns on the VG-8020 and on zerobas, SCREEN 1 on the National CF-2000 --
where the NMS 1200 never writes SCRMOD after the routine and ours had switched to SCREEN 0 / 37 for the prompt
([AE_1b_cf2000_cellw_Philips_NMS_1200.out](../../evidence/AE_1b_cf2000_cellw_Philips_NMS_1200.out),
[AE_date_Philips_VG_8020.out](../../evidence/AE_date_Philips_VG_8020.out),
[AE_date_vg_ref.out](../../evidence/AE_date_vg_ref.out), [AE_date_zb.out](../../evidence/AE_date_zb.out)).

## 5. On an MS-BASIC host, H.RUNC does not return: the disk ROM hands over [M]

After its H.RUNC work the disk ROM never returns to BASIC's start-up. Measured on the VG-8020 + NMS 1200, the National
CF-2000 + NMS 1200 and the NMS 8250's own disk ROM -- work-area cells, the stack pointer, the registers at two calls,
never a ROM byte ([AE_banner_stkw_ref.out](../../evidence/AE_banner_stkw_ref.out),
[AE_banner_stk_cf2000.out](../../evidence/AE_banner_stk_cf2000.out),
[AE_banner_stk_nms8250.out](../../evidence/AE_banner_stk_nms8250.out),
[AE_banner_target_ref.out](../../evidence/AE_banner_target_ref.out),
[AE_banner_target_cf2000.out](../../evidence/AE_banner_target_cf2000.out),
[AE_banner_target_nms8250.out](../../evidence/AE_banner_target_nms8250.out),
[AE_banner_handback_ref.out](../../evidence/AE_banner_handback_ref.out),
[AE_banner_handback_cf2000.out](../../evidence/AE_banner_handback_cf2000.out),
[AE_banner_handback_nms8250.out](../../evidence/AE_banner_handback_nms8250.out)):

1. BUF+10 := `RUN"AUTOEXEC.BAS`, or `RUN` (the quote zeroed) when the file is missing;
2. the program area's first three bytes, TXTTAB-1 and the end link, := 0 -- on a 16 KB machine the boot sector,
   read to $C000, lies there ([AE_1b_cf2000_c000w_Philips_NMS_1200.out](../../evidence/AE_1b_cf2000_c000w_Philips_NMS_1200.out));
3. CURLIN := $FFFF (direct mode), CNSDFG := $FF (the function-key row on);
4. SP := STKTOP, then CHR$(12) through OUTDO;
5. CALBAS with IX = $7D31: BASIC prints its version line (+ "Bytes free" on MSX1) and returns;
6. CR LF and the disk ROM's own line;
7. ENASLT the main ROM into page 1 and JP $4173 with HL = BUF+9, DE = $000C, BC = $00F3, A = 0 (Z, NC), the stack
   empty. BASIC crunches and runs BUF+10 -- that RUN is what fires H.RUNC / H.CLEA / H.LOPD / H.STKE again.

So the disk ROM's line ("Disk BASIC version 1.0") sits under BASIC's banner, and AUTOEXEC.BAS runs. No hook lies
between BASIC's banner and READY, and a line printed from H.STKE is wiped by its INITXT
([todo/done/D-FOREIGNBASIC.md](../../todo/done/D-FOREIGNBASIC.md)): this is the only moment a disk ROM can show
itself on a foreign BASIC. $7D31 and $4173 are not published; they were each recorded once, as a value only (Joost's
ruling, 2026-12-03), and are the same on all three machines -- MSX-BASIC 1.0's and the MSX2 BASIC's alike.

**zerobas (met in part, 2026-12-04, Joost: "the only real way zerobas can show to the user that a zb disk rom is in
use"):** on a foreign BASIC (ZB_HOST, `$FD0A`, is not `$42`) hrunc_tail ([disk/kernel.asm](../../disk/kernel.asm)) does steps
2-7, with `RUN` and "ZB Disk BASIC 1.0" (the text since 2026-12-04; `RUN"AUTOEXEC.BAS` waits for LOAD on a foreign
BASIC, which goes through its channel chain -- todo/open/D-FOREIGNCHAN.md); the jump runs from BUF, behind the line, since ENASLT takes page 1 from
the disk ROM. Since 2026-12-09 zerobas's own main ROM gets the same hand-over: main implements $7D31 (its title, through
init_ceil) and $4173 (boot_run: H.STKE, a cartridge's program, BUF+10, the prompt), so the $7F7C banner entry and the
return to main are gone, and another disk ROM (the NMS 1200) boots zerobas too
([AE_zbnms_boot.out](../../evidence/AE_zbnms_boot.out)).
After: the VG-8020 and the CF-2000 come up line for line as with the NMS 1200 -- SCREEN 1 and the key row kept on
the CF-2000, an error reads "Syntax error", not "in 0", a stored program runs
([AE_1b_vgtype_after.out](../../evidence/AE_1b_vgtype_after.out),
[AE_1b_cf2000type_after.out](../../evidence/AE_1b_cf2000type_after.out),
[AE_1b_cf2000type_ref2.out](../../evidence/AE_1b_cf2000type_ref2.out),
[AE_1b_zb_after.out](../../evidence/AE_1b_zb_after.out)). Still open: step 1's AUTOEXEC.BAS, and the line's text.

## What the disk ROM writes

Every RAM address the NMS 1200 writes on the reference from power-on, with the first write's time:
[AE_nmsram_ref.out](../../evidence/AE_nmsram_ref.out). Below $F380: its HIMEM claim, its buffers, the boot sector at
$C000. Above: published system cells (DRVTBL, HIMEM, MEMSIZ / STKTOP, FILTAB, SAVSTK) and hooks. A host must keep
none of its own state in the RAM below HIMEM a disk ROM may claim -- zerobas's main BASIC state already lives at
$F380 and above ([ram_inventory_f380.md](../../evidence/ram_inventory_f380.md)); what sits below is its own disk
ROM's.

The same question for every machine at once -- the VG-8020, the VG-8020 + Sony HBD-F1, the CF-3300 and zerobas --
split by moment (boot, INIT, H.RUNC, MSX-DOS, BASIC): the generated [high RAM atlas](../ram-atlas.md)
(`make ram-atlas`). Two things it showed first (2026-11-25): on both references the whole of $F195-$F37F,
the RAM INIT claims, is the disk ROM's own work area; and zerobas claims $DF86-$E8AC at H.RUNC without writing it,
where the references leave most of that band unwritten too -- room to arrange its own state inside the claim
(D-DISKROMHOST step 4).

## Open (not measured or not met)

- The date format of the start-up prompt: D-M-Y on zerobas, M-D-Y on the VG-8020 -- the disk ROM reads it from the
  main ROM's published machine-ID information. A locale setting (C-BIOS EU's `LOCALE_DATE`); kept as C-BIOS has it
  (Joost, 2026-11-24).
- The screen before the NMS 1200's prompt: met by item 4.
- After the date: the reference enters Disk BASIC through MS-BASIC's own entries -- item 5; on zerobas's own BASIC
  main ROM does it instead.
- MSX-DOS: the NMS 1200 in openMSX runs the boot sector ($C01E) of three DOS disks and never reaches DOS ($0100) --
  on the VG-8020, the Goldstar FC-200 and the National CF-3000 alike, and in a plain primary slot as well as the
  extension's secondary one ([AE_nms_dosboot.out](../../evidence/AE_nms_dosboot.out)); the only ROM image at hand is
  the extension's version 6 (version 4 not available). So the NMS 1200 as emulated here boots no DOS on any host --
  its cartridge / ROM / emulation, not the host. The Sony HBD-F1 is the working cartridge DOS reference. With the Sony HBD-F1 the VG-8020 boots MSX-DOS 1.03 to COMMAND.COM's date prompt, and so does zerobas
  without its disk ROM (2026-11-24) -- apart from the screen (item 4).
- H.RUNC on LOAD: unmeasured (zerobas calls it through NEW's code on LOAD's ASCII path).
- Met by zerobas's own disk ROM since D-DISKROMHOST step 2b, see "zerobas's own disk ROM" under item 3: the two-step
  claim. Still not done there: the stock ROMs move their stack below each new STKTOP; ours does not
  ([AE_diskhost2_ref.out](../../evidence/AE_diskhost2_ref.out)). They also record their work area in SLTWRK, and
  since scheme D (2026-11-26) ours does too: its page-1 entry = $F1BF - N (`make diskguard-acceptance`).
- Other disk interfaces: the Sony HBD-F1 measured (items 1-4 hold); the Panasonic FS-FD1A does not start in this
  openMSX (no ROM).
