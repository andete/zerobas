<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# `DSKIO` ($4010, disk ROM) — called directly

> **Spec:** FINAL (2026-11-22), two measured rounds on two references, review passes 1 and 2 answered
> ([`evidence/BDIO_review1.md`](../../evidence/BDIO_review1.md),
> [`evidence/BDIO_review2.md`](../../evidence/BDIO_review2.md)): pass 2 found no new behaviour, only
> combinations, now [A] (docs/spec-method.md §7, the small-call stop).
> The disk interface's own sector entry. Programs normally reach it through the main BIOS's
> [PHYDIO](../bios/PHYDIO.md) ($0144), which goes through H.PHYD to it; this page measures the DIRECT call
> (CALSLT into the interface's slot) against PHYDIO's answers, so everything PHYDIO's page pins about the
> transfer holds here unless a rule below says otherwise.

## Summary

Called with CALSLT into the disk interface's slot (DRVTBL's first slot byte, $FB22) at $4010, with A the
drive, the carry set for a write, B the sector count, C the media byte, DE the first sector and HL the
buffer, DSKIO does what PHYDIO does on the same machine, case for case: the same error codes in A, the
carry, B (the sectors NOT done: 0 after a whole transfer), the interrupt state, every byte moved, and the
same F, C and DE. The one difference is HL: DSKIO returns the address the LAST sector it attempted went (or
was to go) into -- the buffer + 512 x (the sectors attempted - 1), a failed sector counting -- where PHYDIO
returns HL as entered.

A program finds the interface through DRVTBL ($FB21 the drive count, $FB22 the slot) and H.PHYD: with no
interface both say so (DRVTBL 0, H.PHYD a bare RET), whatever cartridge is plugged in; with one, $FB22 is the
slot H.PHYD calls.

zerobas's DSKIO answers as the CF-3300's does, registers and HL included, and its PHYDIO hands HL back as
entered (a C-BIOS repack patch, `cbios-repack/phydio-keep-hl.patch`). Where the two interfaces part (C $3C after a
good transfer on the CF-3300, $32 on the NMS 1200) zerobas follows the CF-3300.

**A third interface.** Every rule here holds on the NMS 8250's built-in drive too (MSX2, the Philips-style FDC;
rows N, evidence/XDSKIO1_run3.out, XDSKIO2_run3.out against its own PHYDIO, XDSK1_nms8250.out,
XDSKIO2P_run3.out): a direct DSKIO answers as that machine's PHYDIO does, whatever the interface.

## The specification

References: the Philips VG-8020 with an NMS 1200 disk interface (row `D`) AND the National CF-3300
(row `C`). Ours: zerobas's disk build, judged on row `C`; rows `D` and `N` are reference-only (each rule is checked
on them, zerobas is not judged there).

**Re-run 2026-12-21** after D-PHYDIOREGS (the reference's readings are the same as the runs below; the tables are
rendered from these): XDSKIO1 [`evidence/XDSKIO1_run1221.out`](../../evidence/XDSKIO1_run1221.out) (`--row both`)
and [`evidence/XDSKIO1_cf1221.out`](../../evidence/XDSKIO1_cf1221.out) (`--row cf3300`), XDSKIO2
[`evidence/XDSKIO2_run1221.out`](../../evidence/XDSKIO2_run1221.out),
[`evidence/XDSKIO2_cf1221.out`](../../evidence/XDSKIO2_cf1221.out), XDSKIO2P
[`evidence/XDSKIO2P_run1221.out`](../../evidence/XDSKIO2P_run1221.out),
[`evidence/XDSKIO2P_cf1221.out`](../../evidence/XDSKIO2P_cf1221.out), and PHYDIO's round 1
[`evidence/XDSK1_run1221.out`](../../evidence/XDSK1_run1221.out). Every CF-3300 run is ALL SAME.

**Evidence.** **[XI rNN]**: case `NN` on row `r` of the XDSKIO1 probe -- run 1
([`evidence/XDSKIO1_run1.out`](../../evidence/XDSKIO1_run1.out), `--row both`: the disk section),
run 2 ([`evidence/XDSKIO1_run2.out`](../../evidence/XDSKIO1_run2.out), `--row cf3300`).
`probes/bios/spec/xdskio1.asm` is XDSK1 (PHYDIO's round 1, `probes/bios/spec/xdsk1.asm`) with each
`CALL PHYDIO` replaced by CALSLT to $4010: the same eleven cases (reads of the boot sector, the FAT, the
last sector, past the end, B 0, media $F8, a write and its read-back, F $FE with interrupts on, a buffer at
$8000, two sectors across the last) and the same 14-byte record (A, F, B, C, D, E, H, L, the interrupt
state, the buffer's 16-bit sum, +0, +512). The expected values are the same machine's PHYDIO answers:
[`evidence/XDSK1_run2.out`](../../evidence/XDSK1_run2.out) (the VG-8020 + NMS 1200) and
[`evidence/XDSK1_cf3300.out`](../../evidence/XDSK1_cf3300.out) (the CF-3300, run for this page). The
NODISK row of run 1 has no interface: the reference's record holds the registers as entered (the call
skipped); ours is all zeros with one malformed record -- no rule reads that row.

**[XT r]**: row `r` (N, D) of the XDRVTBL probe
([`evidence/XDRVTBL_run1.out`](../../evidence/XDRVTBL_run1.out), `--row both`):
`probes/bios/spec/xdrvtbl.asm` copies DRVTBL ($FB21 .. $FB2C) and H.PHYD ($FFA7 .. $FFAB) from H.STKE, calling
nothing. (The zerobas side was re-run after D-DRVTBLNODISK's fix: before it, the diskless target read 1 / 1
-- the probe's own cartridge recorded as a disk interface.)

**[XI2 rNN]**: case `NN` of the XDSKIO2 probe (round 2, answering review pass 1) -- run 1
([`evidence/XDSKIO2_run1.out`](../../evidence/XDSKIO2_run1.out), the disk section), run 2
([`evidence/XDSKIO2_run2.out`](../../evidence/XDSKIO2_run2.out), `--row cf3300`);
`probes/bios/spec/xdskio2.asm`: six cases for HL -- B 2 from past the end, B 3 from the boot, B 2 into
$8000 and into $A401, B 3 from 1438 (two read, the third past), B 1 -- with its twin
`probes/bios/spec/xdskio2p.asm`, the same cases through PHYDIO
([`evidence/XDSKIO2P_run1.out`](../../evidence/XDSKIO2P_run1.out),
[`evidence/XDSKIO2P_run2.out`](../../evidence/XDSKIO2P_run2.out)), whose answers are the expected
values.

<!-- RULES BEGIN -->
<!-- GENERATED by tools/spec_rules.py from probes/bios/spec/xdskio_rules.py -- do not edit; `python3 tools/spec_rules.py probes/bios/spec/xdskio_rules.py --write` -->

**4 rules; 4 hold on the reference. Of the 544 recorded outputs (each case's cursor, cells, A, table entries ...): 544 read by a rule's check, 0 declared NOT evidence (below), 0 unread.**

#### 1. DSKIO called directly

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-DI-SAME** Called directly (CALSLT to $4010 in the interface's slot) with PHYDIO's inputs -- A the drive, the carry write / read, B the count, C the media byte, DE the first sector, HL the buffer -- DSKIO does what PHYDIO ($0144) does on the same machine, case for case: A (the error code), the carry, B (the sectors NOT done: 0 after a whole transfer, the count left after an error), the interrupt state after, and every byte moved (the buffer's sum, +0 and +512) -- reads, a write, past the end, B 0, the media $F8, a buffer at $8000. PHYDIO is DSKIO behind H.PHYD; nothing on its way in changes the transfer. | 51 | ✓ | ✓ |
| **R-DI-REGS** The rest of F, and C and DE, are PHYDIO's too on both references (working values, as PHYDIO leaves them on that machine). | 51 | ✓ | ✓ |
| **R-DI-HL** HL is where the two differ: DSKIO returns HL = the address the LAST sector it attempted went (or was to go) into -- the buffer + 512 x (the sectors attempted - 1), a failed sector counting as attempted: B 3 read whole, + $400; B 3 from 1438 (two read, the third past the end), + $400; B 2 from past the end, + 0; B 0 from 1439 (one read, the second past), + $200; from $8000 and from $A401 alike. PHYDIO returns HL as entered. | 51 | ✓ | ✓ |

#### 2. Finding the interface

| rule | cases | reference | zerobas |
|---|---|---|---|
| **R-DI-FIND** A program finds DSKIO through DRVTBL ($FB21 the first interface's drive count, $FB22 its slot) and H.PHYD ($FFA7): with no disk interface DRVTBL is all 0 ($FB21 .. $FB2C) and H.PHYD a bare RET ($C9 x 5, as every unused hook) -- whatever cartridge is plugged in; with one, the count is not 0 and $FB22 is the slot byte of H.PHYD's RST 30h call ($F7, slot, a page-1 address, then RET), the other interfaces' entries 0. (The VG-8020 + NMS 1200: 2 drives, slot $81.) | 2 | ✓ | ✓ |

<!-- RULES END -->

## Differences from the reference

| TODO item | rules zerobas fails |
|---|---|
| none: on row C every rule holds | -- |

## On later generations (MSX2, MSX2+)

Measured 2026-11-23 on the HB-F900 and NMS 8250 (MSX2) and the FS-A1WSX (MSX2+), each with its own built-in drive and disk ROM: the page's probes through `probes/bios/biosl_run.py --row msx2all` ([evidence/AE_m1on2/xdskio1.out](../../evidence/AE_m1on2/xdskio1.out), [evidence/AE_m1on2/xdskio2.out](../../evidence/AE_m1on2/xdskio2.out), [evidence/AE_m1on2/xdskio2p.out](../../evidence/AE_m1on2/xdskio2p.out), [evidence/AE_m1on2/xdsk1.out](../../evidence/AE_m1on2/xdsk1.out), [evidence/AE_m1on2/xdrvtbl.out](../../evidence/AE_m1on2/xdrvtbl.out)); triage [evidence/m1on2-triage-disk.md](../../evidence/m1on2-triage-disk.md). Each rule's check was run on each machine's capture: the NMS 8250's in row N (its own interface's row, which it reproduces), the others' in the VG-8020 + NMS 1200's.

| rule | HB-F900 | NMS 8250 | FS-A1WSX |
|---|---|---|---|
| R-DI-SAME | on the past-end error paths (XI 03, 04, 10; XI2 00, 04) DSKIO leaves interrupts OFF where its PHYDIO leaves them ON [M] | holds (row N) [M] | holds -- DSKIO answers PHYDIO's error $0C past the end too [M] |
| every other rule | holds [M] | holds [M] | holds [M] |

The slot map, not the call: DRVTBL's slot byte and H.PHYD's are $8B on the HB-F900 and FS-A1WSX, $8F on the NMS 8250; 2 drives on all three [M].

**On the turbo R** (FS-A1GT / FS-A1ST, measured 2026-11-23, D-TRSPEC): every case gives the same bytes as on the FS-A1WSX, on both models: the FS-A1WSX column above holds (DRVTBL / H.PHYD slot $8B, 2 drives) [M] ([AE_trall/xdsk1.out](../../evidence/AE_trall/xdsk1.out), [AE_trall/xdskio1.out](../../evidence/AE_trall/xdskio1.out), [AE_trall/xdskio2.out](../../evidence/AE_trall/xdskio2.out), [AE_trall/xdskio2p.out](../../evidence/AE_trall/xdskio2p.out), [AE_trall/xdrvtbl.out](../../evidence/AE_trall/xdrvtbl.out); overview: [turbor/remeasured.md](../turbor/remeasured.md)).

## Open (not measured)

- **[A]** A read that fails in the MIDDLE of the disk (a bad CRC, a missing sector -- every failure here
  was past the end, error 2, refused before a transfer): B, HL and the bytes then; bytes outside the 1 KB
  the record sums (a B 3 read's third sector, a failed third sector's untouched bytes, anything written
  past the transfer).
- **[A]** HL after a multi-sector write; the bytes, A and B of a multi-sector write; writes past the end, write-protected, not ready, a wrong media
  byte (error codes other than 2); the media $F8 beyond track 0 (C as the geometry on a direct call).
- **[A]** The interrupt state: CALSLT turns interrupts off on the way in and the inter-slot return sets the
  state seen after, on both paths -- DSKIO's own entry / exit state is not observable this way (a plain CALL
  with the interface selected in page 1 would be); a drive number other than 0; a buffer in page 1 or across
  a page boundary on a direct call; WHO sets D and E (0 / the entry F here, checked against PHYDIO's on
  every case) -- DSKIO or the inter-slot call both paths share; with A always 0, "D 0" and "D = the drive"
  are not told apart.

## Related pages

[PHYDIO](../bios/PHYDIO.md); [DSKCHG](DSKCHG.md); [GETDPB](GETDPB.md); [DSKFMT](DSKFMT.md);
[the disk concept page](../concepts/disk.md).

## Tests that cover it

**`spec-live`** ([tools/spec_live.py](../../tools/spec_live.py), in every gate): every rule above, run live on zerobas against these cases' measured reference values. It fails if a rule fails that *Differences from the reference* does not name, or a named one holds ([docs/spec-method.md](../spec-method.md) §8).
