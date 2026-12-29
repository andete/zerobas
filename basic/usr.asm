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

; ---------------------------------------------------------------------------------------
; --- set_errflg: A = an ERR code -> call H.ERRO, then ERR := the code -------
; The VG-8020 calls the published error hook H.ERRO ($FFB1) once on every error --
; trapped or not, from ERROR or BASIC itself -- before ERR is stored, with E = the code,
; and takes the code back from E (a hook doing `ld e,5` turns ERROR 7 into Illegal
; function call). Every site that records an error calls this instead of storing
; ERRFLG directly. The editor rejects that print a fixed message (line too large,
; line-buffer overflow, CONT at the prompt) keep that message even if a hook rewrites E.
; Out: A = the (possibly rewritten) code. Clobbers DE.
; Evidence: evidence/catalias_design.md, evidence/herro_probe.py@75c35e018, evidence/strspace_run5.out.
set_errflg:
                ld      e,a
                call    H_ERRO              ; RET unless something hooked it
                ld      a,e
                ; A Device I/O error (19) waits for Ctrl-STOP to be released: the tape BIOS
                ; returns at the press with the key down, and the run loop polls the key's
                ; level, so an ON ERROR handler entered with it down would break at its first
                ; statement, where the VG-8020 runs it. Done here, which every raise
                ; passes. F is preserved.
                ; Evidence: probes/tape/bios_probe_tapdiff.py, evidence/caswbrk_hold_tap.out.
                push    af
                cp      19
                call    z,brk_release
                pop     af
                ld      (ERRFLG),a
                ret

lg_and:         and     e
                ret

lg_eqv:         xor     e
                cpl                         ; EQV = NOT (a XOR b)
                ret

; --- for_push: the value in hand onto the stack in the loop's type, 2 or 8 bytes. Out: A = its sign in bit 7, Z = it is 0,
; HL = the text behind it. Clobbers BC, DE.
for_push:
                call    for_type
                cp      2
                jr      z,fpu_int
                call    vsf_float_coerce    ; a single variable's loop: the limit and the step are rounded to a single too
                call    dac_dbl
                pop     bc
                ld      hl,DAC+7
                ld      a,4
fpu_lp:
                ld      d,(hl)
                dec     hl
                ld      e,(hl)
                dec     hl
                push    de
                dec     a
                jr      nz,fpu_lp
                or      e                   ; the lead byte: 0, or the sign in bit 7
                jr      fpu_end
fpu_int:
                call    fac_to_int_strict
                pop     bc
                push    de
                ld      a,d
                or      e
                ld      a,d
fpu_end:
                push    bc
                ld      hl,(TEMP2)
                ret

; --- auto_num: the number of the next line, for AUTO --------------------------
; docs/spec-basic-editverb.md §3.3. AUTFLG becomes the character behind the number: a space, or `*` when
; the line exists. The line is read from column 1 on, so the number is part of it; dispatch_line drops the
; `*`. Clobbers all.
auto_num:
                ld      de,(AUTLIN)
                push    de
                call    list_num
                pop     bc
                call    find_line_bc        ; CF set = that line exists
                ld      a,' '
                jr      nc,an_mark
                ld      a,'*'
an_mark:
                ld      (AUTFLG),a
                rst     $18
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    39
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    4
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
lg_imp:         cpl
                or      e                   ; IMP = (NOT a) OR b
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
