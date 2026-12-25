; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; title-body.inc — the startup-header body, shared by both builds.
; ===========================================================================
; Shared by two builds: the retired lean 16 KB cart (included from
; basic/title.asm) and zerobas's build (included by overflow/title.asm as the
; overflow ROM page-1 tenant OVF_IDX_TITLE; docs/spec-basic-input-devices.md §9.5).
; Same shape as casmatch-body.inc and cal-refill-body.inc.
;
; A page-1 tenant fits: the only outward edge is CHPUT, which is
; page-0 BIOS and so visible from page 1. No arguments, no return value, no RAM
; state.
;
; Uses only documented BIOS entry points (CHPUT); no disassembly.
; ===========================================================================
show_title:
                ld      hl,banner_text
st_loop:
                ld      a,(hl)
                or      a
                ret     z               ; 0x00 ends the header
                push    hl              ; guard HL across the BIOS call
                call    CHPUT
                pop     hl
                inc     hl
                jr      st_loop

; The text is our own; copying the reference's would be a clean-room violation and a false copyright claim
; (basic/PROVENANCE.md). The `ZB` prompt is not `Ok` for the same reason: it marks this as not the reference.
; The blank line parts the header from what comes next. From MSX2 on C-BIOS's SETSCR prints the header
; (cbios/src/basic_sub.asm).
banner_text:
                db      "zerobas version 0.1",13,10
                db      "clean-room MSX1 BASIC",13,10,13,10
                db      0
