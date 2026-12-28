; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; dos2fns.com -- makes harmless MSX-DOS 2 calls at $0005, one per row, so that dos2entry.py@75c35e018 sees MSXDOS2.SYS pass each to the kernel.

        org 0100h
        ld hl,rows
next:   ld a,(hl)
        cp 0FFh
        jr z,done
        ld c,a
        inc hl
        ld b,(hl)
        inc hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        push hl
        ld hl,nofile
        ld ix,fib
        xor a
        call 5
        pop hl
        jr next
done:   ld bc,0062h
        call 5

rows:   db 0Bh,0,0,0, 0Ch,0,0,0, 19h,0,0,0, 18h,0,0,0, 2Ah,0,0,0, 2Ch,0,0,0
        db 1Ah,0
        dw dta
        db 02h,0,2Eh,0
        db 0Dh,0,0,0, 0Eh,0,0,0, 1Bh,0,1,0, 2Eh,0,0,0
        db 0Fh,0
        dw fcb
        db 11h,0
        dw fcb
        db 40h,0
        dw all
        db 41h,0,0,0
        db 43h,0
        dw nofile
        db 45h,63,0,0, 46h,63,0,0, 47h,63,0,0, 48h,63,0,40h, 49h,63,0,40h, 4Ah,63,0,0, 4Bh,1,0,0
        db 4Ch,1
        dw nofile
        db 4Dh,0
        dw nofile
        db 4Eh,0
        dw nofile
        db 4Fh,0
        dw nofile
        db 50h,0
        dw nofile
        db 51h,0
        dw nofile
        db 52h,63,0,0, 53h,63,0,0, 54h,63,0,0, 55h,63,0,0, 56h,63,0,0, 57h,0,0,0, 58h,0,0,0
        db 59h,0
        dw dta
        db 5Ah,0
        dw nofile
        db 5Bh,0
        dw nofile
        db 5Ch,0
        dw nofile
        db 5Dh,0,61h,0
        db 5Eh,0
        dw dta
        db 5Fh,0FFh,0,0, 60h,0,0,0, 61h,99,0,0, 63h,0,0,0, 64h,0,0,0, 65h,0,0,0
        db 66h,0D7h
        dw dta
        db 68h,0FFh,0,0, 69h,0,0,0, 6Ah,1,0,0FFh
        db 6Bh,0
        dw dta
        db 6Dh,80
        dw 1
        db 6Eh,0,0,0, 6Fh,0,0,0, 70h,0,0,0, 3Fh,0,0,0, 0FFh
nofile: db "NOFILE.XYZ",0
all:    db "*.*",0
fcb:    db 0,"NOFILE  XYZ"
        ds 25
fib:    ds 64
dta:    ds 512
