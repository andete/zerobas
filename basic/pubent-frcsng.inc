; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-frcsng.inc -- FRCSNG ($2FB2)
; Included at the one source point where the fixed address falls; the code in front of the entry fills its pad.
; CLEAN-ROOM: own code; the entry's address and contract are the MSX2 Technical Handbook's (App. 2).

; FRCSNG ($2FB2), the Math-Pack's "DAC to single precision" (MSX2 Technical Handbook, App. 2), for code outside
; BASIC: a disk ROM's MKS$ / MKD$ call it with the disk ROM in page 1, so it uses only low-region routines. An
; integer in DAC is MS-BASIC's shape (the value at DAC+2), a float the whole DAC; out: DAC the single, VALTYP 4.
; dl_crunch -- the line in LINEBUF becomes the direct one, crunched in TOKBUF.
dl_crunch:
                call    curlin_direct
                ld      hl,LINEBUF
                ld      de,0                ; H.CRUN's line number
                jp      tokenise

; --- new_prog: clear the stored program (NEW) --------------------------------
; Empty program = a $0000 link word at the text base. Clobbers A, HL.
; (new_prog's body is in basic/files.asm.) NEW is the only thing that clears TRON;
; the tail `jp vars_reset` rebases both the scalar region (ARYTAB = VARTAB) and the
; array area's "no arrays" sentinel (docs/concepts/variables.md;
; docs/spec-basic-arrays-slice4b-scalar-reloc.md §3b).

; --- is_lref: Z iff A is a line reference token, $0E (a number) or $0D (a
; pointer); A preserved.
is_lref:
                cp      LINENO_TOKEN
                ret     z
                cp      LINEADDR_TOKEN
                ret

                ds      $2FB2 - $, $00
zb_frcsng:
                rst     $28
                jp      p,zfc_go
                ld      de,(DAC+2)          ; fac_to_sng reads an integer in DE
zfc_go:
                jp      fac_to_sng          ; DAC := the single, FACTYP := 4
