; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XDENT8 -- DSKCHG ($4013) round 8 (2026-12-03, D-DSKCHGTIME): WHERE between 48 and 96 timer interrupts after its last
; read DSKCHG reads again. XDENT3 (both references: the VG-8020 + NMS 1200 and the CF-3300, scratchpad/
; XDENT3_cf3300.out) answers B 1 at 48 and reads at 96. Here: a first DSKCHG (it reads), then a DSKCHG at 64, 72, 80
; and 88 interrupts, each followed 96 later by one that reads whatever the test answered (the count restarts there:
; a B 1 answer does not restart it, a read does). XDENT3's frame, WAIT step (entry $0001: B x 8 timer interrupts)
; and 30-byte record. 8 records.
; Steps (the entry, B, C):
;   0: DSKCHG first: reads
;   1: DSKCHG at 64       2: DSKCHG 96 later (reads)
;   3: DSKCHG at 72       4: DSKCHG 96 later (reads)
;   5: DSKCHG at 80       6: DSKCHG 96 later (reads)
;   7: DSKCHG at 88
;
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xdent8.asm --row both
; CLEAN-ROOM: 100% own code; only published BIOS entries and work-area cells.
;
; @disk empty
; @type-at 20 \r
; @cap A000
; @caplen 180
; @timeout 120

CALSLT  equ     $001C
DRVSLT  equ     $FB22
tptr    equ     $A202
entry   equ     $A204
cb      equ     $A206
cc      equ     $A207
EXPTBL  equ     $FCC1
H_STKE  equ     $FEDA

DONE    equ     $A000           ; the capture (below HIMEM: the disk ROM's work area is live once H.STKE runs)
CAP     equ     $A001
ptr     equ     $A200
rsave   equ     $A210
buf     equ     $A212

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, $17F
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
                jp      z, fin
                ld      (entry), de
                ld      a, (hl)
                ld      (cb), a
                inc     hl
                ld      a, (hl)
                ld      (cc), a
                inc     hl
                ld      (tptr), hl
                ld      hl, (entry)
                dec     hl
                ld      a, h
                or      l
                jr      z, iswait
                dec     hl
                ld      a, h
                or      l
                jr      nz, notwait
                ld      a, (cb)             ; BUSY: B x 65536 loops, interrupts off
                di
bz1:
                push    af
                ld      bc, 0
bz2:
                dec     bc
                ld      a, b
                or      c
                jr      nz, bz2
                pop     af
                dec     a
                jr      nz, bz1
                jp      nxt
iswait:
                ld      a, (cb)             ; WAIT: B x 8 frames
                ld      b, a
wt1:
                push    bc
                ld      b, 8
wt2:
                ei
                halt
                djnz    wt2
                pop     bc
                djnz    wt1
                jp      nxt
notwait:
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
                ld      a, (cb)
                ld      b, a
                ld      a, (cc)
                ld      c, a
                ld      de, 0
                ld      hl, $A400
                push    bc
                ld      bc, 0
                push    bc
                pop     af                  ; A 0, F 0
                pop     bc
                di
                call    CALSLT
                call    rec
                jp      nxt
skip:
                ld      hl, (ptr)
                ld      de, 30
                add     hl, de
                ld      (ptr), hl
                jp      nxt
fin:
                ld      a, $A5
                ld      (DONE), a
halt_lp:
                jr      halt_lp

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
                dw      $4013
                db      $00, $F9
                dw      $0001
                db      $08, $00
                dw      $4013
                db      $00, $F9
                dw      $0001
                db      $0C, $00
                dw      $4013
                db      $00, $F9
                dw      $0001
                db      $09, $00
                dw      $4013
                db      $00, $F9
                dw      $0001
                db      $0C, $00
                dw      $4013
                db      $00, $F9
                dw      $0001
                db      $0A, $00
                dw      $4013
                db      $00, $F9
                dw      $0001
                db      $0C, $00
                dw      $4013
                db      $00, $F9
                dw      $0001
                db      $0B, $00
                dw      $4013
                db      $00, $F9
                dw      0

                ds      $8000 - $, $FF
