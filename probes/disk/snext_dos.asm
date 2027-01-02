; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: our own test program for MSX-DOS; it calls published BDOS functions and prints their answers.
; Two searches with SFIRST and SNEXT, each with an FCB of its own: S and N with the first (A?.*), s and n with the
; second (B?.*), j is SNEXT with a third FCB (B1). After each letter the name found, or `-`. probes/disk/bdosprot_probe.py runs it.
        org $100
        ld de,dta
        ld c,$1A
        call 5
        ld hl,steps
lp:     ld a,(hl)
        or a
        jr z,fin
        inc hl
        push hl
        ld c,$11
        ld de,f1
        cp 'S'
        jr z,go
        ld de,f2
        cp 's'
        jr z,go
        ld c,$12
        cp 'n'
        jr z,go
        ld de,f1
        cp 'N'
        jr z,go
        ld de,f3
go:     push af
        call 5
        ld b,a
        pop af
        push bc
        call putc
        pop bc
        ld a,b
        or a
        ld a,'-'
        jr nz,no
        ld a,(dta+1)
        call putc
        ld a,(dta+2)
no:     call putc
        ld a,' '
        call putc
        pop hl
        jr lp
fin:    ld hl,endtxt
fin_lp: ld a,(hl)
        or a
        jp z,0
        push hl
        call putc
        pop hl
        inc hl
        jr fin_lp
putc:   ld e,a
        ld c,5                  ; to the printer
        jp 5
endtxt: db 13,10,"END",13,10,0
steps:  db "SNsnNnSNjjNNj",0
f1:     db 0,"A?????????",'?'
        ds 25
f2:     db 0,"B?????????",'?'
        ds 25
f3:     db 0,"B1        ",' '
        ds 25
dta:    ds 128
