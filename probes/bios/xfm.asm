; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XFM -- plays music data through MSX-MUSIC's FM BIOS and logs what it writes to the FM chip, call by call.
; probes/bios/xfm.py appends the cases: `cases` (dw data, db times, db frames, db flags; a word of 0 ends) and the data itself.
; The FM BIOS is found as the book says: "OPLL" at $401C of a slot. Per case: INIOPL, MSTART, OPLDRV as often as asked (called
; straight, no interrupt), each followed by TSTBGM, then MSTOP. Flag 1: no
; INIOPL first. Flag 2: ten more OPLDRV after MSTOP, numbered 201 on. The log is of 3-byte entries: register, byte, and when: 1..200 the
; OPLDRV call, $F0 INIOPL, $F1 MSTART, $F2 MSTOP. Entries of our own have a register over $40: $FE a new case, $FD TSTBGM's
; answer when it changes, $FC the FM BIOS's slot, $FB / $FA a
; SLTWRK byte's place and value, $F9 F A C B E D L H after a call (in: A as listed, CF, BC $1122, DE $33C5, HL a buffer),
; $F8 how many bytes of that buffer it wrote.
;
; CLEAN-ROOM: 100% own code and data; the calls and the data format are the MSX Datapack's, vol. 2, 3.3.
;
; @cap D000
; @caplen 1D00
; @timeout 60
; @opllog C000 C010 C002

DONE    equ     $D000
CAP     equ     $D001
lp      equ     $C000
tag     equ     $C002
fm      equ     $C003
cas     equ     $C004
cnt     equ     $C006
bgm     equ     $C007
tune    equ     $C008
flags   equ     $C00A
CODE    equ     $C010
WORK    equ     $EE00

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0
init:
                di
                ld      hl, DONE
                ld      de, DONE+1
                ld      bc, $1D00
                ld      (hl), 0
                ldir
                ld      hl, blk
                ld      de, CODE
                ld      bc, blk_end - blk
                ldir
                ld      hl, 0
                ld      (lp), hl
                jp      CODE
blk:
                ld      hl, CAP
                ld      (lp), hl
                xor     a
                ld      (tag), a
                call    CODE + find - blk
                ld      (fm), a
                ld      b, $FC
                ld      c, a
                call    CODE + put - blk
                ld      hl, CODE + cases - blk
                ld      (cas), hl
next:
                ld      hl, (cas)
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl
                ld      a, d
                or      e
                jp      z, CODE + finish - blk
                ld      (tune), de
                ld      a, (hl)
                ld      (bgm), a
                inc     hl
                ld      a, (hl)
                ld      (cnt), a
                inc     hl
                ld      a, (hl)
                ld      (flags), a
                inc     hl
                ld      (cas), hl
                ld      bc, $FE00
                call    CODE + put - blk
                ld      a, (flags)
                rra
                jr      c, noini
                ld      a, $F0
                ld      (tag), a
                ld      hl, WORK
                ld      ix, $4113
                call    CODE + go - blk
noini:
                ld      a, $F1
                ld      (tag), a
                ld      hl, (tune)
                ld      a, (bgm)
                ld      ix, $4116
                call    CODE + go - blk
                ld      a, $55
                ld      (bgm), a
                xor     a
                ld      (tag), a
frame:
                ld      hl, tag
                inc     (hl)
                ld      ix, $411F
                call    CODE + go - blk
                ld      ix, $4122
                call    CODE + go - blk
                or      a
                jr      z, f_z
                ld      a, 1
f_z:
                ld      hl, bgm
                cp      (hl)
                jr      z, f_same
                ld      (hl), a
                ld      b, $FD
                ld      c, a
                call    CODE + put - blk
f_same:
                ld      hl, cnt
                dec     (hl)
                jr      nz, frame
                ld      a, $F2
                ld      (tag), a
                ld      ix, $4119
                call    CODE + go - blk
                ld      a, (flags)
                and     2
                jp      z, CODE + next - blk
                xor     a                       ; ten calls more, then MSTOP once more
                ld      (flags), a
                ld      a, 200
                ld      (tag), a
                ld      a, $55
                ld      (bgm), a
                ld      a, 10
                ld      (cnt), a
                jp      CODE + frame - blk
go:                                             ; IX = the call; the other registers go through
                ld      iy, (fm - 1)
                call    $001C
                di
                ret
put:                                            ; an entry of our own: B, C, the tag
                ld      hl, (lp)
                ld      (hl), b
                inc     hl
                ld      (hl), c
                inc     hl
                ld      a, (tag)
                ld      (hl), a
                inc     hl
                ld      (lp), hl
                ret
find:                                           ; A = the slot with "OPLL" at $401C, $FF none
                ld      b, 0
fi_p:
                ld      hl, $FCC1
                ld      a, b
                add     a, l
                ld      l, a
                ld      a, (hl)
                and     $80
                or      b
                ld      c, a
fi_s:
                push    bc
                ld      de, CODE + opll - blk
                ld      hl, $401C
fi_c:
                push    bc
                push    de
                push    hl
                ld      a, c
                call    $000C
                pop     hl
                pop     de
                pop     bc
                ex      de, hl
                cp      (hl)
                ex      de, hl
                jr      nz, fi_no
                inc     de
                inc     hl
                ld      a, l
                cp      $20
                jr      nz, fi_c
                pop     bc
                ld      a, c
                ret
fi_no:
                pop     bc
                bit     7, c
                jr      z, fi_np
                ld      a, c
                add     a, 4
                ld      c, a
                bit     4, a
                jr      z, fi_s
fi_np:
                inc     b
                ld      a, b
                cp      4
                jr      nz, fi_p
                ld      a, $FF
                ret
opll:           db      "OPLL"
finish:                                         ; the rest: SLTWRK, then the registers each call leaves
                ld      a, $E0
                ld      (tag), a
                ld      hl, $FD09
fn_s:
                ld      a, (hl)
                or      a
                jr      z, fn_z
                ld      b, $FB                  ; a SLTWRK byte that is not 0: its place, then its value
                ld      a, l
                sub     9
                ld      c, a
                push    hl
                call    CODE + put - blk
                pop     hl
                push    hl
                ld      b, $FA
                ld      c, (hl)
                call    CODE + put - blk
                pop     hl
fn_z:
                inc     hl
                ld      a, l
                cp      $89
                jr      nz, fn_s
                ld      hl, CODE + calls - blk
fn_r:
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl
                ld      a, d
                or      e
                jr      z, fn_end
                ld      a, (hl)
                inc     hl
                push    hl
                push    de
                pop     ix
                ld      hl, tag
                inc     (hl)
                push    af
                ld      hl, $EF00               ; 16 bytes to see how much RDDATA writes
                ld      b, 16
fn_f:
                ld      (hl), $A7
                inc     hl
                djnz    fn_f
                pop     af
                ld      hl, $EF04
                ld      bc, $1122
                ld      de, $33C5
                scf
                call    CODE + go - blk
                push    hl
                push    de
                push    bc
                push    af
                ld      e, 8
fn_o:
                pop     bc
                push    de
                push    bc
                ld      b, $F9
                call    CODE + put - blk
                pop     bc
                ld      c, b
                ld      b, $F9
                call    CODE + put - blk
                pop     de
                dec     e
                dec     e
                jr      nz, fn_o
                ld      hl, $EF00
                ld      bc, $1000
fn_c:
                ld      a, (hl)
                cp      $A7
                jr      z, fn_k
                inc     c
fn_k:
                inc     hl
                djnz    fn_c
                ld      b, $F8                  ; bytes written there
                call    CODE + put - blk
                pop     hl
                jr      fn_r
calls:
                dw      $4110
                db      $0E
                dw      $4110
                db      $30
                dw      $411C
                db      5
                dw      $411C
                db      $45
                dw      $4119
                db      0
                dw      $4122
                db      0
                dw      $411F
                db      0
                dw      0
fn_end:
                ld      hl, 0
                ld      (lp), hl
                ld      a, $A5
                ld      (DONE), a
                jr      $
