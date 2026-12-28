; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XCLRSPR -- docs/msx2/sub/CLRSPR.md: the sub-ROM's CLRSPR ($00F5) through EXTROM and the main ROM's ($0069); and the
; colours above 15 of CHGMOD (docs/msx2/sub/CHGMOD.md).
; Each case (the table `cases`, 15 bytes): the entry, PATBAS and ATRBAS (words; 0: as CHGMOD set them), 1 for the main
; ROM's, A, FORCLR, BAKCLR, the mode set first by the main CHGMOD, the two low bits of RG1SAV (not sent to the VDP),
; ACPAGE, SCRMOD, 1 for EI. Then VRAM := $5A, all 128 KB. BC $1357, DE $9BDF, HL $2468 and F $D7 at the call.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case a 64-byte record from +3:
;   +0 A, +1 F, +2 bit 7 IFF2 (read twice), +3 B, C, D, E, H, L (CHGMOD: 0), +9 R#1 and +10 R#8 (the debugger),
;   +11 RG1SAV, +12 RG8SAV, +13 SCRMOD, +14 PATBAS, +16 ATRBAS, +18 FORCLR, BAKCLR, +20 0, 0,
;   +22 per 16 KB block of VRAM the bytes that are not $5A and a sum that depends on their places (8 x 2 words; in
;   SCREEN 0 and 1 without the 2048 bytes at CGPBAS), +54 4 bytes at ATRBAS, +58 4 bytes at ATRBAS - $200, +62 the byte at $0100, $5E.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xclrspr.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the VDP's registers
; read by the debugger.
;
; @cap C000
; @caplen 12A0
; @vdpfull E8F0 E900
; @timeout 900
; @hostvram 5A cnt sum

CHGMOD  equ     $005F
EXTROM  equ     $015F
RG1SAV  equ     $F3E0
FORCLR  equ     $F3E9
CGPBAS  equ     $F924
PATBAS  equ     $F926
ATRBAS  equ     $F928
ACPAGE  equ     $FAF6
SCRMOD  equ     $FCAF
RG8SAV  equ     $FFE7
DONE    equ     $C000
CAP     equ     $C001
SNAPFN  equ     $E8F0
SNAPP   equ     $E900
ptr     equ     $E904
tp      equ     $E906
rAF     equ     $E908
rBC     equ     $E90A
rDE     equ     $E90C
rHL     equ     $E90E
rFLG    equ     $E910
sum     equ     $E912
cnt     equ     $E914
cur     equ     $E920
SNAPB   equ     $E940
BOOT    equ     $EB00                   ; $F380-$F3F5 of the boot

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
                ld      hl, $F380
                ld      de, BOOT
                ld      bc, $76
                ldir
                ld      hl, CAP+3
                ld      (ptr), hl
                ld      hl, cases
                ld      (tp), hl
c_next:
                di
                ld      hl, (tp)
                ld      de, cur
                ld      bc, 15
                ldir
                ld      (tp), hl
                call    restore
                ld      a, (cur+10)
                call    CHGMOD
                di
                call    vfill
                ld      hl, (cur+2)
                ld      a, h
                or      l
                jr      z, c_tables
                ld      (PATBAS), hl
                ld      hl, (cur+4)
                ld      (ATRBAS), hl
c_tables:
                ld      hl, (cur+8)
                ld      (FORCLR), hl
                ld      a, (RG1SAV)
                and     $FC
                ld      hl, cur+11
                or      (hl)
                ld      (RG1SAV), a
                ld      a, (cur+12)
                ld      (ACPAGE), a
                ld      a, (cur+13)
                ld      (SCRMOD), a
                ld      a, $FF                  ; no key scan during a case
                ld      ($F3F6), a
                ld      a, (cur+7)
                ld      h, a
                ld      l, $D7
                push    hl
                pop     af
                ex      af, af'
                ld      hl, c_back
                push    hl
                ld      hl, (cur)
                push    hl
                ld      a, (cur+6)
                or      a
                jr      nz, c_go
                pop     ix
                ld      hl, EXTROM
                push    hl
c_go:
                ld      a, (cur+14)
                ld      bc, $1357
                ld      de, $9BDF
                ld      hl, $2468
                or      a
                jr      z, c_di
                ex      af, af'
                ei
                ret                             ; the call; it returns to c_back
c_di:
                ex      af, af'
                ret
c_back:
                ld      (rBC), bc
                ld      (rDE), de
                ld      (rHL), hl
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
                ld      (rFLG), a
                pop     hl
                ld      (rAF), hl
                ld      hl, SNAPB
                ld      (SNAPP), hl
                call    SNAPFN
                ld      de, (ptr)
                ld      hl, rAF+1
                call    two
                ld      a, (rFLG)
                call    one
                ld      a, (cur)                ; CHGMOD: BC, DE, HL are scratch
                cp      $D1
                jr      nz, c_regs
                ld      hl, 0
                ld      (rBC), hl
                ld      (rDE), hl
                ld      (rHL), hl
c_regs:
                ld      hl, rBC+1
                call    two
                ld      hl, rDE+1
                call    two
                ld      hl, rHL+1
                call    two
                ld      a, (SNAPB+1)
                call    one
                ld      a, (SNAPB+8)
                call    one
                ld      a, (RG1SAV)
                call    one
                ld      a, (RG8SAV)
                call    one
                ld      a, (SCRMOD)
                call    one
                ld      hl, PATBAS
                ld      bc, 4
                ldir
                ld      hl, FORCLR
                ldi
                ldi
                xor     a
                call    one
                call    one
                call    vsum
                ld      hl, (ATRBAS)
                call    peek4
                ld      hl, (ATRBAS)
                dec     h
                dec     h
                call    peek4
                ld      hl, $0100
                xor     a
                call    vaddr
                nop
                nop
                nop
                in      a, ($98)
                call    one
                ld      a, $5E
                call    one
                ld      (ptr), de
                ld      hl, (CAP+1)
                inc     hl
                ld      (CAP+1), hl
                ld      hl, (tp)
                ld      de, cases_end
                or      a
                sbc     hl, de
                jp      nz, c_next
                call    restore
                xor     a
                ld      (ACPAGE), a
                call    CHGMOD
                ld      a, $A5
                ld      (CAP), a
                ld      (DONE), a
                ei
fin:
                jr      fin

restore:
                ld      hl, BOOT
                ld      de, $F380
                ld      bc, $76
                ldir
                xor     a
                ld      (ACPAGE), a
                ld      ($F3DE), a              ; CNSDFG: no function keys
                ret

; the byte at HL, then the one before it, to DE on
two:
                ld      a, (hl)
                call    one
                dec     hl
                ld      a, (hl)
one:
                ld      (de), a
                inc     de
                ret

; sets the VRAM address to HL (0-$3FFF, plus $4000 for writing), 16 KB block A
vaddr:
                out     ($99), a
                ld      a, $8E
                out     ($99), a
                ld      a, l
                out     ($99), a
                ld      a, h
                out     ($99), a
                ret

; 4 bytes of VRAM at HL to DE on
peek4:
                ld      a, h
                rlca
                rlca
                and     3
                res     7, h
                res     6, h
                call    vaddr
                ld      b, 4
p4_l:
                nop
                nop
                nop
                in      a, ($98)
                call    one
                djnz    p4_l
                ret

; VRAM := $5A, all 128 KB
vfill:
                ld      c, 0
f_block:
                ld      hl, $4000
                ld      a, c
                call    vaddr
                ld      hl, $4000
f_byte:
                ld      a, $5A
                out     ($98), a
                dec     hl
                ld      a, h
                or      l
                jr      nz, f_byte
                inc     c
                ld      a, c
                cp      8
                jr      nz, f_block
f_end:
                xor     a
                ld      hl, 0
                jr      vaddr

; per 16 KB block the count and the sum to DE on
vsum:
                ld      c, 0
v_block:
                push    de
                ld      hl, 0
                ld      (cnt), hl
                ld      (sum), hl
v_sum:
                ld      a, c
                call    vaddr
                ld      hl, 0
v_byte:
                in      a, ($98)
                ld      b, a
                ld      a, c
                or      a
                jr      nz, v_count
                ld      a, (SCRMOD)
                cp      2
                jr      nc, v_count
                push    hl                      ; the font is left out
                ld      de, (CGPBAS)
                or      a
                sbc     hl, de
                ld      a, h
                pop     hl
                cp      8
                jr      c, v_next
v_count:
                push    hl
                ld      a, b
                cp      $5A
                jr      z, v_same
                ld      hl, (cnt)
                inc     hl
                ld      (cnt), hl
v_same:
                ld      hl, (sum)
                add     hl, hl
                jr      nc, v_nc
                inc     hl
v_nc:
                ld      e, b
                ld      d, 0
                add     hl, de
                pop     de                      ; the address, mixed in: runs of one byte
                ld      a, l                    ; would cancel out otherwise
                xor     e
                ld      l, a
                ld      a, h
                xor     d
                ld      h, a
                ld      (sum), hl
                ex      de, hl
v_next:
                inc     hl
                bit     6, h
                jr      z, v_byte
v_end:
                pop     de
                push    bc
                ld      hl, cnt
                ldi
                ldi
                ld      hl, sum
                ldi
                ldi
                pop     bc
                inc     c
                ld      a, c
                cp      8
                jr      nz, v_block
                ret

cases:
                dw      $00F5, $0000, $0000
                db      0, $00, $0A, $04, 0, 0, 0, 0, 0  ; 0 CLRSPR SCREEN 0
                dw      $00F5, $0000, $0000
                db      0, $00, $0A, $04, 1, 0, 0, 1, 0  ; 1 CLRSPR SCREEN 1
                dw      $00F5, $0000, $0000
                db      0, $00, $0A, $04, 2, 0, 0, 2, 0  ; 2 CLRSPR SCREEN 2
                dw      $00F5, $0000, $0000
                db      0, $00, $0A, $04, 3, 0, 0, 3, 0  ; 3 CLRSPR SCREEN 3
                dw      $00F5, $0000, $0000
                db      0, $00, $0A, $04, 4, 0, 0, 4, 0  ; 4 CLRSPR SCREEN 4
                dw      $00F5, $0000, $0000
                db      0, $00, $0A, $04, 5, 0, 0, 5, 0  ; 5 CLRSPR SCREEN 5
                dw      $00F5, $0000, $0000
                db      0, $00, $0A, $04, 6, 0, 0, 6, 0  ; 6 CLRSPR SCREEN 6
                dw      $00F5, $0000, $0000
                db      0, $00, $0A, $04, 7, 0, 0, 7, 0  ; 7 CLRSPR SCREEN 7
                dw      $00F5, $0000, $0000
                db      0, $00, $0A, $04, 8, 0, 0, 8, 0  ; 8 CLRSPR SCREEN 8
                dw      $00F5, $0000, $0000
                db      0, $00, $FF, $04, 1, 0, 0, 1, 0  ; 9 CLRSPR SCREEN 1 FORCLR FF
                dw      $00F5, $0000, $0000
                db      0, $00, $FF, $04, 4, 0, 0, 4, 0  ; 10 CLRSPR SCREEN 4 FORCLR FF
                dw      $00F5, $0000, $0000
                db      0, $00, $FF, $04, 5, 0, 0, 5, 0  ; 11 CLRSPR SCREEN 5 FORCLR FF
                dw      $00F5, $0000, $0000
                db      0, $00, $FF, $04, 8, 0, 0, 8, 0  ; 12 CLRSPR SCREEN 8 FORCLR FF
                dw      $00F5, $0000, $0000
                db      0, $00, $3A, $04, 5, 0, 0, 5, 0  ; 13 CLRSPR SCREEN 5 FORCLR 3A
                dw      $00F5, $0000, $0000
                db      0, $00, $0F, $04, 1, 2, 0, 1, 0  ; 14 CLRSPR SCREEN 1 16x16
                dw      $00F5, $0000, $0000
                db      0, $00, $0F, $04, 5, 2, 0, 5, 0  ; 15 CLRSPR SCREEN 5 16x16
                dw      $00F5, $0000, $0000
                db      0, $00, $0F, $04, 5, 1, 0, 5, 0  ; 16 CLRSPR SCREEN 5 magnified
                dw      $00F5, $3000, $2800
                db      0, $00, $0F, $04, 1, 0, 0, 1, 0  ; 17 CLRSPR SCREEN 1 moved
                dw      $00F5, $6000, $6E00
                db      0, $00, $0F, $04, 5, 0, 0, 5, 0  ; 18 CLRSPR SCREEN 5 moved
                dw      $00F5, $3C00, $3F80
                db      0, $00, $0F, $04, 5, 0, 0, 5, 0  ; 19 CLRSPR SCREEN 5 ATRBAS 3F80
                dw      $00F5, $C800, $C000
                db      0, $00, $0F, $04, 1, 0, 0, 1, 0  ; 20 CLRSPR SCREEN 1 ATRBAS C000
                dw      $00F5, $0000, $0000
                db      0, $00, $0F, $04, 5, 0, 1, 5, 0  ; 21 CLRSPR SCREEN 5 ACPAGE 1
                dw      $00F5, $0000, $0000
                db      0, $00, $0F, $04, 8, 0, 1, 8, 0  ; 22 CLRSPR SCREEN 8 ACPAGE 1
                dw      $00F5, $0000, $0000
                db      0, $00, $0F, $04, 1, 0, 1, 1, 0  ; 23 CLRSPR SCREEN 1 ACPAGE 1
                dw      $00F5, $0000, $0000
                db      0, $00, $0F, $04, 5, 0, 0, 1, 0  ; 24 CLRSPR SCREEN 5, SCRMOD 1
                dw      $00F5, $0000, $0000
                db      0, $00, $0F, $04, 1, 0, 0, 5, 0  ; 25 CLRSPR SCREEN 1, SCRMOD 5
                dw      $00F5, $0000, $0000
                db      0, $00, $0F, $04, 5, 0, 0, 9, 0  ; 26 CLRSPR SCREEN 5, SCRMOD 9
                dw      $00F5, $0000, $0000
                db      0, $00, $0F, $04, 5, 0, 0, 5, 1  ; 27 CLRSPR SCREEN 5 EI
                dw      $00F5, $0000, $0000
                db      0, $00, $0F, $04, 1, 0, 0, 1, 1  ; 28 CLRSPR SCREEN 1 EI
                dw      $0069, $0000, $0000
                db      1, $00, $0A, $04, 0, 0, 0, 0, 0  ; 29 main CLRSPR SCREEN 0
                dw      $0069, $0000, $0000
                db      1, $00, $0A, $04, 1, 0, 0, 1, 0  ; 30 main CLRSPR SCREEN 1
                dw      $0069, $0000, $0000
                db      1, $00, $0A, $04, 2, 0, 0, 2, 0  ; 31 main CLRSPR SCREEN 2
                dw      $0069, $0000, $0000
                db      1, $00, $0A, $04, 3, 0, 0, 3, 0  ; 32 main CLRSPR SCREEN 3
                dw      $0069, $0000, $0000
                db      1, $00, $0A, $04, 4, 0, 0, 4, 0  ; 33 main CLRSPR SCREEN 4
                dw      $0069, $0000, $0000
                db      1, $00, $0A, $04, 5, 0, 0, 5, 0  ; 34 main CLRSPR SCREEN 5
                dw      $0069, $0000, $0000
                db      1, $00, $0A, $04, 6, 0, 0, 6, 0  ; 35 main CLRSPR SCREEN 6
                dw      $0069, $0000, $0000
                db      1, $00, $0A, $04, 7, 0, 0, 7, 0  ; 36 main CLRSPR SCREEN 7
                dw      $0069, $0000, $0000
                db      1, $00, $0A, $04, 8, 0, 0, 8, 0  ; 37 main CLRSPR SCREEN 8
                dw      $0069, $0000, $0000
                db      1, $00, $FF, $04, 1, 0, 0, 1, 0  ; 38 main CLRSPR SCREEN 1 FORCLR FF
                dw      $0069, $0000, $0000
                db      1, $00, $FF, $04, 4, 0, 0, 4, 0  ; 39 main CLRSPR SCREEN 4 FORCLR FF
                dw      $0069, $0000, $0000
                db      1, $00, $FF, $04, 5, 0, 0, 5, 0  ; 40 main CLRSPR SCREEN 5 FORCLR FF
                dw      $0069, $0000, $0000
                db      1, $00, $FF, $04, 8, 0, 0, 8, 0  ; 41 main CLRSPR SCREEN 8 FORCLR FF
                dw      $0069, $0000, $0000
                db      1, $00, $3A, $04, 5, 0, 0, 5, 0  ; 42 main CLRSPR SCREEN 5 FORCLR 3A
                dw      $0069, $0000, $0000
                db      1, $00, $0F, $04, 1, 2, 0, 1, 0  ; 43 main CLRSPR SCREEN 1 16x16
                dw      $0069, $0000, $0000
                db      1, $00, $0F, $04, 5, 2, 0, 5, 0  ; 44 main CLRSPR SCREEN 5 16x16
                dw      $0069, $0000, $0000
                db      1, $00, $0F, $04, 5, 1, 0, 5, 0  ; 45 main CLRSPR SCREEN 5 magnified
                dw      $0069, $3000, $2800
                db      1, $00, $0F, $04, 1, 0, 0, 1, 0  ; 46 main CLRSPR SCREEN 1 moved
                dw      $0069, $6000, $6E00
                db      1, $00, $0F, $04, 5, 0, 0, 5, 0  ; 47 main CLRSPR SCREEN 5 moved
                dw      $0069, $3C00, $3F80
                db      1, $00, $0F, $04, 5, 0, 0, 5, 0  ; 48 main CLRSPR SCREEN 5 ATRBAS 3F80
                dw      $0069, $C800, $C000
                db      1, $00, $0F, $04, 1, 0, 0, 1, 0  ; 49 main CLRSPR SCREEN 1 ATRBAS C000
                dw      $0069, $0000, $0000
                db      1, $00, $0F, $04, 5, 0, 1, 5, 0  ; 50 main CLRSPR SCREEN 5 ACPAGE 1
                dw      $0069, $0000, $0000
                db      1, $00, $0F, $04, 8, 0, 1, 8, 0  ; 51 main CLRSPR SCREEN 8 ACPAGE 1
                dw      $0069, $0000, $0000
                db      1, $00, $0F, $04, 1, 0, 1, 1, 0  ; 52 main CLRSPR SCREEN 1 ACPAGE 1
                dw      $0069, $0000, $0000
                db      1, $00, $0F, $04, 5, 0, 0, 1, 0  ; 53 main CLRSPR SCREEN 5, SCRMOD 1
                dw      $0069, $0000, $0000
                db      1, $00, $0F, $04, 1, 0, 0, 5, 0  ; 54 main CLRSPR SCREEN 1, SCRMOD 5
                dw      $0069, $0000, $0000
                db      1, $00, $0F, $04, 5, 0, 0, 9, 0  ; 55 main CLRSPR SCREEN 5, SCRMOD 9
                dw      $0069, $0000, $0000
                db      1, $00, $0F, $04, 5, 0, 0, 5, 1  ; 56 main CLRSPR SCREEN 5 EI
                dw      $0069, $0000, $0000
                db      1, $00, $0F, $04, 1, 0, 0, 1, 1  ; 57 main CLRSPR SCREEN 1 EI
                dw      $00D1, $0000, $0000
                db      0, $00, $FF, $C5, 0, 0, 0, 0, 0  ; 58 CHGMOD 0 colours FF/C5
                dw      $00D1, $0000, $0000
                db      0, $01, $FF, $C5, 0, 0, 0, 0, 0  ; 59 CHGMOD 1 colours FF/C5
                dw      $00D1, $0000, $0000
                db      0, $02, $FF, $C5, 0, 0, 0, 0, 0  ; 60 CHGMOD 2 colours FF/C5
                dw      $00D1, $0000, $0000
                db      0, $03, $FF, $C5, 0, 0, 0, 0, 0  ; 61 CHGMOD 3 colours FF/C5
                dw      $00D1, $0000, $0000
                db      0, $04, $FF, $C5, 0, 0, 0, 0, 0  ; 62 CHGMOD 4 colours FF/C5
                dw      $00D1, $0000, $0000
                db      0, $05, $FF, $C5, 0, 0, 0, 0, 0  ; 63 CHGMOD 5 colours FF/C5
                dw      $00D1, $0000, $0000
                db      0, $06, $FF, $C5, 0, 0, 0, 0, 0  ; 64 CHGMOD 6 colours FF/C5
                dw      $00D1, $0000, $0000
                db      0, $07, $FF, $C5, 0, 0, 0, 0, 0  ; 65 CHGMOD 7 colours FF/C5
                dw      $00D1, $0000, $0000
                db      0, $08, $FF, $C5, 0, 0, 0, 0, 0  ; 66 CHGMOD 8 colours FF/C5
                dw      $00D1, $0000, $0000
                db      0, $01, $3A, $47, 0, 0, 0, 0, 0  ; 67 CHGMOD 1 colours 3A/47
                dw      $00D1, $0000, $0000
                db      0, $02, $3A, $47, 0, 0, 0, 0, 0  ; 68 CHGMOD 2 colours 3A/47
                dw      $00D1, $0000, $0000
                db      0, $03, $3A, $47, 0, 0, 0, 0, 0  ; 69 CHGMOD 3 colours 3A/47
                dw      $00D1, $0000, $0000
                db      0, $04, $3A, $47, 0, 0, 0, 0, 0  ; 70 CHGMOD 4 colours 3A/47
                dw      $00D1, $0000, $0000
                db      0, $05, $3A, $47, 0, 0, 0, 0, 0  ; 71 CHGMOD 5 colours 3A/47
                dw      $00D1, $0000, $0000
                db      0, $06, $3A, $47, 0, 0, 0, 0, 0  ; 72 CHGMOD 6 colours 3A/47
                dw      $00D1, $0000, $0000
                db      0, $08, $3A, $47, 0, 0, 0, 0, 0  ; 73 CHGMOD 8 colours 3A/47
cases_end:

                ds      $8000 - $, $FF
