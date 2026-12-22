; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XACPG -- docs/msx2/main/README.md: where the main ROM's block calls, CLRSPR, CLS and CHGMOD write (LDIRMV: read) in VRAM
; when ACPAGE is not 0. Each case (the table `cases`, 12 bytes): the entry, BC, DE, HL, A, the mode, ACPAGE. CHGMOD sets
; the mode, all 128 KB of VRAM get a pattern (the byte at an address: address AND 3 = 0: its bits 15-8, 1: bit 16, else
; bits 7-0), ACPAGE is set, the entry is called with interrupts off.
; The capture (CAP = C001): +0 $A5 when finished, +1 the case count (word); per case a 72-byte record from +3:
;   +0 a bit for each 256-byte page of VRAM that no longer has the pattern (64; page 0 is bit 0 of the first), +64 the low
;   byte of the first such address, +65 the four bytes at $E95B (LDIRMV's), +69 SCRMOD, ACPAGE after, +71 $5E.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xacpg.asm --row msx2all
;
; CLEAN-ROOM: 100% own code; published BIOS entries, work-area cells and VDP ports; no ROM byte is read.
;
; @cap C000
; @caplen 13B4
; @timeout 400

DONE    equ     $C000
CAP     equ     $C001
SCRMOD  equ     $FCAF
ACPAGE  equ     $FAF6
buf     equ     $E95B
cur     equ     $E900
tp      equ     $E910
ptr     equ     $E912
first   equ     $E914                   ; 0 until the first changed byte is seen

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                xor     a
                ld      ($F3DE), a              ; CNSDFG: no key line
                ld      hl, CAP
                ld      de, CAP+1
                ld      bc, 5043
                ld      (hl), a
                ldir
                ld      hl, CAP+3
                ld      (ptr), hl
                ld      hl, cases
                ld      (tp), hl
c_next:
                ld      hl, (tp)
                ld      de, cur
                ld      bc, 12
                ldir
                ld      (tp), hl
                xor     a
                ld      (ACPAGE), a
                ld      a, (cur+9)
                call    $005F                   ; CHGMOD
                di
                call    fill
                ld      hl, buf
                ld      b, 4
c_buf:
                ld      (hl), $EE
                inc     hl
                djnz    c_buf
                ld      a, (cur+10)
                ld      (ACPAGE), a
                ld      hl, c_back
                push    hl
                ld      hl, (cur)
                push    hl
                ld      bc, (cur+2)
                ld      de, (cur+4)
                ld      hl, (cur+6)
                ld      a, (cur+8)
                cp      a                       ; Z: CLS works only then
                ret
c_back:
                di
                call    waitce
                call    scan
                ld      hl, (ptr)
                ld      bc, 65
                add     hl, bc
                ex      de, hl
                ld      hl, buf
                ld      bc, 4
                ldir
                ld      a, (SCRMOD)
                ld      (de), a
                inc     de
                ld      a, (ACPAGE)
                ld      (de), a
                inc     de
                ld      a, $5E
                ld      (de), a
                inc     de
                ld      (ptr), de
                ld      hl, (CAP+1)
                inc     hl
                ld      (CAP+1), hl
                ld      a, l
                cp      70
                jp      nz, c_next
                xor     a
                ld      (ACPAGE), a
                ld      a, $A5
                ld      (CAP), a
                ld      (DONE), a
halt_:
                jr      halt_

; the VDP's command may still run
waitce:
                ld      a, 2
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                in      a, ($99)
                rra
                jr      c, waitce
                xor     a
                out     ($99), a
                ld      a, $8F
                out     ($99), a
                ret

; the VRAM address := bank C x $4000; A = 0 to read, $40 to write
bank:
                push    af
                ld      a, c
                out     ($99), a
                ld      a, $8E
                out     ($99), a
                xor     a
                out     ($99), a
                pop     af
                out     ($99), a
                ret

; D := the pattern's byte 0 for page H of bank C, E := its byte 1
pattern:
                ld      a, c
                rrca
                rrca
                ld      e, a
                and     $C0
                or      h
                ld      d, a
                ld      a, e
                and     1
                ld      e, a
                ret

fill:
                ld      c, 0
f_bank:
                ld      a, $40
                call    bank
                ld      hl, 0
f_page:
                call    pattern
f_lp:
                ld      a, d
                out     ($98), a
                inc     l
                ld      a, e
                out     ($98), a
                inc     l
                ld      a, l
                out     ($98), a
                inc     l
                ld      a, l
                out     ($98), a
                inc     l
                jr      nz, f_lp
                inc     h
                bit     6, h
                jr      z, f_page
                inc     c
                bit     3, c
                jr      z, f_bank
                ret

scan:
                xor     a
                ld      (first), a
                ld      ix, (ptr)               ; the bit map
                ld      b, 1
                ld      c, 0
s_bank:
                xor     a
                call    bank
                ld      hl, 0
s_page:
                call    pattern
s_lp:
                in      a, ($98)
                cp      d
                call    nz, s_diff
                inc     l
                in      a, ($98)
                cp      e
                call    nz, s_diff
                inc     l
                in      a, ($98)
                cp      l
                call    nz, s_diff
                inc     l
                in      a, ($98)
                cp      l
                call    nz, s_diff
                inc     l
                jr      nz, s_lp
                rlc     b
                jr      nc, s_next
                inc     ix
s_next:
                inc     h
                bit     6, h
                jr      z, s_page
                inc     c
                bit     3, c
                jr      z, s_bank
                ret
s_diff:
                ld      a, (ix+0)
                or      b
                ld      (ix+0), a
                ld      a, (first)
                or      a
                ret     nz
                inc     a
                ld      (first), a
                push    de
                push    hl
                ld      a, l
                ld      hl, (ptr)
                ld      de, 64
                add     hl, de
                ld      (hl), a
                pop     hl
                pop     de
                ret

                ds      $4B9C - $
src:
                db      $C7, $C8, $C9, $CA

cases:
                dw      $0056, $0004, $A55B, $1234
                db      $77, 1, 1, 0  ; 0 FILVRM, SCREEN 1, ACPAGE 1
                dw      $005C, $0004, $1234, src
                db      $00, 1, 1, 0  ; 1 LDIRVM, SCREEN 1, ACPAGE 1
                dw      $0059, $0004, $E95B, $1234
                db      $00, 1, 1, 0  ; 2 LDIRMV, SCREEN 1, ACPAGE 1
                dw      $0069, $0000, $0000, $0000
                db      $00, 1, 1, 0  ; 3 CLRSPR, SCREEN 1, ACPAGE 1
                dw      $00C3, $0000, $0000, $0000
                db      $00, 1, 1, 0  ; 4 CLS, SCREEN 1, ACPAGE 1
                dw      $0056, $0004, $A55B, $1234
                db      $77, 1, 3, 0  ; 5 FILVRM, SCREEN 1, ACPAGE 3
                dw      $005C, $0004, $1234, src
                db      $00, 1, 3, 0  ; 6 LDIRVM, SCREEN 1, ACPAGE 3
                dw      $0059, $0004, $E95B, $1234
                db      $00, 1, 3, 0  ; 7 LDIRMV, SCREEN 1, ACPAGE 3
                dw      $0069, $0000, $0000, $0000
                db      $00, 1, 3, 0  ; 8 CLRSPR, SCREEN 1, ACPAGE 3
                dw      $00C3, $0000, $0000, $0000
                db      $00, 1, 3, 0  ; 9 CLS, SCREEN 1, ACPAGE 3
                dw      $0056, $0004, $A55B, $1234
                db      $77, 3, 1, 0  ; 10 FILVRM, SCREEN 3, ACPAGE 1
                dw      $005C, $0004, $1234, src
                db      $00, 3, 1, 0  ; 11 LDIRVM, SCREEN 3, ACPAGE 1
                dw      $0059, $0004, $E95B, $1234
                db      $00, 3, 1, 0  ; 12 LDIRMV, SCREEN 3, ACPAGE 1
                dw      $0069, $0000, $0000, $0000
                db      $00, 3, 1, 0  ; 13 CLRSPR, SCREEN 3, ACPAGE 1
                dw      $00C3, $0000, $0000, $0000
                db      $00, 3, 1, 0  ; 14 CLS, SCREEN 3, ACPAGE 1
                dw      $0056, $0004, $A55B, $1234
                db      $77, 4, 0, 0  ; 15 FILVRM, SCREEN 4, ACPAGE 0
                dw      $005C, $0004, $1234, src
                db      $00, 4, 0, 0  ; 16 LDIRVM, SCREEN 4, ACPAGE 0
                dw      $0059, $0004, $E95B, $1234
                db      $00, 4, 0, 0  ; 17 LDIRMV, SCREEN 4, ACPAGE 0
                dw      $0069, $0000, $0000, $0000
                db      $00, 4, 0, 0  ; 18 CLRSPR, SCREEN 4, ACPAGE 0
                dw      $00C3, $0000, $0000, $0000
                db      $00, 4, 0, 0  ; 19 CLS, SCREEN 4, ACPAGE 0
                dw      $0056, $0004, $A55B, $1234
                db      $77, 4, 1, 0  ; 20 FILVRM, SCREEN 4, ACPAGE 1
                dw      $005C, $0004, $1234, src
                db      $00, 4, 1, 0  ; 21 LDIRVM, SCREEN 4, ACPAGE 1
                dw      $0059, $0004, $E95B, $1234
                db      $00, 4, 1, 0  ; 22 LDIRMV, SCREEN 4, ACPAGE 1
                dw      $0069, $0000, $0000, $0000
                db      $00, 4, 1, 0  ; 23 CLRSPR, SCREEN 4, ACPAGE 1
                dw      $00C3, $0000, $0000, $0000
                db      $00, 4, 1, 0  ; 24 CLS, SCREEN 4, ACPAGE 1
                dw      $0056, $0004, $A55B, $1234
                db      $77, 4, 2, 0  ; 25 FILVRM, SCREEN 4, ACPAGE 2
                dw      $005C, $0004, $1234, src
                db      $00, 4, 2, 0  ; 26 LDIRVM, SCREEN 4, ACPAGE 2
                dw      $0059, $0004, $E95B, $1234
                db      $00, 4, 2, 0  ; 27 LDIRMV, SCREEN 4, ACPAGE 2
                dw      $0069, $0000, $0000, $0000
                db      $00, 4, 2, 0  ; 28 CLRSPR, SCREEN 4, ACPAGE 2
                dw      $00C3, $0000, $0000, $0000
                db      $00, 4, 2, 0  ; 29 CLS, SCREEN 4, ACPAGE 2
                dw      $0056, $0004, $A55B, $1234
                db      $77, 4, 5, 0  ; 30 FILVRM, SCREEN 4, ACPAGE 5
                dw      $005C, $0004, $1234, src
                db      $00, 4, 5, 0  ; 31 LDIRVM, SCREEN 4, ACPAGE 5
                dw      $0059, $0004, $E95B, $1234
                db      $00, 4, 5, 0  ; 32 LDIRMV, SCREEN 4, ACPAGE 5
                dw      $0069, $0000, $0000, $0000
                db      $00, 4, 5, 0  ; 33 CLRSPR, SCREEN 4, ACPAGE 5
                dw      $00C3, $0000, $0000, $0000
                db      $00, 4, 5, 0  ; 34 CLS, SCREEN 4, ACPAGE 5
                dw      $0056, $0004, $A55B, $1234
                db      $77, 5, 1, 0  ; 35 FILVRM, SCREEN 5, ACPAGE 1
                dw      $005C, $0004, $1234, src
                db      $00, 5, 1, 0  ; 36 LDIRVM, SCREEN 5, ACPAGE 1
                dw      $0059, $0004, $E95B, $1234
                db      $00, 5, 1, 0  ; 37 LDIRMV, SCREEN 5, ACPAGE 1
                dw      $0069, $0000, $0000, $0000
                db      $00, 5, 1, 0  ; 38 CLRSPR, SCREEN 5, ACPAGE 1
                dw      $00C3, $0000, $0000, $0000
                db      $00, 5, 1, 0  ; 39 CLS, SCREEN 5, ACPAGE 1
                dw      $0056, $0004, $A55B, $1234
                db      $77, 8, 1, 0  ; 40 FILVRM, SCREEN 8, ACPAGE 1
                dw      $005C, $0004, $1234, src
                db      $00, 8, 1, 0  ; 41 LDIRVM, SCREEN 8, ACPAGE 1
                dw      $0059, $0004, $E95B, $1234
                db      $00, 8, 1, 0  ; 42 LDIRMV, SCREEN 8, ACPAGE 1
                dw      $0069, $0000, $0000, $0000
                db      $00, 8, 1, 0  ; 43 CLRSPR, SCREEN 8, ACPAGE 1
                dw      $00C3, $0000, $0000, $0000
                db      $00, 8, 1, 0  ; 44 CLS, SCREEN 8, ACPAGE 1
                dw      $0056, $0004, $A55B, $5234
                db      $77, 1, 0, 0  ; 45 FILVRM HL 5234, SCREEN 1, ACPAGE 0
                dw      $005C, $0004, $5234, src
                db      $00, 1, 0, 0  ; 46 LDIRVM DE 5234, SCREEN 1, ACPAGE 0
                dw      $0059, $0004, $E95B, $5234
                db      $00, 1, 0, 0  ; 47 LDIRMV HL 5234, SCREEN 1, ACPAGE 0
                dw      $0056, $0004, $A55B, $5234
                db      $77, 1, 1, 0  ; 48 FILVRM HL 5234, SCREEN 1, ACPAGE 1
                dw      $005C, $0004, $5234, src
                db      $00, 1, 1, 0  ; 49 LDIRVM DE 5234, SCREEN 1, ACPAGE 1
                dw      $0059, $0004, $E95B, $5234
                db      $00, 1, 1, 0  ; 50 LDIRMV HL 5234, SCREEN 1, ACPAGE 1
                dw      $0056, $0004, $A55B, $5234
                db      $77, 4, 0, 0  ; 51 FILVRM HL 5234, SCREEN 4, ACPAGE 0
                dw      $005C, $0004, $5234, src
                db      $00, 4, 0, 0  ; 52 LDIRVM DE 5234, SCREEN 4, ACPAGE 0
                dw      $0059, $0004, $E95B, $5234
                db      $00, 4, 0, 0  ; 53 LDIRMV HL 5234, SCREEN 4, ACPAGE 0
                dw      $0056, $0004, $A55B, $5234
                db      $77, 5, 0, 0  ; 54 FILVRM HL 5234, SCREEN 5, ACPAGE 0
                dw      $005C, $0004, $5234, src
                db      $00, 5, 0, 0  ; 55 LDIRVM DE 5234, SCREEN 5, ACPAGE 0
                dw      $0059, $0004, $E95B, $5234
                db      $00, 5, 0, 0  ; 56 LDIRMV HL 5234, SCREEN 5, ACPAGE 0
                dw      $00C3, $0000, $0000, $0000
                db      $00, 0, 1, 0  ; 57 CLS, SCREEN 0, ACPAGE 1
                dw      $00C3, $0000, $0000, $0000
                db      $00, 2, 1, 0  ; 58 CLS, SCREEN 2, ACPAGE 1
                dw      $0056, $0004, $A55B, $1234
                db      $77, 0, 3, 0  ; 59 FILVRM, SCREEN 0, ACPAGE 3
                dw      $0056, $0004, $A55B, $1234
                db      $77, 2, 3, 0  ; 60 FILVRM, SCREEN 2, ACPAGE 3
                dw      $0056, $0004, $A55B, $1234
                db      $77, 6, 3, 0  ; 61 FILVRM, SCREEN 6, ACPAGE 3
                dw      $0056, $0004, $A55B, $1234
                db      $77, 7, 3, 0  ; 62 FILVRM, SCREEN 7, ACPAGE 3
                dw      $005F, $0000, $0000, $0000
                db      $00, 0, 1, 0  ; 63 CHGMOD the same mode, SCREEN 0, ACPAGE 1
                dw      $005F, $0000, $0000, $0000
                db      $01, 1, 1, 0  ; 64 CHGMOD the same mode, SCREEN 1, ACPAGE 1
                dw      $005F, $0000, $0000, $0000
                db      $02, 2, 1, 0  ; 65 CHGMOD the same mode, SCREEN 2, ACPAGE 1
                dw      $005F, $0000, $0000, $0000
                db      $03, 3, 1, 0  ; 66 CHGMOD the same mode, SCREEN 3, ACPAGE 1
                dw      $005F, $0000, $0000, $0000
                db      $04, 4, 1, 0  ; 67 CHGMOD the same mode, SCREEN 4, ACPAGE 1
                dw      $005F, $0000, $0000, $0000
                db      $05, 5, 1, 0  ; 68 CHGMOD the same mode, SCREEN 5, ACPAGE 1
                dw      $005F, $0000, $0000, $0000
                db      $08, 8, 1, 0  ; 69 CHGMOD the same mode, SCREEN 8, ACPAGE 1
cases_end:
                ds      $8000 - $, $FF
