; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code; it makes and deletes empty files through the published BDOS calls and prints the codes of characters.
; For each code 0 to 255 at one place of an FCB's name: FMAKE, FCLOSE, FDEL. Prints the codes that FMAKE refuses. The argument is the place, 0 to 8.
        org $100
        ld a,($82)
        sub '0'
        ld (plc),a
        ld de,$c000
        ld c,$1a
        call 5
        xor a
        ld (c0),a
lp:     ld hl,tmpl
        ld de,fcb
        ld bc,37
        ldir
        ld a,(plc)
        cp 9
        jr nz,l0
        ld a,8
l0:     ld e,a
        ld d,0
        ld hl,fcb+1
        add hl,de
        ld a,(c0)
        ld (hl),a
        ld de,fcb
        ld c,$16
        call 5
        or a
        jr nz,bad
        ld de,fcb
        ld c,$10
        call 5
        ld hl,fcb+12
        ld b,25
cl:     ld (hl),0
        inc hl
        djnz cl
        ld de,fcb
        ld c,$13
        call 5
        or a
        jr z,nx
        ld e,'!'
        ld c,2
        call 5
bad:    ld a,(c0)
        rrca
        rrca
        rrca
        rrca
        call hx
        ld a,(c0)
        call hx
        ld e,' '
        ld c,2
        call 5
nx:     ld hl,c0
        inc (hl)
        jr nz,lp
        ld e,'z'
        ld c,2
        call 5
        rst 0
hx:     and 15
        add a,'0'
        cp ':'
        jr c,h1
        add a,7
h1:     ld e,a
        ld c,2
        jp 5
plc:      db 0
c0:     db 0
tmpl:   db 0,"AAAAAAAABBB"
        ds 30
fcb:    ds 40
