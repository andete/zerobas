; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; rom.asm -- bank 0 of the DOS 2 ROM: the cartridge header, and the start, which puts the kernel in place.
;
; The ROM is 64 KB, in banks of 16 KB that all appear in page 1, switched by a write to $7FF0, as openMSX models ASCII's cartridge.
; Without a memory mapper of 128 KB or more in the slot of page 3, it changes nothing: the kernel does not start (Program Interface
; Specification 2.20, 5.1).

        include "equates.inc"
        include "resident.inc"

        org 4000h
        db "AB"
        dw init,0,0,0
        ds 4094h - $
        db 0                    ; openMSX takes this byte for the choice of the switch's address: 0 is $7FF0

; INIT, from the ROM scan: takes the memory below $F380 and claims H.RUNC, as kernel 2.20 does (measured). The kernel is put in place from
; there, when every ROM has had its turn: a turbo R has by then copied its ROMs to the RAM's highest segments.
init:   di
        ld hl,(HIMEM)           ; our places in page 3 are fixed: when a ROM before us has taken memory there, DOS 2 does not start
        ld de,NOTOP
        or a
        sbc hl,de
        ret nz
        call ramslot
        ld a,d
        cp 8
        jr c,ram_off
        ld hl,DOS2TOP
        ld (HIMEM),hl
        ld hl,HOKVLD
        ld a,(hl)
        rra
        jr c,in_1
        set 0,(hl)              ; EXTBIO is valid from here on, with nobody behind it yet
        ld hl,EXTBIO
        ld de,EXTBIO + 1
        ld bc,4
        ld (hl),0C9h
        ldir
in_1:   ld hl,H_RUNC
        ld de,OLDRUNC
        ld bc,5
        ldir
        call romslot
        ld hl,H_RUNC
        ld (hl),0F7h            ; RST $30, the slot, the address, RET
        inc hl
        ld (hl),a
        inc hl
        ld de,start
        ld (hl),e
        inc hl
        ld (hl),d
        inc hl
        ld (hl),0C9h

; Page 2 as ramslot found it, from C and IX. Changes AF.
ram_off:
        ld a,1
        out (MAP_P2),a
        push hl
        push ix
        pop hl
        ld a,l
        bit 7,c
        jr z,ro_1
        ld (SSL),a
ro_1:   ld a,h
        out (PSL),a
        pop hl
        ret

; Selects the slot of page 3 in page 2 and counts the segments there. Out: C = the slot, D = the segments (0: no mapper), IX = for ram_off.
ramslot:
        call page3slot
        in a,(PSL)
        ld h,a
        ld a,(SSL)
        cpl
        ld l,a
        push hl
        pop ix
        call ram2
        jp countsegs

; The first H.RUNC: the kernel's start. The hook is given back first, and called, for who had it before.
start:  push af
        push bc
        push de
        push hl
        push ix
        push iy
        di
        ld hl,OLDRUNC
        ld de,H_RUNC
        ld bc,5
        ldir
        call ramslot
        ld a,d
        cp 8
        jr c,st_1
        push bc
        push ix
        call install
        pop ix
        pop bc
st_1:   call ram_off
        pop iy
        pop ix
        pop hl
        pop de
        pop bc
        pop af
        jp H_RUNC

page3slot:
        in a,(PSL)
        rlca
        rlca
        and 3
        ld c,a
        ld b,0
        ld hl,EXPTBL
        add hl,bc
        ld a,(hl)
        and 80h
        ret z
        or c
        ld c,a
        ld a,(SSL)
        cpl
        and 0C0h
        rrca
        rrca
        rrca
        rrca
        or c
        ld c,a
        ret

; Slot C in page 2. Changes AF, B.
ram2:   ld a,c
        and 3
        rlca
        rlca
        rlca
        rlca
        ld b,a
        in a,(PSL)
        and 0CFh
        or b
        out (PSL),a
        ld a,c
        rlca
        ret nc
        ld a,c
        and 0Ch
        rlca
        rlca
        ld b,a
        ld a,(SSL)
        cpl
        and 0CFh
        or b
        ld (SSL),a
        ret

; D = the number of segments of the mapper in page 2, at most 255; 0: no mapper, or page 3 does not hold segment 0. Every byte is put back.
; A segment beyond the last one is an earlier one again, first of all segment 0, which page 3 shows.
countsegs:
        ld d,0
        ld hl,8000h
        xor a
        out (MAP_P2),a
        call alters
        ret nc
cn_lp:  inc d
        ld a,d
        inc a
        ret z                   ; 255
        ld a,d
        out (MAP_P2),a
        ld b,(hl)
        ld a,b
        cpl
        ld (hl),a
        cp (hl)
        ld (hl),b
        ret nz                  ; no RAM
        call alters
        jr nc,cn_lp
        ret

; Carry: another byte at HL is another byte at $C000. Changes AF, B, E.
alters: ld a,(0C000h)
        ld e,a
        ld b,(hl)
        ld a,b
        cpl
        ld (hl),a
        ld a,(0C000h)
        ld (hl),b
        cp e
        scf
        ret nz
        or a
        ret

; The kernel into its place. C = the slot, D = the segments.
install:
        push bc
        push de
        ld hl,resimage
        ld de,RESIDENT
        ld bc,RESLEN
        ldir
        ld hl,jumpimage
        ld de,JUMPTAB
        ld bc,16 * 3
        ldir
        pop de
        pop bc

        ld e,0                  ; a turbo R's last four segments stand in for its ROMs in the R800's DRAM mode
        ld a,(MSXVER)
        cp 3
        jr c,is_0
        ld e,4
is_0:   ld a,d                  ; below them the kernel's code and data
        sub e
        dec a
        ld (p_code + 1),a
        dec a
        ld (p_data + 1),a
        ld a,c                  ; the slot, for pages 0 and 2
        call both
        ld (p_psl + 1),a
        ld a,c
        rrca
        rrca
        call both
        ld (p_ssl + 1),a
        bit 7,c
        jr nz,is_1
        xor a                   ; not expanded: no secondary register to write
        ld hl,p_wr1
        call nop3
        ld hl,p_wr2
        call nop3
is_1:   ld a,(EXPTBL)           ; the main ROM's slot
        and 3
        ld (p_mpri + 1),a
        ld b,a
        ld a,c
        and 83h
        xor b
        cp 80h                  ; the same primary slot as the RAM's, expanded
        jr nz,is_2
        ld a,(EXPTBL)
        rrca
        rrca
        and 3
        ld (p_msub + 1),a
        push bc
        push de
        ld hl,p_wr2             ; LD (SSL),A
        ld de,p_wr3
        ld bc,3
        ldir
        pop de
        pop bc
is_2:
        ld hl,VARTOP - 8        ; the mapper variable table: one mapper
        ld (vartab),hl
        ld (hl),c
        inc hl
        ld (hl),d
        inc hl
        ld a,e
        add a,6
        ld b,a
        ld a,d
        sub b
        ld (hl),a
        inc hl
        ld (hl),b
        xor a
        ld b,5
is_3:   inc hl
        ld (hl),a
        djnz is_3

        push bc
        push de
        ld a,(p_code + 1)       ; bank 1 to the code segment
        out (MAP_P2),a
        ld hl,copier
        ld de,KSTKLOW
        ld bc,COPYLEN
        ldir
        call KSTKLOW
        pop de
        push de
        ld b,d
        ld c,e
        call kstart

        ld hl,EXTBIO            ; EXTBIO: ours first, then who was there
        ld de,oldext
        ld bc,5
        ldir
        ld a,0C3h
        ld (EXTBIO),a
        ld hl,extbio
        ld (EXTBIO + 1),hl
        ld (SYSTEM),a
        ld hl,bdos
        ld (SYSTEM + 1),hl
        ld hl,errvec
        ld (DISKVECT),hl
        ld hl,brkvec
        ld (BREAKVECT),hl
        pop de
        pop bc
        ld a,c
        ld hl,RAMAD0
        ld b,4
is_5:   ld (hl),a
        inc hl
        djnz is_5
        call romslot
        ld (MASTER),a
        ret

; A = this ROM's slot. Changes DE, HL.
romslot:
        in a,(PSL)
        rrca
        rrca
        and 3
        ld e,a
        ld d,0
        ld hl,EXPTBL
        add hl,de
        ld a,(hl)
        and 80h
        jr z,rs_1
        ld hl,SLTTBL            ; expanded: what is in its secondary register
        add hl,de
        ld a,(hl)
        and 0Ch
        or 80h
rs_1:   or e
        ret

both:   and 3                   ; bits 0 and 1 for page 0, and the same in bits 4 and 5 for page 2. Changes B.
        ld b,a
        rlca
        rlca
        rlca
        rlca
        or b
        ret

nop3:   ld (hl),a
        inc hl
        ld (hl),a
        inc hl
        ld (hl),a
        ret

copier: ld a,1
        ld (BANKSEL),a
        ld hl,4000h
        ld de,8000h
        ld bc,4000h - 16        ; up to the switch: writing never happens there, and the kernel is shorter
        ldir
        xor a
        ld (BANKSEL),a
        ret
COPYLEN equ $ - copier

jumpimage:
        jp allseg
        jp freseg
        jp rd_seg
        jp wr_seg
        jp cal_seg
        jp calls
        jp put_ph
        jp get_ph
        jp put_p0
        jp get_p0
        jp put_p1
        jp get_p1
        jp put_p2
        jp get_p2
        jp put_p3
        jp get_p3

resimage:
        incbin "resident.bin"
RESLEN  equ $ - resimage
        end
