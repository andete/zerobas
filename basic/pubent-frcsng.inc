; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-frcsng.inc -- FRCSNG ($2FB2)
; Included at the one source point where the fixed address falls; the code in front of the entry fills its pad.
; CLEAN-ROOM: own code; the entry's address and contract are the MSX2 Technical Handbook's (App. 2).

; FRCSNG ($2FB2), the Math-Pack's "DAC to single precision" (MSX2 Technical Handbook, App. 2), for code outside
; BASIC: a disk ROM's MKS$ / MKD$ call it with the disk ROM in page 1, so it uses only low-region routines. An
; integer in DAC is MS-BASIC's shape (the value at DAC+2), a float the whole DAC; out: DAC the single, VALTYP 4.
; lg_apply: HL = lhs, DE = rhs, BC = apply leaf -> DE = result.
; The byte loop is shared; each leaf is the 2-3 byte ALU core that actually
; distinguishes the six operators. `ld e,d` slides the rhs high byte into E so
; every leaf can name its operand as `e` in both passes.
lg_apply:
                ld      a,l
                call    lg_go
                ld      l,a
                ld      a,h
                ld      e,d
                call    lg_go
                ld      h,a
                ex      de,hl               ; DE = result
                ret

; ms_open0 -- MS-BASIC's $6AFA, which a disk ROM calls (CALBAS) for BLOAD, BSAVE and COPY: file 0 opened by the name in
; FILNAM. in: D = the drive, E = NULO's mode (1 reads, 2 writes); PTRFIL = the block after it. HL and DE kept.
; Evidence: evidence/xdiskentries_regs.out.
ms_open0:
                push    de
                call    file_open0
                pop     de
                ret

                ds      $2FB2 - $, $00
zb_frcsng:
                rst     $28
                jp      p,zfc_go
                ld      de,(DAC+2)          ; fac_to_sng reads an integer in DE
zfc_go:
                jp      fac_to_sng          ; DAC := the single, FACTYP := 4
