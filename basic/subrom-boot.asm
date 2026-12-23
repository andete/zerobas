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
; Clean-room: nothing here is derived from a disassembly or byte-copy of any
; reference BIOS/BASIC ROM. Sources are recorded in basic/PROVENANCE.md.


; try_sub_slot: the sub-ROM, "ZB" at $0000 in slot 3-2, is there: record it. No INIT is
; called: it only answers calls (docs/spec-basic-subrom.md D-7). EXBRSA $FAF8 stays 0, as
; on both MSX1 references (evidence/subsig_probe.out). C-BIOS's search_roms_read reads the word.
try_sub_slot:
                ld      a,$8B
                ld      hl,0
                call    search_roms_read    ; DE = the word at $0000
                ld      hl,'Z' + 256 * 'B'
                rst     $20
                ret     nz
                ld      a,$8B
                ld      (SUBSLOT),a
                ld      a,1
                ld      (SUBSLOT_OK),a
                ret

; sub_first, which records the sub-ROM before the boot scan, is at the end of
; basic/missing.asm.

