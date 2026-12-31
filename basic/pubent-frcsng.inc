; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-frcsng.inc -- FRCSNG ($2FB2)
; Included at the one source point where the fixed address falls; the code in front of the entry fills its pad.
; CLEAN-ROOM: own code; the entry's address and contract are the MSX2 Technical Handbook's (App. 2).

; FRCSNG ($2FB2), the Math-Pack's "DAC to single precision" (MSX2 Technical Handbook, App. 2), for code outside
; BASIC: a disk ROM's MKS$ / MKD$ call it with the disk ROM in page 1, so it uses only low-region routines. An
; integer in DAC is MS-BASIC's shape (the value at DAC+2), a float the whole DAC; out: DAC the single, VALTYP 4.
; exec_stmt's: a STOP or CTRL-STOP was pressed
es_bl:
                call    skipsp_test         ; CONT goes on at the separator, past the blanks before it
                call    iscntc
                jp      es_next             ; no trap test at this boundary

; Placed here to fill the pad ahead of the $3297 pin: a self-contained wrapper
; entered only by `call`; basic/float-arith.asm has the other copy in its ELSE arm.
; Evidence: tools/pin_plan.py.
eval_addr:
                call    eval_any            ; a string is refused after H.FRQI, as on the references
                push    hl
                call    fac_to_int_addr
                pop     hl
                ret

                ds      $2FB2 - $, $00
zb_frcsng:
                rst     $28
                jp      p,zfc_go
                ld      de,(DAC+2)          ; fac_to_sng reads an integer in DE
zfc_go:
                jp      fac_to_sng          ; DAC := the single, FACTYP := 4
