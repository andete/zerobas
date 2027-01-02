; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; The target of probes/bios/xcals0.asm: a 16 KB ROM that probes/bios/xcals0.py puts in page 0 of slots 0-1, 0-2 and 0-3.
; Its entry is at $0138, where the main ROM has RSLREG: a call that does not switch slots gets that, which is harmless.
; Its last byte is the number of the subslot it is in (the script fills it in). It records what it was handed, then
; returns values of its own. Offsets from TREC as in probes/bios/spec/xcalslt.asm.
;
; CLEAN-ROOM: 100% own code; the published slot registers.

TREC    equ     $E920

                org     $0000
                ds      $38, 0
                push    af                      ; the interrupt, when a case enters with EI
                push    hl
                ld      hl, TREC+22
                inc     (hl)
                in      a, ($99)
                pop     hl
                pop     af
                ei
                ret
                ds      $138 - $, 0             ; where the main ROM has RSLREG
tgt:
                ld      (TREC+3), sp
                ld      (TREC+11), hl
                push    af
                pop     hl
                ld      (TREC+5), hl
                ld      (TREC+7), bc
                ld      (TREC+9), de
                ld      (TREC+13), ix
                ld      (TREC+15), iy
                pop     hl                      ; the address this returns to
                push    hl
                ld      (TREC+18), hl
                ld      a, i
                push    af
                ld      a, i
                push    af
                pop     hl
                ld      a, l
                pop     hl
                or      l
                rrca
                rrca
                and     1
                ld      (TREC+1), a
                jr      z, tgt_di
                ei                              ; long enough for an interrupt to come
                ld      bc, 4000
tgt_wait:
                dec     bc
                ld      a, b
                or      c
                jr      nz, tgt_wait
tgt_di:
                di
                in      a, ($A8)
                ld      (TREC+0), a
                ld      b, a
                and     $3F                     ; slot 0 in page 3: its secondary register, without the stack
                out     ($A8), a
                ld      a, ($FFFF)
                cpl
                ld      c, a
                ld      a, b
                out     ($A8), a
                ld      a, c
                ld      (TREC+2), a
                ld      a, ($FCC5)              ; what the BIOS keeps for slot 0's selection
                ld      (TREC+20), a
                ld      a, ($3FFF)
                ld      (TREC+21), a
                ld      a, 1
                ld      (TREC+17), a
                ld      a, (TREC+1)
                or      a
                jr      z, tgt_out
                ei
tgt_out:
                ld      hl, $C3D7
                push    hl
                pop     af
                ld      bc, $1122
                ld      de, $3344
                ld      hl, $5566
                ld      ix, $A55A
                ld      iy, $5AA5
                ret
                ds      $4000 - $, 0
