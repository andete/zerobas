; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-frcsng.inc -- FRCSNG ($2FB2)
; Included at the one source point where the fixed address falls; the code in front of the entry fills its pad.
; CLEAN-ROOM: own code; the entry's address and contract are the MSX2 Technical Handbook's (App. 2).

; FRCSNG ($2FB2), the Math-Pack's "DAC to single precision" (MSX2 Technical Handbook, App. 2), for code outside
; BASIC: a disk ROM's MKS$ / MKD$ call it with the disk ROM in page 1, so it uses only low-region routines. An
; integer in DAC is MS-BASIC's shape (the value at DAC+2), a float the whole DAC; out: DAC the single, VALTYP 4.
lg_eqv:         xor     e
                cpl                         ; EQV = NOT (a XOR b)
                ret

; inp_end -- every variable has its item (basic/read.asm). DE = the last one's end: a comma, or the line's end.
inp_end:
                call    isflio              ; its hook once more, as on the references
                push    hl
                ld      a,(de)
                or      a
                ld      hl,msg_extra        ; `?Extra ignored`
                call    nz,print_string
                pop     hl
                jp      H_FINP

                ds      $2FB2 - $, $00
zb_frcsng:
                rst     $28
                jp      p,zfc_go
                ld      de,(DAC+2)          ; fac_to_sng reads an integer in DE
zfc_go:
                jp      fac_to_sng          ; DAC := the single, FACTYP := 4
