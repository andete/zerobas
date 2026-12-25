; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; ovfboot.asm -- the boot-time half of the zerobas-overflow plumbing: try_ovf_slot, which looks
; whether our overflow ROM is there (called from sub_first, at the end of basic/missing.asm).
;
; These routines come from basic/ovfcall.asm. They live in main page 1, not the
; page-0 low region, which is kept for what a page-1 tenant or the ISR must reach
; (docs/concepts/rom-layout.md "The byte budget, and the walls").
; tools/promote_scout.py says which low-region routines may be promoted this way.
;
; Clean-room: nothing here is derived from a disassembly or byte-copy of any
; reference BIOS/BASIC ROM. Sources are recorded in basic/PROVENANCE.md.


; try_ovf_slot: the overflow ROM, "ZB" at $0000, must be in slot OVF_SLOT. Without it the machine says so and stops: C-BIOS
; built with BASIC has nothing to go on with when its INIT returns. No INIT of the overflow ROM is called: it only answers
; calls (docs/spec-basic-overflow-rom.md D-7). EXBRSA $FAF8 stays 0, as on both MSX1 references (evidence/subsig_probe.out).
; C-BIOS's search_roms_read reads the word.
try_ovf_slot:
                ld      a,OVF_SLOT
                ld      hl,0
                call    search_roms_read    ; DE = the word at $0000
                ld      hl,'Z' + 256 * 'B'
                rst     $20
                ret     z
                ld      hl,msg_noovf
                call    prn_text            ; C-BIOS's
                jp      hang_up_mode
msg_noovf:      db      "Overflow ROM is missing",0
