; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; cal-refill-body.inc -- cal_refill, the reader of one 256-byte block of a file on tape. Included in main
; (basic/cload.asm, for cas_get) and in the overflow ROM (overflow/casmatch.asm, which steps over other files).
;
; Clean-room: our own code (see basic/cload.asm's header for the cassette file format's provenance).

; cal_refill -- the next block of the tape into the 256 bytes at HL. TAPION locks on the block's own leader, then the
; bytes are read without a pause. The motor stops after it: the tape waits until the next block is asked for.
; Out: CF set = no block, or a read cut short. Clobbers all.
cal_refill:
                push    hl
                call    TAPION
                pop     hl
                ret     c
                ld      b,0                 ; 256
cal_fill_lp:
                push    bc
                push    hl
                call    TAPIN
                pop     hl
                pop     bc
                ret     c
                ld      (hl),a
                inc     hl
                djnz    cal_fill_lp
                call    TAPIOF
                or      a
                ret
