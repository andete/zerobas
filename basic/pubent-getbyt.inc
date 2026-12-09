; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; pubent-getbyt.inc -- GETBYT ($521C) and ex_wait (the WAIT statement), which fills the pad in front of it
; Included at the one source point where the fixed address falls; the code in front of the entry fills its pad.
; CLEAN-ROOM: own code; the entry's address and contract are the MSX2 Technical Handbook's (App. 2).

; --- ex_wait: WAIT port,mask[,xor] -------------------------------------------
; Spin until `(INP(port) XOR xor) AND mask` is non-zero.
; `mask = 0` never terminates, on the reference too: that is the documented
; behaviour (WAIT blocks on a hardware line), not a bug to guard.
; Registers in the loop: D = mask, E = xor, C = port.
;   in:  HL -> the WAIT token (the stmt_table contract, as for ex_out)
ex_wait:
                inc     hl                  ; past the token
                call    eval_addr           ; DE = port (checked, as OUT's is)
                call    vdp_comma_byte      ; BC = the port, DE = the mask
                push    bc                  ; wt_go pops it after the optional xor
                                            ; (the mask is NOT optional)
                                            ; DE = mask, 0..255: the byte check
                                            ; matches the VG-8020, which raises 5 for
                                            ; `WAIT 1,256`; its sticky-FPERR check
                                            ; keeps `WAIT 256*256,1` at 6
                                            ; Evidence: scratchpad/t6enum_b9.out.
                ld      d,e                 ; D = mask
                ld      e,0                 ; E = xor, defaulted
                call    skip_comma
                jr      nz,wt_go            ; two-argument form
                inc     hl
                push    de                  ; guard mask+default across the eval
                call    eval_byte_checked   ; DE = xor, 0..255 (`WAIT 1,1,256` is 5)
                ld      a,e
                pop     de
                ld      e,a                 ; E = the given xor
wt_go:
                pop     bc                  ; BC = port (C = the port number)
                call    check_fperr_only    ; an out-of-domain port/mask/xor ->
                                            ; Overflow, exactly as do_out treats it
wt_lp:
                in      a,(c)
                xor     e
                and     d
                jr      z,wt_lp             ; still masked off -> keep waiting
                jp      exec_stmt           ; `in` preserves HL, so no guard is
                                            ; needed (as in do_out below)

; ms_close0 -- CLOSE of file 0 (LOAD's, MERGE's): H.NTFL in BASIC's frame, as fdcc_disk calls it.
; ms_close_a -- the same for file A ($6B24's routine). HL kept: NTFL hands back the word under the block.
ms_close0:
                xor     a
ms_close_a:
                push    hl
                call    ms_blk
                ld      (PTRFIL),hl
                pop     de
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
                push    de                  ; the parse's return word: H.PARD's stack word 3
                jp      ms_fname
; (ms_close0, ms_bsave and ms_bload belong with basic/mschan.inc; they sit here for room.)

; GETBYT ($521C), MS-BASIC's "evaluate a byte" (MSX2 Technical Handbook, App. 2), for code outside BASIC: HL =
; the text; out: A = E = the value 0..255, HL past the expression. Out of range: Illegal function call.
    IF BASICINT_PINS
                ds      $521C - $, $00
getbyt_ent:     jp      eval_byte_checked   ; fixed address $521C
; CONINT ($521F), GETBYT's second half: DAC -> A = E = a byte 0..255, D = 0, else Illegal function call
; (Overflow past int16). A disk ROM's LOF / LOC (the NMS 1200's) takes the file number through it.
; Measured on the reference: scratchpad/AE_nmscalbas_ref.out.
                ds      $521F - $, $00
conint_ent:     jp      conint_body         ; fixed address $521F (basic/interp.asm)
    ENDIF
