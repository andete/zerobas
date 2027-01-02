; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; For probes/disk/dosmem_probe.py, under MSX-DOS: the file W.TXT with the word at $0006, HIMEM ($FC4A), and how many bytes from FROM to
; $DE66 are no longer the probe's own pattern (low byte XOR high byte of the address).
; CLEAN-ROOM: published BDOS calls and work-area cells, our own RAM contents.
                org $100
                jp go
from:           dw $FFFF        ; the probe puts the address here
go:             ld hl,(from)
                ld bc,0
next:           ld de,$DE67
                push hl
                or a
                sbc hl,de
                pop hl
                jr nc,show
                ld a,l
                xor h
                cp (hl)
                jr z,same
                inc bc
same:           inc hl
                jr next
show:           push bc
                ld de,text
                ld hl,($0006)
                call hex4
                inc de
                ld hl,($FC4A)
                call hex4
                inc de
                pop hl
                call hex4
                ld de,fcb
                ld c,$16
                call 5
                ld de,text
                ld c,$1A
                call 5
                ld de,fcb
                ld c,$15
                call 5
                ld de,fcb
                ld c,$10
                call 5
                rst 0
hex4:           ld a,h
                call hex2
                ld a,l
hex2:           push af
                rrca
                rrca
                rrca
                rrca
                call hex1
                pop af
hex1:           and 15
                add a,$90
                daa
                adc a,$40
                daa
                ld (de),a
                inc de
                ret
fcb:            db 0,"W       TXT"
                ds 25
text:           db "0000 0000 0000",13,10
                ds 112,$1A
