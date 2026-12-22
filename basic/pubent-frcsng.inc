; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-frcsng.inc -- FRCSNG ($2FB2)
; Included at the one source point where the fixed address falls; the code in front of the entry fills its pad.
; CLEAN-ROOM: own code; the entry's address and contract are the MSX2 Technical Handbook's (App. 2).

; FRCSNG ($2FB2), the Math-Pack's "DAC to single precision" (MSX2 Technical Handbook, App. 2), for code outside
; BASIC: a disk ROM's MKS$ / MKD$ call it with the disk ROM in page 1, so it uses only low-region routines. An
; integer in DAC is MS-BASIC's shape (the value at DAC+2), a float the whole DAC; out: DAC the single, VALTYP 4.
    IF BASICINT_PINS
                ds      $2FB2 - $, $00
zb_frcsng:
                ld      a,(FACTYP)
                cp      2
                jr      nz,zfc_wide         ; a float: widen_rhs_operand reads DAC
                ld      de,(DAC+2)          ; an integer: widen_rhs_operand reads DE
zfc_wide:
                ld      hl,ARGA
                call    widen_rhs_operand
                jp      round_single_and_pack ; DAC := the single, FACTYP := 4
    ENDIF
