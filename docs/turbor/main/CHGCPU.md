<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `CHGCPU` ($0180) — switch the turbo R between the Z80 and the R800

`CHGCPU` switches the turbo R between the Z80 and the R800.

```asm
        ld   a,$81          ; the R800, with its lamp
        call $0180          ; CHGCPU
```

| | |
|---|---|
| **In** | A: 0 for the Z80, 1 for the R800 with the BIOS in ROM, 2 for the R800 with the BIOS in RAM. Add `$80` to switch the turbo lamp as well: on for the R800, off for the Z80. Without it the lamp stays as it is |
| **Out** | nothing. Interrupts are on, also when they were off |
| **Kept** | all registers |

In mode 2 the BIOS and BASIC run from RAM, which is meant to be faster; in openMSX the calls that were timed take equally long. The top 64 KB of the memory mapper hold that copy, so they can't be written in that mode. A machine ends its start-up in mode 2,
unless there is an MSX-DOS 1 disk or a cartridge with a BASIC program. Cartridges are started on the Z80.

Any other value of A does nothing: the processor and the interrupts stay as they are. Only a turbo R has this call: look at the byte `$002D` in ROM first, which is 3 on a turbo R.

## A program that switches by itself

A program can also write the S1990 chip's register 6 through ports `$E4` and `$E5`. The other processor then goes on where it stopped, and that is inside `CHGCPU`. It takes the stack pointer from `$FFFD`, then the registers from the stack, and returns. So the program lays the same frame before it switches:

```asm
        ld   hl,awake       ; where the other processor goes on
        push hl
        push hl
        push de
        push bc
        push af
        push ix
        push iy
        ex   af,af'
        exx
        push hl
        push de
        push bc
        push af
        ld   a,i
        push af
        ld   ($FFFD),sp
        ld   a,6
        out  ($E4),a
        ld   a,$40          ; the R800, BIOS in ROM; $60 is the Z80
        out  ($E5),a
```

Interrupts are on when the other processor comes out, whatever the frame holds.

The frame is for a processor that stopped inside `CHGCPU`. One that stopped at its own `OUT` goes on behind that `OUT` when it is picked again, whoever picks it, and no frame is used, also when one was laid:

- The program above stops the Z80 at the `OUT`. When the R800 later goes back, by `CHGCPU` or by an `OUT` of its own, the Z80 goes on behind the listing.
- If the R800 went back by its own `OUT`, the next switch to the R800 goes on behind that `OUT`, and a frame laid for it is left on the stack. That holds for `CHGCPU` as well: it does not return to its caller then.
  `PCMPLY` and `PCMREC`, called on the Z80, switch in the same way.
- So let the R800 go back with `CHGCPU` before anything else uses these calls.

When the R800 runs already, the `OUT` wakes nobody and the program goes on behind it.

`CHGCPU` also keeps `$FCB1` and port `$A7`, for the lamp; this listing leaves them alone. Measured on both turbo R machines: [chgcpuframe_probe.out](../../../evidence/chgcpuframe_probe.out), [turbor_calls_probe.out](../../../evidence/turbor_calls_probe.out).

## Differences from the reference

- While the cartridges are started, the word at `$FFFD` has another value.
- Mode 2 has no copy of the ROM in RAM, so the top 64 KB of the mapper can be written.

## Not measured

- The DRAM copy's content and timing: which ROM pages it holds, whether CHGCPU($82) copies again, whether page 0 in
  DRAM mode reads the protected segments (all forbidden or not observable without reading ROM bytes / the copy).
- A values not run: 19 distinct values are measured (above); the remaining 237 are inferred from "A AND $7F in 0-2".
- A stack in pages 0-1; CHGCPU called from code in page 0-2 or from another slot.
- The interrupt mode across the switch (IM 1 / IM 2 set on one CPU, tested on the other after CHGCPU: needs a probe
  that takes an interrupt in IM 2 with a vector table of its own).
- CHGCPU's own duration and stack depth; whether interrupts are taken during the switch; the pause key and port $A7
  bit 0.
- The LED itself (openMSX's LED state was not read; only the OUT to $A7 and $FCB1).
- Real-hardware timing (all timing above is openMSX's model).
- The MSX Turbo-R Technical Handbook's text for CHGCPU (not read; the interface line is MAP's).

## Related pages

[turbo R index](../index.md); [GETCPU](GETCPU.md); [spec method](../../spec-method.md).

## How it was measured

> **Spec:** DRAFT 1

Measured on the Panasonic FS-A1GT and FS-A1ST (identical in every output but
timing jitter; [xchgcpu.asm](../../../probes/bios/spec/xchgcpu.asm),
[evidence/AE_xchgcpu_tr.out](../../../evidence/AE_xchgcpu_tr.out), decoded by
[evidence/xchgcpu_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xchgcpu_decode.py); the boot:
[xtrboot.asm](../../../probes/bios/spec/xtrboot.asm), [evidence/AE_xtrboot_tr.out](../../../evidence/AE_xtrboot_tr.out);
the memory side of DRAM mode: [xtrdram.asm](../../../probes/bios/spec/xtrdram.asm),
[evidence/AE_xtrdram_tr.out](../../../evidence/AE_xtrdram_tr.out), decoded by
[evidence/xtrdram_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xtrdram_decode.py); the later cases:
[xchgcpu2.asm](../../../probes/bios/spec/xchgcpu2.asm),
[evidence/AE_xchgcpu2_tr.out](../../../evidence/AE_xchgcpu2_tr.out)
([decoded](../../../evidence/AE_xchgcpu2_tr_decoded.out), same decoder)).

Main-ROM entry, turbo R only. Listed by MAP's "MSX turbo R BIOS Entries" ([index](../index.md)); zerobas's copy of
C-BIOS has a turbo R build (`make msxtr-acceptance`).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../../msx2/main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

**Interface** [P MAP]: A = `L 0 0 0 0 0 x x`, xx = 00 Z80 (ROM) mode, 01 R800 ROM mode, 10 R800 DRAM mode; L = "the
Turbo LED is switched with the CPU". Output none; registers: none.

**Evidence.** `[XC n]` = case n of xchgcpu (40 cases; table in the probe). Each case: CHGCPU(start) to reach the
start mode, DI, every register loaded with a distinct value (A and F per case), DI or EI, CALL $0180; then the
registers, the IFF (read twice), port $A7, the S1990's registers 0-15 (OUT $E4 / IN $E5), GETCPU, every work-area
cell $F380-$FFFE that changed, the OUTs to $A7 / $E4 / $E5 during the call (openMSX watchpoints), the active CPU
(`@cpusnap`), and three timed loops. `[XC INIT]` = the state at cartridge INIT before any call, `[XC END]` = a closing
CHGCPU($82) from R800 DRAM. `[XB]` = xtrboot. `[XC2 n]` = case n of xchgcpu2 (15 cases, the same code and record;
cases 10-11 make the CALL with SP = $B000 / $A000, cases 12-14 load I before it).

**Which A is accepted** [M]:
- A = $00, $01, $02 and $80, $81, $82 switch the mode, from each of the three start modes with $FCB1's bit 7 set
  [XC 0-17] and without it: the Z80 [XC 28], R800 ROM [XC 29], R800 DRAM [XC2 7-9].
- **Everything else is ignored:** A = $03, $83 (mode 3), $04, $05, $06 (bit 2), $41 (bit 6), $7E, $FD, $FF [XC 18-23,
  30-32, 37-39], and $08, $10, $20 (bits 3, 4, 5 alone) and $88 [XC2 0-3] — from the Z80; $03, $04, $41 from R800 ROM
  mode [XC2 4-6]; $83 from R800 DRAM [XC 39]. Then: no OUT to $A7, $E4 or $E5; no work-area cell changes ($FFFD /
  $FFFE included); the mode stays (GETCPU and the S1990 unchanged); every register comes back as it went in, F included
  (F $00 → $00 [XC 18], F $FF → $FF [XC 37]); the interrupt state is kept (DI stays DI [XC 18-23, 30-32, 37, 39,
  XC2 0-6], EI stays EI [XC 38]). There is no error indication [M]. The accept set measured is exactly "A AND $7F is
  0, 1 or 2" over 19 distinct A values [M, the cases above]; bits 3, 4 and 5 alone are rejected [XC2 0-2], which rules
  out "reject only on bit 2, bit 6 or mode 3". The other A values were not run [A].

**What an accepted call does** [M]:
- **The S1990's register 6** := $60 (Z80), $40 (R800 ROM), $00 (R800 DRAM): one OUT $E4 = 6, then OUT $E5 = the value
  — once for the R800 modes, twice ($60, $60) for the Z80 [XC 0-17]. It does so even when the mode is already the
  current one [XC 7, 14, 17]. The active CPU (openMSX's, `@cpusnap` right after the call) follows: z80 for $60, r800 for
  $40 / $00 [XC 0-17]. The other S1990 registers read the same in every case and both modes: R#0-R#4 $FF, R#5 $00,
  R#7-R#12 $FF, R#13 $03, R#14 $2F, R#15 $8B [XC 0-39].
- **Port $A7 and $FCB1:** one OUT $A7 per call, and the byte written equals $FCB1 after the call [XC 0-17, 24-29,
  33-36]. The new $FCB1 is the old one with **bit 1 := 1 for the Z80, 0 for the R800**, and **bit 7 := 1 for the R800,
  0 for the Z80 when A bit 7 is set**, kept when A bit 7 is clear; bits 6-2 and 0 are kept: $80 → $82 (A $00), $7D →
  $7D (A $01), $7D → $7F (A $80), $FF → $FD (A $01), $02 → $80 (A $81), $80 → $02 (A $80), $02 → $00 (A $01)
  [XC 33-36, 4, 9, 1]. The kept bit 7 comes from $FCB1, not from the port: $FCB1 := $80 with the LED never set by a
  call gives OUT $A7 $82 [XC 33]. Port $A7 reads $00 in every case, before and after [XC 0-39]: the LED state cannot be
  read back from the port. That bit 7 of port $A7 is the turbo LED (and bit 0 the pause LED) is not from a source read
  here [A].
- **$FFFD / $FFFE** (MAP: "temporary stack pointer for CHGCPU") := the caller's SP − $18, a stack address inside the
  call, from garbage that differs per case: $E7E8 for SP $E800 [XC 0-17, 24-29, 33-36], $AFE8 for SP $B000, $9FE8 for
  SP $A000 [XC2 10, 11] [M, three SPs, two of them in page 2]. Consistent with it: PCMPLY's internal switch, called
  from the Z80 one call level deeper, leaves $E7D8 ([PCMPLY](PCMPLY.md)), and at INIT, before this probe calls
  anything, the cell holds $F054 from the boot's own calls [XC INIT].
- **Nothing else in $F380-$FFFE changes** but SCNCNT ($F3F6), JIFFY ($FC9E) and $FCA2, which the timer interrupt
  writes (they change only in cases where an interrupt was taken) [XC 0-39].
- **Registers:** AF, BC, DE, HL, IX, IY and AF', BC', DE', HL' are all kept, F included (entry F $00 and $FF), the
  primary slot register ($A8 = $F4) and page 3's secondary register too [XC 0-39].
- **I is carried to the new CPU** [M]: I := $3C on the Z80, then CHGCPU($81): the R800 reads $3C (its own I was $00);
  I := $C3 on the R800, then CHGCPU($80): the Z80 reads $C3 (its own was $3C); I := $5A, R800 ROM → DRAM: $5A
  [XC2 12-14] (I read with `ld a,i`). The interrupt mode was not tested (Open).
- **Interrupts: an accepted call returns with interrupts ENABLED**, entered DI [XC 0-17, 24, 28, 29, 33-36] or EI
  [XC 25-27] — unlike a rejected one.

**The CPU really switches — timing** [M] (the S1990's system timer, ports $E6 / $E7, reset by OUT $E6, ticks of
3.911 µs as openMSX models it; and the emulated time between two `@cpusnap` breakpoints around the RAM loop; ranges
over both machines and every case of the mode):

| loop | Z80 | R800 ROM | R800 DRAM |
|---|---|---|---|
| 2000 × `dec de / ld a,d / or e / jr nz` in RAM (page 3) — timer ticks | 4290-4291 | 490-492 | 491-494 |
| the same, emulated µs between the snapshots | 16812-16813 | 1936-1938 | 1937-1950 |
| the same loop in the probe cartridge (slot 1, page 1) — ticks | 4290-4291 | 1706-1708 | 1706-1708 |
| 200 × CALL GETCPU (page-0 ROM code) — ticks | 1945-1946 | 924-926 | 971-973 |

The R800 runs the RAM loop 8.7× faster than the Z80, and the external cartridge's code 2.5× faster [M]. On these
page-0 calls DRAM mode is NOT faster than ROM mode in openMSX (GETCPU 5 % slower; KILBUF the same, on
[GETCPU](GETCPU.md)) [M]; why, and whether real hardware agrees [A].

**The boot** [M]: at cartridge INIT (t ≈ 4.9 s) the CPU is the Z80: R#6 $60, $FCB1 $02, port $A7 $00, ($FFFD) $F054
[XC INIT]; GETCPU 00 [XB]. The S1990's register 6 during the boot (polled each 0.1 s) goes $60 (from 0.1 s) → $40 (0.6-0.7 s) →
$60 (1.9 s) → $00 at 13.2 s (FS-A1GT) / 11.4 s (FS-A1ST); at 25 s the machine is in R800 DRAM mode with $FCB1 = $80
[XB]. So the boot itself switches to the R800 and back before the cartridge INITs, and ends in R800 DRAM mode with $FCB1's
LED bit set and bit 1 clear (whether the LED is lit was not read).
A disk without MSX-DOS 2 starts on the Z80 [M]: the boot sector's second call ($C01E) comes with R#6 $60 and $FCB1 $02 on the
FS-A1GT, with zerobas-dos and three games' disks ([evidence/AE_trdiskboot_tr.out](../../../evidence/AE_trdiskboot_tr.out)).
BASIC follows the drive [M]: the switch to DRAM mode comes just before its title, and only when no MSX-DOS 1 disk is in the drive (none, one
that is not formatted, or one with an MSX-DOS 2 boot sector, which has `VOL_ID` at 20h: [evidence/dos2k_boot_probe.out](../../../evidence/dos2k_boot_probe.out)). With an MSX-DOS 1 disk the prompt and the program on the disk are on the Z80, and so is a cartridge's BASIC program, disk or no
disk ([evidence/trbasiccpu.out](../../../evidence/trbasiccpu.out)). A cartridge that has taken `H.STKE` ($FEDA) also keeps the Z80. With the disk ROM
kept out (SHIFT at power-on) both kinds of cartridge get the R800 ([evidence/stkeboot_probe.out](../../../evidence/stkeboot_probe.out)).

**The memory side of R800 DRAM mode** [M] (`[XD]` = xtrdram: in each mode, DRAM first, then R800 ROM, then the Z80,
the slot registers and EXPTBL, what IN $FE reads back after OUT $FE,s for s = 0-63, and a write test per segment:
OUT $FE,s, write $5A then $A5 to $9F00 (page 2), and keep only whether each read back equal — a segment that keeps
neither is never otherwise read, so nothing of what it holds is seen; then a tag pass over the writable segments
shows which segment numbers are the same RAM):
- **The memory mapper** (slot 3-0, port $FC-$FF): the FS-A1GT has 32 segments (512 KB), the FS-A1ST 16 (256 KB):
  segment s and s + 32 (A1GT) / s + 16 (A1ST) are the same RAM, and IN $FC-$FF reads the segment with the unused
  upper bits set — $E0 + s (A1GT), $F0 + s (A1ST); after CHGCPU to each of the three modes the registers (pages 0-3)
  read segments 3, 2, 1, 0 [XD]. They were not read at INIT before a call.
- **In R800 DRAM mode the top four segments refuse writes**: segments 28-31 on the FS-A1GT, 12-15 on the FS-A1ST — the
  top 64 KB of the mapper; every other segment takes both bytes [XD]. In R800 ROM mode and in the Z80 every segment
  is writable, the top four included [XD]. So a program in DRAM mode has 64 KB less mapper RAM: 448 KB (A1GT) / 192
  KB (A1ST) instead of 512 / 256, and those segments are write-protected only while DRAM mode is on.
- That those 64 KB hold the ROM copy the R800 runs in DRAM mode follows from the name of the mode and from this
  protection [A]: the clean room forbids comparing them with the ROM, and nothing else in this probe shows what they
  hold. What is copied (which ROM, which pages) and when — the boot, or each CHGCPU($82) — is not measured. (After
  the R800 ROM-mode test had written into the top four segments, the probe did not switch back to DRAM mode.)
- **Slot state does not change with the mode**: $A8 = $F4 (page 0 slot 0, page 1 this cartridge, pages 2-3 slot 3),
  page 3's secondary register 0 (slot 3-0), EXPTBL = $80, $00, $00, $80 (slots 0 and 3 expanded) in all three modes
  [XD]. DRAM mode is not a different slot for page 0 as the slot registers show it [M]; how the R800 is then served
  from RAM [A].

**CHGCPU and a direct register write** [M for the records, the rule A]: writing the S1990's register 6 directly
(OUT $E4,6 / OUT $E5,value) switches the CPU too, but in xgetcpu a later CHGCPU($82) resumed the R800 right after the
OUT where the direct write had stopped it, and the probe ran its last case a second time ([GETCPU](GETCPU.md), the
run-on record). The turbo R's two CPUs each keep their own registers (the R800 that resumed there read its own I =
$02, not the Z80's $00: [GETCPU](GETCPU.md), xgetcpu records 16 and 18); CHGCPU's call returns normally on the new CPU with the caller's registers and I
[XC 0-17, XC2 12-14], and $FFFD holds a stack address inside the call. Two rules fit every record: (1) only CHGCPU
hands the running program across; (2) each CPU resumes exactly where it last stopped, and CHGCPU works because both
CPUs stop inside it. Rule (2) also explains xgetcpu's record 16 (a direct Z80 → R800 write that gave a normal record: the R800 had
last stopped inside a CHGCPU); rule (1) does not. [chgcpuframe_probe.out](../../../evidence/chgcpuframe_probe.out) decides for (2): the processor that wakes goes on where it stopped,
behind its own `OUT` too.

### The two models, and C-BIOS

**FS-A1GT vs FS-A1ST:** the mapper size (512 KB vs 256 KB; the protected DRAM-mode segments are 28-31 vs 12-15,
the top 64 KB on both) [XD]. Otherwise none in any measured output of the 40 + 15 cases [XC, XC2] — registers, flags, interrupt state, port writes,
S1990 registers, $FCB1, $FFFD, work-area changes, GETCPU, active CPU — beyond interrupt-timing cells and ±2 timer ticks
[XC 0-39]. The boot switches to R800 DRAM later on the FS-A1GT (13.2 s vs 11.4 s) [XB].

**C-BIOS / zerobas:** the turbo R build (`cbios/src/turbor.asm`, on `zerobas_MSXTR_JP_DISK`) agrees with the FS-A1GT in
every field above, case for case, and starts a disk on the Z80 (`make msxtr-acceptance`). Two things differ. DRAM mode does not copy the ROM to RAM: the
machine's mapper is an ordinary one, so no segment refuses writes. And at cartridge INIT ($FFFD) holds $FF00, not $F054.

The test is `make msxtr-acceptance`.
