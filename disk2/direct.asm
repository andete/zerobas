; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; direct.asm -- whole sectors that follow each other on the disk go between the disk and the caller's memory in one call of the driver. One at
; a time, each of them would take a turn of the disk.

; For xfer: IX = the file's record, HL = a cluster, D = the sector in it. Out: NC: as many sectors as follow each other are done, and the
; pointers moved. Carry: nothing is done, HL and D are kept; the sector buffers are the way.
xdirect:
        ld bc,(x_off)
        ld a,b
        or c
        jr nz,xd_no
        ld a,(x_slow)
        or a
        jr nz,xd_no
        ld a,(x_count + 1)
        srl a
        jr z,xd_no
        ld (x_left),a           ; the whole sectors wanted
        push hl
        push de
        ld a,(iy+D_SPC)
        sub d
xd_1:   ld (x_run),a
        ld c,a
        ld a,(x_left)
        cp c
        jr c,xd_lim
        jr z,xd_go
        ld d,h
        ld e,l
        inc de
        call fatnext
        jr c,xd_go
        or a
        sbc hl,de               ; the next cluster on the disk?
        jr nz,xd_go
        ex de,hl
        ld a,(x_run)
        add a,(iy+D_SPC)
        jr xd_1
xd_lim: ld (x_run),a
xd_go:  pop de
        pop hl
        push hl
        push de
        call clussec
        ld e,d
        ld d,0
        add hl,de
        ex de,hl
        call xdrive
        pop de
        pop hl
        ret c
        ld a,(x_run)
        add a,a
        ld b,a
        ld c,0
        ld l,(ix+R_POS)
        ld h,(ix+R_POS + 1)
        add hl,bc
        ld (ix+R_POS),l
        ld (ix+R_POS + 1),h
        jr nc,xd_2
        inc (ix+R_POS + 2)
        jr nz,xd_2
        inc (ix+R_POS + 3)
xd_2:   ld hl,(x_ptr)
        add hl,bc
        ld (x_ptr),hl
        call advance
        or a
        ret
xd_no:  scf
        ret

; x_run sectors from DE on between drive IY and x_ptr, in the direction x_wr. Carry: it went wrong, and x_slow is set: one sector at a
; time will find out where, and tell the program. Keeps IX, IY.
xdrive: ld (x_sec),de
        push ix                 ; what the buffers have of them
        ld ix,bufs
        ld b,NBUF
xv_1:   ld a,(ix+B_DRV)
        cp (iy+D_NUM)
        jr nz,xv_3
        ld l,(ix+B_SEC)
        ld h,(ix+B_SEC + 1)
        or a
        sbc hl,de
        ld a,h
        or a
        jr nz,xv_3
        ld a,(x_run)
        dec a
        cp l
        jr c,xv_3
        ld a,(x_wr)
        or a
        jr nz,xv_2
        push bc                 ; a read: the disk gets it first
        push de
        call flush1
        pop de
        pop bc
        jr xv_3
xv_2:   ld (ix+B_DRV),0         ; a write: it is old
        ld (ix+B_DIRTY),0
xv_3:   call bufnext
        djnz xv_1
        ld a,(x_wr)
        rrca                    ; the carry: write
        ld a,(iy+D_UNIT)
        push af
        pop hl
        ld (BOUNCE),hl          ; the driver's registers go to page 3, where dio finds them
        ld a,(x_run)
        ld b,a
        ld c,(iy+D_MEDIA)
        ld (BOUNCE + 2),bc
        ld (BOUNCE + 4),de
        ld hl,(x_ptr)
        ld (BOUNCE + 6),hl
        ld a,(iy+D_SLOT)
        ld (BOUNCE + 8),a
        call page1
        ld (BOUNCE + 9),a
        call dio
        pop ix
        ld iy,(u_ptr)
        jp nc,io_don
        ld a,1
        ld (x_slow),a
        ret
