<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `WRTVDP` (sub-ROM $012D) — write a VDP register

`WRTVDP` writes a register of the VDP and its copy in the work area. The main ROM's [WRTVDP](../../bios/WRTVDP.md) does the same, but returns with B = 0 for the registers 1 to 7, and for register 0 when its bit 0 stays the same.

| | |
|---|---|
| **In** | C: the register, B: the value |
| **Out** | nothing. Interrupts are on |
| **Changed** | AF |
| **Kept** | BC, DE, HL |
| **Uses** | the copies: registers 0-7 at `$F3DF`, 8-23 at `$FFE7`, and on an MSX2+ 25-27 at `$FFFA` |

The other registers have no copy. Writing register 0 with another bit 0 than before also changes register 9 and the video switch at port `$F7`: that is the bit for digitizing.

This is a call in the sub-ROM: put its address, `$012D`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: WRTVDP's results are the FS-A1WSX's, on both models. What differs is the machine and the timing: $FFF8 = $FF, $FFFD-$FFFE = $F054 (CHGCPU's stack cell), VDP R#16 = $0F as the boot leaves it, JIFFY / INTCNT / SCNCNT and power-on cells ([AE_trall/xwv.out](../../../evidence/AE_trall/xwv.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[VDPSTA](VDPSTA.md); the MSX1 call [WRTVDP $0047](../../bios/WRTVDP.md);
[vdp-and-palette.md](../concepts/vdp-and-palette.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

Measured on the HB-F900, NMS 8250 and FS-A1WSX ([xwv.asm](../../../probes/bios/spec/xwv.asm), [evidence/AE_xwv_msx2.out](../../../evidence/AE_xwv_msx2.out), decoded by [xwv_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xwv_decode.py) into [evidence/AE_xwv_msx2_decoded.out](../../../evidence/AE_xwv_msx2_decoded.out)). "Phase 1" = the first 43 records (two RAM windows); "phase 3" = the 53 records added 2026-11-23 (every C 0-46 plus six C 0 variants, each with a diff of the whole work area $F380-$FFFE and the first eight port $99 bytes).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Shared facts — the register set, the copies, the ports, the recording:
[vdp-and-palette.md](../concepts/vdp-and-palette.md).

#### Interface

- **In:** C, the register number; B, the data [P A1 WRTVDP (sub)].
- **Out:** none. AF and BC may change [P A1 WRTVDP (sub)].

#### Behaviour

- VDP register C := B [P A1 WRTVDP (sub)], by a direct write: B, then $80 | C, to port $99.
- The RAM copy := B: RG0SAV + C for C 0-7, $FFE7 + (C - 8) for C 8-23, on an MSX2+ $FFFA + (C - 25) for C 25-27; none for
  any other C [M W 0-56].
- Numbers above 46 go to the port as $80 | C; the VDP sees their low six bits, so C $80 writes R#0 and C $49 R#9, without a
  copy [M W 47-56].
- **R#0's bit 0.** When B's bit 0 differs from that of RG0SAV, first R#9 := its copy with bit 5 clear and bit 4 = B's bit 0,
  the copy too; and AVCSAV ($FAF7) := itself with bit 7 set and bit 6 = the inverse of B's bit 0, also sent to port $F7.
  When it does not differ, neither is touched [M W 57-90].
- Out: A $00, F $44, B and C kept; interrupts on, whatever they were [M W 0-96].

**Measured** [M] (the same on all three references; B = the register's own value XOR $0F unless said):
- Every write is DIRECT: B then $80 | C through port $99, never through R#17 / port $9B -- for every C 0-46
  (phase 1: C 0-27, 32-46; phase 3: C 0-46 including 28-31).
- The copy, from the whole-work-area diff (phase 3): C 0-7 -> $F3DF + C; C 8-23 -> $FFE7 + (C - 8); on the
  FS-A1WSX also C 25-27 -> $FFFA-$FFFC (its V9958's registers). C 24 and 28-46 (and 25-27 on the V9938 machines)
  write NO byte of $F380-$FFFE; in particular "RG0SAV + C" ($F3E7-$F40D) is never written for C >= 8. The other
  bytes the diff shows are the timer interrupt's (JIFFY $FC9E, INTCNT $FCA2, SCNCNT / REPCNT $F3F6 / $F3F7, and
  STATFL $F3E7 in some cases): **an interrupt is taken during the call although the probe enters with DI** -- the
  EXTROM path or the call enables interrupts; which of the two is open (WV-11's control call).
- **C 0 also writes R#9** when bit 0 changes (the rule above). Phase 3 had RG0SAV's bit 0 clear in every case, so there it
  looked like "when B's bit 0 is set".
- Out (phase 1): A $00, F $44, B and C kept.
- The VDP keeps only its own bits (R#0 $0F -> $0E, R#8 $07 -> $03, R#14 $0F -> $07 ...): the chip's, not the call's;
  C 24-31 on the V9938 machines (HB-F900, NMS 8250) and C 24 / 28-31 on the FS-A1WSX read back $00 -- the
  registers do not exist there.

`W n` = [xwv2.asm](../../../probes/bios/spec/xwv2.asm) case n
([evidence/AE_xwv2_msx2_decoded.out](../../../evidence/AE_xwv2_msx2_decoded.out)), the same on all three references but for
R#25-R#27, which only the FS-A1WSX has. DE, HL, IX and IY are kept in every case.
- **The main ROM's WRTVDP ($0047)** on the same machines writes the same bytes to the same ports and cells. For C 1-7, and for
  C 0 when bit 0 stays, it returns as on MSX1: A = B, then B = 0. For C 8 and up, and C 0 when bit 0 changes, it returns as the
  sub-ROM's does [M W 97-193].

### Open (not measured)

Recording as in [vdp-and-palette.md](../concepts/vdp-and-palette.md#how-every-case-is-recorded):
R#0-R#46 by snapshot, every port $99 / $9B write logged, the whole of RAM diffed (RG0SAV + C
reaches $F400-$F40D for C 33-46 and $F4DE for C $FF). Each register's preset differs from its
copy's; R#17 and R#15 are preset distinctive.

| case | inputs | state | what it separates |
|---|---|---|---|
| WV-04 | C 32-45, B $5A; C 46 with B $00 (stop) and B $D0 (HMMM, a harmless rectangle preset in R#32-R#43) | — | command registers written; any RAM copy; C 46 starts a command (S#2 CE, VRAM) |
| WV-07 | C 1, B with bit 5 (IE0) set | a VDP interrupt pending | whether the interrupt is taken inside the call (IFF1 in the port log) |
| WV-08 | C 15, B 2 | DI throughout, S#0 non-zero | R#15 left at 2 vs reset to 0 by the call (no ISR can do it) |
| WV-10 | C 32 | a VDP command running (CE = 1) | the register written mid-command vs waits |

The runs of C-BIOS: [AE_xwv2_msx2.out](../../../evidence/AE_xwv2_msx2.out).

The test is `make msx2stage-acceptance`.
