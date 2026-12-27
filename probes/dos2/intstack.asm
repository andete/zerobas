; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; intstack.asm -- STK.COM of the session intstack in dos2basic.ses: how many bytes of a program's stack an interrupt takes, with the stack
; at 3000h, 7000h, 9000h, C800h and D000h. Printed: the high byte of each address and the count.
        org 100h
        ld sp,0A000h            ; the program's own stack, away from what is measured
        ld ix,tab
nx:     ld l,(ix+0)
        ld h,(ix+1)
        ld a,h
        or l
        jp z,0
        ld (top),hl
        ld b,0
fill:   dec hl
        ld (hl),5Ah
        djnz fill
        ld (btm),hl
        ld (sps),sp
        ld sp,(top)
        ei
        ld b,120
wt:     halt
        djnz wt
        di
        ld sp,(sps)
        ld hl,(btm)
        ld b,0
        ld c,0
cnt:    ld a,(hl)
        cp 5Ah
        jr nz,dn
        inc hl
        inc c
        djnz cnt
dn:     xor a
        sub c
        ld c,a                  ; bytes used
        ei
        push ix
        ld a,(top+1)
        call hex
        ld a,c
        call hex
        ld e,' '
        ld c,2
        call 5
        pop ix
        inc ix
        inc ix
        jr nx
hex:    push bc
        push af
        rrca
        rrca
        rrca
        rrca
        call nib
        pop af
        push af
        call nib
        pop af
        pop bc
        ret
nib:    and 15
        add a,90h
        daa
        adc a,40h
        daa
        ld e,a
        ld c,2
        jp 5
tab:    dw 3000h,7000h,9000h,0C800h,0D000h,0
top:    dw 0
btm:    dw 0
sps:    dw 0
