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

; Evidence: evidence/uplus_probe.py@75c35e018.
ev_f_neg:
                inc     hl
                call    ev_pw               ; DE = operand (`^` binds tighter
                                            ; than unary minus: -2^2=-4 and
                                            ; 2^-3^2=2^-(3^2) fall out)
                push    hl
                ld      bc,fn_back
                push    bc                  ; HL comes back there
                call    neg_de_hl           ; HL = 0 - operand. P/V is set only for
                                            ; the int16 operand $8000, which is its
                                            ; own negation: 0-(-32768) = +32768 is
                                            ; out of range
                push    af                  ; carry P/V across the FACTYP read --
                                            ; `cp 2` overwrites it with parity
                ex      de,hl
                rst     $28
                jp      z,err_type
                jp      p,evfn_flt
                pop     af
                ret     po                  ; int, no overflow -> DE is the answer
                jp      sng_32768           ; int $8000: the true value is +32768,
                                            ; which fits no int16: a single
                                            ; (measured: docs/fixpoint8000-msx1-sweep.md §4.6)

; --- relop_bit: A = token -> CF set & B = relation bit, else CF clear -------
; '<' -> 1 (less), '=' -> 2 (equal), '>' -> 4 (greater). --- relop_id: A = the token - GT_TOKEN, one of the three.
relop_bit:
                sub     GT_TOKEN
                cp      3
                ret     nc
relop_id:
                ld      b,a
                inc     b
                ld      a,8
rb_down:
                rrca
                djnz    rb_down
                ld      b,a
                scf
                ret

; --- cmp16_bits: signed compare HL(lhs) vs DE(rhs) -> A = 1/2/4 -------------
; 1 = lhs<rhs, 2 = equal, 4 = lhs>rhs. Clobbers A, HL, flags (DE preserved).
;
; Lives in basic/float-arith.asm (page-0 low region), so the page-0 float core can reach it
; while main-ROM page 1 is switched out; callers here resolve to it by label.

din_len:
                ld      bc,din_out
                push    bc                  ; where the handler returns
                cp      6
                jr      z,din_lof
                jr      nc,din_loc
                call    H_EOF
                ret                         ; unclaimed: to din_out
din_lof:
                call    H_LOF
                ret
din_loc:
                call    H_LOC
                ret

; get_vram_arg: FAC -> DE = a VRAM address 0..16383, else abort (ERR 6 if >int16,
; ERR 5 if in-int16 but outside 0..16383 -- top two address bits set, incl. any
; negative). Serves VPOKE (statement) and VPEEK (function; see expr.asm). A/HL kept.
get_vram_arg:
                call    get_int16_checked
                ld      a,d
                and     $C0                 ; 0..16383 iff $0000..$3FFF (top 2 bits clear)
                ret     z
                jp      err_illegal

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    34
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    9
                include "basic/circle.asm"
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
; $5432, FRMQNT behind its FRMEVL: DE = the value in DAC, of type VALTYP, as an address. HL is kept. A disk ROM calls it for the
; record's number of GET and PUT. Evidence: evidence/dbldiv_probe.py.
                push    hl
                call    $5439
                ex      de,hl
                pop     hl
                ret
; $5439: the value in DAC, of type VALTYP; out: HL = it as an address. Errors as FRMQNT's. The MSX2's sub-ROM calls it.
; Evidence: evidence/mainentry_probe.out (the same on MSX1).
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
