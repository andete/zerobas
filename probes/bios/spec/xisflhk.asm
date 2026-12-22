; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; XISFLHK -- docs/bios/ISFLIO.md, and the same entry on later machines (docs/msx2/main/README.md): does ISFLIO ($014A)
; call H.ISFL ($FEDF), and with which registers? The hook := a jump to a RAM routine that counts, records A, F, HL, BC and
; DE, and returns A = $77, Cy = 1. Two cases: PTRFIL ($F864) $0000 and $1234.
; The capture (CAP = C001): per case 16 bytes: +0 the count, +1 A at the hook, +2 F, +3 / +4 HL, +5 / +6 BC, +7 / +8 DE there;
;   +9 A, +10 F, +11 / +12 HL after ISFLIO, +13 / +14 BC after.
; Run: python3 -u probes/bios/biosl_run.py probes/bios/spec/xisflhk.asm --row msx2all (and --row both)
;
; CLEAN-ROOM: 100% own code; a published BIOS entry, hook and work-area cell; registers only.
;
; @cap C000
; @caplen 20
; @timeout 60

ISFLIO  equ     $014A
H_ISFL  equ     $FEDF
PTRFIL  equ     $F864
DONE    equ     $C000
CAP     equ     $C001
ptr     equ     $C100

                org     $4000
                db      "AB"
                dw      init, 0, 0, 0
                ds      6, 0

init:
                di
                ld      hl, CAP
                ld      de, CAP + 1
                ld      bc, $50
                ld      (hl), 0
                ldir
                ld      hl, hook
                ld      de, $C200
                ld      bc, hook_end - hook
                ldir
                ld      hl, CAP
                ld      (ptr), hl
                ld      hl, 0
                call    one
                ld      hl, $1234
                call    one
                ld      a, $A5
                ld      (DONE), a
stop:           jr      stop

one:
                ld      (PTRFIL), hl
                ld      a, $C3
                ld      (H_ISFL), a
                ld      hl, $C200
                ld      (H_ISFL + 1), hl
                ld      a, $5A
                or      a
                ld      hl, $2468
                ld      bc, $1357
                ld      de, $9BDF
                call    ISFLIO
                push    bc
                push    hl
                push    af
                ld      a, $C9
                ld      (H_ISFL), a
                ld      hl, 0
                ld      (PTRFIL), hl
                ld      ix, (ptr)
                pop     hl
                ld      (ix + 9), h
                ld      (ix + 10), l
                pop     hl
                ld      (ix + 11), l
                ld      (ix + 12), h
                pop     hl
                ld      (ix + 13), l
                ld      (ix + 14), h
                ld      hl, (ptr)
                ld      de, 16
                add     hl, de
                ld      (ptr), hl
                ret

; runs at $C200 (no absolute address of its own in it)
hook:
                push    ix
                push    hl
                push    af
                ld      ix, (ptr)
                inc     (ix + 0)
                ld      (ix + 3), l
                ld      (ix + 4), h
                ld      (ix + 5), c
                ld      (ix + 6), b
                ld      (ix + 7), e
                ld      (ix + 8), d
                pop     hl
                ld      (ix + 1), h
                ld      (ix + 2), l
                pop     hl
                pop     ix
                ld      a, $77
                scf
                ret
hook_end:
                ds      $8000 - $, 0
