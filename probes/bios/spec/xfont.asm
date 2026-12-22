; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XFONT -- docs/bios/INITXT.md, docs/msx2/sub/INITXT.md: which font the text modes put in the pattern table. Each case (the
; table `cases`, 6 bytes): the main ROM's entry (word), A, the font's place (0 this cartridge, 1 RAM, 2 the boot's CGPNT),
; its address. CGPNT is set to it and the entry is called.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case a 16-byte record from +3:
;   +0 CGPBAS, SCRMOD, +3 0 (6), +9 a sum of the 2048 bytes at CGPBAS that depends on
;   their places (word; 0 for the machine's own font, which differs per machine), +11 the bytes of the 2048 that are not
;   the font's (word; likewise), +13 0 (2), +15 $5E.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xfont.asm --row msx2all (and --row nodisk)
;
; CLEAN-ROOM: 100% own code and font; published BIOS entries, work-area cells and VDP ports; no ROM byte is read.
;
; @cap C000
; @caplen 130
; @timeout 120

DONE    equ     $C000
CAP     equ     $C001
CGPNT   equ     $F91F
CGPBAS  equ     $F924
RAMAD3  equ     $F344
cur     equ     $E900
slot    equ     $E910
boot    equ     $E912                   ; the boot's CGPNT
ptr     equ     $E916
tp      equ     $E918
sum     equ     $E924
cnt     equ     $E926
FONTR   equ     $D000                   ; a copy of the font in RAM, each byte + $35

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $0130
                ld      (hl), 0
                ldir
                ld      hl, CGPNT
                ld      de, boot
                ld      bc, 3
                ldir
                in      a, ($A8)                ; this cartridge's slot
                rrca
                rrca
                and     3
                ld      c, a
                ld      b, 0
                ld      hl, $FCC1
                add     hl, bc
                ld      a, (hl)
                and     $80
                or      c
                ld      c, a
                jp      p, i_slot
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      a, (hl)
                and     $0C
                or      c
i_slot:
                ld      (slot), a
                ld      hl, $4400
                ld      de, FONTR
                ld      bc, $0800
i_copy:
                ld      a, (hl)
                add     a, $35
                ld      (de), a
                inc     hl
                inc     de
                dec     bc
                ld      a, b
                or      c
                jr      nz, i_copy
                xor     a
                ld      ($F3DE), a              ; CNSDFG: no key line
                ld      hl, CAP+3
                ld      (ptr), hl
                ld      hl, cases
                ld      (tp), hl
c_next:
                ld      hl, (tp)
                ld      de, cur
                ld      bc, 6
                ldir
                ld      (tp), hl
                ld      hl, (cur+4)
                ld      a, (cur+3)
                or      a
                ld      a, (slot)
                jr      z, c_font
                ld      a, (cur+3)
                dec     a
                ld      a, (RAMAD3)             ; no disk ROM: 0
                call    z, ramslot
                jr      z, c_font
                ld      a, (boot)
                ld      hl, (boot+1)
c_font:
                ld      (CGPNT), a
                ld      (CGPNT+1), hl
                ld      a, 2
                call    $005F                   ; CHGMOD: the pattern table is written over
                ld      hl, c_back
                push    hl
                ld      hl, (cur)
                push    hl
                ld      a, (cur+2)
                ld      bc, $1357
                ld      de, $2468
                ld      hl, $369C
                ret
c_back:
                ld      hl, 0
                ld      (sum), hl
                ld      (cnt), hl
                ld      a, (cur+3)
                cp      2
                call    nz, compare
                ld      de, (ptr)
                ld      hl, CGPBAS+1
                call    two
                ld      a, ($FCAF)              ; SCRMOD
                ld      (de), a
                ld      hl, 7
                add     hl, de
                ex      de, hl
                ld      hl, sum
                ldi
                ldi
                ldi
                ldi
                xor     a
                ld      (de), a
                inc     de
                ld      (de), a
                inc     de
                ld      a, $5E
                ld      (de), a
                inc     de
                ld      (ptr), de
                ld      hl, (CAP+1)
                inc     hl
                ld      (CAP+1), hl
                ld      hl, (tp)
                ld      de, cases_end
                or      a
                sbc     hl, de
                jp      nz, c_next
                ld      hl, boot
                ld      de, CGPNT
                ld      bc, 3
                ldir
                xor     a
                call    $005F
                ld      a, $A5
                ld      (CAP), a
                ld      (DONE), a
                ei
fin:
                jr      fin

; A := the slot of the RAM in page 3; keeps HL; Z
ramslot:
                push    hl
                in      a, ($A8)
                rlca
                rlca
                and     3
                ld      c, a
                ld      b, 0
                ld      hl, $FCC1
                add     hl, bc
                ld      a, (hl)
                and     $80
                or      c
                ld      c, a
                jp      p, r_slot
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      a, (hl)
                rlca
                rlca
                rlca
                rlca
                and     $0C
                or      c
                ld      c, a
r_slot:
                cp      a
                ld      a, c
                pop     hl
                ret

; the 2048 bytes at CGPBAS: their sum, and how many are not those at the case's address
compare:
                di
                ld      hl, (CGPBAS)
                ld      a, l
                out     ($99), a
                ld      a, h
                and     $3F
                out     ($99), a
                ld      de, (cur+4)
                ld      bc, $0800
co_l:
                in      a, ($98)
                push    bc
                ld      b, a
                ld      hl, (sum)
                add     hl, hl
                jr      nc, co_nc
                inc     hl
co_nc:
                xor     c
                add     a, l
                ld      l, a
                jr      nc, co_n2
                inc     h
co_n2:
                ld      (sum), hl
                ld      a, (de)
                cp      b
                jr      z, co_same
                ld      hl, (cnt)
                inc     hl
                ld      (cnt), hl
co_same:
                pop     bc
                inc     de
                dec     bc
                ld      a, b
                or      c
                jr      nz, co_l
                ei
                ret

; the byte at HL, then the one before it, to DE on
two:
                ld      a, (hl)
                ld      (de), a
                inc     de
                dec     hl
                ld      a, (hl)
                ld      (de), a
                inc     de
                ret

cases:
                dw      $006C
                db      $00, 0
                dw      $4400  ; 0 INITXT, font cart 4400
                dw      $006C
                db      $00, 0
                dw      $4481  ; 1 INITXT, font cart 4481
                dw      $006C
                db      $00, 1
                dw      $D000  ; 2 INITXT, font ram D000
                dw      $006C
                db      $00, 2
                dw      $0000  ; 3 INITXT, font rom 0000
                dw      $006F
                db      $00, 0
                dw      $4400  ; 4 INIT32, font cart 4400
                dw      $006F
                db      $00, 0
                dw      $4481  ; 5 INIT32, font cart 4481
                dw      $006F
                db      $00, 1
                dw      $D000  ; 6 INIT32, font ram D000
                dw      $006F
                db      $00, 2
                dw      $0000  ; 7 INIT32, font rom 0000
                dw      $005F
                db      $00, 0
                dw      $4400  ; 8 CHGMOD 0, font cart 4400
                dw      $005F
                db      $00, 0
                dw      $4481  ; 9 CHGMOD 0, font cart 4481
                dw      $005F
                db      $00, 1
                dw      $D000  ; 10 CHGMOD 0, font ram D000
                dw      $005F
                db      $00, 2
                dw      $0000  ; 11 CHGMOD 0, font rom 0000
                dw      $005F
                db      $01, 0
                dw      $4400  ; 12 CHGMOD 1, font cart 4400
                dw      $005F
                db      $01, 0
                dw      $4481  ; 13 CHGMOD 1, font cart 4481
                dw      $005F
                db      $01, 1
                dw      $D000  ; 14 CHGMOD 1, font ram D000
                dw      $005F
                db      $01, 2
                dw      $0000  ; 15 CHGMOD 1, font rom 0000
                dw      $005F
                db      $02, 0
                dw      $4400  ; 16 CHGMOD 2, font cart 4400
                dw      $005F
                db      $02, 0
                dw      $4481  ; 17 CHGMOD 2, font cart 4481
cases_end:

                ds      $4400 - $, $FF
font:
                db      $35, $90, $EB, $46, $A1, $FC, $57, $B2, $0D, $68, $C3, $1E, $79, $D4, $2F, $8A
                db      $E5, $40, $9B, $F6, $51, $AC, $07, $62, $BD, $18, $73, $CE, $29, $84, $DF, $3A
                db      $95, $F0, $4B, $A6, $01, $5C, $B7, $12, $6D, $C8, $23, $7E, $D9, $34, $8F, $EA
                db      $45, $A0, $FB, $56, $B1, $0C, $67, $C2, $1D, $78, $D3, $2E, $89, $E4, $3F, $9A
                db      $F5, $50, $AB, $06, $61, $BC, $17, $72, $CD, $28, $83, $DE, $39, $94, $EF, $4A
                db      $A5, $00, $5B, $B6, $11, $6C, $C7, $22, $7D, $D8, $33, $8E, $E9, $44, $9F, $FA
                db      $55, $B0, $0B, $66, $C1, $1C, $77, $D2, $2D, $88, $E3, $3E, $99, $F4, $4F, $AA
                db      $05, $60, $BB, $16, $71, $CC, $27, $82, $DD, $38, $93, $EE, $49, $A4, $FF, $5A
                db      $B5, $10, $6B, $C6, $21, $7C, $D7, $32, $8D, $E8, $43, $9E, $F9, $54, $AF, $0A
                db      $65, $C0, $1B, $76, $D1, $2C, $87, $E2, $3D, $98, $F3, $4E, $A9, $04, $5F, $BA
                db      $15, $70, $CB, $26, $81, $DC, $37, $92, $ED, $48, $A3, $FE, $59, $B4, $0F, $6A
                db      $C5, $20, $7B, $D6, $31, $8C, $E7, $42, $9D, $F8, $53, $AE, $09, $64, $BF, $1A
                db      $75, $D0, $2B, $86, $E1, $3C, $97, $F2, $4D, $A8, $03, $5E, $B9, $14, $6F, $CA
                db      $25, $80, $DB, $36, $91, $EC, $47, $A2, $FD, $58, $B3, $0E, $69, $C4, $1F, $7A
                db      $D5, $30, $8B, $E6, $41, $9C, $F7, $52, $AD, $08, $63, $BE, $19, $74, $CF, $2A
                db      $85, $E0, $3B, $96, $F1, $4C, $A7, $02, $5D, $B8, $13, $6E, $C9, $24, $7F, $DA
                db      $46, $A1, $FC, $57, $B2, $0D, $68, $C3, $1E, $79, $D4, $2F, $8A, $E5, $40, $9B
                db      $F6, $51, $AC, $07, $62, $BD, $18, $73, $CE, $29, $84, $DF, $3A, $95, $F0, $4B
                db      $A6, $01, $5C, $B7, $12, $6D, $C8, $23, $7E, $D9, $34, $8F, $EA, $45, $A0, $FB
                db      $56, $B1, $0C, $67, $C2, $1D, $78, $D3, $2E, $89, $E4, $3F, $9A, $F5, $50, $AB
                db      $06, $61, $BC, $17, $72, $CD, $28, $83, $DE, $39, $94, $EF, $4A, $A5, $00, $5B
                db      $B6, $11, $6C, $C7, $22, $7D, $D8, $33, $8E, $E9, $44, $9F, $FA, $55, $B0, $0B
                db      $66, $C1, $1C, $77, $D2, $2D, $88, $E3, $3E, $99, $F4, $4F, $AA, $05, $60, $BB
                db      $16, $71, $CC, $27, $82, $DD, $38, $93, $EE, $49, $A4, $FF, $5A, $B5, $10, $6B
                db      $C6, $21, $7C, $D7, $32, $8D, $E8, $43, $9E, $F9, $54, $AF, $0A, $65, $C0, $1B
                db      $76, $D1, $2C, $87, $E2, $3D, $98, $F3, $4E, $A9, $04, $5F, $BA, $15, $70, $CB
                db      $26, $81, $DC, $37, $92, $ED, $48, $A3, $FE, $59, $B4, $0F, $6A, $C5, $20, $7B
                db      $D6, $31, $8C, $E7, $42, $9D, $F8, $53, $AE, $09, $64, $BF, $1A, $75, $D0, $2B
                db      $86, $E1, $3C, $97, $F2, $4D, $A8, $03, $5E, $B9, $14, $6F, $CA, $25, $80, $DB
                db      $36, $91, $EC, $47, $A2, $FD, $58, $B3, $0E, $69, $C4, $1F, $7A, $D5, $30, $8B
                db      $E6, $41, $9C, $F7, $52, $AD, $08, $63, $BE, $19, $74, $CF, $2A, $85, $E0, $3B
                db      $96, $F1, $4C, $A7, $02, $5D, $B8, $13, $6E, $C9, $24, $7F, $DA, $35, $90, $EB
                db      $57, $B2, $0D, $68, $C3, $1E, $79, $D4, $2F, $8A, $E5, $40, $9B, $F6, $51, $AC
                db      $07, $62, $BD, $18, $73, $CE, $29, $84, $DF, $3A, $95, $F0, $4B, $A6, $01, $5C
                db      $B7, $12, $6D, $C8, $23, $7E, $D9, $34, $8F, $EA, $45, $A0, $FB, $56, $B1, $0C
                db      $67, $C2, $1D, $78, $D3, $2E, $89, $E4, $3F, $9A, $F5, $50, $AB, $06, $61, $BC
                db      $17, $72, $CD, $28, $83, $DE, $39, $94, $EF, $4A, $A5, $00, $5B, $B6, $11, $6C
                db      $C7, $22, $7D, $D8, $33, $8E, $E9, $44, $9F, $FA, $55, $B0, $0B, $66, $C1, $1C
                db      $77, $D2, $2D, $88, $E3, $3E, $99, $F4, $4F, $AA, $05, $60, $BB, $16, $71, $CC
                db      $27, $82, $DD, $38, $93, $EE, $49, $A4, $FF, $5A, $B5, $10, $6B, $C6, $21, $7C
                db      $D7, $32, $8D, $E8, $43, $9E, $F9, $54, $AF, $0A, $65, $C0, $1B, $76, $D1, $2C
                db      $87, $E2, $3D, $98, $F3, $4E, $A9, $04, $5F, $BA, $15, $70, $CB, $26, $81, $DC
                db      $37, $92, $ED, $48, $A3, $FE, $59, $B4, $0F, $6A, $C5, $20, $7B, $D6, $31, $8C
                db      $E7, $42, $9D, $F8, $53, $AE, $09, $64, $BF, $1A, $75, $D0, $2B, $86, $E1, $3C
                db      $97, $F2, $4D, $A8, $03, $5E, $B9, $14, $6F, $CA, $25, $80, $DB, $36, $91, $EC
                db      $47, $A2, $FD, $58, $B3, $0E, $69, $C4, $1F, $7A, $D5, $30, $8B, $E6, $41, $9C
                db      $F7, $52, $AD, $08, $63, $BE, $19, $74, $CF, $2A, $85, $E0, $3B, $96, $F1, $4C
                db      $A7, $02, $5D, $B8, $13, $6E, $C9, $24, $7F, $DA, $35, $90, $EB, $46, $A1, $FC
                db      $68, $C3, $1E, $79, $D4, $2F, $8A, $E5, $40, $9B, $F6, $51, $AC, $07, $62, $BD
                db      $18, $73, $CE, $29, $84, $DF, $3A, $95, $F0, $4B, $A6, $01, $5C, $B7, $12, $6D
                db      $C8, $23, $7E, $D9, $34, $8F, $EA, $45, $A0, $FB, $56, $B1, $0C, $67, $C2, $1D
                db      $78, $D3, $2E, $89, $E4, $3F, $9A, $F5, $50, $AB, $06, $61, $BC, $17, $72, $CD
                db      $28, $83, $DE, $39, $94, $EF, $4A, $A5, $00, $5B, $B6, $11, $6C, $C7, $22, $7D
                db      $D8, $33, $8E, $E9, $44, $9F, $FA, $55, $B0, $0B, $66, $C1, $1C, $77, $D2, $2D
                db      $88, $E3, $3E, $99, $F4, $4F, $AA, $05, $60, $BB, $16, $71, $CC, $27, $82, $DD
                db      $38, $93, $EE, $49, $A4, $FF, $5A, $B5, $10, $6B, $C6, $21, $7C, $D7, $32, $8D
                db      $E8, $43, $9E, $F9, $54, $AF, $0A, $65, $C0, $1B, $76, $D1, $2C, $87, $E2, $3D
                db      $98, $F3, $4E, $A9, $04, $5F, $BA, $15, $70, $CB, $26, $81, $DC, $37, $92, $ED
                db      $48, $A3, $FE, $59, $B4, $0F, $6A, $C5, $20, $7B, $D6, $31, $8C, $E7, $42, $9D
                db      $F8, $53, $AE, $09, $64, $BF, $1A, $75, $D0, $2B, $86, $E1, $3C, $97, $F2, $4D
                db      $A8, $03, $5E, $B9, $14, $6F, $CA, $25, $80, $DB, $36, $91, $EC, $47, $A2, $FD
                db      $58, $B3, $0E, $69, $C4, $1F, $7A, $D5, $30, $8B, $E6, $41, $9C, $F7, $52, $AD
                db      $08, $63, $BE, $19, $74, $CF, $2A, $85, $E0, $3B, $96, $F1, $4C, $A7, $02, $5D
                db      $B8, $13, $6E, $C9, $24, $7F, $DA, $35, $90, $EB, $46, $A1, $FC, $57, $B2, $0D
                db      $79, $D4, $2F, $8A, $E5, $40, $9B, $F6, $51, $AC, $07, $62, $BD, $18, $73, $CE
                db      $29, $84, $DF, $3A, $95, $F0, $4B, $A6, $01, $5C, $B7, $12, $6D, $C8, $23, $7E
                db      $D9, $34, $8F, $EA, $45, $A0, $FB, $56, $B1, $0C, $67, $C2, $1D, $78, $D3, $2E
                db      $89, $E4, $3F, $9A, $F5, $50, $AB, $06, $61, $BC, $17, $72, $CD, $28, $83, $DE
                db      $39, $94, $EF, $4A, $A5, $00, $5B, $B6, $11, $6C, $C7, $22, $7D, $D8, $33, $8E
                db      $E9, $44, $9F, $FA, $55, $B0, $0B, $66, $C1, $1C, $77, $D2, $2D, $88, $E3, $3E
                db      $99, $F4, $4F, $AA, $05, $60, $BB, $16, $71, $CC, $27, $82, $DD, $38, $93, $EE
                db      $49, $A4, $FF, $5A, $B5, $10, $6B, $C6, $21, $7C, $D7, $32, $8D, $E8, $43, $9E
                db      $F9, $54, $AF, $0A, $65, $C0, $1B, $76, $D1, $2C, $87, $E2, $3D, $98, $F3, $4E
                db      $A9, $04, $5F, $BA, $15, $70, $CB, $26, $81, $DC, $37, $92, $ED, $48, $A3, $FE
                db      $59, $B4, $0F, $6A, $C5, $20, $7B, $D6, $31, $8C, $E7, $42, $9D, $F8, $53, $AE
                db      $09, $64, $BF, $1A, $75, $D0, $2B, $86, $E1, $3C, $97, $F2, $4D, $A8, $03, $5E
                db      $B9, $14, $6F, $CA, $25, $80, $DB, $36, $91, $EC, $47, $A2, $FD, $58, $B3, $0E
                db      $69, $C4, $1F, $7A, $D5, $30, $8B, $E6, $41, $9C, $F7, $52, $AD, $08, $63, $BE
                db      $19, $74, $CF, $2A, $85, $E0, $3B, $96, $F1, $4C, $A7, $02, $5D, $B8, $13, $6E
                db      $C9, $24, $7F, $DA, $35, $90, $EB, $46, $A1, $FC, $57, $B2, $0D, $68, $C3, $1E
                db      $8A, $E5, $40, $9B, $F6, $51, $AC, $07, $62, $BD, $18, $73, $CE, $29, $84, $DF
                db      $3A, $95, $F0, $4B, $A6, $01, $5C, $B7, $12, $6D, $C8, $23, $7E, $D9, $34, $8F
                db      $EA, $45, $A0, $FB, $56, $B1, $0C, $67, $C2, $1D, $78, $D3, $2E, $89, $E4, $3F
                db      $9A, $F5, $50, $AB, $06, $61, $BC, $17, $72, $CD, $28, $83, $DE, $39, $94, $EF
                db      $4A, $A5, $00, $5B, $B6, $11, $6C, $C7, $22, $7D, $D8, $33, $8E, $E9, $44, $9F
                db      $FA, $55, $B0, $0B, $66, $C1, $1C, $77, $D2, $2D, $88, $E3, $3E, $99, $F4, $4F
                db      $AA, $05, $60, $BB, $16, $71, $CC, $27, $82, $DD, $38, $93, $EE, $49, $A4, $FF
                db      $5A, $B5, $10, $6B, $C6, $21, $7C, $D7, $32, $8D, $E8, $43, $9E, $F9, $54, $AF
                db      $0A, $65, $C0, $1B, $76, $D1, $2C, $87, $E2, $3D, $98, $F3, $4E, $A9, $04, $5F
                db      $BA, $15, $70, $CB, $26, $81, $DC, $37, $92, $ED, $48, $A3, $FE, $59, $B4, $0F
                db      $6A, $C5, $20, $7B, $D6, $31, $8C, $E7, $42, $9D, $F8, $53, $AE, $09, $64, $BF
                db      $1A, $75, $D0, $2B, $86, $E1, $3C, $97, $F2, $4D, $A8, $03, $5E, $B9, $14, $6F
                db      $CA, $25, $80, $DB, $36, $91, $EC, $47, $A2, $FD, $58, $B3, $0E, $69, $C4, $1F
                db      $7A, $D5, $30, $8B, $E6, $41, $9C, $F7, $52, $AD, $08, $63, $BE, $19, $74, $CF
                db      $2A, $85, $E0, $3B, $96, $F1, $4C, $A7, $02, $5D, $B8, $13, $6E, $C9, $24, $7F
                db      $DA, $35, $90, $EB, $46, $A1, $FC, $57, $B2, $0D, $68, $C3, $1E, $79, $D4, $2F
                db      $9B, $F6, $51, $AC, $07, $62, $BD, $18, $73, $CE, $29, $84, $DF, $3A, $95, $F0
                db      $4B, $A6, $01, $5C, $B7, $12, $6D, $C8, $23, $7E, $D9, $34, $8F, $EA, $45, $A0
                db      $FB, $56, $B1, $0C, $67, $C2, $1D, $78, $D3, $2E, $89, $E4, $3F, $9A, $F5, $50
                db      $AB, $06, $61, $BC, $17, $72, $CD, $28, $83, $DE, $39, $94, $EF, $4A, $A5, $00
                db      $5B, $B6, $11, $6C, $C7, $22, $7D, $D8, $33, $8E, $E9, $44, $9F, $FA, $55, $B0
                db      $0B, $66, $C1, $1C, $77, $D2, $2D, $88, $E3, $3E, $99, $F4, $4F, $AA, $05, $60
                db      $BB, $16, $71, $CC, $27, $82, $DD, $38, $93, $EE, $49, $A4, $FF, $5A, $B5, $10
                db      $6B, $C6, $21, $7C, $D7, $32, $8D, $E8, $43, $9E, $F9, $54, $AF, $0A, $65, $C0
                db      $1B, $76, $D1, $2C, $87, $E2, $3D, $98, $F3, $4E, $A9, $04, $5F, $BA, $15, $70
                db      $CB, $26, $81, $DC, $37, $92, $ED, $48, $A3, $FE, $59, $B4, $0F, $6A, $C5, $20
                db      $7B, $D6, $31, $8C, $E7, $42, $9D, $F8, $53, $AE, $09, $64, $BF, $1A, $75, $D0
                db      $2B, $86, $E1, $3C, $97, $F2, $4D, $A8, $03, $5E, $B9, $14, $6F, $CA, $25, $80
                db      $DB, $36, $91, $EC, $47, $A2, $FD, $58, $B3, $0E, $69, $C4, $1F, $7A, $D5, $30
                db      $8B, $E6, $41, $9C, $F7, $52, $AD, $08, $63, $BE, $19, $74, $CF, $2A, $85, $E0
                db      $3B, $96, $F1, $4C, $A7, $02, $5D, $B8, $13, $6E, $C9, $24, $7F, $DA, $35, $90
                db      $EB, $46, $A1, $FC, $57, $B2, $0D, $68, $C3, $1E, $79, $D4, $2F, $8A, $E5, $40
                db      $AC, $07, $62, $BD, $18, $73, $CE, $29, $84, $DF, $3A, $95, $F0, $4B, $A6, $01
                db      $5C, $B7, $12, $6D, $C8, $23, $7E, $D9, $34, $8F, $EA, $45, $A0, $FB, $56, $B1
                db      $0C, $67, $C2, $1D, $78, $D3, $2E, $89, $E4, $3F, $9A, $F5, $50, $AB, $06, $61
                db      $BC, $17, $72, $CD, $28, $83, $DE, $39, $94, $EF, $4A, $A5, $00, $5B, $B6, $11
                db      $6C, $C7, $22, $7D, $D8, $33, $8E, $E9, $44, $9F, $FA, $55, $B0, $0B, $66, $C1
                db      $1C, $77, $D2, $2D, $88, $E3, $3E, $99, $F4, $4F, $AA, $05, $60, $BB, $16, $71
                db      $CC, $27, $82, $DD, $38, $93, $EE, $49, $A4, $FF, $5A, $B5, $10, $6B, $C6, $21
                db      $7C, $D7, $32, $8D, $E8, $43, $9E, $F9, $54, $AF, $0A, $65, $C0, $1B, $76, $D1
                db      $2C, $87, $E2, $3D, $98, $F3, $4E, $A9, $04, $5F, $BA, $15, $70, $CB, $26, $81
                db      $DC, $37, $92, $ED, $48, $A3, $FE, $59, $B4, $0F, $6A, $C5, $20, $7B, $D6, $31
                db      $8C, $E7, $42, $9D, $F8, $53, $AE, $09, $64, $BF, $1A, $75, $D0, $2B, $86, $E1
                db      $3C, $97, $F2, $4D, $A8, $03, $5E, $B9, $14, $6F, $CA, $25, $80, $DB, $36, $91
                db      $EC, $47, $A2, $FD, $58, $B3, $0E, $69, $C4, $1F, $7A, $D5, $30, $8B, $E6, $41
                db      $9C, $F7, $52, $AD, $08, $63, $BE, $19, $74, $CF, $2A, $85, $E0, $3B, $96, $F1
                db      $4C, $A7, $02, $5D, $B8, $13, $6E, $C9, $24, $7F, $DA, $35, $90, $EB, $46, $A1
                db      $FC, $57, $B2, $0D, $68, $C3, $1E, $79, $D4, $2F, $8A, $E5, $40, $9B, $F6, $51
                db      $BD, $18, $73, $CE, $29, $84, $DF, $3A, $95, $F0, $4B, $A6, $01, $5C, $B7, $12
                db      $6D, $C8, $23, $7E, $D9, $34, $8F, $EA, $45, $A0, $FB, $56, $B1, $0C, $67, $C2
                db      $1D, $78, $D3, $2E, $89, $E4, $3F, $9A, $F5, $50, $AB, $06, $61, $BC, $17, $72
                db      $CD, $28, $83, $DE, $39, $94, $EF, $4A, $A5, $00, $5B, $B6, $11, $6C, $C7, $22
                db      $7D, $D8, $33, $8E, $E9, $44, $9F, $FA, $55, $B0, $0B, $66, $C1, $1C, $77, $D2
                db      $2D, $88, $E3, $3E, $99, $F4, $4F, $AA, $05, $60, $BB, $16, $71, $CC, $27, $82
                db      $DD, $38, $93, $EE, $49, $A4, $FF, $5A, $B5, $10, $6B, $C6, $21, $7C, $D7, $32
                db      $8D, $E8, $43, $9E, $F9, $54, $AF, $0A, $65, $C0, $1B, $76, $D1, $2C, $87, $E2
                db      $3D, $98, $F3, $4E, $A9, $04, $5F, $BA, $15, $70, $CB, $26, $81, $DC, $37, $92
                db      $ED, $48, $A3, $FE, $59, $B4, $0F, $6A, $C5, $20, $7B, $D6, $31, $8C, $E7, $42
                db      $9D, $F8, $53, $AE, $09, $64, $BF, $1A, $75, $D0, $2B, $86, $E1, $3C, $97, $F2
                db      $4D, $A8, $03, $5E, $B9, $14, $6F, $CA, $25, $80, $DB, $36, $91, $EC, $47, $A2
                db      $FD, $58, $B3, $0E, $69, $C4, $1F, $7A, $D5, $30, $8B, $E6, $41, $9C, $F7, $52
                db      $AD, $08, $63, $BE, $19, $74, $CF, $2A, $85, $E0, $3B, $96, $F1, $4C, $A7, $02
                db      $5D, $B8, $13, $6E, $C9, $24, $7F, $DA, $35, $90, $EB, $46, $A1, $FC, $57, $B2
                db      $0D, $68, $C3, $1E, $79, $D4, $2F, $8A, $E5, $40, $9B, $F6, $51, $AC, $07, $62

                ds      $8000 - $, $FF
