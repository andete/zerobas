; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; messages.asm -- 66h: the text of an error, which romtext.asm has.

f_explain:                      ; B = the error, DE = 64 bytes. Out: the text; B = 0, or B as it was when there is no text of its own
        ld (x_ptr),de
        xor a
        call romcall
        ld hl,BOUNCE + 16
        ld de,BOUNCE
        push bc
        ld b,0
        push bc
        ldir
        pop bc
        call give
        pop bc
        ld de,(r_de)
        xor a
        ret

; Service A of bank 0 of our ROM (rom.asm, service), with B, C and DE; HL becomes BOUNCE + 16. Out: A, F, B and C from it. What passes through BOUNCE lies from
; BOUNCE + 16 on. Changes the other registers.
romcall:
        push af
        pop hl
        ld (BOUNCE),hl
        ld (BOUNCE + 2),bc
        ld (BOUNCE + 4),de
        ld hl,BOUNCE + 16
        ld (BOUNCE + 6),hl
        ld a,(MASTER)
        ld (BOUNCE + 8),a
        call page1
        ld (BOUNCE + 9),a
        ld hl,4010h
        ld (BOUNCE + 10),hl
        call dio
        ld bc,(BOUNCE + 2)
        ld iy,(u_ptr)
        ret
