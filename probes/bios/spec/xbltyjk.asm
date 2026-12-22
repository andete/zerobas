; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XBLTYJK -- docs/msx2/concepts/block-transfer.md: the block transfers BLTVV, BLTVM and BLTMV ($0191, $0195, $0199 through
; EXTROM) in SCREEN 10 (R#25 $18, MODE bit 5) and SCREEN 12 (R#25 $08), beside SCREEN 8. On an MSX2 R#25 is left alone.
; Per case (the table `cases`, 26 bytes): the entry, the parameter block (15 bytes), the window's preset byte, the window's
; X (word) and Y, 1 = the destination is RAM, R#25, MODE's bit 5, the window's preset by hand or 4 = not preset.
; The source rectangle (8, 8) 8 x 4 := $10 + row x 16 + column; the array at $DA00 := NX 4, NY 2, $A1-$A8.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count; per case a 128-byte record from +2:
;   +0 the case, +1 A, +2 the carry, +3 IFF, +4..+18 the block after, +19 R#25's copy, +20 MODE's bit 5, +21..+31 0,
;   +32..+127 the window (6 lines x 16 bytes) or $DB00-$DB2B.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xbltyjk.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports.
;
; @cap C000
; @caplen 1600
; @vdpfull E8F0 E900
; @timeout 200

CHGMOD  equ     $005F
EXTROM  equ     $015F
BLK     equ     $F562
DONE    equ     $C000
CAP     equ     $C001
ptr     equ     $E904
tp      equ     $E906
cidx    equ     $E908
rsave   equ     $E910
SNAPFN  equ     $E8F0                   ; a `ret`: the debugger's snapshot point (@vdpfull)
SNAPP   equ     $E900                   ; @vdpfull's pointer word
SNAPB   equ     $E000                   ; 114 bytes: R#0-63, S#0-15, pointer (2), palette (32)
RG25SAV equ     $FFFA
MODE    equ     $FAFC
cur     equ     $E920                   ; entry (2), SCRMOD, block (15), preset, wx (2), wy, ram, R#25, MODE = 25

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      a, $C9
                ld      (SNAPFN), a
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $15FF
                ld      (hl), 0
                ldir
                ld      hl, CAP+2
                ld      (ptr), hl
                ld      hl, cases
                ld      (tp), hl
                xor     a
                ld      (cidx), a
c_next:
                ld      hl, (tp)
                ld      a, (hl)
                inc     hl
                or      (hl)
                dec     hl
                jp      z, finish
                ld      de, cur
                ld      bc, 25
                ldir
                ld      (tp), hl
                ld      a, (cur+2)
                call    CHGMOD
                di
                ld      a, (cur+24)
                ld      hl, MODE
                res     5, (hl)
                or      (hl)
                ld      (hl), a
                ld      a, ($002D)
                cp      2
                jr      c, c_msx2
                ld      a, (cur+23)
                ld      (RG25SAV), a
                out     ($99), a
                ld      a, $80+25
                out     ($99), a
c_msx2:
                call    src_set
                ld      a, (cur+22)
                and     4
                ld      c, $40
                call    z, win
                ld      hl, arr
                ld      de, $DA00
                ld      bc, 12
                ldir
                ld      hl, $DB00
                ld      de, $DB01
                ld      bc, 95
                ld      (hl), $EE
                ldir
                ld      hl, cur+3
                ld      de, BLK
                ld      bc, 15
                ldir
                ld      ix, (cur)
                ld      hl, BLK
                ld      a, (cur+22)
                and     2
                jr      nz, c_sub
                call    EXTROM
                jr      c_ret
c_sub:
                call    subpath
c_ret:
                push    af
                ld      a, i
                di
                push    af
                pop     hl
                ld      a, l
                rrca
                rrca
                and     1
                ld      (rsave+2), a
                pop     hl
                ld      (rsave), hl
                ld      hl, SNAPB               ; S#2 as the call left it, read by the debugger (@vdpfull):
                ld      (SNAPP), hl             ; a port read of S#2 here broke the next BLTMV on the references
                call    SNAPFN
                ld      a, (SNAPB+66)
                ld      (rsave+3), a
                call    cewait
                ld      de, (ptr)
                ld      a, (cidx)
                ld      (de), a
                inc     de
                ld      a, (rsave+1)
                ld      (de), a
                inc     de
                ld      a, (rsave)
                and     1
                ld      (de), a
                inc     de
                ld      a, (rsave+2)
                ld      (de), a
                inc     de
                ld      hl, BLK
                ld      bc, 15
                ldir
                ld      a, ($002D)
                cp      2
                ld      a, 0
                jr      c, c_no25
                ld      a, (RG25SAV)
c_no25:
                ld      (de), a                 ; +19 R#25's copy
                inc     de
                ld      a, (MODE)
                and     $20
                ld      (de), a                 ; +20 MODE's bit 5
                ld      hl, (ptr)
                ld      bc, 32
                add     hl, bc
                ld      (ptr), hl
                ld      a, (cur+22)
                and     1
                jr      z, c_vr
                ld      hl, $DB00
                ld      de, (ptr)
                ld      bc, 44
                ld      a, (cur+22)
                and     8
                jr      z, c_r44
                ld      bc, 96
c_r44:
                ldir
                jr      c_rec
c_vr:
                ld      c, $00
                call    win
c_rec:
                ld      hl, (ptr)
                ld      bc, 96
                add     hl, bc
                ld      (ptr), hl
                ld      a, (cidx)
                inc     a
                ld      (cidx), a
                ld      (CAP+1), a
                jp      c_next
finish:
                ld      a, $A5
                ld      (CAP), a
                ld      (DONE), a
                xor     a
                call    CHGMOD
                ei
fin:
                jr      fin

; SUBROM the handbook's way: PUSH IX (comes back in IX), IX = the routine, JP SUBROM; returns to our caller
subpath:
                push    ix
                jp      $015C

cewait:
                ld      a, 2
                out     ($99), a
                ld      a, $8F
                out     ($99), a
cw_lp:
                in      a, ($99)
                rrca
                jr      c, cw_lp
                xor     a
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                ret

; the line Y = A's address (HL) at pixel X = DE: SCREEN 8 Y x 256 + X; SCREEN 5 Y x 128 + X / 2
lineaddr:
                ld      b, a
                ld      a, (cur+2)
                cp      8
                jr      nz, la5
                ld      h, b
                ld      l, 0
                add     hl, de
                ret
la5:
                ld      h, 0
                ld      l, b
                add     hl, hl
                add     hl, hl
                add     hl, hl
                add     hl, hl
                add     hl, hl
                add     hl, hl
                add     hl, hl
                srl     d
                rr      e
                add     hl, de
                ret
; HL for writing (C $40) / reading (C $00), A16 = 0
vset:
                ld      a, h
                rlca
                rlca
                and     3
                out     ($99), a
                ld      a, $8E
                out     ($99), a
                ld      a, l
                out     ($99), a
                ld      a, h
                and     $3F
                or      c
                out     ($99), a
                ret

; the source rectangle (8, 8), four lines
src_set:
                ld      a, 8
ss_lp:
                push    af
                ld      de, 8
                call    lineaddr
                ld      c, $40
                call    vset
                pop     af
                push    af
                sub     8
                add     a, a
                add     a, a
                add     a, a
                add     a, a
                add     a, $10
                ld      c, a
                ld      a, (cur+2)
                cp      8
                jr      nz, ss5
                ld      b, 8
ss8:
                ld      a, c
                out     ($98), a
                inc     c
                djnz    ss8
                jr      ss_nx
ss5:
                ld      hl, s5row
                ld      b, 4
ss5b:
                ld      a, (hl)
                out     ($98), a
                inc     hl
                djnz    ss5b
ss_nx:
                pop     af
                inc     a
                cp      12
                jr      nz, ss_lp
                ret
s5row:          db      $12, $34, $56, $78

; the window: 6 lines from wy x 16 bytes from wx; write (C $40) the preset or read (C $00) into (ptr)
win:
                ld      a, (cur+22)
                and     1
                ret     nz
                ld      a, (cur+21)
                ld      b, 6
                ld      ix, (ptr)
w_line:
                push    bc
                push    af
                push    bc
                ld      de, (cur+19)
                call    lineaddr
                pop     bc
                call    vset
                ld      b, 16
w_b:
                ld      a, c
                or      a
                jr      z, w_rd
                ld      a, (cur+18)
                out     ($98), a
                jr      w_nx
w_rd:
                in      a, ($98)
                ld      (ix+0), a
                inc     ix
w_nx:
                djnz    w_b
                pop     af
                inc     a
                pop     bc
                djnz    w_line
                ret

arr:            dw      4, 2
                db      $A1, $A2, $A3, $A4, $A5, $A6, $A7, $A8

cases:
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $00, $5A
                dw      36
                db      7, 0, $00, $00   ; 0 BLTVV SCREEN 8 LOGOP 0
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $00, $5A
                dw      36
                db      19, 0, $00, $00   ; 1 BLTVM SCREEN 8 LOGOP 0
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $03, $5A
                dw      36
                db      7, 0, $00, $00   ; 2 BLTVV SCREEN 8 LOGOP 3
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $03, $5A
                dw      36
                db      19, 0, $00, $00   ; 3 BLTVM SCREEN 8 LOGOP 3
                dw      $0191
                db      8, $0F, $00, $08, $00, $13, $00, $08, $00, $08, $00, $04, $00, $00, $04, $00, $00
                dw      8
                db      7, 4, $00, $00   ; 4 BLTVV SCREEN 8, overlap, DIX
                dw      $0195
                db      8, $00, $DA, $00, $00, $FE, $00, $14, $00, $00, $00, $00, $00, $00, $00, $00, $5A
                dw      240
                db      19, 0, $00, $00   ; 5 BLTVM SCREEN 8 at the right edge
                dw      $0199
                db      8, $08, $00, $08, $00, $00, $DB, $00, $00, $08, $00, $04, $00, $00, $00, $00, $00
                dw      0
                db      0, 1, $00, $00   ; 6 BLTMV SCREEN 8
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $00, $5A
                dw      36
                db      7, 0, $18, $20   ; 7 BLTVV SCREEN 10 LOGOP 0
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $00, $5A
                dw      36
                db      19, 0, $18, $20   ; 8 BLTVM SCREEN 10 LOGOP 0
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $01, $5A
                dw      36
                db      7, 0, $18, $20   ; 9 BLTVV SCREEN 10 LOGOP 1
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $01, $5A
                dw      36
                db      19, 0, $18, $20   ; 10 BLTVM SCREEN 10 LOGOP 1
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $02, $5A
                dw      36
                db      7, 0, $18, $20   ; 11 BLTVV SCREEN 10 LOGOP 2
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $02, $5A
                dw      36
                db      19, 0, $18, $20   ; 12 BLTVM SCREEN 10 LOGOP 2
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $03, $5A
                dw      36
                db      7, 0, $18, $20   ; 13 BLTVV SCREEN 10 LOGOP 3
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $03, $5A
                dw      36
                db      19, 0, $18, $20   ; 14 BLTVM SCREEN 10 LOGOP 3
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $04, $5A
                dw      36
                db      7, 0, $18, $20   ; 15 BLTVV SCREEN 10 LOGOP 4
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $04, $5A
                dw      36
                db      19, 0, $18, $20   ; 16 BLTVM SCREEN 10 LOGOP 4
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $08, $5A
                dw      36
                db      7, 0, $18, $20   ; 17 BLTVV SCREEN 10 LOGOP 8
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $08, $5A
                dw      36
                db      19, 0, $18, $20   ; 18 BLTVM SCREEN 10 LOGOP 8
                dw      $0191
                db      8, $0F, $00, $08, $00, $13, $00, $08, $00, $08, $00, $04, $00, $00, $04, $00, $00
                dw      8
                db      7, 4, $18, $20   ; 19 BLTVV SCREEN 10, overlap, DIX
                dw      $0195
                db      8, $00, $DA, $00, $00, $FE, $00, $14, $00, $00, $00, $00, $00, $00, $00, $00, $5A
                dw      240
                db      19, 0, $18, $20   ; 20 BLTVM SCREEN 10 at the right edge
                dw      $0199
                db      8, $08, $00, $08, $00, $00, $DB, $00, $00, $08, $00, $04, $00, $00, $00, $00, $00
                dw      0
                db      0, 1, $18, $20   ; 21 BLTMV SCREEN 10
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $00, $5A
                dw      36
                db      7, 0, $08, $00   ; 22 BLTVV SCREEN 12 LOGOP 0
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $00, $5A
                dw      36
                db      19, 0, $08, $00   ; 23 BLTVM SCREEN 12 LOGOP 0
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $01, $5A
                dw      36
                db      7, 0, $08, $00   ; 24 BLTVV SCREEN 12 LOGOP 1
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $01, $5A
                dw      36
                db      19, 0, $08, $00   ; 25 BLTVM SCREEN 12 LOGOP 1
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $02, $5A
                dw      36
                db      7, 0, $08, $00   ; 26 BLTVV SCREEN 12 LOGOP 2
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $02, $5A
                dw      36
                db      19, 0, $08, $00   ; 27 BLTVM SCREEN 12 LOGOP 2
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $03, $5A
                dw      36
                db      7, 0, $08, $00   ; 28 BLTVV SCREEN 12 LOGOP 3
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $03, $5A
                dw      36
                db      19, 0, $08, $00   ; 29 BLTVM SCREEN 12 LOGOP 3
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $04, $5A
                dw      36
                db      7, 0, $08, $00   ; 30 BLTVV SCREEN 12 LOGOP 4
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $04, $5A
                dw      36
                db      19, 0, $08, $00   ; 31 BLTVM SCREEN 12 LOGOP 4
                dw      $0191
                db      8, $08, $00, $08, $00, $28, $00, $08, $00, $08, $00, $04, $00, $00, $00, $08, $5A
                dw      36
                db      7, 0, $08, $00   ; 32 BLTVV SCREEN 12 LOGOP 8
                dw      $0195
                db      8, $00, $DA, $00, $00, $28, $00, $14, $00, $00, $00, $00, $00, $00, $00, $08, $5A
                dw      36
                db      19, 0, $08, $00   ; 33 BLTVM SCREEN 12 LOGOP 8
                dw      $0191
                db      8, $0F, $00, $08, $00, $13, $00, $08, $00, $08, $00, $04, $00, $00, $04, $00, $00
                dw      8
                db      7, 4, $08, $00   ; 34 BLTVV SCREEN 12, overlap, DIX
                dw      $0195
                db      8, $00, $DA, $00, $00, $FE, $00, $14, $00, $00, $00, $00, $00, $00, $00, $00, $5A
                dw      240
                db      19, 0, $08, $00   ; 35 BLTVM SCREEN 12 at the right edge
                dw      $0199
                db      8, $08, $00, $08, $00, $00, $DB, $00, $00, $08, $00, $04, $00, $00, $00, $00, $00
                dw      0
                db      0, 1, $08, $00   ; 36 BLTMV SCREEN 12
                dw      0

                ds      $8000 - $, $FF
