; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; BDOSXD.COM -- D-DOSDRVBX2 (2026-12-02): a SEQUENCE of BDOS calls through $0005, builder-patched, so the drive
; edges can be measured (SFIRST on B:, an FCB call on A:, then SNEXT; GETALLOC's own drive; a sequential read that
; does not mount). Up to 8 steps; each is (function, DE selector, DE value):
;   selector 0 = DE as given, 1 = fcbA, 2 = fcbB, 3 = the DTA buffer
; Each step's registers on return go to `recs` (8 B: fn, A, B, C, D, E, H, L). The DTA is set to `dta` first.
; fcbA / fcbB are builder-patched (drive byte + 11-byte name). `done` runs at $9000 (page 2: a page-0 anchor also
; fires inside the BIOS ROM). The arm signature is $0102 = $5D.
; CLEAN-ROOM: own code; the published MSX-DOS 1 BDOS interface.

                org     $0100

BDOS            equ     $0005

start:
                jr      begin
                db      $5D                     ; $0102: the arm signature
begin:
                ld      de, dta
                ld      c, $1A
                call    BDOS                    ; SETDTA dta
                ld      hl, steps
                ld      ix, recs
step:
                ld      a, (hl)                 ; the function; $FF ends the table
                inc     a
                jr      z, fin
                dec     a
                ld      (ix+0), a
                ld      c, a
                inc     hl
                ld      a, (hl)                 ; the DE selector
                inc     hl
                ld      e, (hl)
                inc     hl
                ld      d, (hl)
                inc     hl
                push    hl
                or      a
                jr      z, st_go
                ld      de, fcbA
                dec     a
                jr      z, st_go
                ld      de, fcbB
                dec     a
                jr      z, st_go
                ld      de, dta
st_go:
                push    ix
                call    BDOS
                pop     ix
                ld      (ix+1), a
                ld      (ix+2), b
                ld      (ix+3), c
                ld      (ix+4), d
                ld      (ix+5), e
                ld      (ix+6), h
                ld      (ix+7), l
                ld      de, 8
                add     ix, de
                pop     hl
                jr      step
fin:
                ld      hl, $FE18               ; `jr $` at $9000
                ld      (done), hl
                jp      done
done            equ     $9000

steps:          ds      8*4, $FF                ; builder-patched: fn, selector, DE (word); $FF ends
                db      $FF
fcbA:           db      1, "COMMAND COM"
                ds      25
fcbB:           db      2, "???????????"
                ds      25
recs:           ds      8*8, $EE                ; the capture block: 8 records
dta:            ds      128, $EE
