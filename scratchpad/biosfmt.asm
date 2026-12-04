; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; D-BIOSFORMAT (2026-12-04): FMTB.COM -- BIOS FORMAT ($0147, MSX2 TH) called from an MSX-DOS program, through
; CALSLT ($001C, which MSX-DOS keeps in page 0) into the main ROM's slot (EXPTBL). Our own code only: marks the
; call's start and end by writing $A1 / $A2 to MARK (xbiosfmt.py gates its write log on them), keeps the registers that
; come back at REGS, prints "FMTRET" and returns to MSX-DOS.
BDOS    equ     $0005
CALSLT  equ     $001C
EXPTBL  equ     $FCC1
        org     $0100
        ld      de, m_go
        ld      c, 9
        call    BDOS
        ld      a, $A1
        ld      (MARK), a           ; the write log on
        ld      iy, (EXPTBL - 1)    ; IYH = the main ROM's slot
        ld      ix, $0147
        call    CALSLT
        ld      (REGS + 2), bc
        ld      (REGS + 4), de
        ld      (REGS + 6), hl
        push    af
        pop     hl
        ld      (REGS), hl          ; F, A
        ld      (REGS + 8), sp
        ld      a, $A2
        ld      (MARK), a           ; the write log off
        ld      de, m_ret
        ld      c, 9
        call    BDOS
        ret
m_go:   db      "FMTGO", 13, 10, "$"
m_ret:  db      13, 10, "FMTRET", 13, 10, "$"
        ds      $01E0 - $, 0
REGS:   ds      10                  ; $01E0: F A C B E D L H SPl SPh
MARK:   db      0                   ; $01EA
