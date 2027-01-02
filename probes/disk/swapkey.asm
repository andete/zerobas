; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: our own MSX-DOS program for probes/disk/swapkey_probe.py; BDOS calls and the published JIFFY ($FC9E) only.
;
; SK x: waits while `pq` is typed; the calls of row x; then a file on B: is opened, and the keys that are still to be had are printed.
; The stack is in page 2: the disk ROM comes in page 1 during a call.

        org 100h
        ld sp,0C000h
        ld de,t_wait
        ld c,9
        call 5
        ld hl,(0FC9Eh)
        ld de,150
        add hl,de
wait:   push hl
        ld de,(0FC9Eh)
        or a
        sbc hl,de
        pop hl
        jp p,wait
        ld hl,rows              ; a row: its letter, function and E in pairs, 0
find:   ld a,(82h)
        cp (hl)
        inc hl
        jr z,calls
skip:   ld a,(hl)
        inc hl
        or a
        jr z,find
        inc hl
        jr skip
calls:  ld c,(hl)
        inc hl
        inc c
        dec c
        jr z,open
        ld e,(hl)
        inc hl
        push hl
        call 5
        pop hl
        jr calls
open:   ld de,fcb
        ld c,0Fh
        call 5
        ld hl,keys
        ld b,3
left:   push hl
        push bc
        ld e,0FFh
        ld c,6
        call 5
        pop bc
        pop hl
        or a
        jr z,none
        ld (hl),a
        inc hl
none:   djnz left
        ld de,t_left
        ld c,9
        call 5
        rst 0

rows:   db "A",0
        db "B",2,".",0
        db "C",0Bh,0,0
        db "D",1,0,0
        db "E",1,0,2,".",0
        db "F",6,0FFh,0
        db "G",8,0,2,13,2,10,0
t_wait: db "WAITING",13,10,"$"
t_left: db "KEYS "
keys:   db "---",13,10,"$"
fcb:    db 2,"ONE     TXT"
        ds 25
