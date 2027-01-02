; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code; it prints only bytes of its own buffers and files, through the published BDOS calls.
; WRZER from a buffer in page 1, then the search for MARKED.DAT with the DTA at seven places around page 1.
        org $100
BDOS:   equ 5
        ld hl,$5000
        ld de,$5001
        ld bc,$7F
        ld (hl),$55
        ldir
        ld de,$5000
        ld c,$1A
        call BDOS
        ld de,fcb
        ld c,$16
        call BDOS
        call hex
        ld a,4
        ld (fcb+33),a
        ld de,fcb
        ld c,$28
        call BDOS
        call hex
        ld de,fcb
        ld c,$10
        call BDOS
        call hex
        ld de,buf
        ld c,$1A
        call BDOS
        ld de,fcb2
        ld c,$0F
        call BDOS
        call hex
        ld b,5
l1:     push bc
        ld de,fcb2
        ld c,$14
        call BDOS
        call hex
        ld a,(buf)
        call hex
        ld a,(buf+127)
        call hex
        pop bc
        djnz l1
        call line
        ld hl,tab
t1:     ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,d
        or e
        ret z
        push hl
        push de
        ld h,d
        ld l,e
        inc de
        ld bc,$30
        ld (hl),$55
        ldir
        pop de
        push de
        ld c,$1A
        call BDOS
        ld de,fcb3
        ld c,$11
        call BDOS
        call hex
        pop hl
        ld b,34
l2:     push bc
        ld a,(hl)
        inc hl
        push hl
        call hex
        pop hl
        pop bc
        djnz l2
        call line
        pop hl
        jr t1
tab:    dw $2000,$3FF8,$3FF0,$3FE0,$3FDF,$5000,$7FF0,0
line:   ld e,13
        ld c,5
        call BDOS
        ld e,10
        ld c,5
        jp BDOS
hex:    push af
        rrca
        rrca
        rrca
        rrca
        call hx
        pop af
        call hx
        ld e,' '
        jr out1
hx:     and 15
        add a,'0'
        cp ':'
        jr c,hx1
        add a,7
hx1:    ld e,a
out1:   ld c,5
        jp BDOS
fcb:    db 0,"ZER     DAT"
        ds 25
fcb2:   db 0,"ZER     DAT"
        ds 25
fcb3:   db 0,"MARKED  DAT"
        ds 25
buf:    ds 128
