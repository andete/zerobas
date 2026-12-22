; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; The graphics calls of video.asm in SCREEN 5-8, main ROM of MSX2 and later:
; READC and SETC go to the sub-ROM; SCANR and SCANL are not written yet.
;
; CLEAN-ROOM: 100% own code, from the measured behaviour of the calls.

readc_bitmap:
                ld      ix,$0095        ; READC in the sub-ROM
                jp      extrom
; The main ROM's SETC does not look at LOGOPR, the sub-ROM's does.
setc_bitmap:
                ld      a,(LOGOPR)
                push    af
                xor     a
                ld      (LOGOPR),a
                ld      ix,$009D        ; SETC in the sub-ROM
                call    extrom
                pop     af
                ld      (LOGOPR),a
                ld      hl,(CLOC)
                xor     a
                ld      a,$50
                ret

scanr_stub:
                push    hl
                push    af
                ld      hl,scanr_text
                call    print_debug
                pop     af
                pop     hl
                ret
scanr_text:     db      "SCANR",0

scanl_stub:
                push    hl
                push    af
                ld      hl,scanl_text
                call    print_debug
                pop     af
                pop     hl
                ret
scanl_text:     db      "SCANL",0

; vim:ts=8:expandtab:filetype=z8a:syntax=z8a:
