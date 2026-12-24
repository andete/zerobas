; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; subrom-boot.asm -- the boot-time half of the zerobas-sub plumbing: try_sub_slot, which looks
; whether our sub-ROM is there (called from sub_first, at the end of basic/missing.asm).
;
; These routines come from basic/subromcall.asm. They live in main page 1, not the
; page-0 low region, which is kept for what a page-1 tenant or the ISR must reach
; (docs/concepts/rom-layout.md "The byte budget, and the walls").
; tools/promote_scout.py says which low-region routines may be promoted this way.
;
; Clean-room: nothing here is derived from a disassembly or byte-copy of any
; reference BIOS/BASIC ROM. Sources are recorded in basic/PROVENANCE.md.


; try_sub_slot: the sub-ROM, "ZB" at $0000, must be in slot SUB_SLOT. Without it the machine says so and stops: C-BIOS
; built with BASIC has nothing to go on with when its INIT returns. No INIT of the sub-ROM is called: it only answers
; calls (docs/spec-basic-subrom.md D-7). EXBRSA $FAF8 stays 0, as on both MSX1 references (evidence/subsig_probe.out).
; C-BIOS's search_roms_read reads the word.
try_sub_slot:
                ld      a,SUB_SLOT
                ld      hl,0
                call    search_roms_read    ; DE = the word at $0000
                ld      hl,'Z' + 256 * 'B'
                rst     $20
                ret     z
                ld      hl,msg_nosub
                call    prn_text            ; C-BIOS's
                jp      hang_up_mode
msg_nosub:      db      "zerobas-sub ROM missing",0
