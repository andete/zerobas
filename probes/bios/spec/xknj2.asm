; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XKNJ2 -- docs/msx2/sub/KNJPRT.md: the sub-ROM's KNJPRT ($01BD) in every screen mode, for codes over the whole table, at the
; edges, on another page and with other logical operations. probes/bios/xknj2.py generates the case table, gives every machine
; the same kanji font (our own), runs this and decodes it.
; Per case: CHGMOD (SCREEN 10-12: 8, then R#25 through WRTVDP, and MODE bit 5 in 11); ACPAGE; all 128 KB of VRAM := $33; FORCLR $0F,
; BAKCLR, $F3F2, $F3F3 $0A; GRPACX / GRPACY; GXPOS / GYPOS 40; LOGOPR; DE $2468 HL $369C; the call; the command engine waited
; for; then all of VRAM read back.
; The capture: +0 $A5 when finished, +1 the case count; per case 224 bytes from +2:
;   +0 the case, +1 1 = not run, +2 AF BC DE HL, +10 IFF, +12 GRPACX GRPACY GXPOS GYPOS, +20 how many bytes differ from $33,
;   +22 the first and the last such address in its 16 KB bank, +26 the banks of those two, +28 two sums over (address, byte),
;   +32 the first 192 such bytes. At $E300: the character drawn for each code of a sweep over rows $20-$7F.
;
; CLEAN-ROOM: 100% own code; published BIOS entries and work-area cells, the VDP's published ports. The kanji ROM is
; never read: only what the call draws.
;
; @cap 8000
; @caplen 6900
; @timeout 900

CHGMOD  equ     $005F
EXTROM  equ     $015F
WRTVDP  equ     $0047
MODE    equ     $FAFC
LOGOPR  equ     $FB02
ACPAGE  equ     $FAF6
GXPOS   equ     $FCB3
GRPACX  equ     $FCB7
DONE    equ     $8000
CAP     equ     $8001
REC     equ     224
SWEEP   equ     $E300                   ; per code: the font's character number, or $FFFF: refused
ptr     equ     $E904
tp      equ     $E906
cidx    equ     $E908
cur     equ     $E910                   ; mode, EI, A, BC, LOGOPR, X (2), Y (2), $F3F2, BAKCLR, ACPAGE = 13
bank    equ     $E920
datp    equ     $E922
datn    equ     $E924                   ; how many bytes are stored
rec0    equ     $E930                   ; the record's first 32 bytes, built here
rcnt    equ     rec0 + 20
rfirst  equ     rec0 + 22
rlast   equ     rec0 + 24
rbanks  equ     rec0 + 26
rsum1   equ     rec0 + 28
rsum2   equ     rec0 + 30

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $68FF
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
                cp      $EE
                jp      z, finish
                ld      de, cur
                ld      bc, 13
                ldir
                ld      (tp), hl
                ld      hl, rec0
                ld      de, rec0+1
                ld      bc, 31
                ld      (hl), 0
                ldir
                ld      a, (cidx)
                ld      (rec0), a
                ld      a, (cur)
                cp      9
                jr      c, c_mode
                ld      a, 1                ; SCREEN 10-12 with a V9958 only: S#1 bits 1-5 = 2
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                in      a, ($99)
                ld      b, a
                xor     a
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                ld      a, b
                and     $3E
                cp      4
                jr      nc, c_mode
                ld      a, 1
                ld      (rec0+1), a
                jp      c_store
c_mode:
                ld      a, (cur)
                cp      9
                jr      c, c_chg
                ld      a, 8
c_chg:
                ld      hl, MODE
                res     5, (hl)
                call    CHGMOD
                ld      a, (cur)
                cp      9
                jr      c, c_page
                cp      12                  ; CHGMOD knows no 10-12: they are SCREEN 8 with YJK, and in 10 and 11
                ld      b, $18              ; YAE too, in R#25
                jr      nz, c_yjk
                ld      b, $08
c_yjk:
                cp      11
                jr      nz, c_r25
                ld      hl, MODE            ; SCREEN 11 and not 10: bit 5
                set     5, (hl)
c_r25:
                ld      c, 25
                call    WRTVDP
c_page:
                di
                ld      a, (cur+12)
                ld      (ACPAGE), a
                call    v_fill
                ld      a, $0F
                ld      ($F3E9), a
                ld      a, (cur+11)
                ld      ($F3EA), a
                ld      a, (cur+10)
                ld      ($F3F2), a
                ld      a, $0A
                ld      ($F3F3), a
                ld      hl, 40
                ld      (GXPOS), hl
                ld      (GXPOS+2), hl
                ld      hl, (cur+6)
                ld      (GRPACX), hl
                ld      hl, (cur+8)
                ld      (GRPACX+2), hl
                ld      a, (cur+5)
                ld      (LOGOPR), a
                ld      bc, (cur+3)
                ld      de, $2468
                ld      hl, $369C
                ld      iy, $8765
                ld      ix, $01BD
                ld      a, (cur+1)
                or      a
                ld      a, (cur+2)
                jr      z, c_call
                ei
c_call:
                call    EXTROM
                push    af
                ld      (rec0+4), bc
                ld      (rec0+6), de
                ld      (rec0+8), hl
                pop     hl
                ld      (rec0+2), hl
                ld      a, i
                jp      pe, if_on
                ld      a, i
if_on:
                di
                ld      hl, rec0+10
                ld      (hl), 0
                jp      po, if_off
                ld      (hl), 1
if_off:
                ld      hl, GRPACX
                ld      de, rec0+12
                ld      bc, 4
                ldir
                ld      hl, GXPOS
                ld      bc, 4
                ldir
ce_wait:
                ld      a, 2
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                in      a, ($99)
                ld      b, a
                xor     a
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                bit     0, b
                jr      nz, ce_wait
                call    v_scan
c_store:
                ld      hl, rec0
                ld      de, (ptr)
                ld      bc, 32
                ldir
                ld      hl, (ptr)
                ld      bc, REC
                add     hl, bc
                ld      (ptr), hl
                ld      a, (cidx)
                inc     a
                ld      (cidx), a
                ld      (CAP+1), a
                jp      c_next
finish:
                ; which codes draw which character: rows $20-$7F, eight cells each, in SCREEN 8 at (0,0)
                ld      a, 8
                call    CHGMOD
                di
                ld      a, $FF
                ld      ($F3F2), a
                xor     a
                ld      ($F3EA), a
                ld      (LOGOPR), a
                ld      hl, SWEEP
                ld      (ptr), hl
                ld      b, $20
sw_row:
                ld      hl, sw_cells
sw_cell:
                ld      a, (hl)
                or      a
                jr      z, sw_next
                push    hl
                push    bc
                ld      c, a
                ld      hl, 0
                ld      (GRPACX), hl
                ld      (GRPACX+2), hl
                xor     a
                ld      ix, $01BD
                call    EXTROM
                di
                ld      de, $FFFF
                ld      a, (GRPACX)
                or      a
                jr      z, sw_store         ; refused: $FFFF
                ld      hl, 0
                call    sw_byte
                ld      e, d
                ld      hl, 256
                call    sw_byte
sw_store:
                ld      hl, (ptr)
                ld      (hl), e
                inc     hl
                ld      (hl), d
                inc     hl
                ld      (ptr), hl
                pop     bc
                pop     hl
                inc     hl
                jr      sw_cell
sw_next:
                inc     b
                bit     7, b
                jr      z, sw_row
                ld      a, $A5
                ld      (CAP), a
                ld      (DONE), a
fin:            jr      fin

sw_cells:       db      $20, $21, $22, $40, $5F, $60, $7E, $7F, 0

; D = the eight dots from VRAM address HL, 1 for $FF
sw_byte:
                push    de
                xor     a
                ld      c, a
                push    hl
                call    v_bank
                pop     hl
                ld      a, l
                out     ($99), a
                ld      a, h
                out     ($99), a
                pop     de
                ld      b, 8
sw_dot:
                in      a, ($98)
                rlca
                rl      d
                djnz    sw_dot
                ret

; bank A's first address for a write (C = $40) or a read (C = 0)
v_bank:
                out     ($99), a
                ld      a, $8E
                out     ($99), a
                xor     a
                out     ($99), a
                ld      a, c
                out     ($99), a
                ret

v_fill:
                xor     a
vf_bank:
                push    af
                ld      c, $40
                call    v_bank
                ld      de, $4000
vf_byte:
                ld      a, $33
                out     ($98), a
                dec     de
                ld      a, d
                or      e
                jr      nz, vf_byte
                pop     af
                inc     a
                cp      8
                jr      nz, vf_bank
                ret

v_scan:
                ld      hl, (ptr)
                ld      bc, 32
                add     hl, bc
                ld      (datp), hl
                ld      hl, 0
                ld      (datn), hl
                xor     a
vs_bank:
                ld      (bank), a
                ld      c, 0
                call    v_bank
                ld      hl, 0
vs_byte:
                in      a, ($98)
                cp      $33
                call    nz, vs_diff
                inc     hl
                bit     6, h
                jr      z, vs_byte
                ld      a, (bank)
                inc     a
                cp      8
                jr      nz, vs_bank
                ret

vs_diff:
                push    hl
                ld      c, a
                ex      de, hl              ; DE = the address
                ld      hl, (rcnt)
                ld      a, h
                or      l
                inc     hl
                ld      (rcnt), hl
                ld      a, (bank)
                jr      nz, vd_later
                ld      (rfirst), de
                ld      (rbanks), a
vd_later:
                ld      (rlast), de
                ld      (rbanks+1), a
                ld      hl, (rsum1)         ; sum 1: rotated, + the address, + the byte
                add     hl, hl
                jr      nc, vd_s1
                inc     hl
vd_s1:
                add     hl, de
                ld      b, a
                ld      a, l
                add     a, c
                ld      l, a
                ld      a, h
                adc     a, b
                ld      h, a
                ld      (rsum1), hl
                ld      hl, (rsum2)         ; sum 2: + the byte x 257, XOR the address
                ld      b, c
                add     hl, bc
                ld      a, l
                xor     e
                ld      l, a
                ld      a, h
                xor     d
                ld      h, a
                ld      (rsum2), hl
                ld      hl, (datn)
                ld      a, l
                cp      REC - 32
                jr      nc, vd_done
                inc     hl
                ld      (datn), hl
                ld      hl, (datp)
                ld      (hl), c
                inc     hl
                ld      (datp), hl
vd_done:
                pop     hl
                ret

; ---- CASES BEGIN (generated: python3 probes/bios/xknj2.py table) ----
cases:
                db      5, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 0
                db      5, 0, 1
                dw      $3021
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 1
                db      5, 0, 2
                dw      $3021
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 2
                db      5, 0, 0
                dw      $3021
                db      0
                dw      13, 15
                db      $05, $04, 0   ; 3
                db      5, 0, 0
                dw      $3021
                db      3
                dw      16, 16
                db      $05, $04, 0   ; 4
                db      5, 0, 0
                dw      $3021
                db      8
                dw      16, 16
                db      $05, $04, 0   ; 5
                db      5, 0, 0
                dw      $3021
                db      0
                dw      248, 16
                db      $05, $04, 0   ; 6
                db      5, 0, 0
                dw      $3021
                db      0
                dw      16, 250
                db      $05, $04, 0   ; 7
                db      6, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $01, $02, 0   ; 8
                db      6, 0, 1
                dw      $3021
                db      0
                dw      16, 16
                db      $01, $02, 0   ; 9
                db      6, 0, 2
                dw      $3021
                db      0
                dw      16, 16
                db      $01, $02, 0   ; 10
                db      6, 0, 0
                dw      $3021
                db      0
                dw      13, 15
                db      $01, $02, 0   ; 11
                db      6, 0, 0
                dw      $3021
                db      3
                dw      16, 16
                db      $01, $02, 0   ; 12
                db      6, 0, 0
                dw      $3021
                db      8
                dw      16, 16
                db      $01, $02, 0   ; 13
                db      6, 0, 0
                dw      $3021
                db      0
                dw      504, 16
                db      $01, $02, 0   ; 14
                db      6, 0, 0
                dw      $3021
                db      0
                dw      16, 250
                db      $01, $02, 0   ; 15
                db      7, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 16
                db      7, 0, 1
                dw      $3021
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 17
                db      7, 0, 2
                dw      $3021
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 18
                db      7, 0, 0
                dw      $3021
                db      0
                dw      13, 15
                db      $05, $04, 0   ; 19
                db      7, 0, 0
                dw      $3021
                db      3
                dw      16, 16
                db      $05, $04, 0   ; 20
                db      7, 0, 0
                dw      $3021
                db      8
                dw      16, 16
                db      $05, $04, 0   ; 21
                db      7, 0, 0
                dw      $3021
                db      0
                dw      504, 16
                db      $05, $04, 0   ; 22
                db      7, 0, 0
                dw      $3021
                db      0
                dw      16, 250
                db      $05, $04, 0   ; 23
                db      8, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 24
                db      8, 0, 1
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 25
                db      8, 0, 2
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 26
                db      8, 0, 0
                dw      $3021
                db      0
                dw      13, 15
                db      $A5, $4E, 0   ; 27
                db      8, 0, 0
                dw      $3021
                db      3
                dw      16, 16
                db      $A5, $4E, 0   ; 28
                db      8, 0, 0
                dw      $3021
                db      8
                dw      16, 16
                db      $A5, $4E, 0   ; 29
                db      8, 0, 0
                dw      $3021
                db      0
                dw      248, 16
                db      $A5, $4E, 0   ; 30
                db      8, 0, 0
                dw      $3021
                db      0
                dw      16, 250
                db      $A5, $4E, 0   ; 31
                db      10, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 32
                db      10, 0, 1
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 33
                db      10, 0, 0
                dw      $3021
                db      0
                dw      13, 15
                db      $A5, $4E, 0   ; 34
                db      10, 0, 0
                dw      $3021
                db      3
                dw      16, 16
                db      $A5, $4E, 0   ; 35
                db      11, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 36
                db      11, 0, 1
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 37
                db      11, 0, 0
                dw      $3021
                db      0
                dw      13, 15
                db      $A5, $4E, 0   ; 38
                db      11, 0, 0
                dw      $3021
                db      3
                dw      16, 16
                db      $A5, $4E, 0   ; 39
                db      12, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 40
                db      12, 0, 1
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 41
                db      12, 0, 0
                dw      $3021
                db      0
                dw      13, 15
                db      $A5, $4E, 0   ; 42
                db      12, 0, 0
                dw      $3021
                db      3
                dw      16, 16
                db      $A5, $4E, 0   ; 43
                db      0, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 44
                db      1, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 45
                db      2, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 46
                db      3, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 47
                db      4, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 0   ; 48
                db      5, 0, 0
                dw      $2121
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 49
                db      5, 0, 0
                dw      $217E
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 50
                db      5, 0, 0
                dw      $2221
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 51
                db      5, 0, 0
                dw      $287E
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 52
                db      5, 0, 0
                dw      $2F21
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 53
                db      5, 0, 0
                dw      $4F53
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 54
                db      5, 0, 0
                dw      $4F7E
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 55
                db      5, 0, 0
                dw      $5021
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 56
                db      5, 0, 0
                dw      $5350
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 57
                db      5, 0, 0
                dw      $7E7E
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 58
                db      5, 0, 0
                dw      $7F21
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 59
                db      5, 0, 0
                dw      $217F
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 60
                db      5, 0, 0
                dw      $2180
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 61
                db      5, 0, 0
                dw      $8021
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 62
                db      5, 0, 0
                dw      $FFFF
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 63
                db      5, 0, 0
                dw      $3021
                db      1
                dw      16, 16
                db      $05, $04, 0   ; 64
                db      5, 0, 0
                dw      $3021
                db      2
                dw      16, 16
                db      $05, $04, 0   ; 65
                db      5, 0, 0
                dw      $3021
                db      4
                dw      16, 16
                db      $05, $04, 0   ; 66
                db      5, 0, 0
                dw      $3021
                db      9
                dw      16, 16
                db      $05, $04, 0   ; 67
                db      5, 0, 0
                dw      $3021
                db      12
                dw      16, 16
                db      $05, $04, 0   ; 68
                db      5, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $05, $04, 1   ; 69
                db      8, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 1   ; 70
                db      5, 1, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $05, $04, 0   ; 71
                db      5, 0, 0
                dw      $3021
                db      0
                dw      272, 16
                db      $05, $04, 0   ; 72
                db      7, 0, 0
                dw      $3021
                db      0
                dw      528, 16
                db      $05, $04, 0   ; 73
                db      5, 0, 0
                dw      $3021
                db      0
                dw      16, 272
                db      $05, $04, 0   ; 74
                db      5, 0, 0
                dw      $3021
                db      0
                dw      16, 204
                db      $05, $04, 0   ; 75
                db      5, 0, 0
                dw      $3021
                db      0
                dw      244, 16
                db      $05, $04, 0   ; 76
                db      5, 0, 0
                dw      $3021
                db      0
                dw      253, 16
                db      $05, $04, 0   ; 77
                db      5, 0, 0
                dw      $3021
                db      0
                dw      248, 250
                db      $05, $04, 0   ; 78
                db      5, 0, 0
                dw      $3021
                db      0
                dw      241, 16
                db      $05, $04, 0   ; 79
                db      5, 0, 1
                dw      $3021
                db      0
                dw      248, 16
                db      $05, $04, 0   ; 80
                db      5, 0, 2
                dw      $3021
                db      0
                dw      244, 16
                db      $05, $04, 0   ; 81
                db      5, 0, 0
                dw      $3021
                db      0
                dw      248, 200
                db      $05, $04, 0   ; 82
                db      5, 0, 0
                dw      $3021
                db      0
                dw      255, 196
                db      $05, $04, 0   ; 83
                db      5, 0, 0
                dw      $3021
                db      0
                dw      247, 16
                db      $05, $04, 0   ; 84
                db      5, 0, 0
                dw      $3021
                db      0
                dw      248, 204
                db      $05, $04, 0   ; 85
                db      5, 0, 0
                dw      $3021
                db      0
                dw      248, 208
                db      $05, $04, 0   ; 86
                db      5, 0, 0
                dw      $3021
                db      0
                dw      248, 211
                db      $05, $04, 0   ; 87
                db      5, 0, 0
                dw      $3021
                db      0
                dw      248, 212
                db      $05, $04, 0   ; 88
                db      5, 0, 0
                dw      $3021
                db      0
                dw      16, 65528
                db      $05, $04, 0   ; 89
                db      5, 0, 0
                dw      $3021
                db      0
                dw      16, 65532
                db      $05, $04, 0   ; 90
                db      5, 0, 0
                dw      $3021
                db      0
                dw      248, 65528
                db      $05, $04, 0   ; 91
                db      5, 0, 0
                dw      $3021
                db      0
                dw      65528, 16
                db      $05, $04, 0   ; 92
                db      5, 0, 0
                dw      $3021
                db      0
                dw      65532, 16
                db      $05, $04, 0   ; 93
                db      7, 0, 0
                dw      $3021
                db      0
                dw      500, 16
                db      $05, $04, 0   ; 94
                db      8, 0, 1
                dw      $3021
                db      0
                dw      252, 16
                db      $A5, $4E, 0   ; 95
                db      10, 0, 0
                dw      $3021
                db      1
                dw      16, 16
                db      $A5, $4E, 0   ; 96
                db      10, 0, 0
                dw      $3021
                db      8
                dw      16, 16
                db      $A5, $4E, 0   ; 97
                db      10, 0, 0
                dw      $3021
                db      2
                dw      16, 16
                db      $A5, $4E, 0   ; 98
                db      10, 0, 0
                dw      $3021
                db      0
                dw      248, 16
                db      $A5, $4E, 0   ; 99
                db      10, 0, 0
                dw      $3021
                db      0
                dw      16, 16
                db      $A5, $4E, 1   ; 100
                db      12, 0, 0
                dw      $3021
                db      8
                dw      16, 16
                db      $A5, $4E, 0   ; 101
                db      $EE
; ---- CASES END ----

                ds      $8000 - $, $FF
