; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: our own test program for MSX-DOS; it calls published BDOS functions and BIOS entries and prints their answers.
; It carries out a list of steps that probes/disk/conkeys_probe.py puts behind it: K n keys (into the BIOS key buffer), C function E
; (a BDOS call, A kept), Z (KILBUF), G (CHGET, A kept), B max count 8 bytes (BUFIN with that buffer, its first 12 bytes kept),
; T text 0. What is kept goes to the printer when the list has ended (0).
        org $100
        ld hl,script
step:   ld a,(hl)
        inc hl
        or a
        jp z,fin
        cp 'K'
        jr z,keys
        cp 'C'
        jr z,callf
        cp 'Z'
        jr z,kill
        cp 'G'
        jr z,chget
        cp 'B'
        jr z,bufin
; T: the text up to 0 to the printer
txt:    ld a,(hl)
        inc hl
        or a
        jr z,step
        push hl
        call putc
        pop hl
        jr txt
keys:   ld b,(hl)               ; count, keys -> the BIOS key buffer
        inc hl
        ld de,$FBF0
        di
        ld ($F3FA),de
kl:     ld a,(hl)
        ld (de),a
        inc hl
        inc de
        djnz kl
        ld ($F3F8),de
        ei
        jr step
callf:  ld c,(hl)
        inc hl
        ld e,(hl)
        inc hl
        push hl
        call 5
        jr show
kill:   push hl
        ld ix,$0156
        call bios
        pop hl
        jr step
chget:  push hl
        ld ix,$009F
        call bios
show:   call hex
        ld a,' '
        call putc
        pop hl
        jr step
bufin:  ld de,buf               ; max, count, 8 bytes of template
        ld bc,10
        ldir
        push hl
        ld de,buf
        ld c,10
        call 5
        ld hl,buf
        ld b,12
bl:     push bc
        push hl
        ld a,(hl)
        call hex
        pop hl
        inc hl
        pop bc
        djnz bl
        ld a,' '
        call putc
        pop hl
        jp step
bios:   ld iy,($FCC1-1)
        jp $001C
hex:    push af
        rrca
        rrca
        rrca
        rrca
        call nib
        pop af
nib:    and 15
        cp 10
        jr c,n1
        add a,7
n1:     add a,'0'
putc:                           ; collected first
        push hl
        ld hl,(outp)
        ld (hl),a
        inc hl
        ld (outp),hl
        pop hl
        ret
fin:    ld hl,($F3F8)           ; no key left waiting
        ld ($F3FA),hl
        ld hl,(outp)
        ld (hl),0
        ld hl,$4000
fl:     ld a,(hl)
        or a
        jp z,0
        inc hl
        push hl
        ld e,a
        ld c,5
        call 5
        pop hl
        jr fl
outp:   dw $4000
buf:    ds 260,$2E
script:
