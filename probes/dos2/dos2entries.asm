; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; dos2entries.asm -- our own MSXDOS.SYS for dos2entries.py: it makes the calls of a table, one after the other. The script reads the registers at `got`.
; A step: the address, AF, BC, DE, HL, IX, IY; with address 0: BC bytes are copied from HL to DE with RAM in page 1; with address 1: the end.

SETROM  equ 0F368h              ; the disk ROM in page 1
SETRAM  equ 0F36Bh              ; RAM in page 1

        org 0100h
start:  ld sp,0BF00h
        ld hl,table
next:   ld (step),hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,d
        or a
        jr nz,go
        ld a,e
        or a
        jr nz,done
        inc hl
        inc hl
        ld c,(hl)
        inc hl
        ld b,(hl)
        inc hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        push hl
        push de
        push bc
        call SETRAM
        pop bc
        pop de
        pop hl
        ldir
        call SETROM
        jr copied
go:     ld (where + 1),de
        di
        ld (oldsp),sp
        ld sp,hl
        pop af
        pop bc
        pop de
        pop hl
        pop ix
        pop iy
        ld sp,(oldsp)
        ei
where:  call 0
got:    nop
copied: nop
        ld hl,(step)
        ld de,14
        add hl,de
        jr next
done:   nop
        jr $
step:   dw 0
oldsp:  dw 0
        ds 0200h - $
table:
