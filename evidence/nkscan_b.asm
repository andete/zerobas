; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; NKSCAN B (evidence/nkscan_phase.py): LPTOUT A=$41 with F set on entry (the low byte of the ld bc,
; patched by the script), no printer, CTRL + STOP held. On the return: F at $D0FE, SCNCNT at $D0FF; then
; STOP (row 7 bit 4) sampled at once and on 63 more frames as (port bit | NEWKEY bit << 1, SCNCNT) at $D100.
ROW equ 7
MSK equ $10
        org $D000
        ei
        ld bc,$4100
        push bc
        pop af
        call $00A5
        push af
        pop bc
        ld a,c
        ld ($D0FE),a
        ld a,($F3F6)
        ld ($D0FF),a
        xor a
        ld ($FC9B),a
        ld hl,$D100
        ld b,64
        jr first
lp:     halt
first:  call smp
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
