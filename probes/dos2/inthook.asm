; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; inthook.asm -- TIM.COM of the session intstack in dos2basic.ses: the stack pointer in a routine behind the timer hook H.TIMI ($FD9F).
HT      equ 0FD9Fh
        org 100h
        ld sp,0A000h
        di
        ld hl,HT
        ld de,old
        ld bc,5
        ldir
        ld hl,hook
        ld de,0C000h
        ld bc,hke-hook
        ldir
        ld a,0C3h
        ld (HT),a
        ld hl,0C000h
        ld (HT+1),hl
        ei
        halt
        halt
        halt
        di
        ld hl,(0C100h)
        push hl
        ld hl,old
        ld de,HT
        ld bc,5
        ldir
        pop hl
        ei
        ld a,h
        push hl
        call hex
        pop hl
        ld a,l
        call hex
        jp 0
hook:   ld (0C100h),sp
        ret
hke:
hex:    push af
        rrca
        rrca
        rrca
        rrca
        call nib
        pop af
nib:    and 15
        add a,90h
        daa
        adc a,40h
        daa
        ld e,a
        ld c,2
        jp 5
old:    ds 5
