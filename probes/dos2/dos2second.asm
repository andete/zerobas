; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; dos2second.py's program: the driver's DSKIO ($4010, through CALSLT and DRVTBL's slot) with a buffer that begins in page 1
; and ends in page 2, RAM in page 1. Not PHYDIO: kernel 2.20 passes no page-1 buffer on.
; The kernel's block copy $F36E is a RET until MSX-DOS runs, so the program puts one of its own there meanwhile. BLOAD "P.BIN",R.
CALSLT          equ     $001C
DSKIO           equ     $4010
DRVTBL          equ     $FB21                   ; the first disk ROM's drives, its slot
ENASLT          equ     $0024
SECTOR          equ     1000
FROM            equ     $7D00                   ; three sectors: $7D00-$82FF
INTO            equ     $5E00
COPY            equ     $F36E
SAVE            equ     $CA00

                org     $BFF9                   ; the BSAVE header
                db      $FE
                dw      start, finish - 1, start
start:
                ld      hl, $8000               ; BASIC's program lies where the buffer ends
                ld      de, SAVE
                ld      bc, $300
                ldir
                ld      a, ($F342)              ; the RAM's slot in page 1
                ld      h, $40
                call    ENASLT
                ld      hl, FROM
                ld      bc, 3 * 512
fill:
                ld      a, l
                xor     h
                add     a, b
                ld      (hl), a
                inc     hl
                dec     bc
                ld      a, b
                or      c
                jr      nz, fill
                ld      hl, COPY
                ld      de, kept
                ld      bc, 3
                ldir
                ld      a, $C3                  ; JP
                ld      (COPY), a
                ld      hl, copy
                ld      (COPY + 1), hl
                ld      hl, FROM
                scf
                call    go
                ld      hl, INTO
                or      a
                call    go
                ld      hl, kept
                ld      de, COPY
                ld      bc, 3
                ldir
                ld      hl, FROM
                ld      de, INTO
                ld      bc, 3 * 512
                push    ix
                ld      ix, result + 8
cmp_lp:
                ld      a, (de)
                cp      (hl)
                jr      z, same
                inc     (ix + 0)                ; bytes that differ, modulo 256
same:
                inc     de
                inc     hl
                dec     bc
                ld      a, b
                or      c
                jr      nz, cmp_lp
                pop     ix
                ld      a, ($FCC1)
                ld      h, $40
                call    ENASLT
                ld      hl, SAVE
                ld      de, $8000
                ld      bc, $300
                ldir
                ei
                ld      a, 1
                ld      (result + 9), a
                ret
; copy -- HL -> DE, BC bytes, page 1 the RAM, then the driver's ROM again
copy:
                push    hl
                push    de
                push    bc
                ld      a, ($F342)
                ld      h, $40
                call    ENASLT
                pop     bc
                pop     de
                pop     hl
                ldir
                push    hl
                push    de
                push    bc
                ld      a, (DRVTBL + 1)
                ld      h, $40
                call    ENASLT
                pop     bc
                pop     de
                pop     hl
                ret
kept:           ds      3
; go -- three sectors, Cy as DSKIO's; keeps F, A and B of the answer in the next cells of result
go:
                ld      a, 0
                ld      bc, 3 * 256 + $F9
                ld      de, SECTOR
                push    ix
                ld      ix, DSKIO
                ld      iy, (DRVTBL)            ; IYH = the slot
                call    CALSLT
                pop     ix
                ei
                push    af
                pop     de
                ld      a, e
                and     1
                ld      hl, (next)
                ld      (hl), a
                inc     hl
                jr      nz, go_err
                ld      d, a                    ; no error: A is not an answer
go_err:
                ld      (hl), d
                inc     hl
                ld      (hl), b
                inc     hl
                ld      (next), hl
                ret
next:           dw      result
result:         ds      10
finish:
