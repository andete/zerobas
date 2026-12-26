; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; system.asm -- small functions: disk reset, drives, buffers, disk checking.

f_dskrst:                       ; 0Dh
        call flushall
        ld hl,80h
        ld (dtaptr),hl
        xor a
        ret

f_format:                       ; 67h: not made yet
        ld a,E_IFORM
        ret

f_ramd:                         ; 68h: there is no RAM disk yet: its size is 0, and none can be made
        ld a,b
        ld b,0
        inc a
        ret z
        dec a
        ret z
        ld a,E_NORAM
        ret

f_buffer:                       ; 69h: the number of buffers is fixed
        ld b,NBUF
        xor a
        ret

f_assign:                       ; 6Ah: B = a drive, D = the drive to use for it, 0: itself again, FFh: only ask. Every drive is itself
        ld a,b
        or a
        jr z,sg_0
        dec a
        ld hl,DRIVES
        cp (hl)
        ld a,E_IDRV
        ret nc
        ld a,d
        ld d,b
        inc a
        ret z
        dec a
        ret z
        cp b
        ld a,0
        ret z
        ld a,E_IDRV
        ret
sg_0:   ld d,a
        ret

f_dskchk:                       ; 6Eh: A = 1: B = 0: a changed disk is looked for, FFh: it is not
        dec a
        ld hl,dskchk
        jr nz,sc_get
        ld a,b
        or a
        jr z,sc_set
        ld a,0FFh
sc_set: ld (hl),a
sc_get: ld b,(hl)
        xor a
        ret
