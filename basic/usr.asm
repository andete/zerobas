; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; usr.asm -- DEF USR[n]=addr (statement) and USR[n](arg) (expression function), and
; the DEFINT / DEFSNG / DEFDBL / DEFSTR type statements (ex_deftype, which have their
; own tokens). ex_def hands DEF FN to basic/deffn.asm. The start (basic/interp.asm) sets the
; ten USR vectors.
;
;   DEFUSR[n] = <addr>      ; store a machine-code entry address (USR0..USR9)
;   x = USR[n](<arg>)       ; call that routine; the non-,R way a loader stub
;                           ; jumps into freshly BLOAD'ed code
;
; The vectors live in the documented USRTAB sysvar ($F39A, 10x2 bytes; see
; sysvars.inc).
;
; Tokens (MSX2 Technical Handbook Table 2.20): DEF = $97, USR = $DD. `DEFUSR` is two
; tokens ($97 $DD); an optional USR number 0..9 follows as a digit token ($11+n).
;
; Calling convention (measured black-box on the Philips VG-8020; observed outputs
; only, no disassembly): an integer argument goes to DAC+2..3 (16-bit LE at offset 2
; of the 8-byte DAC $F7F6, DAC+0..1 = 0) with VALTYP ($F663) = 2; a float argument is
; the whole DAC with VALTYP 4/8 (FAC already holds the same BCD bytes); the routine
; is entered with HL = DAC and A = VALTYP. The RESULT is DAC again, typed by VALTYP,
; which the routine may change -- HL on return means nothing. A routine that never
; RETs is fine.
;
; Clean-room: original code; DEF USR / USR *semantics* from the public MSX-BASIC
; language reference; tokens from Table 2.20; USRTAB from C-BIOS sysvars. No
; disassembly.

; out_scr without its hook
scr_plain:
                xor     a
                ld      (PRTFLG),a
; out_scr's end: PRINT goes to no file
out_nofile:
                xor     a
                ld      (PTRFIL),a
                ld      (PTRFIL+1),a
                ret

ex_on_expr:                                 ; ON <expr> GOTO/GOSUB -- the ordinary form
                call    eval_byte_arg       ; ON's selector is a byte 0..255 (>int16: ERR 6,
                                            ; 256..: ERR 5); E = N.
                                            ; ON 0 is a valid no-branch (falls through).
                ld      a,(hl)
                ld      d,a
                cp      GOTO_TOKEN
                jr      z,eon_list
                cp      GOSUB_TOKEN
                jp      nz,err_syntax
; The Nth line of the list is GOTO's or GOSUB's own operand, and that is a statement of its own, for H.GONE too, as on the references. A
; list that is too short, or N = 0 (which counts on from 255), goes on with the next statement; so does one that breaks off before the Nth.
eon_list:                                   ; HL on GOTO or GOSUB, and then on each comma
                dec     e
                jr      z,eon_jump
                rst     $10
                call    is_lref
                ret     nz
                call    lref_bc
                call    skip_comma
                ret     nz
                dec     hl
                jr      eon_list
eon_jump:
                ld      a,d
                jp      es_word

; tap_ins -- B bytes (0 = 256) from the tape to HL. HL is behind them.
tap_ins:
                call    tap_in
                ld      (hl),a
                inc     hl
                djnz    tap_ins
                ret

tap_wordin:                                 ; HL = the next two bytes
                call    tap_in
                ld      l,a
                call    tap_in
                ld      h,a
                ret

ex_out:
                call    eval_addr
                call    vdp_comma_byte      ; BC = the port, DE = the byte value. No HL
                                            ; guard around `out (c),a` (out preserves HL).
                ld      a,e                 ; A = low byte of value
                out     (c),a               ; raw Z80 port write
                ret                         ; HL still the cursor (out preserves it)

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    23
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    21
                include "basic/mcl.asm"
    ENDIF
; --- usr_index: read an optional USR number 0..9 from (HL) ------------------
; out: A = index (0 if none present); HL advanced past a digit token if taken.
; The number crunches to a digit token ($11..$1A).
usr_index:
                dec     hl
                rst     $10
                cp      INT_DIGIT_BASE      ; $11
                jr      c,usi_dflt
                cp      $1A+1               ; $11..$1A -> digits 0..9
                jr      nc,usi_dflt
                sub     INT_DIGIT_BASE      ; A = 0..9
                inc     hl
                ret
usi_dflt:
                xor     a                   ; default USR0
                ret

; usr_value: the operand in hand := the value in DAC, of the type VALTYP. Clobbers A, DE.
usr_value:
                rst     $28
                ret     p                   ; a float or a string is where it belongs already
                ld      de,(DAC+2)          ; an integer
                ret

                include "basic/data.asm"
                include "basic/math-atn.asm"
; FRMQNT ($542F), MS-BASIC's "evaluate an address" (MSX2 Technical Handbook, App. 2), for code outside BASIC:
; HL = the text; out: DE = the value as an address, -32768..65535 (65535 and -1 alike), HL past the expression.
; A string is Type mismatch, a value outside the range Overflow, both raised at once.
                ds      $542F - $, $00
zb_frmqnt:
                jp      eval_addr
; zb_error -- ERROR ($406F) for code outside BASIC: the code comes in E (MS-BASIC's), raise_error
; takes A. Never returns.
zb_error:
                ld      a,e
                jp      raise_error
; $5439: the value in DAC, of type VALTYP; out: HL = it as an address. Errors as FRMQNT's. The MSX2's sub-ROM calls it.
; Evidence: evidence/mainentry_probe.out (the same on MSX1).
lg_eqv:         xor     e
                cpl                         ; EQV = NOT (a XOR b)
                ret

                ds      $5439 - $, $00
                ld      de,(DAC+2)          ; where an integer is
                call    fac_to_int_addr
                ex      de,hl
                ret

; --- ev_usr: USR[n](arg) factor (called from expr.asm ev_f) ----
; in:  HL -> the USR token. out: DE = result, HL past ')'.
ev_usr:
                inc     hl                  ; past USR token
                call    usr_index           ; A = index 0..9
                push    af                  ; save index
                dec     hl
                rst     $10
                call    ev_f_paren          ; the argument, of either type; `USR` or `USR1` alone: Syntax error
                ; The argument's type travels to the routine; usr_ret decides the result's
                ; type from VALTYP. A string has the address of its descriptor in DAC+2 (for a
                ; variable its own one), as on the VG-8020.
                ; Evidence: evidence/usrstr_measure.out.
                pop     af                  ; A = index

; --- call USRTAB[A] with the argument in DAC; the result is DAC ---
; in:  A = index, DE = argument. out: DE = result. HL (the text) preserved.
; A vector of 0 is jumped to: `DEFUSR=0:A=USR(0)` is the MSX reset, as on the CF-3300
; (loaders re-boot that way). An unset slot is &H475A, the error entry.
; Evidence: evidence/roboirq_fix15.out.
                push    hl                  ; the text must survive the routine
                add     a,a                 ; index * 2 (0..18)
                ld      hl,USRTAB           ; 8-bit index add -- see usr_setslot's
                add     a,l                 ; assert for why no carry is possible
                ld      l,a                 ; HL = slot
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = routine address (0 too: a reset)
                ; The published convention, as measured on the VG-8020: the argument in
                ; DAC with its type in VALTYP, HL = DAC, A = VALTYP, a string's descriptor in DE.
    IF VALTYP_PUB != FACTYP
                db      VALTYP_PUB_IS_NOT_FACTYP__USR_CALL_MUST_STORE_IT
    ENDIF
                ld      a,(FACTYP)
                cp      2
                call    z,zf_int            ; an integer: into DAC; A = VALTYP ($F663) for the routine
                ld      hl,DAC              ; HL = DAC on entry
                ld      de,usr_ret          ; continuation after the routine RETs
                push    de
                push    bc                  ; routine entry
                ld      de,(DAC+2)          ; a string's descriptor. Evidence: evidence/usrcall_probe.out
                ; USR: user machine code in RAM; gets HL = DAC, A = VALTYP, DE = a string's descriptor
                ret                         ; -> routine; its RET -> usr_ret
; --- ex_deftype: DEFSTR, DEFINT, DEFSNG, DEFDBL <letter>[-<letter>][,...] ---------
; In: C = the token. Each letter's type goes into DEFTBL as its range is read, so an error further on leaves the ranges
; in front of it done, as on the references.
    IF (DEFINT_TOKEN != DEFSTR_TOKEN+1) || (DEFSNG_TOKEN != DEFSTR_TOKEN+2) || (DEFDBL_TOKEN != DEFSTR_TOKEN+3)
                db      EX_DEFTYPE_COUNTS_FROM_DEFSTR
    ENDIF
ex_deftype:
                ld      a,c
                sub     DEFSTR_TOKEN
                ld      b,a
                ld      a,DEFTBL_STR
                jr      z,edt_type
                ld      a,1
edt_double:                                 ; 2, 4, 8
                add     a,a
                djnz    edt_double
edt_type:
                ld      c,a
edt_item:
                call    req_letter
                ld      e,a                 ; the first
                ld      d,a                 ; and the last
                rst     $10
                cp      MINUS_TOKEN
                jr      nz,edt_fill
                rst     $10
                call    req_letter
                ld      d,a
                rst     $10
edt_fill:
                ld      a,d
                sub     e
                jp      c,err_syntax
                inc     a
                ld      b,a
                push    hl
                ld      d,0
                ld      hl,DEFTBL-'A'
                add     hl,de
edt_letter:
                ld      (hl),c
                inc     hl
                djnz    edt_letter
                pop     hl
                call    skip_comma
                jr      z,edt_item
                ret
