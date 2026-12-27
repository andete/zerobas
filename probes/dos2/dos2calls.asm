; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; dos2calls -- makes the published MSX-DOS 2 function calls at $F37D from Disk BASIC 2, one per row of a table, and
; stops at `rowdone` after each, where the probe reads the registers and buffers below. All of it is in page 3: the
; published limits of $F37D are no parameters and no stack in page 1, and page 3 is the one page no call switches.
; dos2calls.py appends the rows and strings at `rows` and puts the BLOAD header in front.
; Sources: the Function Specification 2.20; System Specification 2.00, 2.3 (DISKVECT, BREAKVECT, their registers).

F37D    equ 0F37Dh - VIA        ; VIA = 3: the entry MSXDOS2.SYS uses, $F37A
DISKVE  equ 0F323h              ; holds the address of a word with the disk-error routine's address
BREAKV  equ 0F325h              ; the same for the program-end routine

        org 0C000h
start:  ld (bsp),sp
        ld sp,stack
        ld hl,(DISKVE)
        ld (odisk),hl
        ld hl,(BREAKV)
        ld (obrk),hl
        ld hl,diskw
        ld (DISKVE),hl
        ld hl,brkw
        ld (BREAKV),hl
        ld hl,rows
next:   ld (rowp),hl
        ld a,(hl)
        inc a
        jp z,finish
        ld hl,rec               ; the results and the error records start as zero
        ld de,rec+1
        ld bc,recend-rec-1
        ld (hl),0
        ldir
        ld ix,(rowp)
        bit 0,(ix+3)            ; bit 0: keep the buffer
        jr nz,nofill
        ld hl,buf
        ld de,buf+1
        ld bc,255
        ld (hl),0EEh
        ldir
nofill:
        if WAITS
        bit 1,(ix+3)            ; the keys typed just now are to be old: two timer interrupts
        jr z,nowait
        ei
        halt
        halt
nowait:
        endif
        ld l,(ix+8)
        ld h,(ix+9)
        ld (tix),hl
        ld b,(ix+2)
        ld a,(ix+10)            ; B from a saved handle?
        or a
        jr z,lit
        ld hl,slots
        ld c,a
        ld b,0
        add hl,bc
        ld b,(hl)
lit:    ld c,(ix+0)
        ld e,(ix+4)
        ld d,(ix+5)
        ld l,(ix+6)
        ld h,(ix+7)
        exx
        ld bc,0B1B1h
        ld de,0D1D1h
        ld hl,01A1Ah
        exx
        ld a,(ix+1)
        ld ix,(tix)
        ld iy,05A5Ah
        call F37D
        ld (r_hl),hl
        ld (r_de),de
        ld (r_bc),bc
        ld (r_ix),ix
        ld (r_iy),iy
        push af
        pop hl
        ld (r_af),hl
        exx
        ld (r_hl2),hl
        ld (r_de2),de
        ld (r_bc2),bc
        exx
        ld ix,(rowp)
        ld a,(ix+11)            ; keep B as a handle?
        or a
        jr z,rowdone
        ld hl,slots
        ld c,a
        ld b,0
        add hl,bc
        ld a,(r_af+1)           ; only of a call that worked: after an error B is no handle
        or a
        ld a,(r_bc+1)
        jr z,keepb
        ld a,3Eh                ; the highest handle there is, never open in the rows
keepb:  ld (hl),a
rowdone:
        nop                     ; the probe's breakpoint
        ld hl,(rowp)
        ld de,12
        add hl,de
        jp next
finish: ld hl,(odisk)
        ld (DISKVE),hl
        ld hl,(obrk)
        ld (BREAKV),hl
        ld sp,(bsp)
alldone:
        nop                     ; the probe's breakpoint
        ei
        ret

; a disk error: note what we are given, answer "abort"
diskh:  ld (d_sp),sp
        ld (d_de),de
        ld (d_bc),bc
        ld (d_a),a
        ex af,af'
        ld (d_a2),a
        ex af,af'
        ld a,(d_n)
        inc a
        ld (d_n),a
        ld c,2
        ret

; a program end: entered as if the call were about to return, so a RET ends the row
brkh:   ld (b_a),a
        push af
        ld a,b
        ld (b_b),a
        ld a,(b_n)
        inc a
        ld (b_n),a
        pop af
        ret

diskw:  dw diskh
brkw:   dw brkh
odisk:  dw 0
obrk:   dw 0
bsp:    dw 0
rowp:   dw 0
tix:    dw 0
slots:  ds 8
rec:
r_af:   dw 0
r_bc:   dw 0
r_de:   dw 0
r_hl:   dw 0
r_ix:   dw 0
r_iy:   dw 0
r_bc2:  dw 0
r_de2:  dw 0
r_hl2:  dw 0
b_n:    db 0                    ; +18: program ends
b_a:    db 0
b_b:    db 0
d_n:    db 0                    ; +21: disk errors
d_a:    db 0
d_a2:   db 0
d_bc:   dw 0
d_de:   dw 0
d_sp:   dw 0
recend:
fib1:   ds 64
fib2:   ds 64
buf:    ds 256
        ds 256
stack:
rows:
