; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; path.asm -- a drive/path/file name from the caller: its parts, the device it names, and the directory it leads to.

; The caller's string or file info block at DE, 128 bytes, to pathbuf. getstr: at HL.
getpath:
        ex de,hl
getstr: ld de,BOUNCE
        ld bc,BNCLEN
        call umove
        ld hl,BOUNCE
        ld de,pathbuf
        ld bc,BNCLEN
        ldir
        xor a
        ld (de),a               ; a name without an end
        ld a,(curdrv)
        ld (p_def),a
        ret

; Takes the string in pathbuf apart. Out: DE = its end, HL = the last item, p_drive, p_flags (as function 5Bh gives them),
; p_items, p_first, and pat = the last item's name.
parse:  ld a,(p_def)
        ld (p_drive),a
        xor a
        ld (p_items),a
        ld b,a                  ; the flags
        ld hl,pathbuf
        ld a,(hl)
        call upper
        sub 'A'
        cp 26
        jr nc,ps_1
        ld c,a
        inc hl
        ld a,(hl)
        inc hl
        cp ':'
        jr nz,ps_0
        ld a,c
        inc a
        ld (p_drive),a
        ld b,4
        jr ps_1
ps_0:   dec hl
        dec hl
ps_1:   ld (p_first),hl
        ld a,(hl)
        cp '\'
        jr nz,ps_it
        inc hl
        set 0,b
        set 1,b
ps_it:  ld (p_last),hl
        push bc
        ld de,pat
        call pname
        ld a,c
        pop bc
        ld c,a
        ld a,(hl)
        cp '\'
        jr nz,ps_end
        inc hl
        set 0,b
        set 1,b
        ld a,(p_items)
        inc a
        ld (p_items),a
        jr ps_it
ps_end: ld a,c
        or b
        ld (p_flags),a
        ex de,hl
        ld hl,(p_last)
        ret

; One name at HL, as 11 characters to DE. Out: HL = what follows it, C = its parse flags, 0: there is none. Keeps DE.
; "." and ".." are names of their own only when nothing follows; otherwise a dot begins an extension.
pname:  push de
        push hl
        ld h,d
        ld l,e
        ld b,11
pn_1:   ld (hl),' '
        inc hl
        djnz pn_1
        pop hl
        ld c,b
        ld a,(hl)
        cp '.'
        jr nz,pn_main
        push hl
        inc hl
        ld a,(hl)
        cp '.'
        jr nz,pn_d1
        inc hl
        ld a,(hl)
        call isstop
        jr nc,pn_ext
        ld a,'.'
        ld (de),a
        inc de
        ld c,0C9h
        jr pn_d2
pn_d1:  call isstop
        jr nc,pn_ext
        ld c,49h
pn_d2:  ld a,'.'
        ld (de),a
        pop de                  ; the old HL
        pop de
        ret
pn_ext: pop hl
pn_main:
        ld b,8
        call part
        bit 0,c
        jr z,pn_2
        set 3,c
pn_2:   ld a,(hl)
        cp '.'
        jr nz,pn_end
        inc hl
        set 4,c
        pop de
        push de
        push hl
        ld hl,8
        add hl,de
        ex de,hl
        pop hl
        ld b,3
        call part
pn_end: pop de
        ret
; Up to B characters of a name from HL to DE; more are skipped. C: bit 0 when there are any, bit 5 when one is a wildcard.
part:   ld a,(hl)
        cp '.'
        ret z
        call isstop
        ret c
        inc hl
        set 0,c
        cp '*'
        jr z,pt_all
        cp '?'
        jr nz,pt_1
        set 5,c
pt_1:   call upper
        inc b
        dec b
        jr z,part
        ld (de),a
        inc de
        dec b
        jr part
pt_all: set 5,c
        inc b
        dec b
        jr z,part
        ld a,'?'
pt_a1:  ld (de),a
        inc de
        djnz pt_a1
        jr part
; Carry: A ends a name in a path. Keeps the registers.
isstop: cp '\'
        scf
        ret z
        jp isend

; A = the device that pat names, or FFh and carry. What follows its dot does not matter.
isdev:  ld hl,devnames
iv_dev: ld c,(hl)
        inc hl
        ld de,pat
        ld b,3
iv_ch:  ld a,(de)
        cp (hl)
        jr nz,iv_next
        inc de
        inc hl
        djnz iv_ch
        ld b,5
iv_sp:  ld a,(de)
        cp ' '
        jr nz,iv_nx1
        inc de
        djnz iv_sp
        ld a,c
        or a
        ret
iv_next:
        inc hl
        djnz iv_next
iv_nx1: ld a,(hl)
        inc a
        jr nz,iv_dev
        ld a,0FFh
        scf
        ret
devnames:
        db DEV_CON,"CON",DEV_NUL,"NUL",DEV_AUX,"AUX",DEV_PRN,"PRN",DEV_PRN,"LST",0FFh

; From the string in pathbuf to its last item. Out: p_dev; when that is FFh: IY = the drive, d_dir = the directory, pat = the last item.
; Carry, and A = the error.
walk:   call parse
        ld a,(de)
        or a
        jr z,wk_ok
        ld a,(p_drive)          ; characters that cannot be: 2.20 looks at the drive first
        call seldrv
        jr nc,wk_chr
        ld hl,p_def             ; and tells of a drive that is not there only when the string named it
        ld c,a
        ld a,(p_drive)
        cp (hl)
        ld a,c
        scf
        ret nz
wk_chr: ld a,E_IPATH
        scf
        ret
wk_ok:
        ld a,(p_items)
        or a
        jr nz,wk_0
        call isdev              ; without a directory the drive does not matter
        ld (p_dev),a
        ret nc
wk_0:   ld a,(p_drive)          ; 0: IY is the drive (a move without a drive's name)
        or a
        call nz,seldrv
        ret c
        ld de,0
        ld hl,(p_first)
        ld a,(hl)
        cp '\'
        inc hl
        jr z,wk_1
        dec hl
        ld e,(iy+D_CWD)
        ld d,(iy+D_CWD + 1)
wk_1:   ld (d_dir),de
wk_lp:  ld (p_cur),hl
        ld de,(p_last)
        or a
        sbc hl,de
        jr z,wk_end
        ld hl,(p_cur)
        ld de,pat
        call pname
        inc hl
        ld (p_cur),hl
        ld a,c
        or a
        jr z,wk_bad
        bit 5,c
        jr nz,wk_bad
        call finddir
        ret c
        ld hl,(p_cur)
        jr wk_lp
wk_bad: ld a,E_IPATH
        scf
        ret
wk_end: ld hl,(p_last)
        ld de,pat
        call pname
        call isdev
        ld (p_dev),a
        call savepath           ; every call with a path counts for "get whole path string"
        xor a
        ld (w_vol),a
        ret

; d_dir = the directory pat in d_dir. Carry, and A = the error.
finddir:
        ld a,ANYFILE
        call findfirst
        jr c,fd_no
        ld de,11
        add hl,de
        bit 4,(hl)
        jr z,fd_no
        ld e,26 - 11
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        ld (d_dir),de
        or a
        ret
fd_no:  ld a,E_NODIR
        scf
        ret

; The directory that the string in pathbuf names: d_dir. Carry, and A = the error.
walkdir:
        call walk
        ret c
        ld a,(p_dev)
        inc a
        jr nz,fd_no
        ld a,(p_flags)
        bit 5,a
        jr nz,wk_bad
        and 0F8h
        jr nz,finddir
        ret                     ; the path ends in a \, or is empty

upper:  cp 'a'
        ret c
        cp 'z' + 1
        jr nc,up_1
        sub 20h
        ret
up_1:   cp 81h                  ; the international character set, as 2.20 does it on a European machine
        ret c
        push hl
        push bc
        ld hl,uptab
        ld b,UPTAB
up_2:   cp (hl)
        inc hl
        jr z,up_3
        inc hl
        djnz up_2
        jr up_4
up_3:   ld a,(hl)
up_4:   pop bc
        pop hl
        ret
uptab:  db 081h,09Ah, 082h,045h, 083h,041h, 084h,08Eh, 085h,041h, 086h,08Fh, 087h,080h, 088h,045h, 089h,045h, 08Ah,045h
        db 08Bh,049h, 08Ch,049h, 08Dh,049h, 091h,092h, 093h,04Fh, 094h,099h, 095h,04Fh, 096h,055h, 097h,055h, 098h,059h
        db 0A0h,041h, 0A1h,049h, 0A2h,04Fh, 0A3h,055h, 0A4h,0A5h, 0B1h,0B0h, 0B3h,0B2h, 0B5h,0B4h, 0B7h,0B6h, 0B9h,0B8h
UPTAB   equ ($ - uptab) / 2

; Carry: A ends a file name (Function Specification, "parse filename"). Keeps A, BC, DE and HL.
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
