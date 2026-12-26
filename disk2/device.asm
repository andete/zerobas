; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; device.asm -- reading, writing and IOCTL on the devices CON, NUL, AUX and PRN. AUX has no driver: it is as NUL.

; BC = the smaller of BNCLEN and the count left (x_count). Z: nothing is left.
chunk:  ld hl,(x_count)
        ld a,h
        or l
        ret z
        ld bc,BNCLEN
        ld a,h
        or a
        jr nz,ck_1
        ld a,l
        cp BNCLEN
        jr nc,ck_1
        ld c,a
ck_1:   or 1                    ; not Z
        ret

; BC bytes are done: the counts move on.
advance:
        ld hl,(x_done)
        add hl,bc
        ld (x_done),hl
        ld hl,(x_count)
        or a
        sbc hl,bc
        ld (x_count),hl
        ret

; BC bytes, at most BNCLEN, from BOUNCE to the caller.
give:   push bc
        ld hl,BOUNCE
        ld de,(x_ptr)
        call umove
        ld (x_ptr),de
        pop bc
        jr advance

xstart: ld (x_ptr),de
        ld (x_count),hl
        ld hl,0
        ld (x_done),hl
        ret

f_write:                        ; 49h: B = the handle, DE = the data, HL = the count. Out: HL = bytes written
        call xstart
        call livehnd
        jp c,fr_err
        jp nz,filewrite
wr_lp:  call chunk
        jr z,x_ret
        push bc
        ld hl,(x_ptr)
        ld de,BOUNCE
        call umove
        ld (x_ptr),hl
        pop bc
        bit S_ASCII,(ix+R_STAT)
        jr z,wr_all
        push bc                 ; in ASCII mode a Ctrl-Z ends it: counted, not written
        ld hl,BOUNCE
        ld a,1Ah
        cpir
        jr nz,wr_noz
        pop hl
        or a
        sbc hl,bc               ; as many as were looked at
        ld b,h
        ld c,l
        push bc
        call advance
        pop bc
        dec c
        call nz,wr_dev
        jr x_ret
wr_noz: pop bc
wr_all: push bc
        call wr_dev
        pop bc
        call advance
        jr wr_lp
x_ret:  ld hl,(x_done)
        xor a
        ret

; C characters from BOUNCE to the device.
wr_dev: ld a,(ix+R_DEV)
        ld de,CHPUT
        or a
        jr z,wd_1
        cp DEV_PRN
        ret nz
        ld de,LPTOUT
wd_1:   push ix
        push de
        pop ix
        ld b,c
        ld hl,BOUNCE
        call charout
        pop ix
        ret

f_read:                         ; 48h: B = the handle, DE = the buffer, HL = the count. Out: HL = bytes read
        call xstart
        call livehnd
        jp c,fr_err
        jp nz,fileread
        res S_EOF,(ix+R_STAT)
        call chunk
        jr z,x_ret
        ld a,(ix+R_DEV)
        cp DEV_CON
        jr z,rd_con
        bit S_ASCII,(ix+R_STAT)
        jr nz,rd_eof
        ld hl,BOUNCE            ; binary: Ctrl-Zs without end
        ld b,BNCLEN
rd_f:   ld (hl),1Ah
        inc hl
        djnz rd_f
rd_lp:  call chunk
        jr z,x_ret
        call give
        jr rd_lp
rd_eof: ld a,1Ah                ; the buffer gets it, the count does not
        ld (BOUNCE),a
        ld bc,1
        call give
        set S_EOF,(ix+R_STAT)
        ld hl,0
        ld a,E_EOF
        ret

rd_con: bit S_ASCII,(ix+R_STAT)
        jr nz,rd_line
rc_lp:  push ix                 ; binary: keys, without echo
        ld ix,CHGET
        call bios
        pop ix
        ld (BOUNCE),a
        ld bc,1
        call give
        call chunk
        jr nz,rc_lp
        jp x_ret

rd_line:                        ; ASCII: what is left of the last line, or a new one
        ld hl,(lineleft)
        ld a,h
        or l
        jr nz,rl_1
        call getline
        ld a,(linebuf)
        cp 1Ah
        jr nz,rl_1
        ld hl,0
        ld (lineleft),hl
        jr rd_eof
rl_1:   call chunk              ; BC = what the caller still wants, at most BNCLEN
        jp z,x_ret
        ld hl,(lineleft)
        ld a,h
        or l
        jp z,x_ret
        sbc hl,bc
        jr nc,rl_2
        add hl,bc
        ld b,h
        ld c,l
        ld hl,0
rl_2:   ld (lineleft),hl
        push bc
        ld hl,(linepos)
        ld de,BOUNCE
        ldir
        ld (linepos),hl
        pop bc
        call give
        jr rl_1

; A line from the keyboard to linebuf, with CR and LF; linepos and lineleft are set. Backspace takes a character back.
getline:
        push ix
        ld hl,linebuf
        ld (linepos),hl
gl_lp:  push hl
        ld ix,CHGET
        call bios
        pop hl
        cp 13
        jr z,gl_end
        cp 8
        jr z,gl_bs
        ld b,a
        ld a,l                  ; linebuf is on a page boundary: L = the length so far
        cp LINEMAX
        jr z,gl_lp
        ld (hl),b
        inc hl
        ld a,b
        cp 20h
        jr nc,gl_echo
        cp 9
        jr z,gl_echo
        ld a,'^'
        call putc
        ld a,b
        add a,40h
gl_echo:
        call putc
        jr gl_lp
gl_bs:  ld a,l
        or a
        jr z,gl_lp
        dec hl
        ld a,(hl)
        cp 20h
        call c,rubout           ; a control character took two places
        call rubout
        jr gl_lp
gl_end: ld (hl),13
        inc hl
        ld (hl),10
        inc hl
        ld de,linebuf
        or a
        sbc hl,de
        ld (lineleft),hl
        ld a,13
        call putc
        ld a,10
        call putc
        pop ix
        ret
rubout: ld a,8
        call putc
        ld a,' '
        call putc
        ld a,8
putc:   push ix                 ; A = a character for the screen. Keeps BC, DE and HL.
        ld ix,CHPUT
        call bios
        pop ix
        ret

f_ioctl:                        ; 4Bh: A = what, B = the handle, DE = its parameter and result
        ld c,a
        call livehnd
        ret c
        ld a,c
        jr nz,io_file
        or a
        jr z,io_stat
        dec a
        jr z,io_mode
        dec a
        jr z,io_in
        dec a
        jr z,io_out
        dec a
        ld a,E_ISBFN
        ret nz
        ld de,0                 ; 4: the screen's size; the function keys take a line of it
        ld a,(ix+R_DEV)
        cp DEV_CON
        jr nz,io_ok
        ld a,(CNSDFG)
        ld hl,CRTCNT
        add a,(hl)
        ld d,a
        ld a,(LINLEN)
        ld e,a
        jr io_ok
io_mode:                        ; 1: ASCII mode when bit 5 of E is set
        ld a,e
        and 20h
        ld e,a
        ld a,(ix+R_STAT)
        and 0DFh
        or e
        ld (ix+R_STAT),a
io_stat:
        ld e,(ix+R_STAT)
        ld d,0
io_ok:  xor a
        ret
io_in:  ld a,(ix+R_DEV)         ; 2: a character is waiting
        cp DEV_CON
        jr nz,io_yes
        ld hl,(JIFFY)           ; keys come with the timer interrupt: after a "no" it stays "no" until the next one, as on 2.20
        ld de,(nokeyat)
        or a
        sbc hl,de
        jr z,io_no
        ld ix,CHSNS
        call bios
        jr nz,io_yes
        ld hl,(JIFFY)
        ld (nokeyat),hl
io_no:  ld de,0
        jr io_ok
io_out: ld a,(ix+R_DEV)         ; 3: it can take one
        cp DEV_PRN
        jr nz,io_yes
        ld ix,LPTSTT
        call bios
        or a
        jr z,io_no
io_yes: ld de,00FFh
        jr io_ok

io_file:                        ; of a disk file
        or a
        jr z,if_stat
        cp 2
        jr c,if_no              ; it has no ASCII mode
        jr z,if_in
        cp 4
        jp c,io_yes
        jp z,io_no              ; no screen
if_no:  ld a,E_ISBFN
        ret
if_in:  call ateof              ; 2.20 says "ready" at the end, and only there
        jp c,io_yes
        jp io_no
if_stat:
        call ateof
        ld e,(ix+R_STAT)
        ld d,0
        jr nc,if_1
        set S_EOF,e
if_1:   xor a
        ret
; Carry: the pointer of record IX is at the end of the file, or beyond it.
ateof:  call getsize
        ld hl,(x_size)
        ld e,(ix+R_POS)
        ld d,(ix+R_POS + 1)
        scf
        sbc hl,de
        ld hl,(x_size + 2)
        ld e,(ix+R_POS + 2)
        ld d,(ix+R_POS + 3)
        sbc hl,de
        ret
