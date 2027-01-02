; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: an own boot sector, for probes/bios/intnest_probe.py. Published entries, hooks and slot registers only.
;
; Part 1: 64 marked bytes below the stack, twenty interrupts, and how many bytes from the stack down are no longer the mark.
; Part 2: the timer hook H.TIMI calls a routine in the RAM of page 0 (CALSLT), which lets interrupts in and waits for three of them, each
; coming through $0038 in RAM and into the hook again. Twenty rounds. Then the main program prints BC and DE, the stack pointer and DONE.
STACK           equ     $B000
MARKS           equ     STACK - 64
DEPTH           equ     $B100               ; 1 while the hook is inside
INNER           equ     $B101               ; interrupts taken inside
ROUNDS          equ     $B102
OLDHOOK         equ     $B110
WAITER          equ     $0100
                org     $C000
                db      $EB,$FE,$90
                db      "OWNTEST "
                dw      512
                db      2
                dw      1
                db      2
                dw      112,1440
                db      $F9
                dw      3,9,2,0
                ret     nc                  ; the first call: too early
                ld      sp,STACK
                ld      de,$C000            ; the originals keep only the sector's first half: read it whole
                ld      c,$1A
                call    $F37D
                ld      de,0
                ld      hl,$0100
                ld      c,$2F
                call    $F37D
                di
                ld      hl,MARKS
                ld      b,64
fill:           ld      (hl),$A5
                inc     hl
                djnz    fill
                ld      b,20
                ei
ticks:          halt
                djnz    ticks
                ld      hl,MARKS
                ld      bc,64
                ld      a,$A5
count:          cp      (hl)
                jr      nz,used
                inc     hl
                dec     c
                jr      nz,count
used:           ld      a,c
                call    hex2
                ld      hl,waitr
                ld      de,WAITER
                ld      bc,waitr_end-waitr
                ldir
                in      a,($A8)             ; page 0's slot, RAM
                and     3
                ld      c,a
                ld      hl,$FCC1
                add     hl,bc
                bit     7,(hl)
                jr      z,slot_ok
                ld      a,($FFFF)
                cpl
                add     a,a
                add     a,a
                and     $0C
                or      c
                or      $80
slot_ok:        ld      (slot),a
                xor     a
                ld      (DEPTH),a
                ld      (ROUNDS),a
                di
                ld      hl,$FD9F
                ld      de,OLDHOOK
                ld      c,5
                ldir
                ld      hl,hook
                ld      ($FDA0),hl
                ld      a,$C3
                ld      ($FD9F),a
                ld      bc,$1234
                ld      de,$5678
                ei
main:           ld      a,(ROUNDS)
                cp      20
                jr      c,main
                di
                push    bc
                push    de
                ld      hl,OLDHOOK
                ld      de,$FD9F
                ld      bc,5
                ldir
                ei
                pop     de
                pop     hl
                call    hex4
                ex      de,hl
                call    hex4
                ld      hl,0
                add     hl,sp
                call    hex4
                ld      de,done
                ld      c,9
                call    $F37D
stop:           jr      stop
hex4:           push    de
                push    hl
                ld      e," "
                call    out1
                pop     hl
                push    hl
                ld      a,h
                call    hex2
                pop     hl
                push    hl
                ld      a,l
                call    hex2
                pop     hl
                pop     de
                ret
hex2:           push    af
                rrca
                rrca
                rrca
                rrca
                call    hex1
                pop     af
hex1:           and     15
                add     a,$90
                daa
                adc     a,$40
                daa
                ld      e,a
out1:           ld      c,2
                jp      $F37D
done:           db      " DONE",13,10,"$"
iy_word:        db      0
slot:           db      0
waitr:          ei
waitr_1:        ld      a,(INNER)
                cp      3
                jr      c,waitr_1
                di
                ret
waitr_end:
hook:           push    af
                push    hl
                ld      hl,DEPTH
                ld      a,(hl)
                or      a
                jr      nz,inside
                inc     (hl)
                inc     hl
                ld      (hl),a              ; INNER
                push    bc
                push    de
                push    ix
                push    iy
                ld      ix,WAITER
                ld      iy,(iy_word)
                call    $001C
                di
                pop     iy
                pop     ix
                pop     de
                pop     bc
                ld      hl,ROUNDS
                inc     (hl)
                xor     a
                ld      (DEPTH),a
                pop     hl
                pop     af
                ret
inside:         inc     hl
                inc     (hl)
                pop     hl
                pop     af
                ret
                ds      $C200-$
