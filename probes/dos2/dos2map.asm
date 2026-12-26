; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; dos2map -- calls EXTBIO and the 16 mapper support routines from Disk BASIC 2, one call per row of a table, and stops at `rowdone`
; after each, where the probe reads the registers below. In page 3, stack included: the routines need the mapper slot in page 2.
; dos2map.py appends the rows at `rows`. Sources: the Program Interface Specification 2.20, chapter 5.

EXTBIO  equ 0FFCAh
R_ABS   equ 0                   ; flag bit: EXTBIO, not a routine of the jump table
R_DI    equ 1                   ; flag bit: interrupts off before the call
R_ALL   equ 2                   ; flag bit: repeat until carry comes back, and count

        org 0C000h
start:  ld (bsp),sp
        ld sp,stack
        xor a                   ; the two tables' addresses, once
        ld de,0401h
        call EXTBIO
        ld (vartab),hl
        ld a,(hl)
        ld (slots),a            ; slot 0: the primary mapper's slot address
        xor a
        ld de,0402h
        call EXTBIO
        ld (jmptab),hl
        ld hl,rows
next:   ld (rowp),hl
        ld a,(hl)
        inc a
        jp z,finish
        ld hl,0
        ld (count),hl
again:  ld ix,(rowp)            ; +0 flags +1 offset +2 A +3 B +4 DE +6 HL +8 IX +10 IY +12 choice +13 saved number +14 keep A as
        ld hl,EXTBIO
        bit R_ABS,(ix+0)
        jr nz,target
        ld hl,(jmptab)
        ld e,(ix+1)
        ld d,0
        add hl,de
target: ld (thecall+1),hl
        ld l,(ix+10)
        ld h,(ix+11)
        ld (tiy),hl
        ld l,(ix+8)
        ld h,(ix+9)
        ld (tix),hl
        ld h,(ix+2)             ; A
        ld l,0
        ld (taf),hl
        ld hl,0
        ld (inl),hl
        ld (inl+1),hl
        ld b,(ix+3)
        ld a,(ix+12)            ; choice: 0 none, 1 A, 2 IYh, 3 the inline segment (and HL as its address), 4 B = slot + B
        or a
        jr z,ready
        ld c,a
        ld e,(ix+13)
        ld d,0
        ld hl,slots
        add hl,de
        ld a,(hl)
        dec c
        jr nz,not1
        ld (taf+1),a
        jr ready
not1:   dec c
        jr nz,not2
        ld (tiy+1),a
        jr ready
not2:   dec c
        jr nz,not3
        ld (inl),a
        ld l,(ix+8)
        ld h,(ix+9)
        ld (inl+1),hl
        jr ready
not3:   or b
        ld b,a
ready:  ld c,0C0h
        ld e,(ix+4)
        ld d,(ix+5)
        ld l,(ix+6)
        ld h,(ix+7)
        exx
        ld bc,0B1B1h
        ld de,0D1D1h
        ld hl,01A1Ah
        exx
        ld (i_bc),bc
        push hl
        ld hl,(taf)
        ld (i_af),hl
        ld hl,(tiy)
        ld (i_iy),hl
        pop hl
        ei
        bit R_DI,(ix+0)
        jr z,enabled
        di
enabled:
        ld iy,(tiy)
        ld ix,(taf)
        push ix
        pop af
        ld ix,(tix)
thecall:
        call 0
inl:    db 0,0,0                ; the segment and address behind CALLS; three NOPs otherwise
        ld (r_hl),hl
        ld (r_de),de
        ld (r_bc),bc
        ld (r_ix),ix
        ld (r_iy),iy
        push af
        pop hl
        ld (r_af),hl
        ld a,i                  ; P/V = the interrupt state
        push af
        pop hl
        ld (r_if),hl
        ei
        exx
        ld (r_hl2),hl
        ld (r_de2),de
        ld (r_bc2),bc
        exx
        ld ix,(rowp)
        bit R_ALL,(ix+0)
        jr z,once
        ld a,(r_af)
        rra
        jr c,once
        ld hl,(count)
        inc hl
        ld (count),hl
        jp again
once:   ld a,(ix+14)
        or a
        jr z,vars
        ld e,a
        ld d,0
        ld hl,slots
        add hl,de
        ld a,(r_af+1)
        ld (hl),a
vars:   ld hl,(vartab)
        ld de,table
        ld bc,24
        ldir
rowdone:
        nop                     ; the probe's breakpoint
        ld hl,(rowp)
        ld de,15
        add hl,de
        jp next
finish: ld sp,(bsp)
alldone:
        nop                     ; the probe's breakpoint
        ei
        ret

; the routine the inter-segment calls reach, put into a segment through WR_SEG (dos2map.py's rows)
body:   inc a
        inc b
        inc c
        inc d
        inc e
        inc h
        inc l
        ld ix,5566h
        ld iy,7788h
        ret
bodyend:

bsp:    dw 0
rowp:   dw 0
vartab: dw 0
jmptab: dw 0
taf:    dw 0
tix:    dw 0
tiy:    dw 0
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
r_if:   dw 0
i_af:   dw 0
i_bc:   dw 0
i_iy:   dw 0
count:  dw 0
table:  ds 24
recend:
        ds 256
stack:
rows:
