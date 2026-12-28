; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSC10 -- docs/msx2/concepts/screen-modes.md: the pixels of SCREEN 10 (MSX2+): R#25 and RG25SAV $18 (YJK, YAE), bit 5 of
; MODE 0, SCRMOD 8. Each case (the table `cases`, 20 bytes): the entry (word, bit 15: main ROM, else the sub-ROM through
; EXTROM), A, BC, DE, HL, R#25, MODE's bit 5, ATRBYT, LOGOPR, BAKCLR, BDRATR, CLOC (its high byte 0), FORCLR, what is
; left out (1 F, 2 A, 4 B, 8 BC, DE and HL: scratch), GRPACX, GRPACY. On an MSX2 R#25 is left alone. CGPNT points into
; this cartridge, so that every machine has the same font.
; Before the call: CHGMOD 8; VRAM := a pattern of its address, all 128 KB; CMASK 50, GXPOS, GYPOS 110, 50.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case a 48-byte record from +3:
;   +0 A, F, +2 bit 7 IFF2 (read twice), +3 B, C, D, E, H, L, +9 ATRBYT, CLOC (word), CMASK, GRPACX, GRPACY (words),
;   +17 0 (3), +20 the bytes at X 96-111 of row 50, +36 the bytes of VRAM that are not the pattern's (24 bits) and a sum
;   that depends on their places (word), +41 the bytes at X 100-105 of row 51, +47 $5E.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsc10.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the VDP's registers
; and palette read by the debugger.
;
; @cap C000
; @caplen 1DC0
; @vdpfull E8F0 E900
; @timeout 5000
; @hostvram patt

CHGMOD  equ     $005F
EXTROM  equ     $015F
RG25SAV equ     $FFFA
MODE    equ     $FAFC
SCRMOD  equ     $FCAF
ACPAGE  equ     $FAF6
LINTTB  equ     $FBB2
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
plus    equ     $E917                   ; not 0: a V9958
modes   equ     $E918                   ; MODE at boot
cur     equ     $E920
SNAPB   equ     $E940
SAVE2   equ     $EA00                   ; $FFE7-$FFFC of the boot
BOOT    equ     $EB00                   ; $F380-$F3F5 of the boot

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $1DC0
                ld      (hl), 0
                ldir
                ld      a, $C9
                ld      (SNAPFN), a
                ld      a, ($002D)
                sub     2
                sbc     a, a
                cpl
                ld      (plus), a
                ld      a, (MODE)
                and     $DF
                ld      (modes), a
                ld      hl, $F380
                ld      de, BOOT
                ld      bc, $76
                ldir
                ld      hl, $FFE7
                ld      de, SAVE2
                ld      bc, $16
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
                jp      p, c_slot
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      a, (hl)
                and     $0C
                or      c
c_slot:
                ld      ($F91F), a              ; CGPNT: the font is $4400-$4BFF here, so that
                ld      hl, $4400               ; every machine has the same one
                ld      ($F920), hl
                ld      hl, CAP+3
                ld      (ptr), hl
                ld      hl, cases
                ld      (tp), hl
c_next:
                di
                ld      hl, (tp)
                ld      de, cur
                ld      bc, 20
                ldir
                ld      (tp), hl
                call    restore
                ld      hl, $C55A
                ld      ($F3E9), hl             ; FORCLR, BAKCLR for CHGMOD
                ld      a, $3C
                ld      ($F3EB), a
                ld      a, 8
                call    CHGMOD
                di
                call    vfill
                xor     a
                out     ($99), a
                ld      a, $80 + 16
                out     ($99), a
                ld      b, 16
                ld      a, $12
c_pal:
                out     ($9A), a                ; the palette before the call
                push    af
                and     7
                out     ($9A), a
                pop     af
                add     a, $15
                djnz    c_pal
                ld      a, (cur+9)
                call    set25
                ld      a, (cur+10)
                ld      b, a
                ld      a, (modes)
                or      b
                ld      (MODE), a
                ld      a, (cur+16)
                ld      ($F3E9), a              ; FORCLR
                ld      a, (cur+13)
                ld      ($F3EA), a              ; BAKCLR
                ld      a, (cur+15)
                ld      l, a
                ld      h, 0
                ld      ($F92A), hl             ; CLOC
                ld      a, 50
                ld      ($F92C), a              ; CMASK
                ld      a, (cur+11)
                ld      ($F3F2), a              ; ATRBYT
                ld      a, (cur+14)
                ld      ($FCB2), a              ; BDRATR
                ld      hl, 110
                ld      ($FCB3), hl             ; GXPOS
                ld      l, 50
                ld      ($FCB5), hl             ; GYPOS
                ld      a, (cur+18)
                ld      l, a
                ld      ($FCB7), hl             ; GRPACX
                ld      a, (cur+19)
                ld      l, a
                ld      ($FCB9), hl             ; GRPACY
                ld      a, (cur+12)
                ld      ($FB02), a              ; LOGOPR
                ld      hl, LINTTB
                ld      a, $C0
c_links:
                ld      (hl), a
                inc     hl
                inc     a
                cp      $C0 + 24
                jr      nz, c_links
                ld      a, $FF                  ; no key scan during a case
                ld      ($F3F6), a
                ld      hl, c_back
                push    hl
                ld      a, (cur+2)
                ld      h, a
                ld      l, $D7
                push    hl
                ld      hl, (cur)
                ld      a, h
                res     7, h
                push    hl
                pop     ix
                ld      bc, (cur+3)
                ld      de, (cur+5)
                ld      hl, (cur+7)
                add     a, a
                jr      c, c_main
                pop     af
                jp      EXTROM                  ; it returns to c_back
c_main:
                pop     af
                jp      (ix)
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
                ld      a, (cur+17)
                ld      hl, rAF
                call    leave
                inc     hl
                call    leave
                ld      hl, rBC+1
                call    leave
                rrca
                jr      nc, c_keep
                ld      hl, 0
                ld      (rBC), hl
                ld      (rDE), hl
                ld      (rHL), hl
c_keep:
                ld      de, (ptr)
                ld      hl, rAF+1
                call    two
                ld      a, (rFLG)
                call    one
                ld      hl, rBC+1
                call    two
                ld      hl, rDE+1
                call    two
                ld      hl, rHL+1
                call    two
                ld      a, ($F3F2)              ; ATRBYT
                call    one
                ld      hl, $F92A               ; CLOC, CMASK
                ld      bc, 3
                ldir
                ld      hl, $FCB7               ; GRPACX, GRPACY
                ld      bc, 4
                ldir
                xor     a
                call    one
                call    one
                call    one
c_ce:
                ld      a, 2                    ; the VDP's command may still run
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                in      a, ($99)
                rra
                jr      c, c_ce
                xor     a
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                ld      hl, $3260               ; X 96-111 of row 50
                xor     a
                call    vaddr
                ld      b, 16
c_row:
                in      a, ($98)
                call    one
                djnz    c_row
                call    vsum
                ld      hl, $3364               ; X 100-105 of row 51
                xor     a
                call    vaddr
                ld      b, 6
c_row2:
                in      a, ($98)
                call    one
                djnz    c_row2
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
                ld      hl, SAVE2
                ld      de, $FFE7
                ld      bc, $16
                ldir
                xor     a
                ld      (ACPAGE), a
                ld      (ACPAGE-1), a
                ld      ($F3DE), a              ; CNSDFG: no function keys
                ld      a, (modes)
                ld      (MODE), a
                xor     a

; R#25 and its copy := A on a V9958
set25:
                ld      b, a
                ld      a, (plus)
                or      a
                ret     z
                ld      a, b
                ld      (RG25SAV), a
                out     ($99), a
                ld      a, $80 + 25
                out     ($99), a
                ret

; the next bit of A: the byte at HL := 0
leave:
                rrca
                ret     nc
                ld      (hl), 0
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

; E := the pattern's key for the page H (0-$3F) of block C: the byte at HL is L XOR E
patt:
                ld      a, h
                add     a, a
                add     a, a
                add     a, h
                xor     c
                xor     $5A
                ld      e, a
                ret

; VRAM := the pattern, all 128 KB
vfill:
                ld      c, 0
f_block:
                ld      hl, $4000
                ld      a, c
                call    vaddr
                ld      hl, 0
f_page:
                call    patt
f_byte:
                ld      a, l
                xor     e
                out     ($98), a
                inc     l
                jp      nz, f_byte
                inc     h
                bit     6, h
                jr      z, f_page
                inc     c
                ld      a, c
                cp      8
                jr      nz, f_block
f_end:
                xor     a
                ld      hl, 0
                jr      vaddr

; of the bytes that are not the pattern's, the count and the sum to DE on
vsum:
                push    de
                ld      hl, 0
                ld      (cnt), hl
                ld      (cnt+1), hl
                ld      (sum), hl
                ld      c, 0
v_block:
                ld      hl, 0                   ; before vaddr: a read address, so that the VDP fetches ahead
                ld      a, c
                call    vaddr
v_page:
                call    patt
v_byte:
                in      a, ($98)
                ld      b, a
                xor     l
                cp      e
                jp      nz, v_diff
v_next:
                inc     l
                jp      nz, v_byte
                inc     h
                bit     6, h
                jr      z, v_page
v_end:
                inc     c
                ld      a, c
                cp      8
                jr      nz, v_block
                pop     de
                ld      hl, cnt
                ldi
                ldi
                ldi
                ld      hl, sum
                ldi
                ldi
                ret

; B is the byte at HL, block C
v_diff:
                push    de
                push    hl
v_count:
                ld      hl, (cnt)
                inc     hl
                ld      (cnt), hl
                ld      a, h
                or      l
                jr      nz, v_c16
                ld      hl, cnt+2
                inc     (hl)
v_c16:
                ld      hl, (sum)
                add     hl, hl
                jr      nc, v_nc
                inc     hl
v_nc:
                ld      e, b
                ld      d, 0
                add     hl, de
                pop     de                      ; the address, mixed in: runs of one byte
                push    de                      ; would cancel out otherwise
                ld      a, l
                xor     e
                ld      l, a
                ld      a, h
                xor     d
                ld      h, a
                ld      (sum), hl
v_done:
                pop     hl
                pop     de
                jp      v_next


cases:
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $00, $05
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 0 SETC, R#25 00 MODE 00
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $00, $05
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 1 SETC, R#25 08 MODE 00
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $10, $00, $05
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 2 SETC, R#25 10 MODE 00
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 3 SETC, R#25 18 MODE 00
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $1C, $00, $05
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 4 SETC, R#25 1C MODE 00
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $F8, $00, $05
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 5 SETC, R#25 F8 MODE 00
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $00, $20, $05
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 6 SETC, R#25 00 MODE 20
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $08, $20, $05
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 7 SETC, R#25 08 MODE 20
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $10, $20, $05
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 8 SETC, R#25 10 MODE 20
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $20, $05
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 9 SETC, R#25 18 MODE 20
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $1C, $20, $05
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 10 SETC, R#25 1C MODE 20
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $F8, $20, $05
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 11 SETC, R#25 F8 MODE 20
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $60, $05, 0, $64, $32  ; 12 SETC X 96
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $67, $05, 0, $64, $32  ; 13 SETC X 103
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $68, $05, 0, $64, $32  ; 14 SETC X 104
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $6F, $05, 0, $64, $32  ; 15 SETC X 111
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $5A
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 16 SETC colour 5A
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 17 DOGRPH op 0
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $01, $09, $05, $64, $05, 0, $64, $32  ; 18 DOGRPH op 1
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $02, $09, $05, $64, $05, 0, $64, $32  ; 19 DOGRPH op 2
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $03, $09, $05, $64, $05, 0, $64, $32  ; 20 DOGRPH op 3
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $04, $09, $05, $64, $05, 0, $64, $32  ; 21 DOGRPH op 4
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $05, $09, $05, $64, $05, 0, $64, $32  ; 22 DOGRPH op 5
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $06, $09, $05, $64, $05, 0, $64, $32  ; 23 DOGRPH op 6
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $07, $09, $05, $64, $05, 0, $64, $32  ; 24 DOGRPH op 7
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $08, $09, $05, $64, $05, 0, $64, $32  ; 25 DOGRPH op 8
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $09, $09, $05, $64, $05, 0, $64, $32  ; 26 DOGRPH op 9
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $0A, $09, $05, $64, $05, 0, $64, $32  ; 27 DOGRPH op 10
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $0B, $09, $05, $64, $05, 0, $64, $32  ; 28 DOGRPH op 11
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $0C, $09, $05, $64, $05, 0, $64, $32  ; 29 DOGRPH op 12
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $0D, $09, $05, $64, $05, 0, $64, $32  ; 30 DOGRPH op 13
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $0E, $09, $05, $64, $05, 0, $64, $32  ; 31 DOGRPH op 14
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $0F, $09, $05, $64, $05, 0, $64, $32  ; 32 DOGRPH op 15
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $00
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 33 DOGRPH colour 00
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $0F
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 34 DOGRPH colour 0F
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $5A
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 35 DOGRPH colour 5A
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $F7
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 36 DOGRPH colour F7
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $13, $09, $05, $64, $05, 0, $64, $32  ; 37 DOGRPH op 13, bits above
                dw      $00CD
                db      $35
                dw      $0061, $0031, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $64, $05, 12, $64, $32  ; 38 NVBXFL op 0
                dw      $00CD
                db      $35
                dw      $0061, $0031, $0503
                db      $18, $00, $05
                db      $01, $09, $05, $64, $05, 12, $64, $32  ; 39 NVBXFL op 1
                dw      $00CD
                db      $35
                dw      $0061, $0031, $0503
                db      $18, $00, $05
                db      $02, $09, $05, $64, $05, 12, $64, $32  ; 40 NVBXFL op 2
                dw      $00CD
                db      $35
                dw      $0061, $0031, $0503
                db      $18, $00, $05
                db      $03, $09, $05, $64, $05, 12, $64, $32  ; 41 NVBXFL op 3
                dw      $00CD
                db      $35
                dw      $0061, $0031, $0503
                db      $18, $00, $05
                db      $04, $09, $05, $64, $05, 12, $64, $32  ; 42 NVBXFL op 4
                dw      $00CD
                db      $35
                dw      $0061, $0031, $0503
                db      $18, $00, $05
                db      $08, $09, $05, $64, $05, 12, $64, $32  ; 43 NVBXFL op 8
                dw      $00CD
                db      $35
                dw      $0061, $0031, $0503
                db      $18, $00, $05
                db      $09, $09, $05, $64, $05, 12, $64, $32  ; 44 NVBXFL op 9
                dw      $00CD
                db      $35
                dw      $0061, $0031, $0503
                db      $18, $00, $05
                db      $0A, $09, $05, $64, $05, 12, $64, $32  ; 45 NVBXFL op 10
                dw      $00CD
                db      $35
                dw      $0061, $0031, $0503
                db      $18, $00, $05
                db      $0B, $09, $05, $64, $05, 12, $64, $32  ; 46 NVBXFL op 11
                dw      $00CD
                db      $35
                dw      $0061, $0031, $0503
                db      $18, $00, $5A
                db      $00, $09, $05, $64, $05, 12, $64, $32  ; 47 NVBXFL colour 5A
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $10, $09, $05, $64, $05, 0, $64, $32  ; 48 DOGRPH op 10
                dw      $0085
                db      $35
                dw      $0061, $0032, $0503
                db      $18, $00, $05
                db      $30, $09, $05, $64, $05, 0, $64, $32  ; 49 DOGRPH op 30
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $03, $09, $05, $64, $05, 0, $64, $32  ; 50 SETC op 3
                dw      $009D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $00
                db      $08, $09, $05, $64, $05, 0, $64, $32  ; 51 SETC op 8 colour 0
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $00, $00, $05
                db      $00, $09, $05, $C8, $05, 1, $64, $32  ; 52 GRPPRT A, X 200, SCREEN 8
                dw      $0089
                db      $0D
                dw      $0064, $0032, $0503
                db      $00, $00, $05
                db      $00, $09, $05, $C8, $05, 1, $64, $32  ; 53 GRPPRT CR, X 200, SCREEN 8
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $00, $00, $05
                db      $00, $09, $05, $C8, $05, 1, $64, $D4  ; 54 GRPPRT off the bottom, X 200, SCREEN 8
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $00, $00, $05
                db      $00, $09, $05, $C8, $05, 1, $64, $D0  ; 55 GRPPRT at the bottom, X 200, SCREEN 8
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $00, $00, $05
                db      $00, $09, $05, $C8, $05, 1, $FA, $32  ; 56 GRPPRT at the right, X 200, SCREEN 8
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $00, $00, $05
                db      $03, $09, $05, $C8, $05, 1, $FA, $32  ; 57 GRPPRT at the right, op 3, X 200, SCREEN 8
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $C8, $05, 0, $64, $32  ; 58 GRPPRT A, X 200, SCREEN 10
                dw      $0089
                db      $0D
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $C8, $05, 0, $64, $32  ; 59 GRPPRT CR, X 200, SCREEN 10
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $C8, $05, 0, $64, $D4  ; 60 GRPPRT off the bottom, X 200, SCREEN 10
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $C8, $05, 0, $64, $D0  ; 61 GRPPRT at the bottom, X 200, SCREEN 10
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $C8, $05, 0, $FA, $32  ; 62 GRPPRT at the right, X 200, SCREEN 10
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $03, $09, $05, $C8, $05, 0, $FA, $32  ; 63 GRPPRT at the right, op 3, X 200, SCREEN 10
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $20, $05
                db      $00, $09, $05, $C8, $05, 1, $64, $32  ; 64 GRPPRT A, X 200, SCREEN 11
                dw      $0089
                db      $0D
                dw      $0064, $0032, $0503
                db      $18, $20, $05
                db      $00, $09, $05, $C8, $05, 1, $64, $32  ; 65 GRPPRT CR, X 200, SCREEN 11
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $20, $05
                db      $00, $09, $05, $C8, $05, 1, $64, $D4  ; 66 GRPPRT off the bottom, X 200, SCREEN 11
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $20, $05
                db      $00, $09, $05, $C8, $05, 1, $64, $D0  ; 67 GRPPRT at the bottom, X 200, SCREEN 11
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $20, $05
                db      $00, $09, $05, $C8, $05, 1, $FA, $32  ; 68 GRPPRT at the right, X 200, SCREEN 11
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $20, $05
                db      $03, $09, $05, $C8, $05, 1, $FA, $32  ; 69 GRPPRT at the right, op 3, X 200, SCREEN 11
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $08, $20, $05
                db      $00, $09, $05, $C8, $05, 1, $64, $32  ; 70 GRPPRT A, X 200, SCREEN 12
                dw      $0089
                db      $0D
                dw      $0064, $0032, $0503
                db      $08, $20, $05
                db      $00, $09, $05, $C8, $05, 1, $64, $32  ; 71 GRPPRT CR, X 200, SCREEN 12
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $08, $20, $05
                db      $00, $09, $05, $C8, $05, 1, $64, $D4  ; 72 GRPPRT off the bottom, X 200, SCREEN 12
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $08, $20, $05
                db      $00, $09, $05, $C8, $05, 1, $64, $D0  ; 73 GRPPRT at the bottom, X 200, SCREEN 12
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $08, $20, $05
                db      $00, $09, $05, $C8, $05, 1, $FA, $32  ; 74 GRPPRT at the right, X 200, SCREEN 12
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $08, $20, $05
                db      $03, $09, $05, $C8, $05, 1, $FA, $32  ; 75 GRPPRT at the right, op 3, X 200, SCREEN 12
                dw      $00C1
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $05
                db      $00, $09, $00, $A8, $05, 7, $64, $32  ; 76 SCANR border 0 X 168
                dw      $00C1
                db      $35
                dw      $0064, $0008, $0503
                db      $18, $00, $05
                db      $00, $09, $00, $A8, $05, 7, $64, $32  ; 77 SCANR border 0 X 168 DE 8
                dw      $00C1
                db      $35
                dw      $0064, $0004, $0503
                db      $18, $00, $05
                db      $00, $09, $00, $A8, $05, 7, $64, $32  ; 78 SCANR border 0 X 168 DE 4
                dw      $00C1
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $05
                db      $00, $09, $07, $F8, $05, 7, $64, $32  ; 79 SCANR border 7 X 248, colour 5 there
                dw      $00C1
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $04
                db      $00, $09, $07, $F8, $05, 7, $64, $32  ; 80 SCANR border 7 X 248, colour 4
                dw      $00C1
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $05
                db      $03, $09, $00, $64, $05, 7, $64, $32  ; 81 SCANR op 3
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $0C
                db      $00, $09, $07, $70, $05, 7, $64, $32  ; 82 SCANL border 7, colour C there
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $0C
                db      $00, $09, $08, $6C, $05, 7, $64, $32  ; 83 SCANL border 8 X 108, colour C
                dw      $00C9
                db      $35
                dw      $0061, $0030, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $64, $05, 8, $64, $32  ; 84 NVBXLN op 0
                dw      $00C9
                db      $35
                dw      $0061, $0030, $0503
                db      $18, $00, $05
                db      $03, $09, $05, $64, $05, 8, $64, $32  ; 85 NVBXLN op 3
                dw      $00C9
                db      $35
                dw      $0061, $0030, $0503
                db      $18, $00, $05
                db      $08, $09, $05, $64, $05, 8, $64, $32  ; 86 NVBXLN op 8
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 87 GRPPRT op 0
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $01, $09, $05, $64, $05, 0, $64, $32  ; 88 GRPPRT op 1
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $02, $09, $05, $64, $05, 0, $64, $32  ; 89 GRPPRT op 2
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $03, $09, $05, $64, $05, 0, $64, $32  ; 90 GRPPRT op 3
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $04, $09, $05, $64, $05, 0, $64, $32  ; 91 GRPPRT op 4
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $08, $09, $05, $64, $05, 0, $64, $32  ; 92 GRPPRT op 8
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $09, $09, $05, $64, $05, 0, $64, $32  ; 93 GRPPRT op 9
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $0A, $09, $05, $64, $05, 0, $64, $32  ; 94 GRPPRT op 10
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $0B, $09, $05, $64, $05, 0, $64, $32  ; 95 GRPPRT op 11
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $C9, $05, $64, $5A, 0, $64, $32  ; 96 GRPPRT colours 5A C9
                dw      $0089
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $08, $00, $05, $64, $00, 0, $64, $32  ; 97 GRPPRT colours 0 0 op 8
                dw      $0089
                db      $0D
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 98 GRPPRT CR
                dw      $0089
                db      $00
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 99 GRPPRT 00
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $60, $05, 1, $64, $32  ; 100 READC X 96
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $61, $05, 1, $64, $32  ; 101 READC X 97
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $62, $05, 1, $64, $32  ; 102 READC X 98
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $63, $05, 1, $64, $32  ; 103 READC X 99
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 104 READC X 100
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $65, $05, 1, $64, $32  ; 105 READC X 101
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $66, $05, 1, $64, $32  ; 106 READC X 102
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $67, $05, 1, $64, $32  ; 107 READC X 103
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $68, $05, 1, $64, $32  ; 108 READC X 104
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $69, $05, 1, $64, $32  ; 109 READC X 105
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $6A, $05, 1, $64, $32  ; 110 READC X 106
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $6B, $05, 1, $64, $32  ; 111 READC X 107
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $6C, $05, 1, $64, $32  ; 112 READC X 108
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $6D, $05, 1, $64, $32  ; 113 READC X 109
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $6E, $05, 1, $64, $32  ; 114 READC X 110
                dw      $0095
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $6F, $05, 1, $64, $32  ; 115 READC X 111
                dw      $0099
                db      $00
                dw      $0064, $0032, $0503
                db      $18, $00, $77
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 116 SETATR 00
                dw      $0099
                db      $05
                dw      $0064, $0032, $0503
                db      $18, $00, $77
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 117 SETATR 05
                dw      $0099
                db      $0F
                dw      $0064, $0032, $0503
                db      $18, $00, $77
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 118 SETATR 0F
                dw      $0099
                db      $10
                dw      $0064, $0032, $0503
                db      $18, $00, $77
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 119 SETATR 10
                dw      $0099
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $77
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 120 SETATR 35
                dw      $0099
                db      $80
                dw      $0064, $0032, $0503
                db      $18, $00, $77
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 121 SETATR 80
                dw      $0099
                db      $FF
                dw      $0064, $0032, $0503
                db      $18, $00, $77
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 122 SETATR FF
                dw      $00C1
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $05
                db      $00, $09, $00, $64, $05, 7, $64, $32  ; 123 SCANR border 00
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $00, $6C, $05, 7, $64, $32  ; 124 SCANL border 00
                dw      $00C1
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $05
                db      $00, $09, $01, $64, $05, 7, $64, $32  ; 125 SCANR border 01
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $01, $6C, $05, 7, $64, $32  ; 126 SCANL border 01
                dw      $00C1
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $05
                db      $00, $09, $06, $64, $05, 7, $64, $32  ; 127 SCANR border 06
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $06, $6C, $05, 7, $64, $32  ; 128 SCANL border 06
                dw      $00C1
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $05
                db      $00, $09, $07, $64, $05, 7, $64, $32  ; 129 SCANR border 07
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $07, $6C, $05, 7, $64, $32  ; 130 SCANL border 07
                dw      $00C1
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $05
                db      $00, $09, $0F, $64, $05, 7, $64, $32  ; 131 SCANR border 0F
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $0F, $6C, $05, 7, $64, $32  ; 132 SCANL border 0F
                dw      $00C1
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $05
                db      $00, $09, $FF, $64, $05, 7, $64, $32  ; 133 SCANR border FF
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $FF, $6C, $05, 7, $64, $32  ; 134 SCANL border FF
                dw      $00C1
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $05
                db      $00, $09, $56, $64, $05, 7, $64, $32  ; 135 SCANR border 56
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $56, $6C, $05, 7, $64, $32  ; 136 SCANL border 56
                dw      $00C1
                db      $35
                dw      $0064, $0001, $0503
                db      $18, $00, $05
                db      $00, $09, $FF, $64, $05, 7, $64, $32  ; 137 SCANR DE 1
                dw      $00C1
                db      $35
                dw      $0064, $0020, $0503
                db      $18, $00, $05
                db      $00, $09, $FF, $68, $05, 7, $64, $32  ; 138 SCANR X 104
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $01, $05, 7, $64, $32  ; 139 SCANL X 1
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $00, $05, 7, $64, $32  ; 140 SCANL X 0
                dw      $00C1
                db      $35
                dw      $0064, $0020, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $FA, $05, 7, $64, $32  ; 141 SCANR X 250
                dw      $00C1
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $5A
                db      $00, $09, $05, $64, $05, 7, $64, $32  ; 142 SCANR colour 5A
                dw      $00C5
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $5A
                db      $00, $09, $05, $6C, $05, 7, $64, $32  ; 143 SCANL colour 5A
                dw      $0115
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $00, $05, $64, $05, 15, $64, $32  ; 144 CLS colour 00
                dw      $0115
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $05, $05, $64, $05, 15, $64, $32  ; 145 CLS colour 05
                dw      $0115
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $0F, $05, $64, $05, 15, $64, $32  ; 146 CLS colour 0F
                dw      $0115
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $5A, $05, $64, $05, 15, $64, $32  ; 147 CLS colour 5A
                dw      $811A
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $77
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 148 SETATR 35 in main
                dw      $811A
                db      $05
                dw      $0064, $0032, $0503
                db      $18, $00, $77
                db      $00, $09, $05, $64, $05, 0, $64, $32  ; 149 SETATR 05 in main
                dw      $811D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 150 READC in main
                dw      $811D
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $68, $05, 1, $64, $32  ; 151 READC X 104 in main
                dw      $8120
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $64, $05, 9, $64, $32  ; 152 SETC in main
                dw      $8120
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $03, $09, $05, $64, $05, 9, $64, $32  ; 153 SETC op 3 in main
                dw      $812C
                db      $35
                dw      $0064, $0010, $0503
                db      $18, $00, $05
                db      $00, $09, $FF, $64, $05, 7, $64, $32  ; 154 SCANR in main
                dw      $812F
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $FF, $6C, $05, 7, $64, $32  ; 155 SCANL in main
                dw      $808D
                db      $41
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $64, $05, 1, $64, $32  ; 156 GRPPRT in main
                dw      $80C3
                db      $35
                dw      $0064, $0032, $0503
                db      $18, $00, $05
                db      $00, $09, $05, $64, $05, 15, $64, $32  ; 157 CLS in main
cases_end:

                ds      $8000 - $, $FF
