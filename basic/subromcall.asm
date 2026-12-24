; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; subromcall.asm -- the zerobas-sub dispatch helpers, in the page-0 low region (included
; by basic/main.asm). docs/spec-basic-subrom.md §3c/§3g.
;
; Contents: subrom_call (the dispatcher into a sub-ROM tenant), its inline-byte call stubs
; sc_inl0 / sc_inl1, st_play (the music start) and zks_p2 (tail of the function-key repaint).
; The boot-time test that the sub-ROM is there is try_sub_slot, basic/subrom-boot.asm.
;
; Why page 0: these bodies must stay below $4000. They are reached from contexts where
; main page 1 is switched out (a sub-ROM page-1 tenant) or from the interrupt. Callers
; elsewhere reach them with normal slot-0 mapping, so a page-1 to page-0 call is fine.
; subrom_call issuing a page-0 CALSLT from page-0 code is also fine: CALSLT restores
; page 0 to slot 0 before returning.
;
; Sources: CD sub-ROM signature + EXBRSA $FAF8 sub-ROM-slot work area -- MSX2
; Technical Handbook. The RDSLTs read only our own sub-ROM bytes; no C-BIOS code is
; read or relocated (firewall §3g).
;
; Clean-room: nothing here is derived from a disassembly or byte-copy of any
; reference BIOS/BASIC ROM. The CALSLT contract is a public MSX2 Technical Handbook
; ABI, and the dispatch glue is own-design. See basic/PROVENANCE.md.

; try_sub_slot lives in main page 1 (basic/subrom-boot.asm); it is boot-time-only, so
; neither a page-1 tenant nor the $0038 ISR can reach it. What is here is what must
; stay below $4000: the runtime dispatcher, the ISR guard, and the trampoline body.

; subrom_call: call a sub-ROM tenant. IX = its entry address (SUBROM_ENTRY_BASE_P0 or _P1 + 3*index);
; arguments and results are in registers CALSLT passes on (HL, DE, BC in; HL, DE, A out) or in RAM.
; The sub-ROM is part of BASIC: SUB_SLOT is the slot it is built for, and the start-up has seen it
; there. A page-0 tenant runs without the BIOS and its $0038 in page 0, so the whole call is under DI
; (§3b/§3d). CALSLT clobbers every register, so the caller guards what is live, but for IY: PLAY's
; pl_voice and others hold a pointer in it across a string-variable look-up, so it is kept here.
;   out: A = the tenant's, Z iff it is 0, CF = 0.
; Evidence: evidence/blocker_watch.out, evidence/iyclobber.out.
; as sc_inl1
; z80flow: inline
subrom_call:
                push    iy
                ld      iy,SUB_SLOT * 256   ; IYh = the slot (CALSLT ABI)
                di
                call    CALSLT
                ei
                pop     iy
                or      a
                ret

; --- sc_inl0/sc_inl1: a tenant call with its entry INLINE ---------------------
; Instead of `ld ix,BASE+3*idx` + `call subrom_call`, a site is `call <stub>` +
; `db low (BASE+3*idx)`. The stub reads the byte after the call, builds IX from it (the
; high byte is the table's: $00 for the page-0 table, $40 for the page-1 one), steps the
; return address past the byte and goes to subrom_call.
; Preserves BC/DE/HL (the tenants' argument registers); clobbers A, F and IX. Documented
; opcodes only: the host core (tests/z80.py) runs a DD-prefixed reg/reg move on the plain
; register, so `ld ixh,a` / `ld ixl,a` would break host tests that cross the sub-ROM bridge.
; A site that forgets its `db` executes the next opcode as the index; `make
; stubinl-check` (tools/check_stub_inline.py) refuses a stub reached by anything but
; `call`, a `call` not followed by its `db low (...)`, a db naming the other table,
; a label on the db, and a stub used in a body that sub/ or disk/ also assembles.
; The stubs sit low, beside subrom_call: disk.rom and the sub-ROM's page-1 tenants
; call main's LOW routines while page 1 is THEIR ROM, so a low routine that called a
; page-1 stub would jump into the wrong ROM.
; About 130 cycles per tenant call, so the per-element / per-string-op paths
; (call_strheap, str_set_key) keep an open-coded `ld ix`.
STUBINL_P0H     equ     high SUBROM_ENTRY_BASE_P0
STUBINL_P1H     equ     high SUBROM_ENTRY_BASE_P1
                IF STUBINL_P0H
                db      STUBINL_P0_HIGH_BYTE_NOT_ZERO__sc_inl0_HARDCODES_IT
                ENDIF

; zks_p2 -- the low-region tail of the function-key repaint (basic/island-0160.asm
; zks_paint pushed BC DE HL IX): the keystr tenant's paint, then restore.
zks_p2:
                ld      a,KEYOP_FNKPAINT
                ld      (KEYARG),a
                call    sc_inl0
                db      low (SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_KEYSTR)
                pop     ix
                pop     hl
                pop     de
                pop     bc
                ret

; the sub-ROM call wrappers: analysed inside each caller, the tenant (IX or the inline byte) is a
; constant at the CALSLT
; z80flow: inline
sc_inl1:
                ld      a,STUBINL_P1H
                jr      inl_go
; as sc_inl1
; z80flow: inline
sc_inl0:
                xor     a
inl_go:
                ex      (sp),hl             ; HL -> the inline byte; caller's HL parked
                push    hl
                ld      l,(hl)              ; the entry: L from the site, H the table's
                ld      h,a
                push    hl
                pop     ix
                pop     hl
                inc     hl                  ; past the byte
                ex      (sp),hl             ; caller's HL back; return address fixed
                jr      subrom_call

; st_play: PLAY's start, after a window has published every voice (sub/playparse.asm,
; through st_go): music playing, or every ring empty -> nothing; else st_start
; (basic/biosfnk.asm). B, DE, HL clobbered; C kept.
st_play:
                ld      a,(MUSICF)
                or      a
                ret     nz
                ld      hl,QUETAB
                ld      b,3
stp_lp:
                ld      a,(hl)              ; PUT ...
                inc     hl
                cp      (hl)                ; ... against GET
                jp      nz,st_start
                ld      de,QD_STRIDE-1
                add     hl,de
                djnz    stp_lp
                ret


; ===========================================================================
; The page-0 interrupt path (docs/spec-basic-subrom-trampoline.md): the sub ROM's own
; $0038 -> sub/sub.asm sub_isr -> the BIOS's CLPRIM ($F38C) -> basic/island-0b18.asm
; sub_isr_main (the real ISR, then DI). The reference machine keeps PAINT / CIRCLE /
; SCANR scratch at $F92D-$F958, so no RAM stub is copied here at boot.
