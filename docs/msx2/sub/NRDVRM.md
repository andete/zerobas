<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `NRDVRM` (sub-ROM $010D) — read a VRAM byte, 64 KB address

`NRDVRM` reads one byte of video memory. The handbook calls this entry RDVRM.

| | |
|---|---|
| **In** | HL: the address |
| **Out** | A: the byte. Interrupts are on |
| **Changed** | F |
| **Kept** | BC, DE, HL |
| **Uses** | `ACPAGE` (`$FAF6`): the page |

With `ACPAGE` 0 HL is the whole address. Otherwise it counts from the start of that page: 4 KB for each page in SCREEN 0 (8 KB with 80 columns), 16 KB in SCREEN 1 to 4, 32 KB in SCREEN 5 and 6, and 64 KB in SCREEN 7 and 8. An address past the end of the 64 KB that the page is in starts again at the beginning of that 64 KB. The main ROM's
[NRDVRM](../main/NRDVRM.md) goes to the same address in SCREEN 5 to 8 with a page that exists, but not in SCREEN 0 to 4 when `ACPAGE` isn't 0.

This is a call in the sub-ROM: put its address, `$010D`, in IX and call [EXTROM](../main/EXTROM.md).

## Differences from the reference

None: C-BIOS gives the same results in every measured case.

## On the turbo R

On the FS-A1GT and FS-A1ST: every case gives the same bytes as on the FS-A1WSX, on both models (the A1GT and A1ST differ only in case 0's unused fifth port-$99 log slot: power-on RAM) ([AE_trall/xva2.out](../../../evidence/AE_trall/xva2.out); overview: [turbor/remeasured.md](../../turbor/remeasured.md)).

## Related pages

[NWRVRM](NWRVRM.md); the MSX1 calls [RDVRM](../../bios/RDVRM.md), [WRTVRM](../../bios/WRTVRM.md).

## How it was measured

> **Spec:** FINAL (2026-12-30)

The VRAM address and the data: measured on the HB-F900, NMS 8250 and FS-A1WSX ([xva2.asm](../../../probes/bios/spec/xva2.asm), [evidence/AE_xva2_msx2.out](../../../evidence/AE_xva2_msx2.out), decoded by [xva_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xva_decode.py) (the address matrix) and [xva2_decode.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/xva2_decode.py) (the data cases)).

`[M …]` is a measured case, `[P …]` a statement of the published documents ([which ones](../main/README.md#citation-tags)) and `[A]` an assumption.

### The specification

Shared facts: [vdp-and-palette.md](../concepts/vdp-and-palette.md).

#### Interface

- **In:** HL, the VRAM address (0 to $FFFF) [P A1 RDVRM (sub)].
- **Out:** A, the byte read. Only AF changes [P A1 RDVRM (sub)].

#### Behaviour

- Whether MODE's $3FFF mask applies, and the interrupt state, are [A] — the same questions as
  [NWRVRM](NWRVRM.md). The address, R#14 and the counter afterwards are measured below.

**Measured** [M] (the same on all three references; through EXTROM). `[VA-n]` = the
[main ROM's VRAM address matrix](../main/README.md#the-shared-vram-address-matrix) cases as xva2 runs them, `[X n]` =
xva2's cases 25-35, `[VD n]` = its data cases. The in-run baseline of the matrix is the main ROM's
**NSETRD / NSETWR ($016E / $0171)**; the main ROM's NRDVRM $0174 / NWRVRM $0177 themselves ran only in VD 0-4,
where they address the same bytes as NSETRD / NSETWR's rule.

- **The address.** R#14 := A16-A14 and the 14-bit address, four port $99 writes, $FFED not written [M VA-1 - X 35].
  With P = ACPAGE's page size — $1000 in SCREEN 0 at width 40, $4000 in SCREEN 1-4, $8000 in SCREEN 5 / 6,
  $10000 in SCREEN 7 / 8 — the address is **(ACPAGE x P AND $10000) OR ((ACPAGE x P + HL) AND $FFFF)**, ACPAGE x P
  taken mod $20000: the page base's own A16 is kept, and the sum with HL wraps within its 64 KB. Every measured case
  fits it:
  - SCREEN 0 / 40: ACPAGE 1 $C123 -> $0D123, $D123 -> $0E123, $F123 -> $00123; ACPAGE 2 / 3 $C123 -> $0E123 /
    $0F123 [M VA-11f, X 27, 28, 33, 34]. $D123 and $F123 separate "+ ACPAGE x $1000" from "OR $1000": OR would give
    $0D123 and $0F123.
  - SCREEN 0 / 80: ACPAGE 1 $C123 -> $0E123 [M X 26] — P = $2000 there, from this one case [A beyond it].
  - SCREEN 1-4: ACPAGE 1 $C123 -> $00123 in SCREEN 1, 2, 3 and 4, $1234 -> $05234, $0000 -> $04000; SCREEN 1
    ACPAGE 2 / 3 $C123 -> $04123 / $08123 [M VA-11 - 11h, X 25].
  - SCREEN 5 / 6: ACPAGE 1 $1234 -> $09234, $FFFE -> $07FFE (no carry into A16), SCREEN 6 ACPAGE 1 $C123 ->
    $04123; ACPAGE 2 $C123 -> $1C123, ACPAGE 3 -> $14123 [M X 29, 32, 35, VA-3 - 5].
  - SCREEN 7 / 8: ACPAGE 1 $1234 -> $11234; SCREEN 7 ACPAGE 2 -> $01234, SCREEN 8 ACPAGE 3 -> $11234 [M VA-7, X 30,
    31].
  - ACPAGE 0: HL [M VA-1, 2, 8-10].
- **Against the main ROM.** NSETRD / NSETWR give the same address with ACPAGE 0 and in SCREEN 5 [M VA-1 - 6, X 32,
  35], and SCREEN 7 / 8 ACPAGE 1 [M VA-7]. They differ in SCREEN 0-4 with ACPAGE not 0 (the main ROM: ACPAGE x
  $100 + E, e.g. $0015A), SCREEN 7 ACPAGE 2 ($01334) and SCREEN 8 ACPAGE 3 ($11334)
  [M VA-11 - 11h, X 25-31, 33, 34] — what those main-ROM readings mean is the main ROM's pages' business.
- **The data.** With all 128 KB of VRAM holding an address-dependent pattern, A = the byte at that address [M VD 0-4:
  SCREEN 5 ACPAGE 0 / 1, SCREEN 1 ACPAGE 1, SCREEN 0 ACPAGE 1 ($D123 -> the byte of $0E123), SCREEN 8 ACPAGE 1], and no
  VRAM byte changes [M VD 0-4].
- **The VDP's address counter is left at the address + 2** ($1234 -> $1236): the read setting pre-fetches one byte,
  the call's read of port $98 takes it and fetches the next [M VA-1 - X 35, every case]. A port $98 access after the
  call therefore meets the address + 2 [A: the follow-up access itself was not run].
- **Registers.** A = the byte; F varies by case ($10, $14, $30, $34, $3C, $54; not decoded into a rule) [M]. BC, DE, HL,
  IY and the alternate set are kept [M VD 0-4: BC $5AA5, DE $A55A, IY $2468, BC' / DE' / HL' / AF' preset, all
  unchanged]; IX was the entry (EXTROM), so its keeping is not measured.

**Every mode and page** [M] ([xnvram.asm](../../../probes/bios/spec/xnvram.asm),
[evidence/AE_xnvram_msx2_decoded.out](../../../evidence/AE_xnvram_msx2_decoded.out); 240 cases of this call, the same on
all three references): the address rule above holds in SCREEN 0 (40 and 80 columns) to 8 with ACPAGE 0, 1, 2, 3, 5 and
$FF. In SCREEN 0 P is $2000 when LINLEN is over 40. ACPAGE is not cut to the pages a mode has: 5 in SCREEN 5 is page 1,
because the address keeps 17 bits. BC, DE and HL are kept, R#14's copy is not written, and interrupts are on afterwards.

### Open (not measured)

Recording as in [vdp-and-palette.md](../concepts/vdp-and-palette.md#how-every-case-is-recorded).
VRAM is preset by hand through the ports (never by NWRVRM, [spec-method §3a](../../spec-method.md)),
each 64 KB half and each 16 KB block with different address-dependent values. **Every case runs
through $010D and through the main ROM's NRDVRM $0174.** (Measured above: NR-01 in VA-1 / VA-2, NR-03 in X 32 / VD 1 —
$1234 in SCREEN 5 ACPAGE 1 reads the byte of $09234 —, NR-04 in VA-1 / VA-7, the data path in VD 0-4.)

| case | inputs | state | what it separates |
|---|---|---|---|
| NR-02 | HL $4123 | SCRMOD 1, MODE mask set / clear | MODE's mask applies vs not |
| NR-05 | HL $FFFF | SCREEN 7 / 8 ACPAGE 1 (SCREEN 5 ACPAGE 1 $FFFE measured: $07FFE, X 35) | A = the byte at $1FFFF; the counter afterwards $00000 vs $10000 vs $20000 |
| NR-06 | HL $2345, then a port $98 read and a port $98 write | — | where the next access lands: the counter is measured at HL + 2 after the call; whether a following access starts there |
| NR-07 | HL $4123 | MODE's size bits 16 KB / 64 KB by hand | the size bits steer the call vs not |
| NR-08 | — | entry F $00 / $FF; IX through a path that does not use it (SUBROM / CALSLT) | F's rule (the measured values are not decoded into one); IX kept (BC, DE, HL, IY, the alternates measured kept, VD 0-4) |
| NR-09 | — | interrupts on / off; the control call | the call's interrupt state vs the path's |
| NR-10 | HL $1234 | a VDP command running (CE = 1) | read during the command vs waits |

**The main ROM's NRDVRM ($0174)** is not the same call. With ACPAGE 0 and the pages a bitmap mode has, it goes to the same
address. In SCREEN 0-4 with ACPAGE not 0 the references go to ACPAGE · $100 + E, whatever HL is; E is the caller's register, so
this is an accident of their code. With an ACPAGE the mode does not have, HL is off by a multiple of $100
([evidence/AE_xnvmain_msx2_decoded.out](../../../evidence/AE_xnvmain_msx2_decoded.out)). C-BIOS's main ROM
does the same in both cases.

The runs of C-BIOS: [AE_xnvram_msx2.out](../../../evidence/AE_xnvram_msx2.out).

The test is `make msx2stage-acceptance`.
