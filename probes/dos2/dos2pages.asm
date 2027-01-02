; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: an own MSX-DOS 2 program; BDOS calls by their published numbers. No ROM byte is read.
; Opens BIG.DAT and reads its first bytes to each row of `tab` (address, number), then writes them back from there. OUT ($2E) numbers the calls for
; probes/dos2/dos2pages_probe.py.
        org $100
        ld de,name
        xor a
        ld c,$43        ; _OPEN
        call 5
        ld a,b
        ld (h_),a
        ld hl,tab
lp:     ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld c,(hl)
        inc hl
        ld b,(hl)
        inc hl
        push hl
        ld a,b
        or c
        jr z,done
        push de
        push bc
        ld a,(h_)
        ld b,a
        xor a
        ld hl,0
        ld d,h
        ld e,l
        ld c,$4A        ; _SEEK
        call 5
        in a,($2E)
        ld a,(n_)
        inc a
        ld (n_),a
        out ($2E),a
        pop hl
        pop de
        ld a,(op)
        ld c,a          ; _READ / _WRITE
        ld a,(h_)
        ld b,a
        call 5
        pop hl
        jr lp
done:   pop hl
        ld a,(op)
        cp $49
        jr z,out_
        ld a,$49
        ld (op),a
        ld hl,tab
        jr lp
out_:   ld a,(h_)
        ld b,a
        ld c,$45
        call 5
        ld c,0
        jp 5
op:     db $48
h_:     db 0
n_:     db 0
name:   db "BIG.DAT",0
tab:    dw $0400,$6000, $3000,$5000, $4000,$4000, $4000,$8000, $7800,$1000, $7E01,$1000, $7F80,$2000, $5010,$3000, $8000,$5000, $BE00,$0400, $BF00,$0400, $3F00,$0200, $4000,$0200, 0,0
