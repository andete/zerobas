; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; handles.asm -- file handles, and the functions that act on a handle. Only devices can be open yet.

; IX = the record of handle B. Carry, and A = the error: there is none. Keeps BC, DE and HL.
gethnd: ld a,b
        cp HANDLES
        ld a,E_IHAND
        ccf
        ret c
        push hl
        call hndslot
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        or h
        push hl
        pop ix
        pop hl
        ret nz                  ; carry is clear from the OR
        ld a,E_NOPEN
        scf
        ret
hndslot:                        ; HL = the place of handle B in the table. Changes AF.
        ld a,b
        add a,a
        ld l,a
        ld h,handles / 256
        ret

; B = the lowest free handle, HL = its place in the table. Carry, and A = the error: all are in use.
newhnd: ld b,0
nh_lp:  call hndslot
        ld a,(hl)
        inc hl
        or (hl)
        dec hl
        ret z
        inc b
        ld a,b
        cp HANDLES
        jr nz,nh_lp
        ld a,E_NHAND
        scf
        ret

; Opens device A. Out: A = the error, B = the handle.
opendev:
        ld c,a
        call newhnd
        ret c
        ex de,hl
        ld ix,records           ; there is a record for every handle
        push de
        ld de,RECSIZE
od_lp:  ld a,(ix+R_REFS)
        or a
        jr z,od_got
        add ix,de
        jr od_lp
od_got: pop hl
        push ix
        pop de
        ld (hl),e
        inc hl
        ld (hl),d
        ld (ix+R_DEV),c
        inc (ix+R_REFS)
        xor a
        ld (ix+R_POS),a
        ld (ix+R_POS + 1),a
        ld (ix+R_POS + 2),a
        ld (ix+R_POS + 3),a
        ld a,c
        cp DEV_CON
        ld a,0A3h               ; a device, in ASCII mode, the console
        jr z,od_1
        ld a,0A0h
od_1:   ld (ix+R_STAT),a
        xor a
        ret

f_open:                         ; 43h: DE = the name. A device pays no heed to the open mode.
        call parsedev
        ret c
        jr opendev
f_create:                       ; 44h: B = the attributes
        push bc
        call parsedev
        pop bc
        ret c
        bit 4,b                 ; a directory with a device's name
        jr z,opendev
        ld a,E_FILEX
        ret

f_hdelete:                      ; 52h: of a device no more than its handle goes
f_close:                        ; 45h
        call gethnd
        ret c
        dec (ix+R_REFS)
        call hndslot
        xor a
        ld (hl),a
        inc hl
        ld (hl),a
        ret

f_dup:                          ; 47h
        call gethnd
        ret c
        push ix
        pop de
        call newhnd
        ret c
        ld (hl),e
        inc hl
        ld (hl),d
        inc (ix+R_REFS)
        xor a
        ret

f_ensure:                       ; 46h
f_hrename:                      ; 53h, 54h: nothing to do for a device
        call gethnd
        ret c
        xor a
        ret

f_seek:                         ; 4Ah: DE:HL = the offset, A = from 0 the start, 1 here, else the end; a device's end is 0
        push af
        call gethnd
        jr nc,sk_1
        pop hl
        ret
sk_1:   pop af
        dec a
        jr nz,sk_2
        ld c,(ix+R_POS)
        ld b,(ix+R_POS + 1)
        add hl,bc
        ex de,hl
        ld c,(ix+R_POS + 2)
        ld b,(ix+R_POS + 3)
        adc hl,bc
        ex de,hl
sk_2:   ld (ix+R_POS),l
        ld (ix+R_POS + 1),h
        ld (ix+R_POS + 2),e
        ld (ix+R_POS + 3),d
        xor a
        ret

f_htest:                        ; 4Ch: a device is never "the same file"; its handle is not even looked at
        call parsedev
        ret c
        ld b,0
        xor a
        ret

f_hattr:                        ; 55h: L = the attributes, bit 7 for a device
        call gethnd
        ret c
        ld l,80h
        xor a
        ret

f_hftime:                       ; 56h: a device's time (DE) and date (HL) are the clock's; setting them does nothing
        ld c,a
        call gethnd
        ret c
        ld a,c
        dec a
        jp nz,readclock
        ld de,(r_ix)
        ret
