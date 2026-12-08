; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; subrom-boot.asm -- the boot-time half of the zerobas-sub plumbing: try_sub_slot,
; which records the slot of a sub-ROM found by the boot scan. (sub_first, which
; records the sub-ROM before that scan, is at the end of basic/missing.asm.)
;
; These routines come from basic/subromcall.asm. They live in main page 1, not the
; page-0 low region, which is kept for what a page-1 tenant or the ISR must reach
; (docs/concepts/rom-layout.md "The byte budget, and the walls").
; tools/promote_scout.py says which low-region routines may be promoted this way.
;
; Why try_sub_slot may sit in main page 1: two callers cannot see main page 1, so
; anything they reach must stay low: a sub-ROM page-1 tenant (main page 1 is
; switched out under it) and the $0038 ISR (which can land inside that window).
; try_sub_slot runs only from init_ext_roms, under the boot DI, before any tenant
; has been dispatched, so neither can reach it. Page-0 tenants see main page 1
; but not the low region, so moving a routine up only removes a violation.
;
; Staying put in subromcall.asm:
;   * subrom_call / subrom_absent_error, the runtime dispatcher: it issues the
;     CALSLT into a sub-ROM tenant, so it stays on the side of the slot boundary
;     no tenant can page out (promote_scout's --switchers note: a call-graph walk
;     cannot see that pin).
;   * htimi_guard, the ISR path.
;
; Clean-room: nothing here is derived from a disassembly or byte-copy of any
; reference BIOS/BASIC ROM. Sources are recorded in basic/PROVENANCE.md.


; try_sub_slot: if the slot just scanned by try_init_slot (SCAN_SLOT) carries
; zerobas's sub-ROM marker "ZB" at $0000 (page 0), record it. Both MSX1 references
; leave EXBRSA $FAF8 at 0 (scratchpad/subsig_probe.out), so it is not written.
; Called right after try_init_slot in ier_sloop, so SCAN_SLOT already holds this
; subslot's id and RDSLT can reuse it via rdslt_scan. There is no INIT CALSLT: the
; sub-ROM is a passive callee (docs/spec-basic-subrom.md D-7), so recording the slot is the whole job.
try_sub_slot:
                ld      hl,$0000
                call    rdslt_scan
                cp      'Z'
                ret     nz
                ld      hl,$0001
                call    rdslt_scan
                ; a "Z2" ROM fails the 'B' test below and is not recorded
                cp      'B'
                ret     nz
                ; found: record the slot
                ld      a,(SCAN_SLOT)
                ld      (SUBSLOT),a
                ld      a,1
                ld      (SUBSLOT_OK),a
                ret

; sub_first, which records the sub-ROM before the boot scan, is at the end of
; basic/missing.asm.

