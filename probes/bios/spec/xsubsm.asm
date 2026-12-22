; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XSUBSM -- docs/msx2/sub/SETTXT.md, SETT32.md, SETGRP.md, SETMLT.md: the calls that switch the VDP only, through EXTROM
; and at the main ROM's entries.
; Each case (the table `cases`, 11 bytes): the entry (word), 1 for the main ROM's, RG0SAV, RG1SAV-RG7SAV (one value),
; RG8SAV, RG9SAV, LINLEN, SCRMOD, the set of the 20 table address cells $F3B3-$F3DA (0, 4, 5: the boot's values), 1
; for EI.
; NAMBAS is $2C00, CGPBAS $1800 (cell set 4: $1000, 5: $EFFF).
; Before the call the VDP holds `vregs`, unlike the copies; the copies of R#10-R#14, R#18-R#23 and R#26 are `highs`. A
; $B7, F $D7.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case a 42-byte record from +3:
;   +0 A, +1 F, +2 changed: bit 2 IX, 3 IY, bit 7 IFF2 (read twice), +3 the number of bytes that changed in $F380-$F3DE,
;   $F3E8-$F3F5, $F91F-$F930, $FAF5-$FB02, $FCAF-$FCB1, $FFF1-$FFF6, +4 R#0-R#14 (the debugger), +19 RG0SAV-RG7SAV,
;     +27 RG8SAV-RG14SAV,
;   +34 R#18-R#23, +40 R#26, +41 $5E.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xsubsm.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports, the VDP's registers
; read by the debugger.
;
; @cap C000
; @caplen 1C00
; @vdpfull E8F0 E900
; @timeout 180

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
                ld      bc, 11
                ldir
                ld      (tp), hl
                call    restore
                ld      hl, vregs               ; the VDP
                ld      c, $80
c_vreg:
                ld      a, (hl)
                out     ($99), a
                ld      a, c
                out     ($99), a
                inc     hl
                inc     c
                ld      a, c
                cp      $8F
                jr      nz, c_vreg
                ld      bc, $0692               ; R#18-R#23
c_vhigh:
                ld      a, (hl)
                out     ($99), a
                ld      a, c
                out     ($99), a
                inc     hl
                inc     c
                djnz    c_vhigh
                ld      a, 5                    ; R#26
                out     ($99), a
                ld      a, $9A
                out     ($99), a
                ld      hl, highs               ; the copies
                ld      de, RG8SAV+2
                ld      bc, 5
                ldir
                ld      de, RG8SAV+10
                ld      bc, 6
                ldir
                ld      a, 3
                ld      (RG8SAV+19), a
                ld      hl, $2C00
                ld      ($F922), hl
                ld      hl, $1800
                ld      a, (cur+9)
                sub     4
                jr      c, c_cgp
                ld      h, $10
                jr      z, c_cgp
                ld      hl, $EFFF
c_cgp:
                ld      ($F924), hl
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
                ld      (LINLEN), a
                ld      a, (cur+8)
                ld      (SCRMOD), a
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
                ld      hl, ranges
                ld      de, KEEP
                call    copyranges
                ld      hl, $B7D7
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
                or      a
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
                ld      a, (cur+2)
                or      a
                ld      de, $1357
                jr      nz, c_ix
                ld      de, (cur)
c_ix:
                push    ix
                pop     hl
                ld      b, 4
                call    flag
                push    iy
                pop     hl
                ld      de, $1A2B
                ld      b, 8
                call    flag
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
                push    de
                call    countranges
                pop     de
                ld      a, c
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
                ld      a, (SNAPB+26)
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

; sets the bits B in rFLG if HL is not DE
flag:
                or      a
                sbc     hl, de
                ret     z
                ld      a, (rFLG)
                or      b
                ld      (rFLG), a
                ret

; copies the ranges to DE on
copyranges:
                ld      c, (hl)
                inc     hl
                ld      b, (hl)
                inc     hl
                ld      a, (hl)
                or      a
                ret     z
                inc     hl
                push    hl
                ld      h, b
                ld      l, c
                ld      b, 0
                ld      c, a
                ldir
                pop     hl
                jr      copyranges

; C = the number of bytes in the ranges that are not as in KEEP
countranges:
                ld      hl, ranges
                ld      de, KEEP
                ld      c, 0
n_range:
                ld      a, (hl)
                inc     hl
                push    af
                ld      a, (hl)
                inc     hl
                ld      b, (hl)
                inc     hl
                ex      (sp), hl                ; H = the low byte
                ld      l, h
                ld      h, a
                ld      a, b
                or      a
                jr      z, n_end
n_byte:
                ld      a, (de)
                cp      (hl)
                jr      z, n_same
                inc     c
n_same:
                inc     hl
                inc     de
                djnz    n_byte
                pop     hl
                jr      n_range
n_end:
                pop     hl
                ret

ranges:
                dw      $F380
                db      $5F
                dw      $F3E8
                db      $0E
                dw      $F91F
                db      $12
                dw      $FAF5
                db      $0E
                dw      $FCAF
                db      3
                dw      $FFF1
                db      6
                dw      0
                db      0
vregs:          db      $06, $20, $1F, $12, $15, $33, $0C, $6B, $28, $00, $01, $02, $34, $12, $03, $12, $55, $00, $3B, $05, $11
highs:          db      $02, $01, $56, $21, $04, $34, $66, $01, $3A, $04, $22
bases:
                dw      $0400, $1200, $1800, $1E80, $2800, $0C00, $1040, $1800, $1E80, $2800
                dw      $0C00, $0000, $2000, $1E80, $1800, $1400, $0A40, $0800, $0880, $3000
                dw      $C7FF, $F7C1, $E9FF, $D3FF, $CBFF, $C7FF, $F7C1, $E9FF, $D3FF, $CBFF
                dw      $C7FF, $F7C1, $E9FF, $D3FF, $CBFF, $C7FF, $F7C1, $E9FF, $D3FF, $CBFF
                dw      $8400, $8040, $8800, $8080, $8800, $8400, $8040, $8800, $8080, $8800
                dw      $8400, $8040, $8800, $8080, $8800, $8400, $8040, $8800, $8080, $8800
cases:
                dw      $00E5
                db      0, $00, $00, $08, $82, 37, 5, 0, 0  ; 0 SETTXT copies 00/00
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 37, 5, 0, 0  ; 1 SETTXT copies 8F/FF
                dw      $00E5
                db      0, $21, $A5, $08, $82, 37, 5, 0, 0  ; 2 SETTXT copies 21/A5
                dw      $00E5
                db      0, $CF, $42, $08, $82, 37, 5, 0, 0  ; 3 SETTXT copies CF/42
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 37, 5, 1, 0  ; 4 SETTXT copies 8F/FF cells A
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 37, 5, 2, 0  ; 5 SETTXT copies 8F/FF cells B
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 37, 5, 3, 0  ; 6 SETTXT copies 8F/FF cells C
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 37, 5, 0, 1  ; 7 SETTXT copies 8F/FF EI
                dw      $00E5
                db      0, $8F, $FF, $08, $00, 37, 5, 0, 0  ; 8 SETTXT copies 8F/FF RG8SAV 08 RG9SAV 00
                dw      $00E5
                db      0, $8F, $FF, $08, $7D, 37, 5, 0, 0  ; 9 SETTXT copies 8F/FF RG8SAV 08 RG9SAV 7D
                dw      $00E5
                db      0, $8F, $FF, $08, $FF, 37, 5, 0, 0  ; 10 SETTXT copies 8F/FF RG8SAV 08 RG9SAV FF
                dw      $00E5
                db      0, $8F, $FF, $0A, $02, 37, 5, 0, 0  ; 11 SETTXT copies 8F/FF RG8SAV 0A RG9SAV 02
                dw      $00E5
                db      0, $8F, $FF, $D5, $02, 37, 5, 0, 0  ; 12 SETTXT copies 8F/FF RG8SAV D5 RG9SAV 02
                dw      $00E5
                db      0, $8F, $FF, $00, $80, 37, 5, 0, 0  ; 13 SETTXT copies 8F/FF RG8SAV 00 RG9SAV 80
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 37, 0, 0, 0  ; 14 SETTXT copies 8F/FF SCRMOD 0
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 37, 4, 0, 0  ; 15 SETTXT copies 8F/FF SCRMOD 4
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 37, 8, 0, 0  ; 16 SETTXT copies 8F/FF SCRMOD 8
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 40, 5, 0, 0  ; 17 SETTXT copies 8F/FF LINLEN 40
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 41, 5, 0, 0  ; 18 SETTXT copies 8F/FF LINLEN 41
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 79, 5, 0, 0  ; 19 SETTXT copies 8F/FF LINLEN 79
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 80, 5, 0, 0  ; 20 SETTXT copies 8F/FF LINLEN 80
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 0, 5, 0, 0  ; 21 SETTXT copies 8F/FF LINLEN 0
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 255, 5, 0, 0  ; 22 SETTXT copies 8F/FF LINLEN 255
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 80, 5, 1, 0  ; 23 SETTXT copies 8F/FF LINLEN 80 cells A
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 80, 5, 2, 0  ; 24 SETTXT copies 8F/FF LINLEN 80 cells B
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 80, 5, 3, 0  ; 25 SETTXT copies 8F/FF LINLEN 80 cells C
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 80, 5, 4, 0  ; 26 SETTXT copies 8F/FF LINLEN 80 CGPBAS 1000
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 80, 5, 5, 0  ; 27 SETTXT copies 8F/FF LINLEN 80 CGPBAS EFFF
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 37, 5, 4, 0  ; 28 SETTXT copies 8F/FF CGPBAS 1000
                dw      $00E5
                db      0, $8F, $FF, $08, $82, 37, 5, 5, 0  ; 29 SETTXT copies 8F/FF CGPBAS EFFF
                dw      $00E5
                db      0, $00, $00, $08, $82, 80, 5, 0, 0  ; 30 SETTXT copies 00/00 LINLEN 80
                dw      $00E9
                db      0, $00, $00, $08, $82, 37, 5, 0, 0  ; 31 SETT32 copies 00/00
                dw      $00E9
                db      0, $8F, $FF, $08, $82, 37, 5, 0, 0  ; 32 SETT32 copies 8F/FF
                dw      $00E9
                db      0, $21, $A5, $08, $82, 37, 5, 0, 0  ; 33 SETT32 copies 21/A5
                dw      $00E9
                db      0, $CF, $42, $08, $82, 37, 5, 0, 0  ; 34 SETT32 copies CF/42
                dw      $00E9
                db      0, $8F, $FF, $08, $82, 37, 5, 1, 0  ; 35 SETT32 copies 8F/FF cells A
                dw      $00E9
                db      0, $8F, $FF, $08, $82, 37, 5, 2, 0  ; 36 SETT32 copies 8F/FF cells B
                dw      $00E9
                db      0, $8F, $FF, $08, $82, 37, 5, 3, 0  ; 37 SETT32 copies 8F/FF cells C
                dw      $00E9
                db      0, $8F, $FF, $08, $82, 37, 5, 0, 1  ; 38 SETT32 copies 8F/FF EI
                dw      $00E9
                db      0, $8F, $FF, $08, $00, 37, 5, 0, 0  ; 39 SETT32 copies 8F/FF RG8SAV 08 RG9SAV 00
                dw      $00E9
                db      0, $8F, $FF, $08, $7D, 37, 5, 0, 0  ; 40 SETT32 copies 8F/FF RG8SAV 08 RG9SAV 7D
                dw      $00E9
                db      0, $8F, $FF, $08, $FF, 37, 5, 0, 0  ; 41 SETT32 copies 8F/FF RG8SAV 08 RG9SAV FF
                dw      $00E9
                db      0, $8F, $FF, $0A, $02, 37, 5, 0, 0  ; 42 SETT32 copies 8F/FF RG8SAV 0A RG9SAV 02
                dw      $00E9
                db      0, $8F, $FF, $D5, $02, 37, 5, 0, 0  ; 43 SETT32 copies 8F/FF RG8SAV D5 RG9SAV 02
                dw      $00E9
                db      0, $8F, $FF, $00, $80, 37, 5, 0, 0  ; 44 SETT32 copies 8F/FF RG8SAV 00 RG9SAV 80
                dw      $00E9
                db      0, $8F, $FF, $08, $82, 37, 0, 0, 0  ; 45 SETT32 copies 8F/FF SCRMOD 0
                dw      $00E9
                db      0, $8F, $FF, $08, $82, 37, 4, 0, 0  ; 46 SETT32 copies 8F/FF SCRMOD 4
                dw      $00E9
                db      0, $8F, $FF, $08, $82, 37, 8, 0, 0  ; 47 SETT32 copies 8F/FF SCRMOD 8
                dw      $00E9
                db      0, $8F, $FF, $08, $82, 80, 5, 0, 0  ; 48 SETT32 copies 8F/FF LINLEN 80
                dw      $00ED
                db      0, $00, $00, $08, $82, 37, 5, 0, 0  ; 49 SETGRP copies 00/00
                dw      $00ED
                db      0, $8F, $FF, $08, $82, 37, 5, 0, 0  ; 50 SETGRP copies 8F/FF
                dw      $00ED
                db      0, $21, $A5, $08, $82, 37, 5, 0, 0  ; 51 SETGRP copies 21/A5
                dw      $00ED
                db      0, $CF, $42, $08, $82, 37, 5, 0, 0  ; 52 SETGRP copies CF/42
                dw      $00ED
                db      0, $8F, $FF, $08, $82, 37, 5, 1, 0  ; 53 SETGRP copies 8F/FF cells A
                dw      $00ED
                db      0, $8F, $FF, $08, $82, 37, 5, 2, 0  ; 54 SETGRP copies 8F/FF cells B
                dw      $00ED
                db      0, $8F, $FF, $08, $82, 37, 5, 3, 0  ; 55 SETGRP copies 8F/FF cells C
                dw      $00ED
                db      0, $8F, $FF, $08, $82, 37, 5, 0, 1  ; 56 SETGRP copies 8F/FF EI
                dw      $00ED
                db      0, $8F, $FF, $08, $00, 37, 5, 0, 0  ; 57 SETGRP copies 8F/FF RG8SAV 08 RG9SAV 00
                dw      $00ED
                db      0, $8F, $FF, $08, $7D, 37, 5, 0, 0  ; 58 SETGRP copies 8F/FF RG8SAV 08 RG9SAV 7D
                dw      $00ED
                db      0, $8F, $FF, $08, $FF, 37, 5, 0, 0  ; 59 SETGRP copies 8F/FF RG8SAV 08 RG9SAV FF
                dw      $00ED
                db      0, $8F, $FF, $0A, $02, 37, 5, 0, 0  ; 60 SETGRP copies 8F/FF RG8SAV 0A RG9SAV 02
                dw      $00ED
                db      0, $8F, $FF, $D5, $02, 37, 5, 0, 0  ; 61 SETGRP copies 8F/FF RG8SAV D5 RG9SAV 02
                dw      $00ED
                db      0, $8F, $FF, $00, $80, 37, 5, 0, 0  ; 62 SETGRP copies 8F/FF RG8SAV 00 RG9SAV 80
                dw      $00ED
                db      0, $8F, $FF, $08, $82, 37, 0, 0, 0  ; 63 SETGRP copies 8F/FF SCRMOD 0
                dw      $00ED
                db      0, $8F, $FF, $08, $82, 37, 4, 0, 0  ; 64 SETGRP copies 8F/FF SCRMOD 4
                dw      $00ED
                db      0, $8F, $FF, $08, $82, 37, 8, 0, 0  ; 65 SETGRP copies 8F/FF SCRMOD 8
                dw      $00ED
                db      0, $8F, $FF, $08, $82, 80, 5, 0, 0  ; 66 SETGRP copies 8F/FF LINLEN 80
                dw      $00F1
                db      0, $00, $00, $08, $82, 37, 5, 0, 0  ; 67 SETMLT copies 00/00
                dw      $00F1
                db      0, $8F, $FF, $08, $82, 37, 5, 0, 0  ; 68 SETMLT copies 8F/FF
                dw      $00F1
                db      0, $21, $A5, $08, $82, 37, 5, 0, 0  ; 69 SETMLT copies 21/A5
                dw      $00F1
                db      0, $CF, $42, $08, $82, 37, 5, 0, 0  ; 70 SETMLT copies CF/42
                dw      $00F1
                db      0, $8F, $FF, $08, $82, 37, 5, 1, 0  ; 71 SETMLT copies 8F/FF cells A
                dw      $00F1
                db      0, $8F, $FF, $08, $82, 37, 5, 2, 0  ; 72 SETMLT copies 8F/FF cells B
                dw      $00F1
                db      0, $8F, $FF, $08, $82, 37, 5, 3, 0  ; 73 SETMLT copies 8F/FF cells C
                dw      $00F1
                db      0, $8F, $FF, $08, $82, 37, 5, 0, 1  ; 74 SETMLT copies 8F/FF EI
                dw      $00F1
                db      0, $8F, $FF, $08, $00, 37, 5, 0, 0  ; 75 SETMLT copies 8F/FF RG8SAV 08 RG9SAV 00
                dw      $00F1
                db      0, $8F, $FF, $08, $7D, 37, 5, 0, 0  ; 76 SETMLT copies 8F/FF RG8SAV 08 RG9SAV 7D
                dw      $00F1
                db      0, $8F, $FF, $08, $FF, 37, 5, 0, 0  ; 77 SETMLT copies 8F/FF RG8SAV 08 RG9SAV FF
                dw      $00F1
                db      0, $8F, $FF, $0A, $02, 37, 5, 0, 0  ; 78 SETMLT copies 8F/FF RG8SAV 0A RG9SAV 02
                dw      $00F1
                db      0, $8F, $FF, $D5, $02, 37, 5, 0, 0  ; 79 SETMLT copies 8F/FF RG8SAV D5 RG9SAV 02
                dw      $00F1
                db      0, $8F, $FF, $00, $80, 37, 5, 0, 0  ; 80 SETMLT copies 8F/FF RG8SAV 00 RG9SAV 80
                dw      $00F1
                db      0, $8F, $FF, $08, $82, 37, 0, 0, 0  ; 81 SETMLT copies 8F/FF SCRMOD 0
                dw      $00F1
                db      0, $8F, $FF, $08, $82, 37, 4, 0, 0  ; 82 SETMLT copies 8F/FF SCRMOD 4
                dw      $00F1
                db      0, $8F, $FF, $08, $82, 37, 8, 0, 0  ; 83 SETMLT copies 8F/FF SCRMOD 8
                dw      $00F1
                db      0, $8F, $FF, $08, $82, 80, 5, 0, 0  ; 84 SETMLT copies 8F/FF LINLEN 80
                dw      $0078
                db      1, $00, $00, $08, $82, 37, 5, 0, 0  ; 85 main SETTXT copies 00/00
                dw      $0078
                db      1, $8F, $FF, $08, $82, 37, 5, 0, 0  ; 86 main SETTXT copies 8F/FF
                dw      $0078
                db      1, $21, $A5, $08, $82, 37, 5, 0, 0  ; 87 main SETTXT copies 21/A5
                dw      $0078
                db      1, $CF, $42, $08, $82, 37, 5, 0, 0  ; 88 main SETTXT copies CF/42
                dw      $0078
                db      1, $8F, $FF, $08, $82, 37, 5, 1, 0  ; 89 main SETTXT copies 8F/FF cells A
                dw      $0078
                db      1, $8F, $FF, $08, $82, 37, 5, 2, 0  ; 90 main SETTXT copies 8F/FF cells B
                dw      $0078
                db      1, $8F, $FF, $08, $82, 37, 5, 3, 0  ; 91 main SETTXT copies 8F/FF cells C
                dw      $0078
                db      1, $8F, $FF, $08, $82, 37, 5, 0, 1  ; 92 main SETTXT copies 8F/FF EI
                dw      $0078
                db      1, $8F, $FF, $08, $00, 37, 5, 0, 0  ; 93 main SETTXT copies 8F/FF RG8SAV 08 RG9SAV 00
                dw      $0078
                db      1, $8F, $FF, $08, $7D, 37, 5, 0, 0  ; 94 main SETTXT copies 8F/FF RG8SAV 08 RG9SAV 7D
                dw      $0078
                db      1, $8F, $FF, $08, $FF, 37, 5, 0, 0  ; 95 main SETTXT copies 8F/FF RG8SAV 08 RG9SAV FF
                dw      $0078
                db      1, $8F, $FF, $0A, $02, 37, 5, 0, 0  ; 96 main SETTXT copies 8F/FF RG8SAV 0A RG9SAV 02
                dw      $0078
                db      1, $8F, $FF, $D5, $02, 37, 5, 0, 0  ; 97 main SETTXT copies 8F/FF RG8SAV D5 RG9SAV 02
                dw      $0078
                db      1, $8F, $FF, $00, $80, 37, 5, 0, 0  ; 98 main SETTXT copies 8F/FF RG8SAV 00 RG9SAV 80
                dw      $0078
                db      1, $8F, $FF, $08, $82, 37, 0, 0, 0  ; 99 main SETTXT copies 8F/FF SCRMOD 0
                dw      $0078
                db      1, $8F, $FF, $08, $82, 37, 4, 0, 0  ; 100 main SETTXT copies 8F/FF SCRMOD 4
                dw      $0078
                db      1, $8F, $FF, $08, $82, 37, 8, 0, 0  ; 101 main SETTXT copies 8F/FF SCRMOD 8
                dw      $0078
                db      1, $8F, $FF, $08, $82, 40, 5, 0, 0  ; 102 main SETTXT copies 8F/FF LINLEN 40
                dw      $0078
                db      1, $8F, $FF, $08, $82, 41, 5, 0, 0  ; 103 main SETTXT copies 8F/FF LINLEN 41
                dw      $0078
                db      1, $8F, $FF, $08, $82, 79, 5, 0, 0  ; 104 main SETTXT copies 8F/FF LINLEN 79
                dw      $0078
                db      1, $8F, $FF, $08, $82, 80, 5, 0, 0  ; 105 main SETTXT copies 8F/FF LINLEN 80
                dw      $0078
                db      1, $8F, $FF, $08, $82, 0, 5, 0, 0  ; 106 main SETTXT copies 8F/FF LINLEN 0
                dw      $0078
                db      1, $8F, $FF, $08, $82, 255, 5, 0, 0  ; 107 main SETTXT copies 8F/FF LINLEN 255
                dw      $0078
                db      1, $8F, $FF, $08, $82, 80, 5, 1, 0  ; 108 main SETTXT copies 8F/FF LINLEN 80 cells A
                dw      $0078
                db      1, $8F, $FF, $08, $82, 80, 5, 2, 0  ; 109 main SETTXT copies 8F/FF LINLEN 80 cells B
                dw      $0078
                db      1, $8F, $FF, $08, $82, 80, 5, 3, 0  ; 110 main SETTXT copies 8F/FF LINLEN 80 cells C
                dw      $0078
                db      1, $8F, $FF, $08, $82, 80, 5, 4, 0  ; 111 main SETTXT copies 8F/FF LINLEN 80 CGPBAS 1000
                dw      $0078
                db      1, $8F, $FF, $08, $82, 80, 5, 5, 0  ; 112 main SETTXT copies 8F/FF LINLEN 80 CGPBAS EFFF
                dw      $0078
                db      1, $8F, $FF, $08, $82, 37, 5, 4, 0  ; 113 main SETTXT copies 8F/FF CGPBAS 1000
                dw      $0078
                db      1, $8F, $FF, $08, $82, 37, 5, 5, 0  ; 114 main SETTXT copies 8F/FF CGPBAS EFFF
                dw      $0078
                db      1, $00, $00, $08, $82, 80, 5, 0, 0  ; 115 main SETTXT copies 00/00 LINLEN 80
                dw      $007B
                db      1, $00, $00, $08, $82, 37, 5, 0, 0  ; 116 main SETT32 copies 00/00
                dw      $007B
                db      1, $8F, $FF, $08, $82, 37, 5, 0, 0  ; 117 main SETT32 copies 8F/FF
                dw      $007B
                db      1, $21, $A5, $08, $82, 37, 5, 0, 0  ; 118 main SETT32 copies 21/A5
                dw      $007B
                db      1, $CF, $42, $08, $82, 37, 5, 0, 0  ; 119 main SETT32 copies CF/42
                dw      $007B
                db      1, $8F, $FF, $08, $82, 37, 5, 1, 0  ; 120 main SETT32 copies 8F/FF cells A
                dw      $007B
                db      1, $8F, $FF, $08, $82, 37, 5, 2, 0  ; 121 main SETT32 copies 8F/FF cells B
                dw      $007B
                db      1, $8F, $FF, $08, $82, 37, 5, 3, 0  ; 122 main SETT32 copies 8F/FF cells C
                dw      $007B
                db      1, $8F, $FF, $08, $82, 37, 5, 0, 1  ; 123 main SETT32 copies 8F/FF EI
                dw      $007B
                db      1, $8F, $FF, $08, $00, 37, 5, 0, 0  ; 124 main SETT32 copies 8F/FF RG8SAV 08 RG9SAV 00
                dw      $007B
                db      1, $8F, $FF, $08, $7D, 37, 5, 0, 0  ; 125 main SETT32 copies 8F/FF RG8SAV 08 RG9SAV 7D
                dw      $007B
                db      1, $8F, $FF, $08, $FF, 37, 5, 0, 0  ; 126 main SETT32 copies 8F/FF RG8SAV 08 RG9SAV FF
                dw      $007B
                db      1, $8F, $FF, $0A, $02, 37, 5, 0, 0  ; 127 main SETT32 copies 8F/FF RG8SAV 0A RG9SAV 02
                dw      $007B
                db      1, $8F, $FF, $D5, $02, 37, 5, 0, 0  ; 128 main SETT32 copies 8F/FF RG8SAV D5 RG9SAV 02
                dw      $007B
                db      1, $8F, $FF, $00, $80, 37, 5, 0, 0  ; 129 main SETT32 copies 8F/FF RG8SAV 00 RG9SAV 80
                dw      $007B
                db      1, $8F, $FF, $08, $82, 37, 0, 0, 0  ; 130 main SETT32 copies 8F/FF SCRMOD 0
                dw      $007B
                db      1, $8F, $FF, $08, $82, 37, 4, 0, 0  ; 131 main SETT32 copies 8F/FF SCRMOD 4
                dw      $007B
                db      1, $8F, $FF, $08, $82, 37, 8, 0, 0  ; 132 main SETT32 copies 8F/FF SCRMOD 8
                dw      $007B
                db      1, $8F, $FF, $08, $82, 80, 5, 0, 0  ; 133 main SETT32 copies 8F/FF LINLEN 80
                dw      $007E
                db      1, $00, $00, $08, $82, 37, 5, 0, 0  ; 134 main SETGRP copies 00/00
                dw      $007E
                db      1, $8F, $FF, $08, $82, 37, 5, 0, 0  ; 135 main SETGRP copies 8F/FF
                dw      $007E
                db      1, $21, $A5, $08, $82, 37, 5, 0, 0  ; 136 main SETGRP copies 21/A5
                dw      $007E
                db      1, $CF, $42, $08, $82, 37, 5, 0, 0  ; 137 main SETGRP copies CF/42
                dw      $007E
                db      1, $8F, $FF, $08, $82, 37, 5, 1, 0  ; 138 main SETGRP copies 8F/FF cells A
                dw      $007E
                db      1, $8F, $FF, $08, $82, 37, 5, 2, 0  ; 139 main SETGRP copies 8F/FF cells B
                dw      $007E
                db      1, $8F, $FF, $08, $82, 37, 5, 3, 0  ; 140 main SETGRP copies 8F/FF cells C
                dw      $007E
                db      1, $8F, $FF, $08, $82, 37, 5, 0, 1  ; 141 main SETGRP copies 8F/FF EI
                dw      $007E
                db      1, $8F, $FF, $08, $00, 37, 5, 0, 0  ; 142 main SETGRP copies 8F/FF RG8SAV 08 RG9SAV 00
                dw      $007E
                db      1, $8F, $FF, $08, $7D, 37, 5, 0, 0  ; 143 main SETGRP copies 8F/FF RG8SAV 08 RG9SAV 7D
                dw      $007E
                db      1, $8F, $FF, $08, $FF, 37, 5, 0, 0  ; 144 main SETGRP copies 8F/FF RG8SAV 08 RG9SAV FF
                dw      $007E
                db      1, $8F, $FF, $0A, $02, 37, 5, 0, 0  ; 145 main SETGRP copies 8F/FF RG8SAV 0A RG9SAV 02
                dw      $007E
                db      1, $8F, $FF, $D5, $02, 37, 5, 0, 0  ; 146 main SETGRP copies 8F/FF RG8SAV D5 RG9SAV 02
                dw      $007E
                db      1, $8F, $FF, $00, $80, 37, 5, 0, 0  ; 147 main SETGRP copies 8F/FF RG8SAV 00 RG9SAV 80
                dw      $007E
                db      1, $8F, $FF, $08, $82, 37, 0, 0, 0  ; 148 main SETGRP copies 8F/FF SCRMOD 0
                dw      $007E
                db      1, $8F, $FF, $08, $82, 37, 4, 0, 0  ; 149 main SETGRP copies 8F/FF SCRMOD 4
                dw      $007E
                db      1, $8F, $FF, $08, $82, 37, 8, 0, 0  ; 150 main SETGRP copies 8F/FF SCRMOD 8
                dw      $007E
                db      1, $8F, $FF, $08, $82, 80, 5, 0, 0  ; 151 main SETGRP copies 8F/FF LINLEN 80
                dw      $0081
                db      1, $00, $00, $08, $82, 37, 5, 0, 0  ; 152 main SETMLT copies 00/00
                dw      $0081
                db      1, $8F, $FF, $08, $82, 37, 5, 0, 0  ; 153 main SETMLT copies 8F/FF
                dw      $0081
                db      1, $21, $A5, $08, $82, 37, 5, 0, 0  ; 154 main SETMLT copies 21/A5
                dw      $0081
                db      1, $CF, $42, $08, $82, 37, 5, 0, 0  ; 155 main SETMLT copies CF/42
                dw      $0081
                db      1, $8F, $FF, $08, $82, 37, 5, 1, 0  ; 156 main SETMLT copies 8F/FF cells A
                dw      $0081
                db      1, $8F, $FF, $08, $82, 37, 5, 2, 0  ; 157 main SETMLT copies 8F/FF cells B
                dw      $0081
                db      1, $8F, $FF, $08, $82, 37, 5, 3, 0  ; 158 main SETMLT copies 8F/FF cells C
                dw      $0081
                db      1, $8F, $FF, $08, $82, 37, 5, 0, 1  ; 159 main SETMLT copies 8F/FF EI
                dw      $0081
                db      1, $8F, $FF, $08, $00, 37, 5, 0, 0  ; 160 main SETMLT copies 8F/FF RG8SAV 08 RG9SAV 00
                dw      $0081
                db      1, $8F, $FF, $08, $7D, 37, 5, 0, 0  ; 161 main SETMLT copies 8F/FF RG8SAV 08 RG9SAV 7D
                dw      $0081
                db      1, $8F, $FF, $08, $FF, 37, 5, 0, 0  ; 162 main SETMLT copies 8F/FF RG8SAV 08 RG9SAV FF
                dw      $0081
                db      1, $8F, $FF, $0A, $02, 37, 5, 0, 0  ; 163 main SETMLT copies 8F/FF RG8SAV 0A RG9SAV 02
                dw      $0081
                db      1, $8F, $FF, $D5, $02, 37, 5, 0, 0  ; 164 main SETMLT copies 8F/FF RG8SAV D5 RG9SAV 02
                dw      $0081
                db      1, $8F, $FF, $00, $80, 37, 5, 0, 0  ; 165 main SETMLT copies 8F/FF RG8SAV 00 RG9SAV 80
                dw      $0081
                db      1, $8F, $FF, $08, $82, 37, 0, 0, 0  ; 166 main SETMLT copies 8F/FF SCRMOD 0
                dw      $0081
                db      1, $8F, $FF, $08, $82, 37, 4, 0, 0  ; 167 main SETMLT copies 8F/FF SCRMOD 4
                dw      $0081
                db      1, $8F, $FF, $08, $82, 37, 8, 0, 0  ; 168 main SETMLT copies 8F/FF SCRMOD 8
                dw      $0081
                db      1, $8F, $FF, $08, $82, 80, 5, 0, 0  ; 169 main SETMLT copies 8F/FF LINLEN 80
cases_end:

                ds      $8000 - $, $FF
