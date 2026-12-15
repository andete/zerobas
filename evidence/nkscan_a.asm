; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; NKSCAN A (evidence/nkscan_phase.py): wait for SPACE down on the keyboard port, then for 64 frames
; store (port bit | NEWKEY bit << 1, SCNCNT) at $D100.
ROW equ 8
MSK equ $01
        org $D000
        ei
w:      halt
        call smp
        and 1
        jr z,w
        ld hl,$D100
        ld b,64
lp:     halt
        call smp
        ld (hl),a
        inc hl
        ld a,($F3F6)
        ld (hl),a
        inc hl
        djnz lp
        ret
smp:    in a,($AA)
        and $F0
        or ROW
        out ($AA),a
        in a,($A9)
        cpl
        and MSK
        ld c,0
        jr z,s1
        inc c
s1:     ld a,($FBE5+ROW)
        cpl
        and MSK
        ld a,c
        ret z
        or 2
        ret
