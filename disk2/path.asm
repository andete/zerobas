; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; path.asm -- a drive/path/file name from the caller.

; DE = the name, ending in a 0. Out: A = the device it names (DEV_...); carry: A = the error.
; Without drives yet, every name that is not a device's gives "invalid drive".
parsedev:
        ex de,hl
        ld de,BOUNCE
        ld bc,BNCLEN
        call umove
        xor a
        ld (BOUNCE + BNCLEN),a  ; a name without an end
        ld hl,BOUNCE
        ld a,(hl)
        call upper
        cp 'A'
        jr c,pd_1
        cp 'Z' + 1
        jr nc,pd_1
        inc hl
        ld a,(hl)
        inc hl
        cp ':'
        jr z,pd_1
        dec hl
        dec hl
pd_1:   ld a,(hl)
        cp '\'
        jr nz,pd_2
        inc hl                  ; the root
pd_2:   ld d,h                  ; DE = the last item's name
        ld e,l
        ld b,0                  ; B = 1: there are directories before it
pd_lp:  ld a,(hl)
        or a
        jr z,pd_end
        inc hl
        cp '\'
        jr z,pd_dir
        call isend
        jr nc,pd_lp
        ld a,E_IPATH
        ret                     ; carry is set
pd_dir: ld b,1
        jr pd_lp
pd_end: dec b
        jr z,pd_no
        ld hl,devnames
pd_dev: ld c,(hl)               ; the device
        inc hl
        ld b,3
        push de
pd_ch:  ld a,(de)
        call upper
        cp (hl)
        jr nz,pd_next
        inc de
        inc hl
        djnz pd_ch
        ld a,(de)               ; what follows a dot does not matter
        or a
        jr z,pd_ok
        cp '.'
        jr z,pd_ok
        inc b                   ; for the pointer, below
        dec hl
pd_next:
        pop de
pd_skip:
        inc hl
        djnz pd_skip
        ld a,(hl)
        inc a
        jr nz,pd_dev
pd_no:  ld a,E_IDRV
        scf
        ret
pd_ok:  pop de
        ld a,c
        or a
        ret

devnames:
        db DEV_CON,"CON",DEV_NUL,"NUL",DEV_AUX,"AUX",DEV_PRN,"PRN",DEV_PRN,"LST",0FFh

upper:  cp 'a'
        ret c
        cp 'z' + 1
        ret nc
        sub 20h
        ret

; Carry: A ends a file name (Function Specification, "parse filename"). Keeps BC, DE and HL.
isend:  cp 21h
        ret c
        push hl
        push bc
        ld hl,endchars
        ld bc,ENDCHARS
        cpir
        pop bc
        pop hl
        scf
        ret z
        or a
        ret
endchars:
        db ':;,=+/"[]<>|',7Fh,0FFh
ENDCHARS equ $ - endchars
