<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `EXTROM` ($015F) — call a sub-ROM routine

`EXTROM` calls a routine in the sub-ROM, the second BIOS ROM of an MSX2 and up:

```asm
        ld   ix,$0141       ; INIPLT, the start-up palette
        call $015F          ; EXTROM
```

| | |
|---|---|
| **In** | IX: the address of the routine in the sub-ROM. A, F, BC, DE and HL go on to the routine |
| **Out** | AF, BC, DE, HL and IX as the routine leaves them |
| **Kept** | IY and the other register set. They don't reach the routine either |
| **Uses** | `EXBRSA` (`$FAF8`): the slot of the sub-ROM, read at every call |

The routine starts with interrupts off, but many routines switch them on. The interrupt routine then switches the main ROM back in page 0 for the time that it runs, so your own `H.TIMI` routine works during a call too. After the
call interrupts are on if they were on before; if they were off, the routine decides. Only page 0 is switched, so a
routine can read data at `$4000` and up. Don't use it from MSX-DOS: page 0 is RAM there.

With `EXBRSA` 0, a machine without a sub-ROM, the call isn't refused: it runs whatever the main ROM has at that address.

## Differences from the reference

None that a program can see. The routine has 24 bytes of stack below the call, where the original machines use 28, or 20 when the sub-ROM's slot is not expanded.

## On the turbo R

On the FS-A1GT and FS-A1ST: every byte a case writes is as on the FS-A1WSX, on both models; the only difference is the capture's last byte, which no case writes (power-on RAM) ([AE_trall/xextrom.out](../../../evidence/AE_trall/xextrom.out), [AE_trall/xextrom0.out](../../../evidence/AE_trall/xextrom0.out), [AE_trall/xextromnx.out](../../../evidence/AE_trall/xextromnx.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Not measured

- The time it takes (EX-13): the harness has no T-state counter.
- A routine that leaves the stack unbalanced, or a target in page 1-3 (IX >= $4000).
- Whether interrupts are switched off INSIDE EXTROM before the slot switch (only the routine's view is measured).

## Related pages

[region page](README.md), [SUBROM](SUBROM.md), [CHKSLZ](CHKSLZ.md); [CALSLT](../../bios/CALSLT.md),
[slots](../../concepts/slots.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX (the same on all three;
[xextrom.asm](../../../probes/bios/spec/xextrom.asm), [evidence/AE_xextrom_msx2.out](../../../evidence/AE_xextrom_msx2.out),
decoded by `evidence/xextrom_decode.py@75c35e018`; EXBRSA $00: [xextrom0.asm](../../../probes/bios/spec/xextrom0.asm),
[evidence/AE_xextrom0_msx2.out](../../../evidence/AE_xextrom0_msx2.out); a non-expanded EXBRSA slot:
[xextromnx.asm](../../../probes/bios/spec/xextromnx.asm), [evidence/AE_xextromnx_msx2.out](../../../evidence/AE_xextromnx_msx2.out)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](README.md#citation-tags)) and `[A]` an assumption.

### The specification

**Interface.**
- In: IX = the sub-ROM address to call [P A1]; the other registers as the routine takes them [A].
- Out: whatever the routine returns [P A1].
- Registers: the handbook lists "the alternate registers and IY" as **reserved** [P A1]; CALSLT
  destroys IX, IY and the alternate set [P 5§7.2]. Not for use under MSX-DOS [P 5§7.2.2].

**Measured** [M] (run file above; case numbers are the decoder's; identical on all three references):
- **What reaches the routine** (cases 0-11, a RAM stub at IX in page 0 of the RAM slot): A, F (entry $00 and $FF
  both arrive unchanged), BC, DE, HL as the caller set them; IX = the routine's address ($2000, $3ABC: case 4).
  IY and the alternate set do NOT arrive (the routine sees other values) [M 0-11].
- **What comes back** (the clobber stub, cases 0, 1, 4, 6, 14): AF, BC, DE, HL and IX are the routine's (passed out
  untouched, IX included); IY, AF', BC', DE', HL' are the CALLER's entry values -- EXTROM saves and restores them, so
  "reserved" means *preserved for the caller* [M 0, 1, 4, 6, 14]. The same with the real sub-ROM: SETPLT / GETPLT
  (cases 12, 13) give back the routine's registers (GETPLT palette 5 after SETPLT $A3 / $06: B $A3, C $06) and the
  caller's IY and alternates [M 12, 13].
- **Interrupts.** Inside the routine they are OFF, whatever the caller had [M 0-11]. On return: entry ON gives ON,
  even when the routine did DI (case 3) [M 1, 3]; entry OFF gives the routine's state: off when it returns with
  interrupts off (cases 0, 5), ON when it did EI (case 2) or is a real sub-ROM routine that enables them (SETPLT /
  GETPLT, cases 12, 13) [M 0, 2, 5, 12, 13].
- **Slots.** During the routine only page 0 is switched, to EXBRSA's slot (port $A8 bits 1-0 and, for an expanded
  slot, the secondary register's page-0 bits); pages 1-3 are as at the call [M 0-11]. The secondary switch is seen
  directly on the HB-F900 (RAM 3-1: ($FFFF) cpl $50 -> $51) and the NMS 8250 (3-2: $A0 -> $A2); on the FS-A1WSX the
  RAM is 3-0, whose page-0 bits are 0 already, so the stub cases cannot show it there -- the real sub-ROM in 3-1
  answering SETPLT / GETPLT (cases 12, 13) does [M 0-13]. After the return port $A8 and page 3's secondary register are
  exactly as before the call [M 0-14].
- **A non-expanded EXBRSA slot** (bit 7 clear: our cartridge's slot 1, not expanded on any of the three, with the
  routine at its page-0 mirror, [xextromnx](../../../evidence/AE_xextromnx_msx2.out)): port $A8's page-0 bits become 01
  during the routine ($F4 -> $F5) and page 3's secondary register is left as it was ($50 / $A0 / $00); A, F, BC, DE,
  HL and IX (= the target) arrive as set, A $24 / HL $1357 come back from the routine, the slots and EXBRSA are as
  before, interrupts off as entered [M].
- **EXBRSA is read at every call**, not cached: EXBRSA back to the RAM slot after two calls to the real sub-ROM runs the
  stub again (case 14) [M 14]. EXTROM does not change EXBRSA [M 0-14].
- **EXBRSA $00** (the "no sub-ROM" value) is not refused: with IX = RSLREG ($0138) the call runs the main ROM's RSLREG
  -- A comes back $F4, port $A8 with page 0 at slot 0 -- and BC, DE, HL, IY come back unchanged
  ([xextrom0](../../../evidence/AE_xextrom0_msx2.out)) [M]. Whether EXTROM switched page 0 to slot 0 or left page 0
  alone cannot be told, and no caller can tell it: EXTROM itself runs from page 0 of the main ROM, so page 0 is in the
  main ROM's slot at every call -- both rules give the same routine the same view [A].
- **From any page:** called from code in page 2 RAM (case 6) it behaves as from page 1 [M 6].
- **Stack** (counted from the SP at the `CALL EXTROM` instruction, before the CALL pushes its return address): the
  routine's SP is 28 bytes below it for an expanded EXBRSA slot (26 below the pushed return address) [M 0-14], and 20
  bytes below it for a non-expanded one (xextromnx: SP $E800 at the CALL, the routine's $E7EC) [M]; a routine that
  pushes nothing makes the lowest stack byte written 28 below; SP after the return = SP before the CALL [M 0-14]. With
  the real SETPLT / GETPLT the stack went 44 / 40 bytes deep (46 / 40 on the FS-A1WSX) [M 12, 13].
