; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; sv-bsvcas.inc -- BSAVE's TAPE write engine (bsv_cas_open .. bsv_cas_fin).
; ===========================================================================
; Included by the tenant overflow/save.asm, which ends a write that fails.
;
; CLEAN-ROOM: our own code, moved. Cassette/disk format provenance unchanged
; (basic/PROVENANCE.md).
; ===========================================================================

bsv_cas_open:
                ; --- tape header block: TAPOON(long) + 10x$D0 + 6-char name + TAPOOF,
                ; then the data block's TAPOON(short): overflow/save.asm sv_hdr ---
                ld      a,BINARY_ID         ; $D0
                call    sv_hdr
                ; --- tape data block: start/end/exec + data + TAPOOF ---
                ; start (LE): low byte then high byte, each from CURPTR
                ld      hl,CURPTR
                call    tape_putword        ; emits (HL) then (HL+1)
                jr      c,sv_tape_err
                ; end (LE)
                ld      hl,TSV_END
                call    tape_putword
                jr      c,sv_tape_err
                ; exec (LE)
                ld      hl,EXECPTR
                call    tape_putword
                jr      c,sv_tape_err
                ; data bytes RAM[start..end] inclusive; CURPTR = start
bsv_cas_data:
                ld      hl,(CURPTR)
                ld      a,(hl)
                call    TAPOUT
                jr      c,sv_tape_err
                ld      hl,(CURPTR)
                ld      de,(TSV_END)
                or      a
                sbc     hl,de
                add     hl,de               ; HL = CURPTR again (Z kept from sbc)
                jr      z,bsv_cas_fin       ; cur == end -> done
                inc     hl
                ld      (CURPTR),hl
                jr      bsv_cas_data
bsv_cas_fin:
                jp      TAPOOF              ; end of data block; motor off; its ret
                                            ; goes back to the REPL
