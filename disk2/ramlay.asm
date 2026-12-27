; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; ramlay.asm -- in bank 0: the layout of a RAM disk, as kernel 2.20 makes it (evidence/dos2k_ramdisk_220.out, the sets with "size").

RL_LEN  equ 32

; B = the segments, of 32 sectors each. Out: at HL what the boot sector has from 0Bh to 2Ah: the layout, and VOL_ID with its id, always the same one.
ramlay: push hl
        pop ix
        push bc
        ex de,hl
        ld hl,rl_img
        ld bc,RL_LEN
        ldir
        pop bc
        ld l,b
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        push hl
        inc hl                  ; and the boot sector
        ld (ix+13h - 0Bh),l
        ld (ix+14h - 0Bh),h
        ld a,b
        rrca
        rrca
        and 3Fh
        add a,4                 ; the root directory's sectors: 4, and one more for every 4 segments
        ld e,a
        ld d,0
        ld l,a
        ld h,d
        add hl,hl
        add hl,hl
        add hl,hl
        add hl,hl
        ld (ix+11h - 0Bh),l     ; 16 entries in each
        ld (ix+12h - 0Bh),h
        pop hl
        or a
        sbc hl,de
        ld a,b                  ; 1 sector per cluster up to 2 MB, then 2
        cp 129
        jr c,rl_1
        inc (ix+0Dh - 0Bh)
        srl h
        rr l
rl_1:   ld d,h                  ; HL = about the number of clusters, of 3 half bytes each: the sectors of a FAT
        ld e,l
        add hl,hl
        add hl,de
        ld de,1023
        add hl,de
        ld a,h
        rrca
        rrca
        and 3Fh
        ld (ix+16h - 0Bh),a
        ret
rl_img: dw 512
        db 1
        dw 1
        db 2
        dw 0,0
        db 0FFh
        dw 0
        ds 20h - 18h
        db "VOL_ID"
        db 0,1,2,3,4
