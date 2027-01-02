; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: our own test program for MSX-DOS. It calls the disk interface's published entries through the published inter-slot
; call CALSLT and prints the registers that come back. Its list of calls is put behind it by probes/disk/diskentry_probe.py.
        org $100
; list: entry word ($4013 ..), A, F-carry, B, C, D, E -> the registers after it and the 19 bytes at $C000;
; entry 1 = wait for a key; 2, n = wait n interrupts; 3 = read sector 700 by the BDOS; 0 ends
        ld hl,tab
        ld (ptr),hl
next:   ld hl,(ptr)
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,d
        or e
        jp z,fin
        dec de
        ld a,d
        or e
        jr nz,call1
        ld (ptr),hl
        ld c,8
        call 5
        jp next
call1:  inc de
        ld a,d
        or a
        jr nz,call2
        dec e
        dec e
        jr nz,rd700
        ld b,(hl)
        inc hl
        ld (ptr),hl
w1:     ld a,($FC9E)
        ld c,a
w2:     ld a,($FC9E)
        cp c
        jr z,w2
        djnz w1
        jp next
rd700:  ld (ptr),hl
        ld de,$9000
        ld c,$1A
        call 5
        ld de,700
        ld hl,$0100
        ld c,$2F
        call 5
        jp next
call2:
        push de
        pop ix
        ld a,(hl)
        ld (ina),a
        inc hl
        ld b,(hl)
        inc hl
        ld c,(hl)
        inc hl
        ld (ptr),hl
        push bc
        ld hl,$C000
        ld de,$C001
        ld bc,18
        ld (hl),$EE
        ldir
        pop bc
        push bc
        ld a,b
        call hex
        pop bc
        push bc
        ld a,c
        call hex
        pop bc
        ld iy,($FB22-1)
        ld hl,$C000
        ld de,0
        ld a,(ina)
        or a
        call $001C
        ei
        push hl
        push de
        push bc
        push af
        ld a,':'
        call putc
        pop hl
        push hl
        ld a,l
        and 1
        call hex
        pop hl
        ld a,h
        call hex
        ld a,' '
        call putc
        pop hl
        push hl
        ld a,h
        call hex
        pop hl
        ld a,l
        call hex
        pop hl
        pop hl
        push hl
        ld a,' '
        call putc
        pop hl
        push hl
        ld a,h
        call hex
        pop hl
        ld a,l
        call hex
        ld a,' '
        call putc
        ld hl,$C000
        ld b,19
dl:     push bc
        push hl
        ld a,(hl)
        call hex
        pop hl
        inc hl
        pop bc
        djnz dl
        ld a,13
        call putc
        ld a,10
        call putc
        jp next
fin:    ld a,'E'
        call putc
        ld a,13
        call putc
        ld a,10
        call putc
        jp 0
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
putc:   ld e,a
        ld c,5
        jp 5
ptr:    dw 0
ina:    db 0
tab:
