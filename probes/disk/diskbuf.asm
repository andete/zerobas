; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: our own test program for MSX-DOS. It calls DSKIO at its published address ($4010) through the published inter-slot
; call CALSLT, with our own pattern as the data, and prints the registers that come back and whether the data is the same.
; Run by probes/disk/diskphys_probe.py.
        org $100
; for each address in the table: 2 sectors written from there to sector 700, read back to $9000 and compared;
; then the pattern on the disk read to that address and compared
        ld hl,tab
next:   ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,d
        or e
        jp z,fin
        push hl
        ld (adr),de
        ld a,d
        call hex
        call pat                ; the pattern at adr
        ld hl,(adr)
        scf
        call io
        call regs
        ld hl,$9000
        call clr
        ld hl,$9000
        or a
        call io
        ld hl,$9000
        call cmp1
        ld hl,(adr)
        call clr
        ld hl,(adr)
        or a
        call io
        call regs
        ld hl,(adr)
        call cmp1
        ld a,13
        call putc
        ld a,10
        call putc
        pop hl
        jp next
fin:    ld hl,endtxt
fl:     ld a,(hl)
        or a
        jp z,0
        push hl
        call putc
        pop hl
        inc hl
        jr fl
endtxt: db "END",13,10,0
io:     push af
        ld iy,($FB22-1)
        ld ix,$4010
        ld bc,$02F9
        ld de,700
        pop af
        ld a,0
        call $001C
        ei
        ld (rhl),hl
        ld (rbc),bc
        push af
        pop hl
        ld (raf),hl
        ret
pat:    ld hl,(adr)
        ld bc,1024
        ld a,(adr+1)
        ld e,a
pl:     ld a,l
        xor c
        add a,e
        xor b
        ld (hl),a
        inc hl
        dec bc
        ld a,b
        or c
        jr nz,pl
        ret
clr:    ld bc,1023
        ld d,h
        ld e,l
        inc de
        ld (hl),$55
        ldir
        ret
; the pattern computed again and compared with HL
cmp1:   ld de,(adr)
        ld a,(adr+1)
        ld (seed),a
        ld bc,1024
cl:     ld a,(seed)
        push hl
        ld h,a
        ld a,e
        xor c
        add a,h
        xor b
        pop hl
        cp (hl)
        jr nz,cdif
        inc hl
        inc de
        dec bc
        ld a,b
        or c
        jr nz,cl
        ld a,'s'
        jr putc
cdif:   ld a,'D'
        jr putc
regs:   ld a,' '
        call putc
        ld a,(raf)
        and 1
        add a,'0'
        call putc
        ld a,(raf+1)
        call hex
        ld a,(rbc+1)
        call hex
        ld a,' '
        call putc
        ld hl,(rhl)
        ld de,(adr)
        or a
        sbc hl,de
        push hl
        ld a,h
        call hex
        pop hl
        ld a,l
        call hex
        ld a,' '
        jr putc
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
adr:    dw 0
seed:   db 0
rhl:    dw 0
rbc:    dw 0
raf:    dw 0
tab:    dw $1000,$2000,$3E00,$3F01,$4000,$5000,$5001,$7C00,$7E00,$7F01,$8000,$A001,0
