; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; dos2break.asm -- our own MSXDOS.SYS for dos2break.py: it waits for a key, and at each break it makes one call of a list and then calls $535D, which
; prints why the program ended.

BDOS    equ 0F37Dh
SETROM  equ 0F368h              ; the disk ROM in page 1

        org 0100h
start:  ld sp,0BF00h
        ld hl,vector
        ld (0F325h),hl          ; BREAKVECT
again:  ld sp,0BF00h
        ld c,1
        call BDOS
        jr again
vector: dw broken
broken: ld sp,0BF00h
        ld (code),a
        ld a,b
        ld (code + 1),a
        ld hl,(which)
        ld c,(hl)               ; the function, or FFh: none
        inc hl
        ld (which),hl
        ld a,c
        inc a
        jr z,words
        ld de,buffer
        ld b,0
        xor a
        call BDOS
        ld a,b
        ld (code + 2),a         ; what 65h answers is in B
words:  call SETROM
        call 535Dh
got:    nop
        jr again
which:  dw list
list:   db 0FFh,65h,0Bh,19h,2Fh,0FFh,65h,0FFh
code:   ds 3
buffer: ds 256
