; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSUBGC3 -- docs/msx2/sub/SETC.md, READC.md, RIGHTC.md, LEFTC.md, TRIGHT.md, TLEFTC.md, DOWNC.md, UPC.md, TDOWNC.md,
; TUPC.md: the graphics cursor calls with CLOC and CMASK set by hand, through EXTROM, and the main ROM's entries.
; Each case (the table `cases`, 15 bytes): the entry, 1 for the main ROM's, the mode, CLOC, CMASK, ATRBYT, LOGOPR,
; ACPAGE, GRPCGP and MLTCGP (high byte; 0: as CHGMOD left them), the VRAM address to plant $A5 at (word; then bit 0: A16,
; bit 1: GRPCGP only, bit 2: MLTCGP only) with $3C before and $C3 behind it, a mask for F (what is chance is left out).
; The call has A $B7, F $D7, interrupts off. The VDP's command registers are 0 before it.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case a 21-byte record from +3:
;   +0 A, +1 F AND the case's mask, +2 changed: bit 0 BC, 1 DE, 2 HL, bit 7 IFF2 (read twice), +3 CLOC, +5 CMASK, +6 LOGOPR,
;   +7 the three VRAM bytes, +10 R#32-R#39 and R#44-R#46 (the debugger, once the command has ended).
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsubgc3.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the VDP's registers
; read by the debugger.
;
; @cap C000
; @caplen 24A0
; @vdpfull E8F0 E900
; @timeout 180

CHGMOD  equ     $005F
EXTROM  equ     $015F
GRPCGP  equ     $F3CB
MLTCGP  equ     $F3D5
ATRBYT  equ     $F3F2
CLOC    equ     $F92A
CMASK   equ     $F92C
ACPAGE  equ     $FAF6
LOGOPR  equ     $FB02
RG14SAV equ     $FFED
DONE    equ     $C000
CAP     equ     $C001
SNAPB   equ     $E940
SNAPFN  equ     $E8F0
SNAPP   equ     $E900
ptr     equ     $E904
tp      equ     $E906
mode    equ     $E908
rAF     equ     $E90A
rKEEP   equ     $E90C
gsave   equ     $E90E                   ; GRPCGP, MLTCGP as CHGMOD wants them
cur     equ     $E920

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $28E0
                ld      (hl), 0
                ldir
                ld      a, $C9
                ld      (SNAPFN), a
                ld      a, $FF
                ld      (mode), a
                ld      hl, (GRPCGP)
                ld      (gsave), hl
                ld      hl, (MLTCGP)
                ld      (gsave+2), hl
                ld      hl, CAP+3
                ld      (ptr), hl
                ld      hl, cases
                ld      (tp), hl
c_next:
                ld      hl, (tp)
                ld      a, (hl)
                or      a
                jp      z, finish
                ld      de, cur
                ld      bc, 15
                ldir
                ld      (tp), hl
                ld      a, (cur+3)
                ld      hl, mode
                cp      (hl)
                jr      z, c_same
                ld      (hl), a
                call    CHGMOD
c_same:
                di
                ld      a, 32                   ; the command registers := 0
                ld      c, $91
                call    vreg
                xor     a
                ld      b, 14
c_zero:
                out     ($9B), a
                djnz    c_zero
                call    vaddrw
                ld      a, $3C
                out     ($98), a
                nop
                nop
                nop
                nop
                nop
                nop
                nop
                ld      a, $A5
                out     ($98), a
                nop
                nop
                nop
                nop
                nop
                nop
                nop
                ld      a, $C3
                out     ($98), a
                ld      hl, (cur+4)
                ld      (CLOC), hl
                ld      a, (cur+6)
                ld      (CMASK), a
                ld      a, (cur+7)
                ld      (ATRBYT), a
                ld      a, (cur+8)
                ld      (LOGOPR), a
                ld      a, (cur+9)
                ld      (ACPAGE), a
                ld      a, (cur+10)
                or      a
                jr      z, c_nobase
                ld      h, a
                ld      l, 0
                ld      a, (cur+13)
                bit     2, a
                jr      nz, c_nogrp
                ld      (GRPCGP), hl
c_nogrp:
                bit     1, a
                jr      nz, c_nobase
                ld      (MLTCGP), hl
c_nobase:
                xor     a                       ; R#14 as its copy says
                ld      (RG14SAV), a
                ld      c, $8E
                call    vreg
                ld      hl, $B7D7
                push    hl
                pop     af
                ex      af, af'
                ld      ix, (cur)
                ld      a, (cur+2)
                or      a
                ld      hl, c_back
                push    hl
                jr      z, c_sub
                push    ix
                jr      c_go
c_sub:
                ld      hl, EXTROM
                push    hl
c_go:
                ld      bc, $B1C2
                ld      de, $D1E2
                ld      hl, $4A5B
                ex      af, af'
                ret                             ; the call; it returns to c_back
c_back:
                push    af
                ld      a, i
                jp      pe, c_on                ; IFF2 set; a 0 is read again, as an
                ld      a, i                    ; interrupt taken during LD A,I reads 0
                jp      pe, c_on
                xor     a
                jr      c_iff
c_on:
                ld      a, $80
c_iff:
                di
                ld      (rKEEP), a
                ex      (sp), hl
                ld      (rAF), hl
                pop     hl
                push    hl
                push    de
                push    bc
                pop     de
                ld      hl, $B1C2
                ld      a, 1
                call    keep
                pop     de
                ld      hl, $D1E2
                ld      a, 2
                call    keep
                pop     de
                ld      hl, $4A5B
                ld      a, 4
                call    keep
c_wait:
                ld      a, 2                    ; until the command has ended
                ld      c, $8F
                call    vreg
                in      a, ($99)
                rrca
                ld      b, a
                xor     a
                call    vreg
                rl      b
                jr      nc, c_ready
                jr      c_wait
c_ready:
                ld      hl, SNAPB
                ld      (SNAPP), hl
                call    SNAPFN
                ld      de, (ptr)
                ld      a, (rAF+1)
                ld      (de), a
                inc     de
                ld      a, (cur+14)             ; F, or 0 where it is chance
                ld      hl, rAF
                and     (hl)
                ld      (de), a
                inc     de
                ld      a, (rKEEP)
                ld      (de), a
                inc     de
                ld      hl, CLOC
                ldi
                ldi
                ldi
                ld      a, (LOGOPR)
                ld      (de), a
                inc     de
                push    de
                call    vaddrr
                pop     de
                ld      b, 3
c_rd:
                nop
                nop
                nop
                nop
                nop
                in      a, ($98)
                ld      (de), a
                inc     de
                djnz    c_rd
                ld      hl, SNAPB+32
                ld      bc, 8
                ldir
                ld      hl, SNAPB+44
                ld      bc, 3
                ldir
                ld      (ptr), de
                xor     a
                ld      (ACPAGE), a
                ld      (LOGOPR), a
                ld      hl, (gsave)
                ld      (GRPCGP), hl
                ld      hl, (gsave+2)
                ld      (MLTCGP), hl
                ld      hl, (CAP+1)
                inc     hl
                ld      (CAP+1), hl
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

; sets the bits A in rKEEP if DE is not HL
keep:
                or      a
                sbc     hl, de
                ret     z
                ld      hl, rKEEP
                or      (hl)
                ld      (hl), a
                ret

; VDP register C - $80 := A
vreg:
                out     ($99), a
                nop
                ld      a, c
                out     ($99), a
                ret

; the VDP's VRAM address := the case's, less 1; vaddrw to write there, vaddrr to read
vaddrw:
                ld      b, $40
                jr      vaddr
vaddrr:
                ld      b, 0
vaddr:
                ld      hl, (cur+11)
                ld      a, (cur+13)
                ld      e, a
                ld      a, h
                or      l
                jr      nz, v_dec
                ld      a, e
                or      a
                jr      z, v_nodec              ; address 0 stays
                dec     e
v_dec:
                dec     hl
v_nodec:
                ld      a, h
                rlca
                rlca
                and     3
                bit     0, e
                jr      z, v_low
                or      4
v_low:
                ld      c, $8E
                call    vreg
                ld      a, l
                out     ($99), a
                nop
                ld      a, h
                and     $3F
                or      b
                out     ($99), a
                ret

cases:
                dw      $00FC
                db      1, 0, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 0 main RIGHTC SCREEN 0 CLOC $022C CMASK $10
                dw      $00FF
                db      1, 0, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 1 main LEFTC SCREEN 0 CLOC $022C CMASK $10
                dw      $0108
                db      1, 0, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 2 main DOWNC SCREEN 0 CLOC $022C CMASK $10
                dw      $0102
                db      1, 0, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 3 main UPC SCREEN 0 CLOC $022C CMASK $10
                dw      $010B
                db      1, 0, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 4 main TDOWNC SCREEN 0 CLOC $022C CMASK $10
                dw      $0105
                db      1, 0, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 5 main TUPC SCREEN 0 CLOC $022C CMASK $10
                dw      $0120
                db      1, 0, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $D7  ; 6 main SETC SCREEN 0 CLOC $022C CMASK $10 ATRBYT $09 LOGOPR $00
                dw      $011D
                db      1, 0, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 7 main READC SCREEN 0 CLOC $022C CMASK $10
                dw      $011D
                db      1, 0, $2C, $02, $80, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 8 main READC SCREEN 0 CLOC $022C CMASK $80
                dw      $011D
                db      1, 0, $2C, $02, $20, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 9 main READC SCREEN 0 CLOC $022C CMASK $20
                dw      $011D
                db      1, 0, $2C, $02, $01, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 10 main READC SCREEN 0 CLOC $022C CMASK $01
                dw      $00FC
                db      1, 1, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 11 main RIGHTC SCREEN 1 CLOC $022C CMASK $10
                dw      $00FF
                db      1, 1, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 12 main LEFTC SCREEN 1 CLOC $022C CMASK $10
                dw      $0108
                db      1, 1, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 13 main DOWNC SCREEN 1 CLOC $022C CMASK $10
                dw      $0102
                db      1, 1, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 14 main UPC SCREEN 1 CLOC $022C CMASK $10
                dw      $010B
                db      1, 1, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 15 main TDOWNC SCREEN 1 CLOC $022C CMASK $10
                dw      $0105
                db      1, 1, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 16 main TUPC SCREEN 1 CLOC $022C CMASK $10
                dw      $0120
                db      1, 1, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $D7  ; 17 main SETC SCREEN 1 CLOC $022C CMASK $10 ATRBYT $09 LOGOPR $00
                dw      $011D
                db      1, 1, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 18 main READC SCREEN 1 CLOC $022C CMASK $10
                dw      $011D
                db      1, 1, $2C, $02, $80, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 19 main READC SCREEN 1 CLOC $022C CMASK $80
                dw      $011D
                db      1, 1, $2C, $02, $20, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 20 main READC SCREEN 1 CLOC $022C CMASK $20
                dw      $011D
                db      1, 1, $2C, $02, $01, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 21 main READC SCREEN 1 CLOC $022C CMASK $01
                dw      $0095
                db      0, 2, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 22 READC SCREEN 2 CLOC $022C CMASK $F0
                dw      $009D
                db      0, 2, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 23 SETC SCREEN 2 CLOC $022C CMASK $F0 ATRBYT $09 LOGOPR $00
                dw      $009D
                db      0, 2, $2C, $02, $F0, $1A, $00, 0, $00, $2C, $02, $00, $FF  ; 24 SETC SCREEN 2 CLOC $022C CMASK $F0 ATRBYT $1A LOGOPR $00
                dw      $009D
                db      0, 2, $2C, $02, $F0, $09, $03, 0, $00, $2C, $02, $00, $FF  ; 25 SETC SCREEN 2 CLOC $022C CMASK $F0 ATRBYT $09 LOGOPR $03
                dw      $0095
                db      0, 2, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 26 READC SCREEN 2 CLOC $022C CMASK $0F
                dw      $009D
                db      0, 2, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 27 SETC SCREEN 2 CLOC $022C CMASK $0F ATRBYT $09 LOGOPR $00
                dw      $009D
                db      0, 2, $2C, $02, $0F, $1A, $00, 0, $00, $2C, $02, $00, $FF  ; 28 SETC SCREEN 2 CLOC $022C CMASK $0F ATRBYT $1A LOGOPR $00
                dw      $009D
                db      0, 2, $2C, $02, $0F, $09, $03, 0, $00, $2C, $02, $00, $FF  ; 29 SETC SCREEN 2 CLOC $022C CMASK $0F ATRBYT $09 LOGOPR $03
                dw      $0095
                db      0, 2, $2C, $02, $80, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 30 READC SCREEN 2 CLOC $022C CMASK $80
                dw      $009D
                db      0, 2, $2C, $02, $80, $F6, $00, 0, $00, $2C, $02, $00, $FF  ; 31 SETC SCREEN 2 CLOC $022C CMASK $80 ATRBYT $F6 LOGOPR $00
                dw      $0095
                db      0, 2, $2C, $02, $40, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 32 READC SCREEN 2 CLOC $022C CMASK $40
                dw      $009D
                db      0, 2, $2C, $02, $40, $F6, $00, 0, $00, $2C, $02, $00, $FF  ; 33 SETC SCREEN 2 CLOC $022C CMASK $40 ATRBYT $F6 LOGOPR $00
                dw      $0095
                db      0, 2, $2C, $02, $78, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 34 READC SCREEN 2 CLOC $022C CMASK $78
                dw      $009D
                db      0, 2, $2C, $02, $78, $F6, $00, 0, $00, $2C, $02, $00, $FF  ; 35 SETC SCREEN 2 CLOC $022C CMASK $78 ATRBYT $F6 LOGOPR $00
                dw      $0095
                db      0, 2, $2C, $02, $87, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 36 READC SCREEN 2 CLOC $022C CMASK $87
                dw      $009D
                db      0, 2, $2C, $02, $87, $F6, $00, 0, $00, $2C, $02, $00, $FF  ; 37 SETC SCREEN 2 CLOC $022C CMASK $87 ATRBYT $F6 LOGOPR $00
                dw      $0095
                db      0, 2, $2C, $02, $00, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 38 READC SCREEN 2 CLOC $022C CMASK $00
                dw      $009D
                db      0, 2, $2C, $02, $00, $F6, $00, 0, $00, $2C, $02, $00, $FF  ; 39 SETC SCREEN 2 CLOC $022C CMASK $00 ATRBYT $F6 LOGOPR $00
                dw      $0095
                db      0, 2, $2C, $02, $08, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 40 READC SCREEN 2 CLOC $022C CMASK $08
                dw      $009D
                db      0, 2, $2C, $02, $08, $F6, $00, 0, $00, $2C, $02, $00, $FF  ; 41 SETC SCREEN 2 CLOC $022C CMASK $08 ATRBYT $F6 LOGOPR $00
                dw      $0095
                db      0, 2, $2C, $02, $FF, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 42 READC SCREEN 2 CLOC $022C CMASK $FF
                dw      $009D
                db      0, 2, $2C, $02, $FF, $F6, $00, 0, $00, $2C, $02, $00, $FF  ; 43 SETC SCREEN 2 CLOC $022C CMASK $FF ATRBYT $F6 LOGOPR $00
                dw      $009D
                db      0, 2, $2C, $02, $F0, $00, $08, 0, $00, $2C, $02, $00, $FF  ; 44 SETC SCREEN 2 CLOC $022C CMASK $F0 ATRBYT $00 LOGOPR $08
                dw      $009D
                db      0, 2, $2C, $02, $F0, $09, $00, 1, $00, $2C, $42, $00, $FF  ; 45 SETC SCREEN 2 CLOC $022C CMASK $F0 ATRBYT $09 LOGOPR $00 ACPAGE 1
                dw      $009D
                db      0, 2, $2C, $02, $F0, $09, $00, 3, $00, $2C, $C2, $00, $FF  ; 46 SETC SCREEN 2 CLOC $022C CMASK $F0 ATRBYT $09 LOGOPR $00 ACPAGE 3
                dw      $009D
                db      0, 2, $2C, $C2, $F0, $09, $00, 0, $00, $2C, $C2, $00, $FF  ; 47 SETC SCREEN 2 CLOC $C22C CMASK $F0 ATRBYT $09 LOGOPR $00
                dw      $009D
                db      0, 2, $2C, $42, $F0, $09, $00, 1, $00, $2C, $82, $00, $FF  ; 48 SETC SCREEN 2 CLOC $422C CMASK $F0 ATRBYT $09 LOGOPR $00 ACPAGE 1
                dw      $009D
                db      0, 2, $2C, $42, $F0, $09, $00, 3, $00, $2C, $02, $01, $FF  ; 49 SETC SCREEN 2 CLOC $422C CMASK $F0 ATRBYT $09 LOGOPR $00 ACPAGE 3
                dw      $0095
                db      0, 2, $2C, $02, $F0, $09, $00, 1, $00, $2C, $42, $00, $FF  ; 50 READC SCREEN 2 CLOC $022C CMASK $F0 ACPAGE 1
                dw      $0095
                db      0, 2, $2C, $02, $F0, $09, $00, 3, $00, $2C, $C2, $00, $FF  ; 51 READC SCREEN 2 CLOC $022C CMASK $F0 ACPAGE 3
                dw      $0095
                db      0, 2, $2C, $C2, $F0, $09, $00, 0, $00, $2C, $C2, $00, $FF  ; 52 READC SCREEN 2 CLOC $C22C CMASK $F0
                dw      $0095
                db      0, 2, $2C, $42, $F0, $09, $00, 1, $00, $2C, $82, $00, $FF  ; 53 READC SCREEN 2 CLOC $422C CMASK $F0 ACPAGE 1
                dw      $0095
                db      0, 2, $2C, $42, $F0, $09, $00, 3, $00, $2C, $02, $01, $FF  ; 54 READC SCREEN 2 CLOC $422C CMASK $F0 ACPAGE 3
                dw      $00A5
                db      0, 2, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 55 RIGHTC SCREEN 2 CLOC $022C CMASK $F0
                dw      $00A5
                db      0, 2, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 56 RIGHTC SCREEN 2 CLOC $022C CMASK $0F
                dw      $00A5
                db      0, 2, $F8, $00, $0F, $09, $00, 0, $00, $F8, $00, $00, $FF  ; 57 RIGHTC SCREEN 2 CLOC $00F8 CMASK $0F
                dw      $00A5
                db      0, 2, $00, $01, $F0, $09, $00, 0, $00, $00, $01, $00, $FF  ; 58 RIGHTC SCREEN 2 CLOC $0100 CMASK $F0
                dw      $00A5
                db      0, 2, $2C, $02, $40, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 59 RIGHTC SCREEN 2 CLOC $022C CMASK $40
                dw      $00A5
                db      0, 2, $FC, $7F, $00, $09, $00, 0, $00, $FC, $7F, $00, $FF  ; 60 RIGHTC SCREEN 2 CLOC $7FFC CMASK $00
                dw      $00AD
                db      0, 2, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 61 LEFTC SCREEN 2 CLOC $022C CMASK $F0
                dw      $00AD
                db      0, 2, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 62 LEFTC SCREEN 2 CLOC $022C CMASK $0F
                dw      $00AD
                db      0, 2, $F8, $00, $0F, $09, $00, 0, $00, $F8, $00, $00, $FF  ; 63 LEFTC SCREEN 2 CLOC $00F8 CMASK $0F
                dw      $00AD
                db      0, 2, $00, $01, $F0, $09, $00, 0, $00, $00, $01, $00, $FF  ; 64 LEFTC SCREEN 2 CLOC $0100 CMASK $F0
                dw      $00AD
                db      0, 2, $2C, $02, $40, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 65 LEFTC SCREEN 2 CLOC $022C CMASK $40
                dw      $00AD
                db      0, 2, $FC, $7F, $00, $09, $00, 0, $00, $FC, $7F, $00, $FF  ; 66 LEFTC SCREEN 2 CLOC $7FFC CMASK $00
                dw      $00A1
                db      0, 2, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 67 TRIGHT SCREEN 2 CLOC $022C CMASK $F0
                dw      $00A1
                db      0, 2, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 68 TRIGHT SCREEN 2 CLOC $022C CMASK $0F
                dw      $00A1
                db      0, 2, $F8, $00, $0F, $09, $00, 0, $00, $F8, $00, $00, $FF  ; 69 TRIGHT SCREEN 2 CLOC $00F8 CMASK $0F
                dw      $00A1
                db      0, 2, $00, $01, $F0, $09, $00, 0, $00, $00, $01, $00, $FF  ; 70 TRIGHT SCREEN 2 CLOC $0100 CMASK $F0
                dw      $00A1
                db      0, 2, $2C, $02, $40, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 71 TRIGHT SCREEN 2 CLOC $022C CMASK $40
                dw      $00A1
                db      0, 2, $FC, $7F, $00, $09, $00, 0, $00, $FC, $7F, $00, $FF  ; 72 TRIGHT SCREEN 2 CLOC $7FFC CMASK $00
                dw      $00A9
                db      0, 2, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 73 TLEFTC SCREEN 2 CLOC $022C CMASK $F0
                dw      $00A9
                db      0, 2, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 74 TLEFTC SCREEN 2 CLOC $022C CMASK $0F
                dw      $00A9
                db      0, 2, $F8, $00, $0F, $09, $00, 0, $00, $F8, $00, $00, $FF  ; 75 TLEFTC SCREEN 2 CLOC $00F8 CMASK $0F
                dw      $00A9
                db      0, 2, $00, $01, $F0, $09, $00, 0, $00, $00, $01, $00, $FF  ; 76 TLEFTC SCREEN 2 CLOC $0100 CMASK $F0
                dw      $00A9
                db      0, 2, $2C, $02, $40, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 77 TLEFTC SCREEN 2 CLOC $022C CMASK $40
                dw      $00A9
                db      0, 2, $FC, $7F, $00, $09, $00, 0, $00, $FC, $7F, $00, $FF  ; 78 TLEFTC SCREEN 2 CLOC $7FFC CMASK $00
                dw      $00B5
                db      0, 2, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 79 DOWNC SCREEN 2 CLOC $022C CMASK $F0
                dw      $00B5
                db      0, 2, $2F, $02, $F0, $09, $00, 0, $00, $2F, $02, $00, $FF  ; 80 DOWNC SCREEN 2 CLOC $022F CMASK $F0
                dw      $00B5
                db      0, 2, $2F, $07, $F0, $09, $00, 0, $00, $2F, $07, $00, $FF  ; 81 DOWNC SCREEN 2 CLOC $072F CMASK $F0
                dw      $00BD
                db      0, 2, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 82 UPC SCREEN 2 CLOC $022C CMASK $F0
                dw      $00BD
                db      0, 2, $28, $02, $F0, $09, $00, 0, $00, $28, $02, $00, $FF  ; 83 UPC SCREEN 2 CLOC $0228 CMASK $F0
                dw      $00BD
                db      0, 2, $00, $00, $F0, $09, $00, 0, $00, $00, $00, $00, $FF  ; 84 UPC SCREEN 2 CLOC $0000 CMASK $F0
                dw      $00B1
                db      0, 2, $2F, $00, $F0, $09, $00, 0, $00, $2F, $00, $00, $FF  ; 85 TDOWNC SCREEN 2 CLOC $002F CMASK $F0
                dw      $00B1
                db      0, 2, $2F, $04, $F0, $09, $00, 0, $00, $2F, $04, $00, $FF  ; 86 TDOWNC SCREEN 2 CLOC $042F CMASK $F0
                dw      $00B1
                db      0, 2, $FF, $04, $F0, $09, $00, 0, $00, $FF, $04, $00, $FF  ; 87 TDOWNC SCREEN 2 CLOC $04FF CMASK $F0
                dw      $00B1
                db      0, 2, $2E, $05, $F0, $09, $00, 0, $00, $2E, $05, $00, $FF  ; 88 TDOWNC SCREEN 2 CLOC $052E CMASK $F0
                dw      $00B1
                db      0, 2, $2F, $05, $F0, $09, $00, 0, $00, $2F, $05, $00, $FF  ; 89 TDOWNC SCREEN 2 CLOC $052F CMASK $F0
                dw      $00B1
                db      0, 2, $FF, $05, $F0, $09, $00, 0, $00, $FF, $05, $00, $FF  ; 90 TDOWNC SCREEN 2 CLOC $05FF CMASK $F0
                dw      $00B1
                db      0, 2, $2F, $06, $F0, $09, $00, 0, $00, $2F, $06, $00, $FF  ; 91 TDOWNC SCREEN 2 CLOC $062F CMASK $F0
                dw      $00B1
                db      0, 2, $2F, $17, $F0, $09, $00, 0, $00, $2F, $17, $00, $FF  ; 92 TDOWNC SCREEN 2 CLOC $172F CMASK $F0
                dw      $00B1
                db      0, 2, $2F, $08, $F0, $09, $00, 0, $00, $2F, $08, $00, $FF  ; 93 TDOWNC SCREEN 2 CLOC $082F CMASK $F0
                dw      $00B1
                db      0, 2, $2F, $80, $F0, $09, $00, 0, $00, $2F, $80, $00, $FF  ; 94 TDOWNC SCREEN 2 CLOC $802F CMASK $F0
                dw      $00B1
                db      0, 2, $2F, $FF, $F0, $09, $00, 0, $00, $2F, $FF, $00, $FF  ; 95 TDOWNC SCREEN 2 CLOC $FF2F CMASK $F0
                dw      $00B9
                db      0, 2, $28, $00, $F0, $09, $00, 0, $00, $28, $00, $00, $FF  ; 96 TUPC SCREEN 2 CLOC $0028 CMASK $F0
                dw      $00B9
                db      0, 2, $00, $00, $F0, $09, $00, 0, $00, $00, $00, $00, $FF  ; 97 TUPC SCREEN 2 CLOC $0000 CMASK $F0
                dw      $00B9
                db      0, 2, $01, $00, $F0, $09, $00, 0, $00, $01, $00, $00, $FF  ; 98 TUPC SCREEN 2 CLOC $0001 CMASK $F0
                dw      $00B9
                db      0, 2, $F8, $00, $F0, $09, $00, 0, $00, $F8, $00, $00, $FF  ; 99 TUPC SCREEN 2 CLOC $00F8 CMASK $F0
                dw      $00B9
                db      0, 2, $00, $01, $F0, $09, $00, 0, $00, $00, $01, $00, $FF  ; 100 TUPC SCREEN 2 CLOC $0100 CMASK $F0
                dw      $00B9
                db      0, 2, $28, $01, $F0, $09, $00, 0, $00, $28, $01, $00, $FF  ; 101 TUPC SCREEN 2 CLOC $0128 CMASK $F0
                dw      $00B9
                db      0, 2, $00, $10, $F0, $09, $00, 0, $00, $00, $10, $00, $FF  ; 102 TUPC SCREEN 2 CLOC $1000 CMASK $F0
                dw      $00B9
                db      0, 2, $00, $80, $F0, $09, $00, 0, $00, $00, $80, $00, $FF  ; 103 TUPC SCREEN 2 CLOC $8000 CMASK $F0
                dw      $00B9
                db      0, 2, $28, $FF, $F0, $09, $00, 0, $00, $28, $FF, $00, $FF  ; 104 TUPC SCREEN 2 CLOC $FF28 CMASK $F0
                dw      $00B1
                db      0, 2, $2F, $04, $F0, $09, $00, 0, $10, $2F, $04, $00, $FF  ; 105 TDOWNC SCREEN 2 CLOC $042F CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B1
                db      0, 2, $2F, $05, $F0, $09, $00, 0, $10, $2F, $05, $00, $FF  ; 106 TDOWNC SCREEN 2 CLOC $052F CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B1
                db      0, 2, $2F, $14, $F0, $09, $00, 0, $10, $2F, $14, $00, $FF  ; 107 TDOWNC SCREEN 2 CLOC $142F CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B1
                db      0, 2, $2F, $15, $F0, $09, $00, 0, $10, $2F, $15, $00, $FF  ; 108 TDOWNC SCREEN 2 CLOC $152F CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B9
                db      0, 2, $28, $00, $F0, $09, $00, 0, $10, $28, $00, $00, $FF  ; 109 TUPC SCREEN 2 CLOC $0028 CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B9
                db      0, 2, $28, $10, $F0, $09, $00, 0, $10, $28, $10, $00, $FF  ; 110 TUPC SCREEN 2 CLOC $1028 CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B9
                db      0, 2, $28, $11, $F0, $09, $00, 0, $10, $28, $11, $00, $FF  ; 111 TUPC SCREEN 2 CLOC $1128 CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B1
                db      0, 2, $2F, $05, $F0, $09, $00, 0, $10, $2F, $05, $02, $FF  ; 112 TDOWNC SCREEN 2 CLOC $052F CMASK $F0 GRPCGP $1000
                dw      $00B1
                db      0, 2, $2F, $15, $F0, $09, $00, 0, $10, $2F, $15, $02, $FF  ; 113 TDOWNC SCREEN 2 CLOC $152F CMASK $F0 GRPCGP $1000
                dw      $00B9
                db      0, 2, $28, $00, $F0, $09, $00, 0, $10, $28, $00, $02, $FF  ; 114 TUPC SCREEN 2 CLOC $0028 CMASK $F0 GRPCGP $1000
                dw      $00B9
                db      0, 2, $28, $10, $F0, $09, $00, 0, $10, $28, $10, $02, $FF  ; 115 TUPC SCREEN 2 CLOC $1028 CMASK $F0 GRPCGP $1000
                dw      $00B1
                db      0, 2, $2F, $05, $F0, $09, $00, 0, $10, $2F, $05, $04, $FF  ; 116 TDOWNC SCREEN 2 CLOC $052F CMASK $F0 MLTCGP $1000
                dw      $00B1
                db      0, 2, $2F, $15, $F0, $09, $00, 0, $10, $2F, $15, $04, $FF  ; 117 TDOWNC SCREEN 2 CLOC $152F CMASK $F0 MLTCGP $1000
                dw      $00B9
                db      0, 2, $28, $00, $F0, $09, $00, 0, $10, $28, $00, $04, $FF  ; 118 TUPC SCREEN 2 CLOC $0028 CMASK $F0 MLTCGP $1000
                dw      $00B9
                db      0, 2, $28, $10, $F0, $09, $00, 0, $10, $28, $10, $04, $FF  ; 119 TUPC SCREEN 2 CLOC $1028 CMASK $F0 MLTCGP $1000
                dw      $00FC
                db      1, 2, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 120 main RIGHTC SCREEN 2 CLOC $022C CMASK $10
                dw      $00FF
                db      1, 2, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 121 main LEFTC SCREEN 2 CLOC $022C CMASK $10
                dw      $0108
                db      1, 2, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 122 main DOWNC SCREEN 2 CLOC $022C CMASK $10
                dw      $0102
                db      1, 2, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 123 main UPC SCREEN 2 CLOC $022C CMASK $10
                dw      $010B
                db      1, 2, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 124 main TDOWNC SCREEN 2 CLOC $022C CMASK $10
                dw      $0105
                db      1, 2, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 125 main TUPC SCREEN 2 CLOC $022C CMASK $10
                dw      $0120
                db      1, 2, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $D7  ; 126 main SETC SCREEN 2 CLOC $022C CMASK $10 ATRBYT $09 LOGOPR $00
                dw      $011D
                db      1, 2, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 127 main READC SCREEN 2 CLOC $022C CMASK $10
                dw      $010B
                db      1, 2, $2F, $05, $10, $09, $00, 0, $00, $2F, $05, $00, $FF  ; 128 main TDOWNC SCREEN 2 CLOC $052F CMASK $10
                dw      $010B
                db      1, 2, $2F, $15, $10, $09, $00, 0, $00, $2F, $15, $00, $FF  ; 129 main TDOWNC SCREEN 2 CLOC $152F CMASK $10
                dw      $010B
                db      1, 2, $2F, $16, $10, $09, $00, 0, $00, $2F, $16, $00, $FF  ; 130 main TDOWNC SCREEN 2 CLOC $162F CMASK $10
                dw      $010B
                db      1, 2, $2F, $17, $10, $09, $00, 0, $00, $2F, $17, $00, $FF  ; 131 main TDOWNC SCREEN 2 CLOC $172F CMASK $10
                dw      $011D
                db      1, 2, $2C, $02, $80, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 132 main READC SCREEN 2 CLOC $022C CMASK $80
                dw      $011D
                db      1, 2, $2C, $02, $20, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 133 main READC SCREEN 2 CLOC $022C CMASK $20
                dw      $011D
                db      1, 2, $2C, $02, $01, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 134 main READC SCREEN 2 CLOC $022C CMASK $01
                dw      $0095
                db      0, 3, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 135 READC SCREEN 3 CLOC $022C CMASK $F0
                dw      $009D
                db      0, 3, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 136 SETC SCREEN 3 CLOC $022C CMASK $F0 ATRBYT $09 LOGOPR $00
                dw      $009D
                db      0, 3, $2C, $02, $F0, $1A, $00, 0, $00, $2C, $02, $00, $FF  ; 137 SETC SCREEN 3 CLOC $022C CMASK $F0 ATRBYT $1A LOGOPR $00
                dw      $0095
                db      0, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 138 READC SCREEN 3 CLOC $022C CMASK $0F
                dw      $009D
                db      0, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 139 SETC SCREEN 3 CLOC $022C CMASK $0F ATRBYT $09 LOGOPR $00
                dw      $009D
                db      0, 3, $2C, $02, $0F, $1A, $00, 0, $00, $2C, $02, $00, $FF  ; 140 SETC SCREEN 3 CLOC $022C CMASK $0F ATRBYT $1A LOGOPR $00
                dw      $0095
                db      0, 3, $2C, $02, $80, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 141 READC SCREEN 3 CLOC $022C CMASK $80
                dw      $009D
                db      0, 3, $2C, $02, $80, $F6, $00, 0, $00, $2C, $02, $00, $FF  ; 142 SETC SCREEN 3 CLOC $022C CMASK $80 ATRBYT $F6 LOGOPR $00
                dw      $0095
                db      0, 3, $2C, $02, $40, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 143 READC SCREEN 3 CLOC $022C CMASK $40
                dw      $009D
                db      0, 3, $2C, $02, $40, $F6, $00, 0, $00, $2C, $02, $00, $FF  ; 144 SETC SCREEN 3 CLOC $022C CMASK $40 ATRBYT $F6 LOGOPR $00
                dw      $0095
                db      0, 3, $2C, $02, $78, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 145 READC SCREEN 3 CLOC $022C CMASK $78
                dw      $009D
                db      0, 3, $2C, $02, $78, $F6, $00, 0, $00, $2C, $02, $00, $FF  ; 146 SETC SCREEN 3 CLOC $022C CMASK $78 ATRBYT $F6 LOGOPR $00
                dw      $0095
                db      0, 3, $2C, $02, $87, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 147 READC SCREEN 3 CLOC $022C CMASK $87
                dw      $009D
                db      0, 3, $2C, $02, $87, $F6, $00, 0, $00, $2C, $02, $00, $FF  ; 148 SETC SCREEN 3 CLOC $022C CMASK $87 ATRBYT $F6 LOGOPR $00
                dw      $0095
                db      0, 3, $2C, $02, $00, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 149 READC SCREEN 3 CLOC $022C CMASK $00
                dw      $009D
                db      0, 3, $2C, $02, $00, $F6, $00, 0, $00, $2C, $02, $00, $FF  ; 150 SETC SCREEN 3 CLOC $022C CMASK $00 ATRBYT $F6 LOGOPR $00
                dw      $009D
                db      0, 3, $2C, $02, $F0, $09, $00, 1, $00, $2C, $42, $00, $FF  ; 151 SETC SCREEN 3 CLOC $022C CMASK $F0 ATRBYT $09 LOGOPR $00 ACPAGE 1
                dw      $009D
                db      0, 3, $2C, $02, $F0, $09, $00, 3, $00, $2C, $C2, $00, $FF  ; 152 SETC SCREEN 3 CLOC $022C CMASK $F0 ATRBYT $09 LOGOPR $00 ACPAGE 3
                dw      $009D
                db      0, 3, $2C, $C2, $F0, $09, $00, 0, $00, $2C, $C2, $00, $FF  ; 153 SETC SCREEN 3 CLOC $C22C CMASK $F0 ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 3, $2C, $02, $F0, $09, $00, 1, $00, $2C, $42, $00, $FF  ; 154 READC SCREEN 3 CLOC $022C CMASK $F0 ACPAGE 1
                dw      $0095
                db      0, 3, $2C, $02, $F0, $09, $00, 3, $00, $2C, $C2, $00, $FF  ; 155 READC SCREEN 3 CLOC $022C CMASK $F0 ACPAGE 3
                dw      $0095
                db      0, 3, $2C, $C2, $F0, $09, $00, 0, $00, $2C, $C2, $00, $FF  ; 156 READC SCREEN 3 CLOC $C22C CMASK $F0
                dw      $00A5
                db      0, 3, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 157 RIGHTC SCREEN 3 CLOC $022C CMASK $F0
                dw      $00A5
                db      0, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 158 RIGHTC SCREEN 3 CLOC $022C CMASK $0F
                dw      $00A5
                db      0, 3, $F8, $00, $0F, $09, $00, 0, $00, $F8, $00, $00, $FF  ; 159 RIGHTC SCREEN 3 CLOC $00F8 CMASK $0F
                dw      $00A5
                db      0, 3, $00, $01, $F0, $09, $00, 0, $00, $00, $01, $00, $FF  ; 160 RIGHTC SCREEN 3 CLOC $0100 CMASK $F0
                dw      $00A5
                db      0, 3, $2C, $02, $40, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 161 RIGHTC SCREEN 3 CLOC $022C CMASK $40
                dw      $00A5
                db      0, 3, $FC, $7F, $00, $09, $00, 0, $00, $FC, $7F, $00, $FF  ; 162 RIGHTC SCREEN 3 CLOC $7FFC CMASK $00
                dw      $00AD
                db      0, 3, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 163 LEFTC SCREEN 3 CLOC $022C CMASK $F0
                dw      $00AD
                db      0, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 164 LEFTC SCREEN 3 CLOC $022C CMASK $0F
                dw      $00AD
                db      0, 3, $F8, $00, $0F, $09, $00, 0, $00, $F8, $00, $00, $FF  ; 165 LEFTC SCREEN 3 CLOC $00F8 CMASK $0F
                dw      $00AD
                db      0, 3, $00, $01, $F0, $09, $00, 0, $00, $00, $01, $00, $FF  ; 166 LEFTC SCREEN 3 CLOC $0100 CMASK $F0
                dw      $00AD
                db      0, 3, $2C, $02, $40, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 167 LEFTC SCREEN 3 CLOC $022C CMASK $40
                dw      $00AD
                db      0, 3, $FC, $7F, $00, $09, $00, 0, $00, $FC, $7F, $00, $FF  ; 168 LEFTC SCREEN 3 CLOC $7FFC CMASK $00
                dw      $00A1
                db      0, 3, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 169 TRIGHT SCREEN 3 CLOC $022C CMASK $F0
                dw      $00A1
                db      0, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 170 TRIGHT SCREEN 3 CLOC $022C CMASK $0F
                dw      $00A1
                db      0, 3, $F8, $00, $0F, $09, $00, 0, $00, $F8, $00, $00, $FF  ; 171 TRIGHT SCREEN 3 CLOC $00F8 CMASK $0F
                dw      $00A1
                db      0, 3, $00, $01, $F0, $09, $00, 0, $00, $00, $01, $00, $FF  ; 172 TRIGHT SCREEN 3 CLOC $0100 CMASK $F0
                dw      $00A1
                db      0, 3, $2C, $02, $40, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 173 TRIGHT SCREEN 3 CLOC $022C CMASK $40
                dw      $00A1
                db      0, 3, $FC, $7F, $00, $09, $00, 0, $00, $FC, $7F, $00, $FF  ; 174 TRIGHT SCREEN 3 CLOC $7FFC CMASK $00
                dw      $00A9
                db      0, 3, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 175 TLEFTC SCREEN 3 CLOC $022C CMASK $F0
                dw      $00A9
                db      0, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 176 TLEFTC SCREEN 3 CLOC $022C CMASK $0F
                dw      $00A9
                db      0, 3, $F8, $00, $0F, $09, $00, 0, $00, $F8, $00, $00, $FF  ; 177 TLEFTC SCREEN 3 CLOC $00F8 CMASK $0F
                dw      $00A9
                db      0, 3, $00, $01, $F0, $09, $00, 0, $00, $00, $01, $00, $FF  ; 178 TLEFTC SCREEN 3 CLOC $0100 CMASK $F0
                dw      $00A9
                db      0, 3, $2C, $02, $40, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 179 TLEFTC SCREEN 3 CLOC $022C CMASK $40
                dw      $00A9
                db      0, 3, $FC, $7F, $00, $09, $00, 0, $00, $FC, $7F, $00, $FF  ; 180 TLEFTC SCREEN 3 CLOC $7FFC CMASK $00
                dw      $00B5
                db      0, 3, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 181 DOWNC SCREEN 3 CLOC $022C CMASK $F0
                dw      $00B5
                db      0, 3, $2F, $02, $F0, $09, $00, 0, $00, $2F, $02, $00, $FF  ; 182 DOWNC SCREEN 3 CLOC $022F CMASK $F0
                dw      $00B5
                db      0, 3, $2F, $07, $F0, $09, $00, 0, $00, $2F, $07, $00, $FF  ; 183 DOWNC SCREEN 3 CLOC $072F CMASK $F0
                dw      $00BD
                db      0, 3, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 184 UPC SCREEN 3 CLOC $022C CMASK $F0
                dw      $00BD
                db      0, 3, $28, $02, $F0, $09, $00, 0, $00, $28, $02, $00, $FF  ; 185 UPC SCREEN 3 CLOC $0228 CMASK $F0
                dw      $00BD
                db      0, 3, $00, $00, $F0, $09, $00, 0, $00, $00, $00, $00, $FF  ; 186 UPC SCREEN 3 CLOC $0000 CMASK $F0
                dw      $00B1
                db      0, 3, $2F, $00, $F0, $09, $00, 0, $00, $2F, $00, $00, $FF  ; 187 TDOWNC SCREEN 3 CLOC $002F CMASK $F0
                dw      $00B1
                db      0, 3, $2F, $04, $F0, $09, $00, 0, $00, $2F, $04, $00, $FF  ; 188 TDOWNC SCREEN 3 CLOC $042F CMASK $F0
                dw      $00B1
                db      0, 3, $FF, $04, $F0, $09, $00, 0, $00, $FF, $04, $00, $FF  ; 189 TDOWNC SCREEN 3 CLOC $04FF CMASK $F0
                dw      $00B1
                db      0, 3, $2E, $05, $F0, $09, $00, 0, $00, $2E, $05, $00, $FF  ; 190 TDOWNC SCREEN 3 CLOC $052E CMASK $F0
                dw      $00B1
                db      0, 3, $2F, $05, $F0, $09, $00, 0, $00, $2F, $05, $00, $FF  ; 191 TDOWNC SCREEN 3 CLOC $052F CMASK $F0
                dw      $00B1
                db      0, 3, $FF, $05, $F0, $09, $00, 0, $00, $FF, $05, $00, $FF  ; 192 TDOWNC SCREEN 3 CLOC $05FF CMASK $F0
                dw      $00B1
                db      0, 3, $2F, $06, $F0, $09, $00, 0, $00, $2F, $06, $00, $FF  ; 193 TDOWNC SCREEN 3 CLOC $062F CMASK $F0
                dw      $00B1
                db      0, 3, $2F, $17, $F0, $09, $00, 0, $00, $2F, $17, $00, $FF  ; 194 TDOWNC SCREEN 3 CLOC $172F CMASK $F0
                dw      $00B1
                db      0, 3, $2F, $08, $F0, $09, $00, 0, $00, $2F, $08, $00, $FF  ; 195 TDOWNC SCREEN 3 CLOC $082F CMASK $F0
                dw      $00B1
                db      0, 3, $2F, $80, $F0, $09, $00, 0, $00, $2F, $80, $00, $FF  ; 196 TDOWNC SCREEN 3 CLOC $802F CMASK $F0
                dw      $00B1
                db      0, 3, $2F, $FF, $F0, $09, $00, 0, $00, $2F, $FF, $00, $FF  ; 197 TDOWNC SCREEN 3 CLOC $FF2F CMASK $F0
                dw      $00B9
                db      0, 3, $28, $00, $F0, $09, $00, 0, $00, $28, $00, $00, $FF  ; 198 TUPC SCREEN 3 CLOC $0028 CMASK $F0
                dw      $00B9
                db      0, 3, $00, $00, $F0, $09, $00, 0, $00, $00, $00, $00, $FF  ; 199 TUPC SCREEN 3 CLOC $0000 CMASK $F0
                dw      $00B9
                db      0, 3, $01, $00, $F0, $09, $00, 0, $00, $01, $00, $00, $FF  ; 200 TUPC SCREEN 3 CLOC $0001 CMASK $F0
                dw      $00B9
                db      0, 3, $F8, $00, $F0, $09, $00, 0, $00, $F8, $00, $00, $FF  ; 201 TUPC SCREEN 3 CLOC $00F8 CMASK $F0
                dw      $00B9
                db      0, 3, $00, $01, $F0, $09, $00, 0, $00, $00, $01, $00, $FF  ; 202 TUPC SCREEN 3 CLOC $0100 CMASK $F0
                dw      $00B9
                db      0, 3, $28, $01, $F0, $09, $00, 0, $00, $28, $01, $00, $FF  ; 203 TUPC SCREEN 3 CLOC $0128 CMASK $F0
                dw      $00B9
                db      0, 3, $00, $10, $F0, $09, $00, 0, $00, $00, $10, $00, $FF  ; 204 TUPC SCREEN 3 CLOC $1000 CMASK $F0
                dw      $00B9
                db      0, 3, $00, $80, $F0, $09, $00, 0, $00, $00, $80, $00, $FF  ; 205 TUPC SCREEN 3 CLOC $8000 CMASK $F0
                dw      $00B9
                db      0, 3, $28, $FF, $F0, $09, $00, 0, $00, $28, $FF, $00, $FF  ; 206 TUPC SCREEN 3 CLOC $FF28 CMASK $F0
                dw      $00B1
                db      0, 3, $2F, $04, $F0, $09, $00, 0, $10, $2F, $04, $00, $FF  ; 207 TDOWNC SCREEN 3 CLOC $042F CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B1
                db      0, 3, $2F, $05, $F0, $09, $00, 0, $10, $2F, $05, $00, $FF  ; 208 TDOWNC SCREEN 3 CLOC $052F CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B1
                db      0, 3, $2F, $14, $F0, $09, $00, 0, $10, $2F, $14, $00, $FF  ; 209 TDOWNC SCREEN 3 CLOC $142F CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B1
                db      0, 3, $2F, $15, $F0, $09, $00, 0, $10, $2F, $15, $00, $FF  ; 210 TDOWNC SCREEN 3 CLOC $152F CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B9
                db      0, 3, $28, $00, $F0, $09, $00, 0, $10, $28, $00, $00, $FF  ; 211 TUPC SCREEN 3 CLOC $0028 CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B9
                db      0, 3, $28, $10, $F0, $09, $00, 0, $10, $28, $10, $00, $FF  ; 212 TUPC SCREEN 3 CLOC $1028 CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B9
                db      0, 3, $28, $11, $F0, $09, $00, 0, $10, $28, $11, $00, $FF  ; 213 TUPC SCREEN 3 CLOC $1128 CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B1
                db      0, 3, $2F, $05, $F0, $09, $00, 0, $10, $2F, $05, $02, $FF  ; 214 TDOWNC SCREEN 3 CLOC $052F CMASK $F0 GRPCGP $1000
                dw      $00B1
                db      0, 3, $2F, $15, $F0, $09, $00, 0, $10, $2F, $15, $02, $FF  ; 215 TDOWNC SCREEN 3 CLOC $152F CMASK $F0 GRPCGP $1000
                dw      $00B9
                db      0, 3, $28, $00, $F0, $09, $00, 0, $10, $28, $00, $02, $FF  ; 216 TUPC SCREEN 3 CLOC $0028 CMASK $F0 GRPCGP $1000
                dw      $00B9
                db      0, 3, $28, $10, $F0, $09, $00, 0, $10, $28, $10, $02, $FF  ; 217 TUPC SCREEN 3 CLOC $1028 CMASK $F0 GRPCGP $1000
                dw      $00B1
                db      0, 3, $2F, $05, $F0, $09, $00, 0, $10, $2F, $05, $04, $FF  ; 218 TDOWNC SCREEN 3 CLOC $052F CMASK $F0 MLTCGP $1000
                dw      $00B1
                db      0, 3, $2F, $15, $F0, $09, $00, 0, $10, $2F, $15, $04, $FF  ; 219 TDOWNC SCREEN 3 CLOC $152F CMASK $F0 MLTCGP $1000
                dw      $00B9
                db      0, 3, $28, $00, $F0, $09, $00, 0, $10, $28, $00, $04, $FF  ; 220 TUPC SCREEN 3 CLOC $0028 CMASK $F0 MLTCGP $1000
                dw      $00B9
                db      0, 3, $28, $10, $F0, $09, $00, 0, $10, $28, $10, $04, $FF  ; 221 TUPC SCREEN 3 CLOC $1028 CMASK $F0 MLTCGP $1000
                dw      $00FC
                db      1, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 222 main RIGHTC SCREEN 3 CLOC $022C CMASK $0F
                dw      $00FF
                db      1, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 223 main LEFTC SCREEN 3 CLOC $022C CMASK $0F
                dw      $0108
                db      1, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 224 main DOWNC SCREEN 3 CLOC $022C CMASK $0F
                dw      $0102
                db      1, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 225 main UPC SCREEN 3 CLOC $022C CMASK $0F
                dw      $010B
                db      1, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 226 main TDOWNC SCREEN 3 CLOC $022C CMASK $0F
                dw      $0105
                db      1, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 227 main TUPC SCREEN 3 CLOC $022C CMASK $0F
                dw      $0120
                db      1, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $D7  ; 228 main SETC SCREEN 3 CLOC $022C CMASK $0F ATRBYT $09 LOGOPR $00
                dw      $011D
                db      1, 3, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 229 main READC SCREEN 3 CLOC $022C CMASK $0F
                dw      $0095
                db      0, 4, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 230 READC SCREEN 4 CLOC $022C CMASK $F0
                dw      $009D
                db      0, 4, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 231 SETC SCREEN 4 CLOC $022C CMASK $F0 ATRBYT $09 LOGOPR $00
                dw      $009D
                db      0, 4, $2C, $02, $F0, $1A, $00, 0, $00, $2C, $02, $00, $FF  ; 232 SETC SCREEN 4 CLOC $022C CMASK $F0 ATRBYT $1A LOGOPR $00
                dw      $0095
                db      0, 4, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 233 READC SCREEN 4 CLOC $022C CMASK $0F
                dw      $009D
                db      0, 4, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 234 SETC SCREEN 4 CLOC $022C CMASK $0F ATRBYT $09 LOGOPR $00
                dw      $009D
                db      0, 4, $2C, $02, $0F, $1A, $00, 0, $00, $2C, $02, $00, $FF  ; 235 SETC SCREEN 4 CLOC $022C CMASK $0F ATRBYT $1A LOGOPR $00
                dw      $009D
                db      0, 4, $2C, $02, $F0, $09, $00, 1, $00, $2C, $42, $00, $FF  ; 236 SETC SCREEN 4 CLOC $022C CMASK $F0 ATRBYT $09 LOGOPR $00 ACPAGE 1
                dw      $009D
                db      0, 4, $2C, $02, $F0, $09, $00, 3, $00, $2C, $C2, $00, $FF  ; 237 SETC SCREEN 4 CLOC $022C CMASK $F0 ATRBYT $09 LOGOPR $00 ACPAGE 3
                dw      $009D
                db      0, 4, $2C, $C2, $F0, $09, $00, 0, $00, $2C, $C2, $00, $FF  ; 238 SETC SCREEN 4 CLOC $C22C CMASK $F0 ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 4, $2C, $02, $F0, $09, $00, 1, $00, $2C, $42, $00, $FF  ; 239 READC SCREEN 4 CLOC $022C CMASK $F0 ACPAGE 1
                dw      $0095
                db      0, 4, $2C, $02, $F0, $09, $00, 3, $00, $2C, $C2, $00, $FF  ; 240 READC SCREEN 4 CLOC $022C CMASK $F0 ACPAGE 3
                dw      $0095
                db      0, 4, $2C, $C2, $F0, $09, $00, 0, $00, $2C, $C2, $00, $FF  ; 241 READC SCREEN 4 CLOC $C22C CMASK $F0
                dw      $00A5
                db      0, 4, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 242 RIGHTC SCREEN 4 CLOC $022C CMASK $F0
                dw      $00A5
                db      0, 4, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 243 RIGHTC SCREEN 4 CLOC $022C CMASK $0F
                dw      $00AD
                db      0, 4, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 244 LEFTC SCREEN 4 CLOC $022C CMASK $F0
                dw      $00AD
                db      0, 4, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 245 LEFTC SCREEN 4 CLOC $022C CMASK $0F
                dw      $00A1
                db      0, 4, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 246 TRIGHT SCREEN 4 CLOC $022C CMASK $F0
                dw      $00A1
                db      0, 4, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 247 TRIGHT SCREEN 4 CLOC $022C CMASK $0F
                dw      $00A9
                db      0, 4, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 248 TLEFTC SCREEN 4 CLOC $022C CMASK $F0
                dw      $00A9
                db      0, 4, $2C, $02, $0F, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 249 TLEFTC SCREEN 4 CLOC $022C CMASK $0F
                dw      $00B5
                db      0, 4, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 250 DOWNC SCREEN 4 CLOC $022C CMASK $F0
                dw      $00B5
                db      0, 4, $2F, $02, $F0, $09, $00, 0, $00, $2F, $02, $00, $FF  ; 251 DOWNC SCREEN 4 CLOC $022F CMASK $F0
                dw      $00B5
                db      0, 4, $2F, $07, $F0, $09, $00, 0, $00, $2F, $07, $00, $FF  ; 252 DOWNC SCREEN 4 CLOC $072F CMASK $F0
                dw      $00BD
                db      0, 4, $2C, $02, $F0, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 253 UPC SCREEN 4 CLOC $022C CMASK $F0
                dw      $00BD
                db      0, 4, $28, $02, $F0, $09, $00, 0, $00, $28, $02, $00, $FF  ; 254 UPC SCREEN 4 CLOC $0228 CMASK $F0
                dw      $00BD
                db      0, 4, $00, $00, $F0, $09, $00, 0, $00, $00, $00, $00, $FF  ; 255 UPC SCREEN 4 CLOC $0000 CMASK $F0
                dw      $00B1
                db      0, 4, $2F, $00, $F0, $09, $00, 0, $00, $2F, $00, $00, $FF  ; 256 TDOWNC SCREEN 4 CLOC $002F CMASK $F0
                dw      $00B1
                db      0, 4, $2F, $04, $F0, $09, $00, 0, $00, $2F, $04, $00, $FF  ; 257 TDOWNC SCREEN 4 CLOC $042F CMASK $F0
                dw      $00B1
                db      0, 4, $FF, $04, $F0, $09, $00, 0, $00, $FF, $04, $00, $FF  ; 258 TDOWNC SCREEN 4 CLOC $04FF CMASK $F0
                dw      $00B1
                db      0, 4, $2E, $05, $F0, $09, $00, 0, $00, $2E, $05, $00, $FF  ; 259 TDOWNC SCREEN 4 CLOC $052E CMASK $F0
                dw      $00B1
                db      0, 4, $2F, $05, $F0, $09, $00, 0, $00, $2F, $05, $00, $FF  ; 260 TDOWNC SCREEN 4 CLOC $052F CMASK $F0
                dw      $00B1
                db      0, 4, $FF, $05, $F0, $09, $00, 0, $00, $FF, $05, $00, $FF  ; 261 TDOWNC SCREEN 4 CLOC $05FF CMASK $F0
                dw      $00B1
                db      0, 4, $2F, $06, $F0, $09, $00, 0, $00, $2F, $06, $00, $FF  ; 262 TDOWNC SCREEN 4 CLOC $062F CMASK $F0
                dw      $00B1
                db      0, 4, $2F, $17, $F0, $09, $00, 0, $00, $2F, $17, $00, $FF  ; 263 TDOWNC SCREEN 4 CLOC $172F CMASK $F0
                dw      $00B1
                db      0, 4, $2F, $08, $F0, $09, $00, 0, $00, $2F, $08, $00, $FF  ; 264 TDOWNC SCREEN 4 CLOC $082F CMASK $F0
                dw      $00B1
                db      0, 4, $2F, $80, $F0, $09, $00, 0, $00, $2F, $80, $00, $FF  ; 265 TDOWNC SCREEN 4 CLOC $802F CMASK $F0
                dw      $00B1
                db      0, 4, $2F, $FF, $F0, $09, $00, 0, $00, $2F, $FF, $00, $FF  ; 266 TDOWNC SCREEN 4 CLOC $FF2F CMASK $F0
                dw      $00B9
                db      0, 4, $28, $00, $F0, $09, $00, 0, $00, $28, $00, $00, $FF  ; 267 TUPC SCREEN 4 CLOC $0028 CMASK $F0
                dw      $00B9
                db      0, 4, $00, $00, $F0, $09, $00, 0, $00, $00, $00, $00, $FF  ; 268 TUPC SCREEN 4 CLOC $0000 CMASK $F0
                dw      $00B9
                db      0, 4, $01, $00, $F0, $09, $00, 0, $00, $01, $00, $00, $FF  ; 269 TUPC SCREEN 4 CLOC $0001 CMASK $F0
                dw      $00B9
                db      0, 4, $F8, $00, $F0, $09, $00, 0, $00, $F8, $00, $00, $FF  ; 270 TUPC SCREEN 4 CLOC $00F8 CMASK $F0
                dw      $00B9
                db      0, 4, $00, $01, $F0, $09, $00, 0, $00, $00, $01, $00, $FF  ; 271 TUPC SCREEN 4 CLOC $0100 CMASK $F0
                dw      $00B9
                db      0, 4, $28, $01, $F0, $09, $00, 0, $00, $28, $01, $00, $FF  ; 272 TUPC SCREEN 4 CLOC $0128 CMASK $F0
                dw      $00B9
                db      0, 4, $00, $10, $F0, $09, $00, 0, $00, $00, $10, $00, $FF  ; 273 TUPC SCREEN 4 CLOC $1000 CMASK $F0
                dw      $00B9
                db      0, 4, $00, $80, $F0, $09, $00, 0, $00, $00, $80, $00, $FF  ; 274 TUPC SCREEN 4 CLOC $8000 CMASK $F0
                dw      $00B9
                db      0, 4, $28, $FF, $F0, $09, $00, 0, $00, $28, $FF, $00, $FF  ; 275 TUPC SCREEN 4 CLOC $FF28 CMASK $F0
                dw      $00B1
                db      0, 4, $2F, $04, $F0, $09, $00, 0, $10, $2F, $04, $00, $FF  ; 276 TDOWNC SCREEN 4 CLOC $042F CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B1
                db      0, 4, $2F, $05, $F0, $09, $00, 0, $10, $2F, $05, $00, $FF  ; 277 TDOWNC SCREEN 4 CLOC $052F CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B1
                db      0, 4, $2F, $14, $F0, $09, $00, 0, $10, $2F, $14, $00, $FF  ; 278 TDOWNC SCREEN 4 CLOC $142F CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B1
                db      0, 4, $2F, $15, $F0, $09, $00, 0, $10, $2F, $15, $00, $FF  ; 279 TDOWNC SCREEN 4 CLOC $152F CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B9
                db      0, 4, $28, $00, $F0, $09, $00, 0, $10, $28, $00, $00, $FF  ; 280 TUPC SCREEN 4 CLOC $0028 CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B9
                db      0, 4, $28, $10, $F0, $09, $00, 0, $10, $28, $10, $00, $FF  ; 281 TUPC SCREEN 4 CLOC $1028 CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B9
                db      0, 4, $28, $11, $F0, $09, $00, 0, $10, $28, $11, $00, $FF  ; 282 TUPC SCREEN 4 CLOC $1128 CMASK $F0 GRPCGP, MLTCGP $1000
                dw      $00B1
                db      0, 4, $2F, $05, $F0, $09, $00, 0, $10, $2F, $05, $02, $FF  ; 283 TDOWNC SCREEN 4 CLOC $052F CMASK $F0 GRPCGP $1000
                dw      $00B1
                db      0, 4, $2F, $15, $F0, $09, $00, 0, $10, $2F, $15, $02, $FF  ; 284 TDOWNC SCREEN 4 CLOC $152F CMASK $F0 GRPCGP $1000
                dw      $00B9
                db      0, 4, $28, $00, $F0, $09, $00, 0, $10, $28, $00, $02, $FF  ; 285 TUPC SCREEN 4 CLOC $0028 CMASK $F0 GRPCGP $1000
                dw      $00B9
                db      0, 4, $28, $10, $F0, $09, $00, 0, $10, $28, $10, $02, $FF  ; 286 TUPC SCREEN 4 CLOC $1028 CMASK $F0 GRPCGP $1000
                dw      $00B1
                db      0, 4, $2F, $05, $F0, $09, $00, 0, $10, $2F, $05, $04, $FF  ; 287 TDOWNC SCREEN 4 CLOC $052F CMASK $F0 MLTCGP $1000
                dw      $00B1
                db      0, 4, $2F, $15, $F0, $09, $00, 0, $10, $2F, $15, $04, $FF  ; 288 TDOWNC SCREEN 4 CLOC $152F CMASK $F0 MLTCGP $1000
                dw      $00B9
                db      0, 4, $28, $00, $F0, $09, $00, 0, $10, $28, $00, $04, $FF  ; 289 TUPC SCREEN 4 CLOC $0028 CMASK $F0 MLTCGP $1000
                dw      $00B9
                db      0, 4, $28, $10, $F0, $09, $00, 0, $10, $28, $10, $04, $FF  ; 290 TUPC SCREEN 4 CLOC $1028 CMASK $F0 MLTCGP $1000
                dw      $00FC
                db      1, 4, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 291 main RIGHTC SCREEN 4 CLOC $022C CMASK $10
                dw      $00FF
                db      1, 4, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 292 main LEFTC SCREEN 4 CLOC $022C CMASK $10
                dw      $0108
                db      1, 4, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 293 main DOWNC SCREEN 4 CLOC $022C CMASK $10
                dw      $0102
                db      1, 4, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 294 main UPC SCREEN 4 CLOC $022C CMASK $10
                dw      $010B
                db      1, 4, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 295 main TDOWNC SCREEN 4 CLOC $022C CMASK $10
                dw      $0105
                db      1, 4, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 296 main TUPC SCREEN 4 CLOC $022C CMASK $10
                dw      $0120
                db      1, 4, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $D7  ; 297 main SETC SCREEN 4 CLOC $022C CMASK $10 ATRBYT $09 LOGOPR $00
                dw      $011D
                db      1, 4, $2C, $02, $10, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 298 main READC SCREEN 4 CLOC $022C CMASK $10
                dw      $011D
                db      1, 4, $2C, $02, $80, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 299 main READC SCREEN 4 CLOC $022C CMASK $80
                dw      $011D
                db      1, 4, $2C, $02, $20, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 300 main READC SCREEN 4 CLOC $022C CMASK $20
                dw      $011D
                db      1, 4, $2C, $02, $01, $09, $00, 0, $00, $2C, $02, $00, $FF  ; 301 main READC SCREEN 4 CLOC $022C CMASK $01
                dw      $0095
                db      0, 5, $0A, $00, $14, $09, $00, 0, $00, $05, $0A, $00, $00  ; 302 READC SCREEN 5 CLOC $000A CMASK $14
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $00, 0, $00, $05, $0A, $00, $FF  ; 303 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 5, $0B, $00, $14, $09, $00, 0, $00, $05, $0A, $00, $00  ; 304 READC SCREEN 5 CLOC $000B CMASK $14
                dw      $009D
                db      0, 5, $0B, $00, $14, $09, $00, 0, $00, $05, $0A, $00, $FF  ; 305 SETC SCREEN 5 CLOC $000B CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 5, $2C, $01, $14, $09, $00, 0, $00, $16, $0A, $00, $00  ; 306 READC SCREEN 5 CLOC $012C CMASK $14
                dw      $009D
                db      0, 5, $2C, $01, $14, $09, $00, 0, $00, $16, $0A, $00, $FF  ; 307 SETC SCREEN 5 CLOC $012C CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $009D
                db      0, 5, $0A, $00, $14, $1A, $00, 0, $00, $05, $0A, $00, $FF  ; 308 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $1A LOGOPR $00
                dw      $009D
                db      0, 5, $0A, $00, $14, $FF, $00, 0, $00, $05, $0A, $00, $FF  ; 309 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $FF LOGOPR $00
                dw      $009D
                db      0, 5, $0A, $00, $FA, $09, $00, 0, $00, $05, $7D, $00, $FF  ; 310 SETC SCREEN 5 CLOC $000A CMASK $FA ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 5, $0A, $00, $FA, $09, $00, 0, $00, $05, $7D, $00, $00  ; 311 READC SCREEN 5 CLOC $000A CMASK $FA
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $00, 1, $00, $05, $8A, $00, $FF  ; 312 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $00 ACPAGE 1
                dw      $0095
                db      0, 5, $0A, $00, $14, $09, $00, 1, $00, $05, $8A, $00, $00  ; 313 READC SCREEN 5 CLOC $000A CMASK $14 ACPAGE 1
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $00, 3, $00, $05, $8A, $01, $FF  ; 314 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $00 ACPAGE 3
                dw      $0095
                db      0, 5, $0A, $00, $14, $09, $00, 3, $00, $05, $8A, $01, $00  ; 315 READC SCREEN 5 CLOC $000A CMASK $14 ACPAGE 3
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $01, 0, $00, $05, $0A, $00, $FF  ; 316 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $01
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $02, 0, $00, $05, $0A, $00, $FF  ; 317 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $02
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $03, 0, $00, $05, $0A, $00, $FF  ; 318 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $03
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $04, 0, $00, $05, $0A, $00, $FF  ; 319 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $04
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $05, 0, $00, $05, $0A, $00, $FF  ; 320 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $05
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $06, 0, $00, $05, $0A, $00, $FF  ; 321 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $06
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $07, 0, $00, $05, $0A, $00, $FF  ; 322 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $07
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $08, 0, $00, $05, $0A, $00, $FF  ; 323 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $08
                dw      $009D
                db      0, 5, $0A, $00, $14, $00, $08, 0, $00, $05, $0A, $00, $FF  ; 324 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $00 LOGOPR $08
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $09, 0, $00, $05, $0A, $00, $FF  ; 325 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $09
                dw      $009D
                db      0, 5, $0A, $00, $14, $00, $09, 0, $00, $05, $0A, $00, $FF  ; 326 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $00 LOGOPR $09
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $0A, 0, $00, $05, $0A, $00, $FF  ; 327 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $0A
                dw      $009D
                db      0, 5, $0A, $00, $14, $00, $0A, 0, $00, $05, $0A, $00, $FF  ; 328 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $00 LOGOPR $0A
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $0B, 0, $00, $05, $0A, $00, $FF  ; 329 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $0B
                dw      $009D
                db      0, 5, $0A, $00, $14, $00, $0B, 0, $00, $05, $0A, $00, $FF  ; 330 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $00 LOGOPR $0B
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $0C, 0, $00, $05, $0A, $00, $FF  ; 331 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $0C
                dw      $009D
                db      0, 5, $0A, $00, $14, $00, $0C, 0, $00, $05, $0A, $00, $FF  ; 332 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $00 LOGOPR $0C
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $0D, 0, $00, $05, $0A, $00, $FF  ; 333 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $0D
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $0E, 0, $00, $05, $0A, $00, $FF  ; 334 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $0E
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $0F, 0, $00, $05, $0A, $00, $FF  ; 335 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $0F
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $10, 0, $00, $05, $0A, $00, $FF  ; 336 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $10
                dw      $009D
                db      0, 5, $0A, $00, $14, $09, $F3, 0, $00, $05, $0A, $00, $FF  ; 337 SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $F3
                dw      $0120
                db      1, 5, $0A, $00, $14, $09, $00, 0, $00, $05, $0A, $00, $FF  ; 338 main SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $0120
                db      1, 5, $0A, $00, $14, $09, $03, 0, $00, $05, $0A, $00, $FF  ; 339 main SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $03
                dw      $0120
                db      1, 5, $0A, $00, $14, $09, $00, 1, $00, $05, $8A, $00, $FF  ; 340 main SETC SCREEN 5 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $00 ACPAGE 1
                dw      $011D
                db      1, 5, $0A, $00, $14, $09, $00, 0, $00, $05, $0A, $00, $00  ; 341 main READC SCREEN 5 CLOC $000A CMASK $14
                dw      $011D
                db      1, 5, $0B, $00, $14, $09, $00, 1, $00, $05, $8A, $00, $00  ; 342 main READC SCREEN 5 CLOC $000B CMASK $14 ACPAGE 1
                dw      $00B1
                db      0, 5, $0A, $00, $D5, $09, $00, 0, $00, $00, $00, $00, $DF  ; 343 TDOWNC SCREEN 5 CLOC $000A CMASK $D5
                dw      $00B1
                db      0, 5, $0A, $00, $E0, $09, $00, 0, $00, $00, $00, $00, $DF  ; 344 TDOWNC SCREEN 5 CLOC $000A CMASK $E0
                dw      $00B1
                db      0, 5, $0A, $00, $E8, $09, $00, 0, $00, $00, $00, $00, $DF  ; 345 TDOWNC SCREEN 5 CLOC $000A CMASK $E8
                dw      $00B1
                db      0, 5, $0A, $00, $F0, $09, $00, 0, $00, $00, $00, $00, $DF  ; 346 TDOWNC SCREEN 5 CLOC $000A CMASK $F0
                dw      $00B1
                db      0, 5, $0A, $00, $FE, $09, $00, 0, $00, $00, $00, $00, $DF  ; 347 TDOWNC SCREEN 5 CLOC $000A CMASK $FE
                dw      $00B1
                db      0, 5, $0A, $00, $FF, $09, $00, 0, $00, $00, $00, $00, $DF  ; 348 TDOWNC SCREEN 5 CLOC $000A CMASK $FF
                dw      $00B9
                db      0, 5, $0A, $00, $00, $09, $00, 0, $00, $00, $00, $00, $FF  ; 349 TUPC SCREEN 5 CLOC $000A CMASK $00
                dw      $00B9
                db      0, 5, $0A, $00, $01, $09, $00, 0, $00, $00, $00, $00, $FF  ; 350 TUPC SCREEN 5 CLOC $000A CMASK $01
                dw      $00B9
                db      0, 5, $0A, $00, $FF, $09, $00, 0, $00, $00, $00, $00, $FF  ; 351 TUPC SCREEN 5 CLOC $000A CMASK $FF
                dw      $00FC
                db      1, 5, $0A, $00, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 352 main RIGHTC SCREEN 5 CLOC $000A CMASK $14
                dw      $00FC
                db      1, 5, $0A, $00, $D3, $09, $00, 0, $00, $00, $00, $00, $FF  ; 353 main RIGHTC SCREEN 5 CLOC $000A CMASK $D3
                dw      $00FF
                db      1, 5, $0A, $00, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 354 main LEFTC SCREEN 5 CLOC $000A CMASK $14
                dw      $00FF
                db      1, 5, $0A, $00, $D3, $09, $00, 0, $00, $00, $00, $00, $FF  ; 355 main LEFTC SCREEN 5 CLOC $000A CMASK $D3
                dw      $0108
                db      1, 5, $0A, $00, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 356 main DOWNC SCREEN 5 CLOC $000A CMASK $14
                dw      $0108
                db      1, 5, $0A, $00, $D3, $09, $00, 0, $00, $00, $00, $00, $FF  ; 357 main DOWNC SCREEN 5 CLOC $000A CMASK $D3
                dw      $0102
                db      1, 5, $0A, $00, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 358 main UPC SCREEN 5 CLOC $000A CMASK $14
                dw      $0102
                db      1, 5, $0A, $00, $D3, $09, $00, 0, $00, $00, $00, $00, $FF  ; 359 main UPC SCREEN 5 CLOC $000A CMASK $D3
                dw      $010B
                db      1, 5, $0A, $00, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 360 main TDOWNC SCREEN 5 CLOC $000A CMASK $14
                dw      $010B
                db      1, 5, $0A, $00, $D3, $09, $00, 0, $00, $00, $00, $00, $FF  ; 361 main TDOWNC SCREEN 5 CLOC $000A CMASK $D3
                dw      $010B
                db      1, 5, $0A, $00, $FF, $09, $00, 0, $00, $00, $00, $00, $DF  ; 362 main TDOWNC SCREEN 5 CLOC $000A CMASK $FF
                dw      $0105
                db      1, 5, $0A, $00, $00, $09, $00, 0, $00, $00, $00, $00, $FF  ; 363 main TUPC SCREEN 5 CLOC $000A CMASK $00
                dw      $0105
                db      1, 5, $0A, $00, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 364 main TUPC SCREEN 5 CLOC $000A CMASK $14
                dw      $0095
                db      0, 6, $08, $00, $14, $09, $00, 0, $00, $02, $0A, $00, $00  ; 365 READC SCREEN 6 CLOC $0008 CMASK $14
                dw      $009D
                db      0, 6, $08, $00, $14, $09, $00, 0, $00, $02, $0A, $00, $FF  ; 366 SETC SCREEN 6 CLOC $0008 CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 6, $09, $00, $14, $09, $00, 0, $00, $02, $0A, $00, $00  ; 367 READC SCREEN 6 CLOC $0009 CMASK $14
                dw      $009D
                db      0, 6, $09, $00, $14, $09, $00, 0, $00, $02, $0A, $00, $FF  ; 368 SETC SCREEN 6 CLOC $0009 CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 6, $0A, $00, $14, $09, $00, 0, $00, $02, $0A, $00, $00  ; 369 READC SCREEN 6 CLOC $000A CMASK $14
                dw      $009D
                db      0, 6, $0A, $00, $14, $09, $00, 0, $00, $02, $0A, $00, $FF  ; 370 SETC SCREEN 6 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 6, $FF, $01, $14, $09, $00, 0, $00, $7F, $0A, $00, $00  ; 371 READC SCREEN 6 CLOC $01FF CMASK $14
                dw      $009D
                db      0, 6, $FF, $01, $14, $09, $00, 0, $00, $7F, $0A, $00, $FF  ; 372 SETC SCREEN 6 CLOC $01FF CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $009D
                db      0, 6, $08, $00, $14, $1A, $00, 0, $00, $02, $0A, $00, $FF  ; 373 SETC SCREEN 6 CLOC $0008 CMASK $14 ATRBYT $1A LOGOPR $00
                dw      $009D
                db      0, 6, $08, $00, $14, $FF, $00, 0, $00, $02, $0A, $00, $FF  ; 374 SETC SCREEN 6 CLOC $0008 CMASK $14 ATRBYT $FF LOGOPR $00
                dw      $009D
                db      0, 6, $08, $00, $FA, $09, $00, 0, $00, $02, $7D, $00, $FF  ; 375 SETC SCREEN 6 CLOC $0008 CMASK $FA ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 6, $08, $00, $FA, $09, $00, 0, $00, $02, $7D, $00, $00  ; 376 READC SCREEN 6 CLOC $0008 CMASK $FA
                dw      $009D
                db      0, 6, $08, $00, $14, $09, $00, 1, $00, $02, $8A, $00, $FF  ; 377 SETC SCREEN 6 CLOC $0008 CMASK $14 ATRBYT $09 LOGOPR $00 ACPAGE 1
                dw      $0095
                db      0, 6, $08, $00, $14, $09, $00, 1, $00, $02, $8A, $00, $00  ; 378 READC SCREEN 6 CLOC $0008 CMASK $14 ACPAGE 1
                dw      $009D
                db      0, 6, $08, $00, $14, $09, $00, 3, $00, $02, $8A, $01, $FF  ; 379 SETC SCREEN 6 CLOC $0008 CMASK $14 ATRBYT $09 LOGOPR $00 ACPAGE 3
                dw      $0095
                db      0, 6, $08, $00, $14, $09, $00, 3, $00, $02, $8A, $01, $00  ; 380 READC SCREEN 6 CLOC $0008 CMASK $14 ACPAGE 3
                dw      $009D
                db      0, 6, $08, $00, $14, $01, $02, 0, $00, $02, $0A, $00, $FF  ; 381 SETC SCREEN 6 CLOC $0008 CMASK $14 ATRBYT $01 LOGOPR $02
                dw      $0095
                db      0, 7, $2C, $01, $14, $09, $00, 0, $00, $96, $14, $00, $00  ; 382 READC SCREEN 7 CLOC $012C CMASK $14
                dw      $009D
                db      0, 7, $2C, $01, $14, $09, $00, 0, $00, $96, $14, $00, $FF  ; 383 SETC SCREEN 7 CLOC $012C CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 7, $2D, $01, $14, $09, $00, 0, $00, $96, $14, $00, $00  ; 384 READC SCREEN 7 CLOC $012D CMASK $14
                dw      $009D
                db      0, 7, $2D, $01, $14, $09, $00, 0, $00, $96, $14, $00, $FF  ; 385 SETC SCREEN 7 CLOC $012D CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 7, $58, $02, $14, $09, $00, 0, $00, $2C, $14, $00, $00  ; 386 READC SCREEN 7 CLOC $0258 CMASK $14
                dw      $009D
                db      0, 7, $58, $02, $14, $09, $00, 0, $00, $2C, $14, $00, $FF  ; 387 SETC SCREEN 7 CLOC $0258 CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $009D
                db      0, 7, $2C, $01, $14, $1A, $00, 0, $00, $96, $14, $00, $FF  ; 388 SETC SCREEN 7 CLOC $012C CMASK $14 ATRBYT $1A LOGOPR $00
                dw      $009D
                db      0, 7, $2C, $01, $14, $FF, $00, 0, $00, $96, $14, $00, $FF  ; 389 SETC SCREEN 7 CLOC $012C CMASK $14 ATRBYT $FF LOGOPR $00
                dw      $009D
                db      0, 7, $2C, $01, $FA, $09, $00, 0, $00, $96, $FA, $00, $FF  ; 390 SETC SCREEN 7 CLOC $012C CMASK $FA ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 7, $2C, $01, $FA, $09, $00, 0, $00, $96, $FA, $00, $00  ; 391 READC SCREEN 7 CLOC $012C CMASK $FA
                dw      $009D
                db      0, 7, $2C, $01, $14, $09, $00, 1, $00, $96, $14, $01, $FF  ; 392 SETC SCREEN 7 CLOC $012C CMASK $14 ATRBYT $09 LOGOPR $00 ACPAGE 1
                dw      $0095
                db      0, 7, $2C, $01, $14, $09, $00, 1, $00, $96, $14, $01, $00  ; 393 READC SCREEN 7 CLOC $012C CMASK $14 ACPAGE 1
                dw      $009D
                db      0, 7, $2C, $01, $14, $09, $01, 0, $00, $96, $14, $00, $FF  ; 394 SETC SCREEN 7 CLOC $012C CMASK $14 ATRBYT $09 LOGOPR $01
                dw      $00A5
                db      0, 7, $2C, $02, $F0, $09, $00, 0, $00, $00, $00, $00, $FF  ; 395 RIGHTC SCREEN 7 CLOC $022C CMASK $F0
                dw      $00A5
                db      0, 7, $2C, $02, $0F, $09, $00, 0, $00, $00, $00, $00, $FF  ; 396 RIGHTC SCREEN 7 CLOC $022C CMASK $0F
                dw      $00AD
                db      0, 7, $2C, $02, $F0, $09, $00, 0, $00, $00, $00, $00, $FF  ; 397 LEFTC SCREEN 7 CLOC $022C CMASK $F0
                dw      $00AD
                db      0, 7, $2C, $02, $0F, $09, $00, 0, $00, $00, $00, $00, $FF  ; 398 LEFTC SCREEN 7 CLOC $022C CMASK $0F
                dw      $00A1
                db      0, 7, $2C, $02, $F0, $09, $00, 0, $00, $00, $00, $00, $FF  ; 399 TRIGHT SCREEN 7 CLOC $022C CMASK $F0
                dw      $00A1
                db      0, 7, $2C, $02, $0F, $09, $00, 0, $00, $00, $00, $00, $FF  ; 400 TRIGHT SCREEN 7 CLOC $022C CMASK $0F
                dw      $00A9
                db      0, 7, $2C, $02, $F0, $09, $00, 0, $00, $00, $00, $00, $FF  ; 401 TLEFTC SCREEN 7 CLOC $022C CMASK $F0
                dw      $00A9
                db      0, 7, $2C, $02, $0F, $09, $00, 0, $00, $00, $00, $00, $FF  ; 402 TLEFTC SCREEN 7 CLOC $022C CMASK $0F
                dw      $00B5
                db      0, 7, $2C, $02, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 403 DOWNC SCREEN 7 CLOC $022C CMASK $14
                dw      $00B5
                db      0, 7, $2F, $02, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 404 DOWNC SCREEN 7 CLOC $022F CMASK $14
                dw      $00B5
                db      0, 7, $2F, $07, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 405 DOWNC SCREEN 7 CLOC $072F CMASK $14
                dw      $00BD
                db      0, 7, $2C, $02, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 406 UPC SCREEN 7 CLOC $022C CMASK $14
                dw      $00BD
                db      0, 7, $28, $02, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 407 UPC SCREEN 7 CLOC $0228 CMASK $14
                dw      $00BD
                db      0, 7, $00, $00, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 408 UPC SCREEN 7 CLOC $0000 CMASK $14
                dw      $00B1
                db      0, 7, $2F, $00, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 409 TDOWNC SCREEN 7 CLOC $002F CMASK $14
                dw      $00B1
                db      0, 7, $2F, $04, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 410 TDOWNC SCREEN 7 CLOC $042F CMASK $14
                dw      $00B1
                db      0, 7, $FF, $04, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 411 TDOWNC SCREEN 7 CLOC $04FF CMASK $14
                dw      $00B1
                db      0, 7, $2E, $05, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 412 TDOWNC SCREEN 7 CLOC $052E CMASK $14
                dw      $00B1
                db      0, 7, $2F, $05, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 413 TDOWNC SCREEN 7 CLOC $052F CMASK $14
                dw      $00B1
                db      0, 7, $FF, $05, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 414 TDOWNC SCREEN 7 CLOC $05FF CMASK $14
                dw      $00B1
                db      0, 7, $2F, $06, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 415 TDOWNC SCREEN 7 CLOC $062F CMASK $14
                dw      $00B1
                db      0, 7, $2F, $17, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 416 TDOWNC SCREEN 7 CLOC $172F CMASK $14
                dw      $00B1
                db      0, 7, $2F, $08, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 417 TDOWNC SCREEN 7 CLOC $082F CMASK $14
                dw      $00B1
                db      0, 7, $2F, $80, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 418 TDOWNC SCREEN 7 CLOC $802F CMASK $14
                dw      $00B1
                db      0, 7, $2F, $FF, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 419 TDOWNC SCREEN 7 CLOC $FF2F CMASK $14
                dw      $00B9
                db      0, 7, $28, $00, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 420 TUPC SCREEN 7 CLOC $0028 CMASK $14
                dw      $00B9
                db      0, 7, $00, $00, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 421 TUPC SCREEN 7 CLOC $0000 CMASK $14
                dw      $00B9
                db      0, 7, $01, $00, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 422 TUPC SCREEN 7 CLOC $0001 CMASK $14
                dw      $00B9
                db      0, 7, $F8, $00, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 423 TUPC SCREEN 7 CLOC $00F8 CMASK $14
                dw      $00B9
                db      0, 7, $00, $01, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 424 TUPC SCREEN 7 CLOC $0100 CMASK $14
                dw      $00B9
                db      0, 7, $28, $01, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 425 TUPC SCREEN 7 CLOC $0128 CMASK $14
                dw      $00B9
                db      0, 7, $00, $10, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 426 TUPC SCREEN 7 CLOC $1000 CMASK $14
                dw      $00B9
                db      0, 7, $00, $80, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 427 TUPC SCREEN 7 CLOC $8000 CMASK $14
                dw      $00B9
                db      0, 7, $28, $FF, $14, $09, $00, 0, $00, $00, $00, $00, $FF  ; 428 TUPC SCREEN 7 CLOC $FF28 CMASK $14
                dw      $0095
                db      0, 8, $0A, $00, $14, $09, $00, 0, $00, $0A, $14, $00, $00  ; 429 READC SCREEN 8 CLOC $000A CMASK $14
                dw      $009D
                db      0, 8, $0A, $00, $14, $09, $00, 0, $00, $0A, $14, $00, $FF  ; 430 SETC SCREEN 8 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 8, $2C, $01, $14, $09, $00, 0, $00, $2C, $14, $00, $00  ; 431 READC SCREEN 8 CLOC $012C CMASK $14
                dw      $009D
                db      0, 8, $2C, $01, $14, $09, $00, 0, $00, $2C, $14, $00, $FF  ; 432 SETC SCREEN 8 CLOC $012C CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $009D
                db      0, 8, $0A, $00, $14, $1A, $00, 0, $00, $0A, $14, $00, $FF  ; 433 SETC SCREEN 8 CLOC $000A CMASK $14 ATRBYT $1A LOGOPR $00
                dw      $009D
                db      0, 8, $0A, $00, $14, $FF, $00, 0, $00, $0A, $14, $00, $FF  ; 434 SETC SCREEN 8 CLOC $000A CMASK $14 ATRBYT $FF LOGOPR $00
                dw      $009D
                db      0, 8, $0A, $00, $FA, $09, $00, 0, $00, $0A, $FA, $00, $FF  ; 435 SETC SCREEN 8 CLOC $000A CMASK $FA ATRBYT $09 LOGOPR $00
                dw      $0095
                db      0, 8, $0A, $00, $FA, $09, $00, 0, $00, $0A, $FA, $00, $00  ; 436 READC SCREEN 8 CLOC $000A CMASK $FA
                dw      $009D
                db      0, 8, $0A, $00, $14, $09, $00, 1, $00, $0A, $14, $01, $FF  ; 437 SETC SCREEN 8 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $00 ACPAGE 1
                dw      $0095
                db      0, 8, $0A, $00, $14, $09, $00, 1, $00, $0A, $14, $01, $00  ; 438 READC SCREEN 8 CLOC $000A CMASK $14 ACPAGE 1
                dw      $009D
                db      0, 8, $0A, $00, $14, $5A, $03, 0, $00, $0A, $14, $00, $FF  ; 439 SETC SCREEN 8 CLOC $000A CMASK $14 ATRBYT $5A LOGOPR $03
                dw      $0120
                db      1, 8, $0A, $00, $14, $09, $00, 0, $00, $0A, $14, $00, $FF  ; 440 main SETC SCREEN 8 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $00
                dw      $0120
                db      1, 8, $0A, $00, $14, $09, $03, 0, $00, $0A, $14, $00, $FF  ; 441 main SETC SCREEN 8 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $03
                dw      $0120
                db      1, 8, $0A, $00, $14, $09, $00, 1, $00, $0A, $14, $01, $FF  ; 442 main SETC SCREEN 8 CLOC $000A CMASK $14 ATRBYT $09 LOGOPR $00 ACPAGE 1
                dw      $011D
                db      1, 8, $0A, $00, $14, $09, $00, 0, $00, $0A, $14, $00, $00  ; 443 main READC SCREEN 8 CLOC $000A CMASK $14
                dw      $011D
                db      1, 8, $0B, $00, $14, $09, $00, 1, $00, $0B, $14, $01, $00  ; 444 main READC SCREEN 8 CLOC $000B CMASK $14 ACPAGE 1
                db      0

                ds      $8000 - $, $FF
