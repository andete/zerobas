; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; title-body.inc — the startup-header body, shared by both builds.
; ===========================================================================
; Shared by two builds: the retired lean 16 KB cart (included from
; basic/title.asm) and the repack build (included by sub/title.asm as the
; sub-ROM page-1 tenant SUBROM_IDX_TITLE; docs/spec-basic-input-devices.md §9.5).
; Same shape as casmatch-body.inc and cal-refill-body.inc.
;
; A page-1 tenant fits: the only outward edges are INITXT and CHPUT, which are
; page-0 BIOS and so visible from page 1. No arguments, no return value, no RAM
; state, and no absent-sub-ROM error path (a header that silently does not
; print is a fine degradation).
;
; Uses only documented BIOS entry points (INITXT, CHPUT); no disassembly.
; ===========================================================================
show_title:
                call    INITXT          ; SCREEN 0 text mode + display on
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

; Printed from the home position. 13/10 = CR/LF. The trailing blank line
; separates the header from whatever the interpreter prints next.
banner_text:
                db      "zerobas version 0.1",13,10
                ; The header text is our own content; copying the reference's would be a
                ; clean-room violation and a false copyright claim (basic/PROVENANCE.md).
                ; The `ZB` prompt is deliberately not `Ok`: it marks this as not the
                ; reference. It stays; do not change it to `Ok`.
                db      "clean-room MSX1 BASIC",13,10,13,10
                db      0
