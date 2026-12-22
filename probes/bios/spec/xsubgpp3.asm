; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSUBGPP3 -- docs/msx2/sub/GRPPRT.md: the sub-ROM's GRPPRT ($0089) through EXTROM with a font of the probe's own (CGPNT
; points into this cartridge), so that the pixels compare from machine to machine: the colours' width, LOGOPR, the
; right and bottom edges in 212 and 192 lines, control codes, the page, SCREEN 2-4.
; Each case (the table `cases`: SCRMOD, GRPACX, GRPACY, one or two characters (0: no second), FORCLR, BAKCLR, LOGOPR,
; ACPAGE, 1 = 192 lines, the window's first byte and row): CHGMOD; the window := $5A; ATRBYT $0A, GXPOS and GYPOS 100,
; GRPHED 0; the call with interrupts off, garbage in the registers.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count; per case a 112-byte record from +2:
;   +0 the case, +1 A XOR the character, +2 0 if BC, DE and HL are kept, +3 IFF2 (read twice), +4 GRPACX, +6 GRPACY,
;   +8 ATRBYT, +9 GRPHED, +10 GXPOS, +12 GYPOS, +14 0, +16 the window: 12 rows of 8 bytes (in SCREEN 2-4 a row is 128
;   bytes too).
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsubgpp3.asm --row msx2all
;
; CLEAN-ROOM: 100% own code and font; published BIOS entries and work-area cells, the VDP's published ports.
;
; @cap C000
; @caplen 1700
; @timeout 120

CHGMOD  equ     $005F
EXTROM  equ     $015F
FORCLR  equ     $F3E9
BAKCLR  equ     $F3EA
ATRBYT  equ     $F3F2
CGPNT   equ     $F91F
ACPAGE  equ     $FAF6
LOGOPR  equ     $FB02
GRPHED  equ     $FCA6
GXPOS   equ     $FCB3
GRPACX  equ     $FCB7
RG9SAV  equ     $FFE8
DONE    equ     $C000
CAP     equ     $C001
ptr     equ     $E904
tp      equ     $E906
cidx    equ     $E908
rA      equ     $E909
rIFF    equ     $E90A
rKEEP   equ     $E90B
slot    equ     $E90C
cur     equ     $E920                   ; the case: 15 bytes

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $16FF
                ld      (hl), 0
                ldir
                ; this cartridge's slot
                in      a, ($A8)
                rrca
                rrca
                and     3
                ld      c, a
                ld      b, 0
                ld      hl, $FCC1
                add     hl, bc
                ld      a, (hl)
                and     $80
                jr      z, i_slot
                or      c
                ld      c, a
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      a, (hl)
                and     $0C
i_slot:
                or      c
                ld      (slot), a
                ld      hl, CAP+2
                ld      (ptr), hl
                ld      hl, cases
                ld      (tp), hl
                xor     a
                ld      (cidx), a
c_next:
                ld      hl, (tp)
                ld      a, (hl)
                inc     a
                jp      z, finish
                ld      de, cur
                ld      bc, 15
                ldir
                ld      (tp), hl
                ld      a, (cur)
                call    CHGMOD
                di
                ld      a, (cur+11)
                or      a
                jr      z, c_lines
                ld      a, (RG9SAV)
                and     $7F
                ld      (RG9SAV), a
                out     ($99), a
                ld      a, $89
                out     ($99), a
c_lines:
                ld      c, $40
                call    window
                ld      a, (slot)
                ld      (CGPNT), a
                ld      hl, font
                ld      (CGPNT+1), hl
                ld      hl, 100
                ld      (GXPOS), hl
                ld      (GXPOS+2), hl
                ld      hl, (cur+1)
                ld      (GRPACX), hl
                ld      hl, (cur+3)
                ld      (GRPACX+2), hl
                ld      a, (cur+7)
                ld      (FORCLR), a
                ld      a, (cur+8)
                ld      (BAKCLR), a
                ld      a, (cur+9)
                ld      (LOGOPR), a
                ld      a, (cur+10)
                ld      (ACPAGE), a
                ld      a, $0A
                ld      (ATRBYT), a
                xor     a
                ld      (GRPHED), a
                ld      a, (cur+5)
                call    print
                ld      a, (cur+6)
                or      a
                call    nz, print
                ld      de, (ptr)
                ld      a, (cidx)
                ld      (de), a
                inc     de
                ld      a, (rA)
                ld      (de), a
                inc     de
                ld      a, (rKEEP)
                ld      (de), a
                inc     de
                ld      a, (rIFF)
                ld      (de), a
                inc     de
                ld      hl, GRPACX
                ld      bc, 4
                ldir
                ld      a, (ATRBYT)
                ld      (de), a
                inc     de
                ld      a, (GRPHED)
                ld      (de), a
                inc     de
                ld      hl, GXPOS
                ld      bc, 4
                ldir
                inc     de
                inc     de
                ld      c, 0
                call    window
                ld      (ptr), de
                ld      hl, cidx
                inc     (hl)
                ld      a, (hl)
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

; the call with the character A
print:
                push    af
                ld      bc, $B1C2
                ld      de, $D1E2
                ld      hl, $4A5B
                ld      ix, $0089
                call    EXTROM
                push    hl
                push    de
                push    bc
                ld      c, a
                ld      a, i
                jp      pe, p_on                ; IFF2 set; a 0 is read again, as an
                ld      a, i                    ; interrupt taken during LD A,I reads 0
                jp      pe, p_on
                xor     a
                jr      p_iff
p_on:
                ld      a, 1
p_iff:
                di
                ld      (rIFF), a
                ld      a, c
                ld      (rA), a
                xor     a
                ld      (rKEEP), a
                pop     hl
                ld      bc, $B1C2
                call    p_cmp
                pop     hl
                ld      bc, $D1E2
                call    p_cmp
                pop     hl
                ld      bc, $4A5B
                call    p_cmp
                pop     bc
                ld      a, (rA)
                xor     b
                ld      (rA), a
                ret
p_cmp:
                or      a
                sbc     hl, bc
                ret     z
                ld      a, 1
                ld      (rKEEP), a
                ret

; the window: 12 rows of 8 bytes; C $40: := $5A, C 0: read to DE, once the VDP is ready
window:
                ld      a, 2
                out     ($99), a
                ld      a, $8F
                out     ($99), a
w_ce:
                in      a, ($99)
                rrca
                jr      c, w_ce
                xor     a
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                ld      hl, (cur+13)            ; the row, 9 bits
                ld      b, 12
w_row:
                push    bc
                push    hl
                ld      a, (cur)
                cp      7
                jr      nc, w_wide
                srl     h                       ; x 128
                ld      h, l
                ld      l, 0
                rr      h
                rr      l
                jr      w_addr
w_wide:
                ld      h, l                    ; x 256
                ld      l, 0
w_addr:
                ld      a, (cur+12)
                add     a, l
                ld      l, a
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
                ld      b, 8
w_b:
                ld      a, c
                or      a
                jr      z, w_rd
                ld      a, $5A
                out     ($98), a
                jr      w_nx
w_rd:
                in      a, ($98)
                ld      (de), a
                inc     de
w_nx:
                djnz    w_b
                pop     hl
                inc     hl
                pop     bc
                djnz    w_row
                ret

cases:
                db      5                       ; 0 SCREEN 5 (10,20)
                dw      $000A, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 4
                dw      19
                db      5                       ; 1 SCREEN 5 X 11
                dw      $000B, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 4
                dw      19
                db      6                       ; 2 SCREEN 6 (10,20), FORCLR 7
                dw      $000A, $0014
                db      $41, $00, $07, $01, $00, 0, 0, 0
                dw      19
                db      6                       ; 3 SCREEN 6 X 11
                dw      $000B, $0014
                db      $41, $00, $02, $01, $00, 0, 0, 0
                dw      19
                db      7                       ; 4 SCREEN 7 X 11
                dw      $000B, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 4
                dw      19
                db      8                       ; 5 SCREEN 8 FORCLR $C3
                dw      $000A, $0014
                db      $41, $00, $C3, $1C, $00, 0, 0, 10
                dw      19
                db      5                       ; 6 SCREEN 5 FORCLR $C3
                dw      $000A, $0014
                db      $41, $00, $C3, $1C, $00, 0, 0, 4
                dw      19
                db      5                       ; 7 LOGOPR 3
                dw      $000A, $0014
                db      $41, $00, $09, $02, $03, 0, 0, 4
                dw      19
                db      5                       ; 8 LOGOPR 8, BAKCLR 0
                dw      $000A, $0014
                db      $41, $00, $09, $00, $08, 0, 0, 4
                dw      19
                db      5                       ; 9 LOGOPR 8, FORCLR 0
                dw      $000A, $0014
                db      $41, $00, $00, $02, $08, 0, 0, 4
                dw      19
                db      5                       ; 10 LOGOPR $13
                dw      $000A, $0014
                db      $41, $00, $09, $02, $13, 0, 0, 4
                dw      19
                db      5                       ; 11 SCREEN 5 X 247
                dw      $00F7, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 120
                dw      19
                db      5                       ; 12 SCREEN 5 X 248
                dw      $00F8, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 120
                dw      19
                db      5                       ; 13 SCREEN 5 X 249
                dw      $00F9, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 120
                dw      19
                db      5                       ; 14 SCREEN 5 X 255
                dw      $00FF, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 120
                dw      19
                db      6                       ; 15 SCREEN 6 X 248
                dw      $00F8, $0014
                db      $41, $00, $02, $01, $00, 0, 0, 60
                dw      19
                db      6                       ; 16 SCREEN 6 X 503
                dw      $01F7, $0014
                db      $41, $00, $02, $01, $00, 0, 0, 120
                dw      19
                db      6                       ; 17 SCREEN 6 X 504
                dw      $01F8, $0014
                db      $41, $00, $02, $01, $00, 0, 0, 120
                dw      19
                db      6                       ; 18 SCREEN 6 X 506
                dw      $01FA, $0014
                db      $41, $00, $02, $01, $00, 0, 0, 120
                dw      19
                db      7                       ; 19 SCREEN 7 X 506
                dw      $01FA, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 248
                dw      19
                db      8                       ; 20 SCREEN 8 X 248
                dw      $00F8, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 248
                dw      19
                db      5                       ; 21 X 256
                dw      $0100, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 0
                dw      19
                db      5                       ; 22 X -3
                dw      $FFFD, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 0
                dw      19
                db      5                       ; 23 Y 212
                dw      $000A, $00D4
                db      $41, $00, $09, $02, $00, 0, 0, 4
                dw      211
                db      5                       ; 24 Y -3
                dw      $000A, $FFFD
                db      $41, $00, $09, $02, $00, 0, 0, 4
                dw      0
                db      5                       ; 25 Y 207
                dw      $000A, $00CF
                db      $41, $00, $09, $02, $00, 0, 0, 4
                dw      206
                db      5                       ; 26 (250,203)
                dw      $00FA, $00CB
                db      $41, $00, $09, $02, $00, 0, 0, 120
                dw      202
                db      5                       ; 27 (250,204)
                dw      $00FA, $00CC
                db      $41, $00, $09, $02, $00, 0, 0, 120
                dw      203
                db      5                       ; 28 CR at (10,20)
                dw      $000A, $0014
                db      $0D, $00, $09, $02, $00, 0, 0, 4
                dw      19
                db      5                       ; 29 CR at (10,204)
                dw      $000A, $00CC
                db      $0D, $00, $09, $02, $00, 0, 0, 4
                dw      203
                db      5                       ; 30 LF
                dw      $000A, $0014
                db      $0A, $00, $09, $02, $00, 0, 0, 4
                dw      19
                db      5                       ; 31 BS
                dw      $000A, $0014
                db      $08, $00, $09, $02, $00, 0, 0, 4
                dw      19
                db      5                       ; 32 $1F
                dw      $000A, $0014
                db      $1F, $00, $09, $02, $00, 0, 0, 4
                dw      19
                db      5                       ; 33 $7F
                dw      $000A, $0014
                db      $7F, $00, $09, $02, $00, 0, 0, 4
                dw      19
                db      5                       ; 34 $00
                dw      $000A, $0014
                db      $00, $00, $09, $02, $00, 0, 0, 4
                dw      19
                db      5                       ; 35 $01
                dw      $000A, $0014
                db      $01, $00, $09, $02, $00, 0, 0, 4
                dw      19
                db      5                       ; 36 $01 'A'
                dw      $000A, $0014
                db      $01, $41, $09, $02, $00, 0, 0, 4
                dw      19
                db      5                       ; 37 $01 $0D
                dw      $000A, $0014
                db      $01, $0D, $09, $02, $00, 0, 0, 4
                dw      19
                db      5                       ; 38 ACPAGE 1
                dw      $000A, $0014
                db      $41, $00, $09, $02, $00, 1, 0, 4
                dw      275
                db      5                       ; 39 192 lines, (250,183)
                dw      $00FA, $00B7
                db      $41, $00, $09, $02, $00, 0, 1, 120
                dw      182
                db      5                       ; 40 192 lines, (250,184)
                dw      $00FA, $00B8
                db      $41, $00, $09, $02, $00, 0, 1, 120
                dw      183
                db      5                       ; 41 192 lines, Y 187
                dw      $000A, $00BB
                db      $41, $00, $09, $02, $00, 0, 1, 4
                dw      186
                db      2                       ; 42 SCREEN 2
                dw      $000A, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 0
                dw      0
                db      2                       ; 43 SCREEN 2 X 250
                dw      $00FA, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 0
                dw      0
                db      2                       ; 44 SCREEN 2 CR
                dw      $000A, $0014
                db      $0D, $00, $09, $02, $00, 0, 0, 0
                dw      0
                db      3                       ; 45 SCREEN 3
                dw      $000A, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 0
                dw      0
                db      4                       ; 46 SCREEN 4
                dw      $000A, $0014
                db      $41, $00, $09, $02, $00, 0, 0, 0
                dw      0
                db      $FF

; the font: 256 glyphs of 8 rows, row r of glyph n = n x 37 + r x 91 + 53
font:
                db      $35, $90, $EB, $46, $A1, $FC, $57, $B2
                db      $5A, $B5, $10, $6B, $C6, $21, $7C, $D7
                db      $7F, $DA, $35, $90, $EB, $46, $A1, $FC
                db      $A4, $FF, $5A, $B5, $10, $6B, $C6, $21
                db      $C9, $24, $7F, $DA, $35, $90, $EB, $46
                db      $EE, $49, $A4, $FF, $5A, $B5, $10, $6B
                db      $13, $6E, $C9, $24, $7F, $DA, $35, $90
                db      $38, $93, $EE, $49, $A4, $FF, $5A, $B5
                db      $5D, $B8, $13, $6E, $C9, $24, $7F, $DA
                db      $82, $DD, $38, $93, $EE, $49, $A4, $FF
                db      $A7, $02, $5D, $B8, $13, $6E, $C9, $24
                db      $CC, $27, $82, $DD, $38, $93, $EE, $49
                db      $F1, $4C, $A7, $02, $5D, $B8, $13, $6E
                db      $16, $71, $CC, $27, $82, $DD, $38, $93
                db      $3B, $96, $F1, $4C, $A7, $02, $5D, $B8
                db      $60, $BB, $16, $71, $CC, $27, $82, $DD
                db      $85, $E0, $3B, $96, $F1, $4C, $A7, $02
                db      $AA, $05, $60, $BB, $16, $71, $CC, $27
                db      $CF, $2A, $85, $E0, $3B, $96, $F1, $4C
                db      $F4, $4F, $AA, $05, $60, $BB, $16, $71
                db      $19, $74, $CF, $2A, $85, $E0, $3B, $96
                db      $3E, $99, $F4, $4F, $AA, $05, $60, $BB
                db      $63, $BE, $19, $74, $CF, $2A, $85, $E0
                db      $88, $E3, $3E, $99, $F4, $4F, $AA, $05
                db      $AD, $08, $63, $BE, $19, $74, $CF, $2A
                db      $D2, $2D, $88, $E3, $3E, $99, $F4, $4F
                db      $F7, $52, $AD, $08, $63, $BE, $19, $74
                db      $1C, $77, $D2, $2D, $88, $E3, $3E, $99
                db      $41, $9C, $F7, $52, $AD, $08, $63, $BE
                db      $66, $C1, $1C, $77, $D2, $2D, $88, $E3
                db      $8B, $E6, $41, $9C, $F7, $52, $AD, $08
                db      $B0, $0B, $66, $C1, $1C, $77, $D2, $2D
                db      $D5, $30, $8B, $E6, $41, $9C, $F7, $52
                db      $FA, $55, $B0, $0B, $66, $C1, $1C, $77
                db      $1F, $7A, $D5, $30, $8B, $E6, $41, $9C
                db      $44, $9F, $FA, $55, $B0, $0B, $66, $C1
                db      $69, $C4, $1F, $7A, $D5, $30, $8B, $E6
                db      $8E, $E9, $44, $9F, $FA, $55, $B0, $0B
                db      $B3, $0E, $69, $C4, $1F, $7A, $D5, $30
                db      $D8, $33, $8E, $E9, $44, $9F, $FA, $55
                db      $FD, $58, $B3, $0E, $69, $C4, $1F, $7A
                db      $22, $7D, $D8, $33, $8E, $E9, $44, $9F
                db      $47, $A2, $FD, $58, $B3, $0E, $69, $C4
                db      $6C, $C7, $22, $7D, $D8, $33, $8E, $E9
                db      $91, $EC, $47, $A2, $FD, $58, $B3, $0E
                db      $B6, $11, $6C, $C7, $22, $7D, $D8, $33
                db      $DB, $36, $91, $EC, $47, $A2, $FD, $58
                db      $00, $5B, $B6, $11, $6C, $C7, $22, $7D
                db      $25, $80, $DB, $36, $91, $EC, $47, $A2
                db      $4A, $A5, $00, $5B, $B6, $11, $6C, $C7
                db      $6F, $CA, $25, $80, $DB, $36, $91, $EC
                db      $94, $EF, $4A, $A5, $00, $5B, $B6, $11
                db      $B9, $14, $6F, $CA, $25, $80, $DB, $36
                db      $DE, $39, $94, $EF, $4A, $A5, $00, $5B
                db      $03, $5E, $B9, $14, $6F, $CA, $25, $80
                db      $28, $83, $DE, $39, $94, $EF, $4A, $A5
                db      $4D, $A8, $03, $5E, $B9, $14, $6F, $CA
                db      $72, $CD, $28, $83, $DE, $39, $94, $EF
                db      $97, $F2, $4D, $A8, $03, $5E, $B9, $14
                db      $BC, $17, $72, $CD, $28, $83, $DE, $39
                db      $E1, $3C, $97, $F2, $4D, $A8, $03, $5E
                db      $06, $61, $BC, $17, $72, $CD, $28, $83
                db      $2B, $86, $E1, $3C, $97, $F2, $4D, $A8
                db      $50, $AB, $06, $61, $BC, $17, $72, $CD
                db      $75, $D0, $2B, $86, $E1, $3C, $97, $F2
                db      $9A, $F5, $50, $AB, $06, $61, $BC, $17
                db      $BF, $1A, $75, $D0, $2B, $86, $E1, $3C
                db      $E4, $3F, $9A, $F5, $50, $AB, $06, $61
                db      $09, $64, $BF, $1A, $75, $D0, $2B, $86
                db      $2E, $89, $E4, $3F, $9A, $F5, $50, $AB
                db      $53, $AE, $09, $64, $BF, $1A, $75, $D0
                db      $78, $D3, $2E, $89, $E4, $3F, $9A, $F5
                db      $9D, $F8, $53, $AE, $09, $64, $BF, $1A
                db      $C2, $1D, $78, $D3, $2E, $89, $E4, $3F
                db      $E7, $42, $9D, $F8, $53, $AE, $09, $64
                db      $0C, $67, $C2, $1D, $78, $D3, $2E, $89
                db      $31, $8C, $E7, $42, $9D, $F8, $53, $AE
                db      $56, $B1, $0C, $67, $C2, $1D, $78, $D3
                db      $7B, $D6, $31, $8C, $E7, $42, $9D, $F8
                db      $A0, $FB, $56, $B1, $0C, $67, $C2, $1D
                db      $C5, $20, $7B, $D6, $31, $8C, $E7, $42
                db      $EA, $45, $A0, $FB, $56, $B1, $0C, $67
                db      $0F, $6A, $C5, $20, $7B, $D6, $31, $8C
                db      $34, $8F, $EA, $45, $A0, $FB, $56, $B1
                db      $59, $B4, $0F, $6A, $C5, $20, $7B, $D6
                db      $7E, $D9, $34, $8F, $EA, $45, $A0, $FB
                db      $A3, $FE, $59, $B4, $0F, $6A, $C5, $20
                db      $C8, $23, $7E, $D9, $34, $8F, $EA, $45
                db      $ED, $48, $A3, $FE, $59, $B4, $0F, $6A
                db      $12, $6D, $C8, $23, $7E, $D9, $34, $8F
                db      $37, $92, $ED, $48, $A3, $FE, $59, $B4
                db      $5C, $B7, $12, $6D, $C8, $23, $7E, $D9
                db      $81, $DC, $37, $92, $ED, $48, $A3, $FE
                db      $A6, $01, $5C, $B7, $12, $6D, $C8, $23
                db      $CB, $26, $81, $DC, $37, $92, $ED, $48
                db      $F0, $4B, $A6, $01, $5C, $B7, $12, $6D
                db      $15, $70, $CB, $26, $81, $DC, $37, $92
                db      $3A, $95, $F0, $4B, $A6, $01, $5C, $B7
                db      $5F, $BA, $15, $70, $CB, $26, $81, $DC
                db      $84, $DF, $3A, $95, $F0, $4B, $A6, $01
                db      $A9, $04, $5F, $BA, $15, $70, $CB, $26
                db      $CE, $29, $84, $DF, $3A, $95, $F0, $4B
                db      $F3, $4E, $A9, $04, $5F, $BA, $15, $70
                db      $18, $73, $CE, $29, $84, $DF, $3A, $95
                db      $3D, $98, $F3, $4E, $A9, $04, $5F, $BA
                db      $62, $BD, $18, $73, $CE, $29, $84, $DF
                db      $87, $E2, $3D, $98, $F3, $4E, $A9, $04
                db      $AC, $07, $62, $BD, $18, $73, $CE, $29
                db      $D1, $2C, $87, $E2, $3D, $98, $F3, $4E
                db      $F6, $51, $AC, $07, $62, $BD, $18, $73
                db      $1B, $76, $D1, $2C, $87, $E2, $3D, $98
                db      $40, $9B, $F6, $51, $AC, $07, $62, $BD
                db      $65, $C0, $1B, $76, $D1, $2C, $87, $E2
                db      $8A, $E5, $40, $9B, $F6, $51, $AC, $07
                db      $AF, $0A, $65, $C0, $1B, $76, $D1, $2C
                db      $D4, $2F, $8A, $E5, $40, $9B, $F6, $51
                db      $F9, $54, $AF, $0A, $65, $C0, $1B, $76
                db      $1E, $79, $D4, $2F, $8A, $E5, $40, $9B
                db      $43, $9E, $F9, $54, $AF, $0A, $65, $C0
                db      $68, $C3, $1E, $79, $D4, $2F, $8A, $E5
                db      $8D, $E8, $43, $9E, $F9, $54, $AF, $0A
                db      $B2, $0D, $68, $C3, $1E, $79, $D4, $2F
                db      $D7, $32, $8D, $E8, $43, $9E, $F9, $54
                db      $FC, $57, $B2, $0D, $68, $C3, $1E, $79
                db      $21, $7C, $D7, $32, $8D, $E8, $43, $9E
                db      $46, $A1, $FC, $57, $B2, $0D, $68, $C3
                db      $6B, $C6, $21, $7C, $D7, $32, $8D, $E8
                db      $90, $EB, $46, $A1, $FC, $57, $B2, $0D
                db      $B5, $10, $6B, $C6, $21, $7C, $D7, $32
                db      $DA, $35, $90, $EB, $46, $A1, $FC, $57
                db      $FF, $5A, $B5, $10, $6B, $C6, $21, $7C
                db      $24, $7F, $DA, $35, $90, $EB, $46, $A1
                db      $49, $A4, $FF, $5A, $B5, $10, $6B, $C6
                db      $6E, $C9, $24, $7F, $DA, $35, $90, $EB
                db      $93, $EE, $49, $A4, $FF, $5A, $B5, $10
                db      $B8, $13, $6E, $C9, $24, $7F, $DA, $35
                db      $DD, $38, $93, $EE, $49, $A4, $FF, $5A
                db      $02, $5D, $B8, $13, $6E, $C9, $24, $7F
                db      $27, $82, $DD, $38, $93, $EE, $49, $A4
                db      $4C, $A7, $02, $5D, $B8, $13, $6E, $C9
                db      $71, $CC, $27, $82, $DD, $38, $93, $EE
                db      $96, $F1, $4C, $A7, $02, $5D, $B8, $13
                db      $BB, $16, $71, $CC, $27, $82, $DD, $38
                db      $E0, $3B, $96, $F1, $4C, $A7, $02, $5D
                db      $05, $60, $BB, $16, $71, $CC, $27, $82
                db      $2A, $85, $E0, $3B, $96, $F1, $4C, $A7
                db      $4F, $AA, $05, $60, $BB, $16, $71, $CC
                db      $74, $CF, $2A, $85, $E0, $3B, $96, $F1
                db      $99, $F4, $4F, $AA, $05, $60, $BB, $16
                db      $BE, $19, $74, $CF, $2A, $85, $E0, $3B
                db      $E3, $3E, $99, $F4, $4F, $AA, $05, $60
                db      $08, $63, $BE, $19, $74, $CF, $2A, $85
                db      $2D, $88, $E3, $3E, $99, $F4, $4F, $AA
                db      $52, $AD, $08, $63, $BE, $19, $74, $CF
                db      $77, $D2, $2D, $88, $E3, $3E, $99, $F4
                db      $9C, $F7, $52, $AD, $08, $63, $BE, $19
                db      $C1, $1C, $77, $D2, $2D, $88, $E3, $3E
                db      $E6, $41, $9C, $F7, $52, $AD, $08, $63
                db      $0B, $66, $C1, $1C, $77, $D2, $2D, $88
                db      $30, $8B, $E6, $41, $9C, $F7, $52, $AD
                db      $55, $B0, $0B, $66, $C1, $1C, $77, $D2
                db      $7A, $D5, $30, $8B, $E6, $41, $9C, $F7
                db      $9F, $FA, $55, $B0, $0B, $66, $C1, $1C
                db      $C4, $1F, $7A, $D5, $30, $8B, $E6, $41
                db      $E9, $44, $9F, $FA, $55, $B0, $0B, $66
                db      $0E, $69, $C4, $1F, $7A, $D5, $30, $8B
                db      $33, $8E, $E9, $44, $9F, $FA, $55, $B0
                db      $58, $B3, $0E, $69, $C4, $1F, $7A, $D5
                db      $7D, $D8, $33, $8E, $E9, $44, $9F, $FA
                db      $A2, $FD, $58, $B3, $0E, $69, $C4, $1F
                db      $C7, $22, $7D, $D8, $33, $8E, $E9, $44
                db      $EC, $47, $A2, $FD, $58, $B3, $0E, $69
                db      $11, $6C, $C7, $22, $7D, $D8, $33, $8E
                db      $36, $91, $EC, $47, $A2, $FD, $58, $B3
                db      $5B, $B6, $11, $6C, $C7, $22, $7D, $D8
                db      $80, $DB, $36, $91, $EC, $47, $A2, $FD
                db      $A5, $00, $5B, $B6, $11, $6C, $C7, $22
                db      $CA, $25, $80, $DB, $36, $91, $EC, $47
                db      $EF, $4A, $A5, $00, $5B, $B6, $11, $6C
                db      $14, $6F, $CA, $25, $80, $DB, $36, $91
                db      $39, $94, $EF, $4A, $A5, $00, $5B, $B6
                db      $5E, $B9, $14, $6F, $CA, $25, $80, $DB
                db      $83, $DE, $39, $94, $EF, $4A, $A5, $00
                db      $A8, $03, $5E, $B9, $14, $6F, $CA, $25
                db      $CD, $28, $83, $DE, $39, $94, $EF, $4A
                db      $F2, $4D, $A8, $03, $5E, $B9, $14, $6F
                db      $17, $72, $CD, $28, $83, $DE, $39, $94
                db      $3C, $97, $F2, $4D, $A8, $03, $5E, $B9
                db      $61, $BC, $17, $72, $CD, $28, $83, $DE
                db      $86, $E1, $3C, $97, $F2, $4D, $A8, $03
                db      $AB, $06, $61, $BC, $17, $72, $CD, $28
                db      $D0, $2B, $86, $E1, $3C, $97, $F2, $4D
                db      $F5, $50, $AB, $06, $61, $BC, $17, $72
                db      $1A, $75, $D0, $2B, $86, $E1, $3C, $97
                db      $3F, $9A, $F5, $50, $AB, $06, $61, $BC
                db      $64, $BF, $1A, $75, $D0, $2B, $86, $E1
                db      $89, $E4, $3F, $9A, $F5, $50, $AB, $06
                db      $AE, $09, $64, $BF, $1A, $75, $D0, $2B
                db      $D3, $2E, $89, $E4, $3F, $9A, $F5, $50
                db      $F8, $53, $AE, $09, $64, $BF, $1A, $75
                db      $1D, $78, $D3, $2E, $89, $E4, $3F, $9A
                db      $42, $9D, $F8, $53, $AE, $09, $64, $BF
                db      $67, $C2, $1D, $78, $D3, $2E, $89, $E4
                db      $8C, $E7, $42, $9D, $F8, $53, $AE, $09
                db      $B1, $0C, $67, $C2, $1D, $78, $D3, $2E
                db      $D6, $31, $8C, $E7, $42, $9D, $F8, $53
                db      $FB, $56, $B1, $0C, $67, $C2, $1D, $78
                db      $20, $7B, $D6, $31, $8C, $E7, $42, $9D
                db      $45, $A0, $FB, $56, $B1, $0C, $67, $C2
                db      $6A, $C5, $20, $7B, $D6, $31, $8C, $E7
                db      $8F, $EA, $45, $A0, $FB, $56, $B1, $0C
                db      $B4, $0F, $6A, $C5, $20, $7B, $D6, $31
                db      $D9, $34, $8F, $EA, $45, $A0, $FB, $56
                db      $FE, $59, $B4, $0F, $6A, $C5, $20, $7B
                db      $23, $7E, $D9, $34, $8F, $EA, $45, $A0
                db      $48, $A3, $FE, $59, $B4, $0F, $6A, $C5
                db      $6D, $C8, $23, $7E, $D9, $34, $8F, $EA
                db      $92, $ED, $48, $A3, $FE, $59, $B4, $0F
                db      $B7, $12, $6D, $C8, $23, $7E, $D9, $34
                db      $DC, $37, $92, $ED, $48, $A3, $FE, $59
                db      $01, $5C, $B7, $12, $6D, $C8, $23, $7E
                db      $26, $81, $DC, $37, $92, $ED, $48, $A3
                db      $4B, $A6, $01, $5C, $B7, $12, $6D, $C8
                db      $70, $CB, $26, $81, $DC, $37, $92, $ED
                db      $95, $F0, $4B, $A6, $01, $5C, $B7, $12
                db      $BA, $15, $70, $CB, $26, $81, $DC, $37
                db      $DF, $3A, $95, $F0, $4B, $A6, $01, $5C
                db      $04, $5F, $BA, $15, $70, $CB, $26, $81
                db      $29, $84, $DF, $3A, $95, $F0, $4B, $A6
                db      $4E, $A9, $04, $5F, $BA, $15, $70, $CB
                db      $73, $CE, $29, $84, $DF, $3A, $95, $F0
                db      $98, $F3, $4E, $A9, $04, $5F, $BA, $15
                db      $BD, $18, $73, $CE, $29, $84, $DF, $3A
                db      $E2, $3D, $98, $F3, $4E, $A9, $04, $5F
                db      $07, $62, $BD, $18, $73, $CE, $29, $84
                db      $2C, $87, $E2, $3D, $98, $F3, $4E, $A9
                db      $51, $AC, $07, $62, $BD, $18, $73, $CE
                db      $76, $D1, $2C, $87, $E2, $3D, $98, $F3
                db      $9B, $F6, $51, $AC, $07, $62, $BD, $18
                db      $C0, $1B, $76, $D1, $2C, $87, $E2, $3D
                db      $E5, $40, $9B, $F6, $51, $AC, $07, $62
                db      $0A, $65, $C0, $1B, $76, $D1, $2C, $87
                db      $2F, $8A, $E5, $40, $9B, $F6, $51, $AC
                db      $54, $AF, $0A, $65, $C0, $1B, $76, $D1
                db      $79, $D4, $2F, $8A, $E5, $40, $9B, $F6
                db      $9E, $F9, $54, $AF, $0A, $65, $C0, $1B
                db      $C3, $1E, $79, $D4, $2F, $8A, $E5, $40
                db      $E8, $43, $9E, $F9, $54, $AF, $0A, $65
                db      $0D, $68, $C3, $1E, $79, $D4, $2F, $8A
                db      $32, $8D, $E8, $43, $9E, $F9, $54, $AF
                db      $57, $B2, $0D, $68, $C3, $1E, $79, $D4
                db      $7C, $D7, $32, $8D, $E8, $43, $9E, $F9
                db      $A1, $FC, $57, $B2, $0D, $68, $C3, $1E
                db      $C6, $21, $7C, $D7, $32, $8D, $E8, $43
                db      $EB, $46, $A1, $FC, $57, $B2, $0D, $68
                db      $10, $6B, $C6, $21, $7C, $D7, $32, $8D

                ds      $8000 - $, $FF
