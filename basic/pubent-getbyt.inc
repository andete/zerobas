; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-getbyt.inc -- GETBYT ($521C), and the CLOSE entries that fill the pad in front of it
; Included at the one source point where the fixed address falls; the code in front of the entry fills its pad.
; CLEAN-ROOM: own code; the entry's address and contract are the MSX2 Technical Handbook's (App. 2).

; ms_close0 -- CLOSE of file 0 (LOAD's, MERGE's): H.NTFL in BASIC's frame, as fdcc_disk calls it.
; ms_close_a -- the same for file A ($6B24's routine). HL kept: NTFL hands back the word under the block.
ms_close0:
                xor     a
ms_close_a:
                push    hl
                call    ms_blkptr
                pop     de
                call    blk_ext
                ld      a,2
                jp      c,ext_call
                ld      bc,msc0_back
                push    bc
                push    de
                push    hl
                call    H_NTFL
msc0_back:
                ei
                ret
; ms_bsave / ms_bload -- BSAVE's and BLOAD's continuations for a disk name (sub/loadsave.asm): the name parsed
; through H.PARD as MS-BASIC parses it, returning to MS-BASIC's own word for the statement (ms_bsave_ret,
; ms_bload_ret), which is what a disk ROM replaces to take the statement over.
ms_bsave:
                ld      de,ms_bsave_ret
                jr      msb_go
ms_bload:
                ld      de,ms_bload_ret
msb_go:
                ld      bc,exec_stmt        ; the disk ROM leaves with a `ret`: the rest of the line
                push    bc
                push    de                  ; the parse's return word: H.PARD's stack word 3
                jp      ms_fname
; (ms_close0, ms_bsave and ms_bload belong with basic/mschan.inc; they sit here for room.)

; GETBYT ($521C), MS-BASIC's "evaluate a byte" (MSX2 Technical Handbook, App. 2), for code outside BASIC: HL =
; the text; out: A = E = the value 0..255, HL past the expression, Z at the statement's end (CHRGTR's flags for
; the character at HL). Out of range: Illegal function call.
    IF BASICINT_PINS
; $520F, "evaluate an integer": HL = the text; out: DE = the value, -32768..32767, HL past it, A and F as CHRGTR's there.
; The MSX2's sub-ROM calls it. Evidence: evidence/mainentry_probe.out (the same on MSX1).
                ds      $520F - $, $00
                call    eval_int16_checked
                dec     hl
                rst     $10
                ret
                ds      $521B - $, $00
                rst     $10                 ; $521B: past the next character first (a disk ROM's FIELD)
                ds      $521C - $, $00
getbyt_ent:     jp      ms_getbyt           ; fixed address $521C
; CONINT ($521F), GETBYT's second half: DAC -> A = E = a byte 0..255, D = 0, else Illegal function call
; (Overflow past int16). A disk ROM's LOF / LOC (the NMS 1200's) takes the file number through it.
; Measured on the reference: evidence/AE_nmscalbas_ref.out.
                ds      $521F - $, $00
conint_ent:     jp      conint_body         ; fixed address $521F (basic/interp.asm)
    ENDIF
