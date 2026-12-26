; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; title.asm -- the header at the top of the screen before the first prompt, as MSX-BASIC has its version line there.
; CLEAN-ROOM: the text is zerobas's own, no text of a reference ROM; see basic/PROVENANCE.md.

    IF NOT DEFINED MSX2_BASIC
show_title:
                ld      hl,banner_text
                jp      prn_text            ; C-BIOS's
; The text is our own; copying the reference's would be a clean-room violation and a false copyright claim
; (basic/PROVENANCE.md). The `ZB` prompt is not `Ok` for the same reason: it marks this as not the reference.
; The blank line parts the header from what comes next. From MSX2 on C-BIOS's SETSCR prints the header
; (cbios/src/basic_sub.asm).
banner_text:
                db      "zerobas version 0.1",13,10
                db      "clean-room MSX1 BASIC",13,10,13,10
                db      0
    ENDIF
