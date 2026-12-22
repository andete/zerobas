; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; The graphics calls of video.asm in SCREEN 5-8, main ROM of MSX2 and later:
; READC, SETC, SCANR and SCANL go to the sub-ROM.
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

; SCANR and SCANL in SCREEN 5-8: the sub-ROM's. B is not looked at there.
scanr_sub:
                push    ix
                ld      ix,$00C1
                jp      subrom
scanl_sub:
                push    ix
                ld      ix,$00C5
                jp      subrom

; vim:ts=8:expandtab:filetype=z8a:syntax=z8a:
