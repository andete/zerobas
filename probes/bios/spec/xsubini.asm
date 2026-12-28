; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSUBINI -- docs/msx2/sub/CHGMOD.md, INITXT.md, INIT32.md, INIGRP.md, INIMLT.md through EXTROM and at the main ROM's
; entries. The previous screen mode is set by the main CHGMOD; then VRAM := $5A.
; Each case (the table `cases`, 12 bytes): the entry (word), 1 for the main ROM's, RG0SAV, RG1SAV-RG7SAV (one value),
; RG8SAV, RG9SAV, LINL40, the previous mode, the set of the 20 table address cells $F3B3-$F3DA (0: the boot's
; values), 1 for EI + 2 for the function key line on, A. The copies of R#10-R#14, R#18-R#23 are `highs`; LINLEN 20,
; LINL32 33, SCRMOD 7, OLDSCR 6,
; FORCLR, BAKCLR, BDRCLR $0A, $05, $03, CSRY, CSRX 9, 7. F $D7 at the call.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case an 88-byte record from +3:
;   +0 A, +1 F, +2 bit 7 IFF2 (read twice), +3 0, +4 R#0-R#14 (the debugger),
;   +19 RG0SAV-RG7SAV, +27 RG8SAV-RG14SAV, +34 R#18-R#23, +40 NAMBAS-ATRBAS, +48 SCRMOD, OLDSCR, LINLEN, CSRY, CSRX,
;   DPPAGE, ACPAGE, +55 TXTCOL, +57 ASPCT1, ASPCT2, +61 per 16 KB of VRAM the bytes that are not $5A (8 words; without
;     the font in SCREEN 0 and 1),
;   +77 the sum of the first 16 KB without the 2048 bytes at CGPBAS (word; SCREEN 0 and 1), +79 the sum of the rest
;   (word), +81 the first 6 bytes at ATRBAS, +87 $5E.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsubini.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the VDP's registers
; read by the debugger.
;
; @cap C000
; @caplen 1620
; @vdpfull E8F0 E900
; @timeout 900
; @hostvram 5A cnt sumn

CHGMOD  equ     $005F
EXTROM  equ     $015F
LINLEN  equ     $F3B0
TXTNAM  equ     $F3B3
RG0SAV  equ     $F3DF
RG8SAV  equ     $FFE7
SCRMOD  equ     $FCAF
DONE    equ     $C000
CAP     equ     $C001
SNAPFN  equ     $E8F0
SNAPP   equ     $E900
ptr     equ     $E904
tp      equ     $E906
rAF     equ     $E908
rFLG    equ     $E90A
cur     equ     $E910
SNAPB   equ     $E940
KEEP    equ     $EA00                   ; the ranges as they were before the call
BOOT    equ     $EB00                   ; $F380-$F3F5 of the boot
cnt     equ     $E920
sum0    equ     $E922                   ; then sumn
sumn    equ     $E924
HIGHB   equ     $EB80                   ; RG8SAV-RG14SAV of the boot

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
                ld      hl, RG8SAV
                ld      de, HIGHB
                ld      bc, 22
                ldir
                ld      hl, CAP+3
                ld      (ptr), hl
                ld      hl, cases
                ld      (tp), hl
c_next:
                di
                ld      hl, (tp)
                ld      de, cur
                ld      bc, 12
                ldir
                ld      (tp), hl
                call    restore
                xor     a                       ; no line interrupt left over from the last case
                out     ($99), a
                ld      a, $80
                out     ($99), a
                ld      a, 1
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                in      a, ($99)                ; S#1
                xor     a
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                xor     a
                ld      ($F3DE), a              ; CNSDFG: no function keys
                ld      a, (cur+8)
                call    CHGMOD
                di
                call    vfill
                ld      hl, highs               ; the copies
                ld      de, RG8SAV+2
                ld      bc, 5
                ldir
                ld      de, RG8SAV+10
                ld      bc, 6
                ldir
                ld      hl, RG0SAV
                ld      a, (cur+3)
                ld      (hl), a
                ld      a, (cur+4)
                ld      b, 7
c_copy:
                inc     hl
                ld      (hl), a
                djnz    c_copy
                ld      a, (cur+5)
                ld      (RG8SAV), a
                ld      a, (cur+6)
                ld      (RG8SAV+1), a
                ld      a, (cur+7)
                ld      ($F3AE), a              ; LINL40
                ld      a, 33
                ld      ($F3AF), a
                ld      a, 20
                ld      (LINLEN), a
                ld      hl, $0607               ; SCRMOD, OLDSCR
                ld      (SCRMOD), hl
                ld      hl, $0709               ; CSRY, CSRX
                ld      ($F3DC), hl
                ld      hl, $050A
                ld      ($F3E9), hl
                ld      a, 3
                ld      ($F3EB), a
                ld      a, (cur+9)
                or      a
                jr      z, c_cells
                cp      4
                jr      nc, c_cells
                ld      hl, bases - 40
                ld      de, 40
c_base:
                add     hl, de
                dec     a
                jr      nz, c_base
                ld      de, TXTNAM
                ld      bc, 40
                ldir
c_cells:
                ld      a, $FF                  ; no key scan during a case
                ld      ($F3F6), a
                ld      a, (cur+10)
                and     2
                jr      z, c_keys
                ld      a, $FF
c_keys:
                ld      ($F3DE), a
                ld      a, (cur+11)
                ld      h, a
                ld      l, $D7
                push    hl
                pop     af
                ex      af, af'
                ld      hl, c_back
                push    hl
                ld      hl, (cur)
                ld      a, (cur+2)
                or      a
                jr      z, c_sub
                push    hl
                ld      ix, $1357
                jr      c_go
c_sub:
                push    hl
                pop     ix
                ld      hl, EXTROM
                push    hl
c_go:
                ld      iy, $1A2B
                ld      a, (cur+10)
                and     1
                jr      z, c_di
                ex      af, af'
                ei
                ret                             ; the call; it returns to c_back
c_di:
                ex      af, af'
                ret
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
                ld      (rFLG), a
                pop     hl
                ld      (rAF), hl
                ld      hl, SNAPB
                ld      (SNAPP), hl
                call    SNAPFN
                ld      de, (ptr)
                ld      a, (rAF+1)
                ld      (de), a
                inc     de
                ld      a, (rAF)
                ld      (de), a
                inc     de
                ld      a, (rFLG)
                ld      (de), a
                inc     de
                xor     a
                ld      (de), a
                inc     de
                ld      hl, SNAPB
                ld      bc, 15
                ldir
                ld      hl, RG0SAV
                ld      bc, 8
                ldir
                ld      hl, RG8SAV
                ld      bc, 7
                ldir
                ld      hl, SNAPB+18
                ld      bc, 6
                ldir
                ld      hl, $F922
                ld      bc, 8
                ldir
                ld      hl, (SCRMOD)
                ex      de, hl
                ld      (hl), e
                inc     hl
                ld      (hl), d
                inc     hl
                ex      de, hl
                ld      a, (LINLEN)
                ld      (de), a
                inc     de
                ld      hl, $F3DC
                ldi
                ldi
                ld      hl, $FAF5
                ldi
                ldi
                ld      hl, $F3B5
                ldi
                ldi
                ld      hl, $F40B
                ld      bc, 4
                ldir
                call    vsum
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
                ld      hl, HIGHB
                ld      de, RG8SAV
                ld      bc, 22
                ldir
                ret

; sets the VRAM address to HL, 16 KB block A, plus $4000 for writing
vaddr:
                out     ($99), a
                ld      a, $8E
                out     ($99), a
                ld      a, l
                out     ($99), a
                ld      a, h
                out     ($99), a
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

; the counts, the sums and the sprite bytes to DE on. SCRMOD 5 and up keep the VDP's own order of the bytes.
vsum:
                push    de
                ld      hl, 0
                ld      (sum0), hl
                ld      (sumn), hl
                ld      c, 0
v_block:
                ld      hl, 0
                ld      (cnt), hl
v_sum:
                ld      a, c
                call    vaddr
                ld      hl, 0
v_byte:
                in      a, ($98)
                ld      e, a
                ld      a, c
                or      a
                jr      nz, v_count
                ld      a, (SCRMOD)
                cp      2
                jr      nc, v_count
                push    hl                      ; the font is left out
                push    de
                ld      de, ($F924)
                or      a
                sbc     hl, de
                ld      a, h
                pop     de
                pop     hl
                cp      8
                jr      c, v_next
v_count:
                ld      a, e
                cp      $5A
                jr      z, v_same
                push    hl
                ld      hl, (cnt)
                inc     hl
                ld      (cnt), hl
                pop     hl
v_same:
                ld      a, c
                or      a
                jr      nz, v_rest
                push    hl
                ld      hl, (sum0)
                ld      d, 0
                add     hl, hl                  ; the order counts too
                jr      nc, v_nc
                inc     hl
v_nc:
                add     hl, de
                pop     de                      ; the address, mixed in: runs of one byte
                ld      a, l                    ; would cancel out otherwise
                xor     e
                ld      l, a
                ld      a, h
                xor     d
                ld      h, a
                ld      (sum0), hl
                ex      de, hl
                jr      v_next
v_rest:
                push    hl
                ld      hl, (sumn)
                ld      d, 0
                add     hl, hl
                jr      nc, v_nr
                inc     hl
v_nr:
                add     hl, de
                pop     de                      ; the address, mixed in: runs of one byte
                ld      a, l                    ; would cancel out otherwise
                xor     e
                ld      l, a
                ld      a, h
                xor     d
                ld      h, a
                ld      (sumn), hl
                ex      de, hl
v_next:
                inc     hl
                bit     6, h
                jp      z, v_byte
v_end:
                pop     de
                ld      hl, cnt
                ldi
                ldi
                push    de
                inc     c
                inc     c
                inc     c                       ; LDI took 2 off C
                ld      a, c
                cp      8
                jp      nz, v_block
                pop     de
                ld      hl, sum0
                ld      bc, 4
                ldir
                ld      hl, ($F928)             ; ATRBAS; inside the font: 0
                push    hl
                ld      bc, ($F924)
                or      a
                sbc     hl, bc
                ld      a, h
                pop     hl
                ld      b, 6
                cp      8
                jr      nc, v_sprites
                xor     a
v_none:
                ld      (de), a
                inc     de
                djnz    v_none
                ret
v_sprites:
                ld      a, h
                and     $C0
                rlca
                rlca
                res     7, h
                res     6, h
                call    vaddr
                ld      b, 6
v_atr:
                nop
                nop
                nop
                in      a, ($98)
                ld      (de), a
                inc     de
                djnz    v_atr
                ret

highs:          db      $02, $01, $56, $21, $04, $34, $66, $01, $3A, $04, $22
bases:
                dw      $0400, $1200, $1800, $1E80, $2800, $0C00, $1040, $1800, $1E80, $2800
                dw      $0C00, $0000, $2000, $1E80, $1800, $1400, $0A40, $0800, $0880, $3000
                dw      $C7FF, $F7C1, $E9FF, $D3FF, $CBFF, $C7FF, $F7C1, $E9FF, $D3FF, $CBFF
                dw      $C7FF, $F7C1, $E9FF, $D3FF, $CBFF, $C7FF, $F7C1, $E9FF, $D3FF, $CBFF
                dw      $8400, $8040, $8800, $8080, $8800, $8400, $8040, $8800, $8080, $8800
                dw      $8400, $8040, $8800, $8080, $8800, $8400, $8040, $8800, $8080, $8800
cases:
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 0, 0, 0, 0  ; 0 CHGMOD 0 from 0
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 0  ; 1 CHGMOD 0
                dw      $00D1
                db      0, $45, $00, $08, $82, 40, 8, 0, 0, 0  ; 2 CHGMOD 0 copies 45/00
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 0, 0, 0, 1  ; 3 CHGMOD 1 from 0
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 1  ; 4 CHGMOD 1
                dw      $00D1
                db      0, $45, $00, $08, $82, 40, 8, 0, 0, 1  ; 5 CHGMOD 1 copies 45/00
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 0, 0, 0, 2  ; 6 CHGMOD 2 from 0
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 2  ; 7 CHGMOD 2
                dw      $00D1
                db      0, $45, $00, $08, $82, 40, 8, 0, 0, 2  ; 8 CHGMOD 2 copies 45/00
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 0, 0, 0, 3  ; 9 CHGMOD 3 from 0
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 3  ; 10 CHGMOD 3
                dw      $00D1
                db      0, $45, $00, $08, $82, 40, 8, 0, 0, 3  ; 11 CHGMOD 3 copies 45/00
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 0, 0, 0, 4  ; 12 CHGMOD 4 from 0
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 4  ; 13 CHGMOD 4
                dw      $00D1
                db      0, $45, $00, $08, $82, 40, 8, 0, 0, 4  ; 14 CHGMOD 4 copies 45/00
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 0, 0, 0, 5  ; 15 CHGMOD 5 from 0
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 5  ; 16 CHGMOD 5
                dw      $00D1
                db      0, $45, $00, $08, $82, 40, 8, 0, 0, 5  ; 17 CHGMOD 5 copies 45/00
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 0, 0, 0, 6  ; 18 CHGMOD 6 from 0
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 6  ; 19 CHGMOD 6
                dw      $00D1
                db      0, $45, $00, $08, $82, 40, 8, 0, 0, 6  ; 20 CHGMOD 6 copies 45/00
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 0, 0, 0, 7  ; 21 CHGMOD 7 from 0
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 7  ; 22 CHGMOD 7
                dw      $00D1
                db      0, $45, $00, $08, $82, 40, 8, 0, 0, 7  ; 23 CHGMOD 7 copies 45/00
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 0, 0, 0, 8  ; 24 CHGMOD 8 from 0
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 8  ; 25 CHGMOD 8
                dw      $00D1
                db      0, $45, $00, $08, $82, 40, 8, 0, 0, 8  ; 26 CHGMOD 8 copies 45/00
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 1, 0  ; 27 CHGMOD 0 EI
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 1, 2  ; 28 CHGMOD 2 EI
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 1, 5  ; 29 CHGMOD 5 EI
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 80, 8, 0, 0, 0  ; 30 CHGMOD 0 LINL40 80
                dw      $00D1
                db      0, $8F, $FF, $08, $82, 41, 8, 0, 0, 0  ; 31 CHGMOD 0 LINL40 41
                dw      $00D1
                db      0, $8F, $FF, $08, $7D, 40, 8, 0, 0, 5  ; 32 CHGMOD 5 RG9SAV 7D
                dw      $00D5
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 0  ; 33 INITXT
                dw      $00D5
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 1, 0  ; 34 INITXT EI
                dw      $00D5
                db      0, $00, $00, $08, $82, 40, 5, 0, 0, 0  ; 35 INITXT from 5 copies 00/00
                dw      $00D5
                db      0, $8F, $FF, $08, $82, 40, 8, 1, 0, 0  ; 36 INITXT cells A
                dw      $00D9
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 0  ; 37 INIT32
                dw      $00D9
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 1, 0  ; 38 INIT32 EI
                dw      $00D9
                db      0, $00, $00, $08, $82, 40, 5, 0, 0, 0  ; 39 INIT32 from 5 copies 00/00
                dw      $00D9
                db      0, $8F, $FF, $08, $82, 40, 8, 1, 0, 0  ; 40 INIT32 cells A
                dw      $00DD
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 0  ; 41 INIGRP
                dw      $00DD
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 1, 0  ; 42 INIGRP EI
                dw      $00DD
                db      0, $00, $00, $08, $82, 40, 5, 0, 0, 0  ; 43 INIGRP from 5 copies 00/00
                dw      $00DD
                db      0, $8F, $FF, $08, $82, 40, 8, 1, 0, 0  ; 44 INIGRP cells A
                dw      $00E1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 0, 0  ; 45 INIMLT
                dw      $00E1
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 1, 0  ; 46 INIMLT EI
                dw      $00E1
                db      0, $00, $00, $08, $82, 40, 5, 0, 0, 0  ; 47 INIMLT from 5 copies 00/00
                dw      $00E1
                db      0, $8F, $FF, $08, $82, 40, 8, 1, 0, 0  ; 48 INIMLT cells A
                dw      $00D5
                db      0, $8F, $FF, $08, $82, 80, 8, 1, 0, 0  ; 49 INITXT LINL40 80 cells A
                dw      $005F
                db      1, $8F, $FF, $08, $82, 40, 8, 0, 0, 0  ; 50 main CHGMOD 0
                dw      $005F
                db      1, $8F, $FF, $08, $82, 40, 8, 0, 0, 1  ; 51 main CHGMOD 1
                dw      $005F
                db      1, $8F, $FF, $08, $82, 40, 8, 0, 0, 2  ; 52 main CHGMOD 2
                dw      $005F
                db      1, $8F, $FF, $08, $82, 40, 8, 0, 0, 5  ; 53 main CHGMOD 5
                dw      $006C
                db      1, $8F, $FF, $08, $82, 40, 8, 0, 0, 0  ; 54 main INITXT
                dw      $006F
                db      1, $8F, $FF, $08, $82, 40, 8, 0, 0, 0  ; 55 main INIT32
                dw      $0072
                db      1, $8F, $FF, $08, $82, 40, 8, 0, 0, 0  ; 56 main INIGRP
                dw      $0075
                db      1, $8F, $FF, $08, $82, 40, 8, 0, 0, 0  ; 57 main INIMLT
                dw      $00D5
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 2, 0  ; 58 INITXT keys
                dw      $00D9
                db      0, $8F, $FF, $08, $82, 40, 8, 0, 2, 0  ; 59 INIT32 keys
                dw      $006C
                db      1, $8F, $FF, $08, $82, 40, 8, 0, 2, 0  ; 60 main INITXT keys
                dw      $006F
                db      1, $8F, $FF, $08, $82, 40, 8, 0, 2, 0  ; 61 main INIT32 keys
                dw      $0072
                db      1, $8F, $FF, $08, $82, 40, 8, 0, 2, 0  ; 62 main INIGRP keys
                dw      $005F
                db      1, $8F, $FF, $08, $82, 80, 8, 0, 2, 0  ; 63 main CHGMOD 0 LINL40 80 keys
cases_end:

                ds      $8000 - $, $FF
