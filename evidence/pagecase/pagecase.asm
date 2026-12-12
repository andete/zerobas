; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; D-COPYMOTOR probe program (MSX-DOS .COM): RDBLK and WRBLK of 1024 bytes (RS = 1) with the DTA in each page and across
; each page boundary below page 3, the case number written to port $2E before each, so an FDC log can be split by case.
; Own code; the BDOS calls are the published MSX-DOS 1 / CP/M ones.
BDOS:           equ     $0005
MARK:           equ     $2E
                org     $0100
                ld      de, ifcb
                ld      c, $0F                  ; FOPEN
                call    BDOS
                ld      hl, 1
                ld      (ifcb + 14), hl         ; RS = 1
                ld      hl, rtab
                ld      (ptr), hl
rd_lp:          call    nxt
                jr      z, wr_go
                ld      de, ifcb
                ld      hl, 1024
                ld      c, $27                  ; RDBLK
                call    BDOS
                jr      rd_lp
wr_go:          ld      de, ofcb
                ld      c, $16                  ; FMAKE
                call    BDOS
                ld      hl, 1
                ld      (ofcb + 14), hl
                ld      hl, wtab
                ld      (ptr), hl
wr_lp:          call    nxt
                jr      z, wr_end
                ld      de, ofcb
                ld      hl, 1024
                ld      c, $26                  ; WRBLK
                call    BDOS
                jr      wr_lp
wr_end:         ld      de, ofcb
                ld      c, $10                  ; FCLOSE
                call    BDOS
                ld      a, $EE
                out     (MARK), a
                ret
; nxt -- the next case: marker to the port, its DTA set; Z at the table's end
nxt:            ld      hl, (ptr)
                ld      a, (hl)
                or      a
                ret     z
                out     (MARK), a
                inc     hl
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl
                ld      (ptr), hl
                ld      c, $1A                  ; SETDTA
                call    BDOS
                or      1                       ; NZ
                ret
rtab:           db      1
                dw      $1000
                db      2
                dw      $3F00
                db      3
                dw      $5000
                db      4
                dw      $7F00
                db      5
                dw      $9000
                db      0
wtab:           db      11
                dw      $1000
                db      12
                dw      $3F00
                db      13
                dw      $5000
                db      14
                dw      $7F00
                db      15
                dw      $9000
                db      0
ptr:            dw      0
ifcb:           db      0, "MSXBUNSEROM"
                ds      25, 0
ofcb:           db      0, "OUT     BIN"
                ds      25, 0
