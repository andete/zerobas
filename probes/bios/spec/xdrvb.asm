; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XDRVB -- the disk entries and two BDOS calls with a drive number other than 0 on a machine with ONE drive: GETDPB ($4016),
; DSKCHG ($4013) and DSKIO ($4010) in the disk interface's slot with A 0, 1 (drive B) and 2 (no such drive), and SELDSK / CURDRV /
; ALLOC through $F37D with E 2 and $FF. XDENT1's frame (probes/bios/spec/xdent1.asm) and its 30-byte record: A F B C D E H L, the
; interrupt state, the first 21 bytes at $A400 ($E5 before each call). `cases` lists them: the entry, A, C, B, DE.
; The last case is DSKIO with A 1 after drive A was used: a driver that asks for the other disk waits for a key there. H.CHGE
; ends the probe at that wait: CAP + $1E0 = $77 and an empty last record.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xdrvb.asm --row cf3300   (and --row both)
; CLEAN-ROOM: 100% own code; only published BIOS entries and work-area cells.
;
; @disk empty
; @type-at 20 \r
; @cap A000
; @caplen 1E1
; @timeout 90

CALSLT  equ     $001C
DRVSLT  equ     $FB22
tptr    equ     $A202
entry   equ     $A204
ca      equ     $A206
cb      equ     $A207             ; C, B, E, D: as the table holds them
c_de    equ     $A20A
c_bc    equ     $A208
EXPTBL  equ     $FCC1
H_STKE  equ     $FEDA
H_CHGE  equ     $FDC2
WKRAM   equ     $A300

DONE    equ     $A000           ; the capture (below HIMEM: the disk ROM's work area is live once H.STKE runs)
CAP     equ     $A001
ptr     equ     $A1F0
rsave   equ     $A20C
buf     equ     $A212

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $1E0
                ld      (hl), 0
                ldir
                in      a, ($A8)            ; our slot ID (page 1), for the RST 30h call in H.STKE
                rrca
                rrca
                and     3
                ld      c, a
                ld      hl, EXPTBL
                add     a, l
                ld      l, a
                ld      a, (hl)
                and     $80
                jr      z, plain
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      a, (hl)
                rrca
                rrca
                and     3
                rlca
                rlca
                or      c
                or      $80
                ld      c, a
plain:
                ld      a, $F7              ; RST 30h, slot, address, RET
                ld      (H_STKE), a
                ld      a, c
                ld      (H_STKE+1), a
                ld      hl, stke
                ld      (H_STKE+2), hl
                ld      a, $C9
                ld      (H_STKE+4), a
                ret

stke:
                ld      a, $C9
                ld      (H_STKE), a         ; once
                ld      hl, CAP
                ld      (ptr), hl
                ld      hl, wk              ; H.CHGE: a call that waits for a key ends the probe
                ld      de, WKRAM
                ld      bc, wk_end - wk
                ldir
                ld      a, $C3
                ld      (H_CHGE), a
                ld      hl, WKRAM
                ld      (H_CHGE+1), hl
                ld      hl, cases
                ld      (tptr), hl
nxt:
                ld      hl, (tptr)
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl
                ld      a, d
                or      e
                jr      z, fin
                ld      (entry), de
                ld      a, (hl)
                ld      (ca), a
                inc     hl
                ld      c, (hl)
                inc     hl
                ld      b, (hl)
                inc     hl
                ld      (c_bc), bc
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl
                ld      (c_de), de
                ld      (tptr), hl
                ld      hl, $A400           ; the DPB buffer: $E5 x 32
                ld      b, 32
fl:
                ld      (hl), $E5
                inc     hl
                djnz    fl
                ld      a, (DRVSLT)
                or      a
                jr      z, skip             ; no disk interface (the NODISK row)
                ld      iyh, a
                ld      ix, (entry)
                ld      bc, (c_bc)
                ld      de, (c_de)
                ld      hl, (entry)
                ld      a, h
                cp      $F3
                ld      a, (ca)
                ld      hl, $A400
                di
                jr      z, bdos
                or      a                   ; Cy 0: DSKIO reads
                call    CALSLT
                jr      back
bdos:
                call    $F37D
back:
                call    rec
                jr      nxt
skip:
                ld      hl, (ptr)
                ld      de, 30
                add     hl, de
                ld      (ptr), hl
                jr      nxt
fin:
                ld      a, $A5
                ld      (DONE), a
halt_lp:
                jr      halt_lp

wk:                                     ; runs at WKRAM: the call's own slot is in page 1
                ld      a, $77
                ld      (CAP+$1E0), a
                ld      a, $A5
                ld      (DONE), a
                jr      $
wk_end:

; rec -- the 30-byte record: A F B C D E H L, the interrupt state, the buffer's 21 bytes
rec:
                ld      (rsave), hl
                push    af
                ld      hl, (ptr)
                ld      (hl), a
                inc     hl
                push    hl
                push    af
                pop     hl
                ld      a, l
                pop     hl
                ld      (hl), a
                inc     hl
                ld      (hl), b
                inc     hl
                ld      (hl), c
                inc     hl
                ld      (hl), d
                inc     hl
                ld      (hl), e
                inc     hl
                ld      a, (rsave+1)
                ld      (hl), a
                inc     hl
                ld      a, (rsave)
                ld      (hl), a
                inc     hl
                ld      a, i                    ; P/V := IFF2, read twice
                jp      pe, ion
                ld      a, i
ion:
                ld      a, 0
                jp      po, ioff
                ld      a, 1
ioff:
                ld      (hl), a
                inc     hl
                di
                ex      de, hl
                ld      hl, $A400
                ld      bc, 21
                ldir
                ld      (ptr), de
                pop     af
                ret

cases:
                dw      $4016
                db      $00, $00, $F9
                dw      $0000
                dw      $4016
                db      $01, $00, $F9
                dw      $0000
                dw      $4016
                db      $02, $00, $F9
                dw      $0000
                dw      $4013
                db      $00, $F9, $00
                dw      $0000
                dw      $4013
                db      $02, $F9, $00
                dw      $0000
                dw      $4010
                db      $00, $F9, $01
                dw      $0000
                dw      $4010
                db      $02, $F9, $01
                dw      $0000
                dw      $F37D
                db      $00, $0E, $00
                dw      $0002
                dw      $F37D
                db      $00, $19, $00
                dw      $0000
                dw      $F37D
                db      $00, $0E, $00
                dw      $00FF
                dw      $F37D
                db      $00, $19, $00
                dw      $0000
                dw      $F37D
                db      $00, $1B, $00
                dw      $0003
                dw      $F37D
                db      $00, $1B, $00
                dw      $00FF
                dw      $4010
                db      $01, $F9, $01
                dw      $0000
                dw      0

                ds      $8000 - $, $FF
