; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; expr.asm -- the expression evaluator.
;
; Evaluates an expression from the crunched token stream (spec-tokens-statements.md
; §3/§4): numeric constants arrive as their MSX-BASIC tokens ($11+n digit, $0F+byte,
; $1C+word, $0C+word for &H, and the floating-point constant forms) and are decoded
; here; operators and function names are tokens, '(' ')' stay verbatim.
;
; Values are typed. The result type is left in FACTYP (integer, single, double or
; string). Integers are 16-bit, floating-point values live in the FAC registers
; (basic/float.asm, basic/float-arith.asm), and strings are handled by
; basic/str-engine.asm. Operands of mixed type are coerced as the operator requires.
;
; Entry points: `eval` (HL = cursor in; DE = value, HL advanced past the expression),
; `inc_eval` (step past one byte, then eval), `ev_logic` (a full expression, cursor
; in IX), `ev_e` (the arithmetic levels only, for a numeric argument) and `ev_pw`
; (`^` only: the operand of a unary minus).
;
; Precedence, tightest first, is handled by one operator-precedence loop (the table
; and the way it keeps its operator stack are described below):
;     ^  >  unary -  >  * /  >  \  >  MOD  >  + -  >  relational  >  NOT
;        >  AND  >  OR  >  XOR / EQV  >  IMP
; Relationals compare numbers or strings and yield -1 (true) or 0 (false).
;
; Factors (ev_f and its arms) are: numeric constants, variables and array elements,
; parenthesised expressions, unary minus, user functions (ev_fn), the reserved
; variables ERR, ERL, CSRLIN and TIME, VARPTR, BASE, and the function tokens behind
; the $FF prefix (ev_f_ff: PEEK, VPEEK, INP, STICK, STRIG, PAD, PDL, POS, LPOS, EOF,
; LOF, LOC, FRE, CVI / CVS / CVD, ABS, SGN, INT, FIX,
; CINT, CSNG, CDBL, SQR, LOG, EXP). mul16 and udiv16 (16-bit multiply and divide)
; are at the end of the file.
;
; Clean-room: original code. POKE/PEEK *semantics* from the public MSX-BASIC
; language reference; the evaluator algorithm is our own. No disassembly.
;
; Cursor lives in IX throughout, which frees HL/DE/BC for arithmetic. The public
; wrapper converts to/from the caller's HL convention.

; --- inc_eval: `inc hl` then eval, as one call ---------------------------
; A handler that steps past its own token and evaluates what follows saves 1 B per
; site with `call inc_eval` over `inc hl` / `call eval`. inc_eval falls through into
; eval, so eval's `ret` returns to inc_eval's caller. Invariant: nothing may fall into
; eval from above; this is the first code in expr.asm and the file included before it
; ends in an unconditional `ret`.
inc_eval:
                inc     hl

; --- eval: HL = cursor in -> DE = value, HL advanced past the expression -----
; A string is Type mismatch. Preserves the caller's IX. Clobbers A, BC, DE, HL.
eval:
                push    ix
                push    hl
                pop     ix                  ; IX = cursor
                call    set_factyp2         ; FACTYP = 2 (int) on entry
                call    ev_logic            ; lowest precedence layer
                push    ix
                pop     hl                  ; HL = cursor (advanced)
                pop     ix
                ld      a,(FACTYP)
                cp      3
                ret     nz
                jp      type_mismatch_set   ; a string where a number is needed

; --- eval_any: eval for a caller that takes either type ---------------------
; out: as eval; FACTYP = 3 for a string, and then STRPTR -> its descriptor.
eval_any:
                push    ix
                push    hl
                pop     ix
                call    set_factyp2
                call    ev_logic
                push    ix
                pop     hl
                pop     ix
                ret

; str_eval_desc: as str_eval, and A = the string's length, DE = its address. For our overflow ROM: the descriptor of an empty string is in
; main's page 1, which it does not see.
str_eval_desc:
                call    str_eval
                push    hl
                ld      hl,(STRPTR)
                ld      a,(hl)
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                pop     hl
                ret

; --- str_eval: a string expression at HL ------------------------------------
; out: STRPTR -> its descriptor, HL past it; a number is Type mismatch.
; str_eval_next (basic/interp.asm) steps past a delimiter first.
str_eval:
                call    eval_any
str_only:                                   ; FACTYP must say string
                ld      a,(FACTYP)
                cp      3
                ret     z
                jp      type_mismatch_set

; --- the precedence climber: one loop for every binary level ----------------
; Precedence, tightest first (arithmetic from the language reference §13.3, the logical
; half as measured on the VG-8020: every ordered pair, bare and both parenthesisations):
;
;     ^  >  unary -  >  * /  >  \  >  MOD  >  + -  >  relational  >  NOT
;        >  AND  >  OR  >  XOR == EQV  >  IMP
;
; All binary levels are left-associative. XOR and EQV cannot be told apart by any
; expression (mutually associative), so EQV is simply placed looser. Relationals chain
; left-associatively (`1 = 0 = 0` is `(1 = 0) = 0` = -1). AND OR XOR EQV IMP MOD \ are
; strict int16 on both sides; + - * / ^ and the relationals keep the typed-operand frame.
; Evidence: docs/logicops-vg8020-characterization.md §6 (relational chaining, the logical levels).
;
; Operator-precedence parsing with the operator stack on the machine stack:
;   * the caller pushes a SENTINEL whose code says the loosest level it accepts, then
;     the loop parses an operand (`call ev_f`) and looks the next token up in cl_lvtab;
;   * an operator that binds tighter than the top entry is SHIFTED: its left operand
;     (and, for the typed ops, the FAC frame) goes on the stack under a one-word entry
;     [code | id], and the next operand is parsed;
;   * otherwise the top is REDUCED (its leaf applied to the frame below it and the
;     operand in hand) and the same token is looked at again; at the sentinel the
;     token is the caller's and the loop returns.
; The code byte (H) is 2 x the level, so the comparison is one `cp`; a sentinel's is odd
; (2 x the level below the loosest it accepts, + 1), so no operator at or below it ever
; reduces it, and `rra` tells it from an operator.
; The entry's low byte (L): + - * / ^ AND OR XOR EQV IMP MOD \ their id (token - GT_TOKEN,
; 3..14; cl_leaf has those from 8); a relational $10 | its requested relation
; bits (1 <, 2 =, 4 >), + $20 when its left operand is a string.
;
; An operand is a number (FACTYP 2, 4, 8: DE / FAC) or a string (FACTYP 3: STRPTR -> its
; descriptor). `+` joins two strings at once, one operand at a time; a comparison keeps
; its left string as one word (str_hold) and checks the types when it is reduced; any
; other operator on a string is Type mismatch, before its right side is evaluated.
; What waits on the stack is what waits there on the references, to the byte, since FRE(0) shows it: `(` 6, NOT and
; unary minus 6, a function's argument 10, AND OR XOR EQV IMP MOD \ 8, + - * / ^ 8 and the left operand's width
; (2, 4 or 8), a comparison 10 and that width.
; Evidence: evidence/frestack_probe.out, docs/spec-basic-frelive.md.
; Evidence: probes/basic/basic_probe_logicops.py, evidence/evalslope_after.out,
;   evidence/evalslope_typed.out, evidence/stackcorrupt_r84.out.
CL_IMP          equ     2                   ; the codes, 2 x the level (loosest 1)
CL_EQV          equ     4
CL_XOR          equ     6
CL_OR           equ     8
CL_AND          equ     10
CL_REL          equ     14
CL_ADD          equ     16
CL_MOD          equ     18
CL_IDIV         equ     20
CL_MUL          equ     22
CL_POW          equ     26                  ; (24 is unary minus's level: ev_pw)

; --- entry points: push the sentinel, then the operand ----------------------
; ev_logic: a full expression. ev_pw: `^` only -- unary minus's operand, so -2^2 = -4
; and 2^-3^2 = 2^-(3^2) fall out.
ev_pw:
                ld      h,CL_POW-1          ; only `^` joins
                push    hl                  ; [sentinel]
                jr      cl_opnd
ev_logic:
                ld      h,1                 ; every level joins (IMP is 2)
                push    hl                  ; [sentinel]
; the next operand. NOT is one of them (basic/files.asm: evnf_not).
cl_opnd:
                call    ev_f                ; DE / FAC / STRPTR = the operand
cl_after:
                call    ev_sp               ; A = the next token
                ld      b,0                 ; B = its code; 0: not an operator
                sub     GT_TOKEN            ; every binary operator is $EE..$FC
                cp      IDIV_TOKEN-GT_TOKEN+1
                jr      nc,cl_cmp
                ld      c,a                 ; C = its id
                ld      hl,cl_lvtab
                add     hl,bc
                ld      b,(hl)
cl_cmp:                                     ; B = the incoming code, C = its id
                pop     hl                  ; HL = the top entry
                ld      a,h
                cp      b
                jp      c,cl_shift          ; the top binds looser: shift
                rra
                ; sentinel test: every operator entry pushed by cl_shift / cl_sh_int / cl_sh_rel
                ; has an even code (cl_lvtab), the caller's sentinel an odd one, so this ret is
                ; taken exactly at the routine's entry depth
                ; z80flow: depth 0
                ret     c                   ; the sentinel: the token is our caller's
; --- reduce the top entry: its routine is under it, then the left operand; the right one is in hand
                ld      c,l
                ; z80flow: targets cl_red_num cl_red_int cl_red_str
                ret                         ; the routine; what is under its operand is where it returns
; + - * / ^ and a comparison of two numbers, C = the entry's low byte: the left operand comes off the stack as
; cl_shift put it there. Two integers go to op_int in HL and DE; any other pair to op_dbl as doubles, the left one in
; DAC, the right one in ARG, B = the left one's type.
; Evidence: evidence/operands_probe.out.
cl_red_num:
                pop     af                  ; A = the left operand's type
                cp      2
                jr      nz,crn_real
                ld      a,(FACTYP)
                cp      2
                pop     hl
                jp      z,op_int
                                            ; an integer and a real number
                ld      b,2
                push    bc
                push    hl
                call    op_right
                pop     de
                ld      hl,DAC
                call    dbl_int
                pop     bc
                jr      crn_dbl
crn_real:
                ld      b,a
                push    bc
                call    op_right
                pop     bc
                pop     hl
                ld      (DAC),hl
                pop     hl
                ld      (DAC+2),hl
                ld      hl,0                ; a single's last four bytes
                ld      d,h
                ld      e,h
                bit     3,b
                jr      z,crn_sgl
                pop     hl
                pop     de
crn_sgl:
                ld      (DAC+4),hl
                ld      (DAC+6),de
crn_dbl:
                jp      op_dbl
; --- cl_lhs_str: a string left operand is shifted, B and C the incoming code and id --------
cl_lhs_str:
                call    set_factyp2         ; for the next operand (A = 2)
                ld      a,b
                cp      CL_ADD
                jr      c,cls_rel
                ld      a,c
                cp      PLUS_TOKEN-GT_TOKEN
                jp      nz,type_mismatch_set
                ; `+`: join with one operand, now. The result is again the operand in hand.
                ; A NOT there takes the rest as its own operand and the left string is
                ; forgotten, as on the VG-8020 (`A$+NOT 2` is -3).
                pop     hl                  ; cl_after: nothing waits for this operator
                call    ev_sp
                cp      NOT_TOKEN
                jp      z,cl_opnd
                call    str_hold            ; HL = the word that keeps the left string
                push    hl
                call    ev_f
                call    str_only
                pop     hl
                call    str_resolve
                ex      de,hl               ; DE = the left string
                ld      hl,(STRPTR)         ; HL = the operand
                call    str_join            ; STRPTR = the result; FACTYP stays 3
                jp      cl_after
cls_rel:                                    ; [cl_after][op_rel2][the word that keeps it][cl_red_str][entry]
                push    bc
                call    str_hold
                pop     bc
                push    hl
                ld      hl,cl_red_str
                jp      cl_sh_entry

; fch_use -- file E in use: PTRFIL := HL = its block; A = its mode. Not open: ERR 59.
fch_use:
                ld      a,e
                call    ms_blkptr
                ret     nz
                jp      err_notopen_raise
; blk_dev -- the device of the file whose block is at HL (+4): A = 0 GRP:, 1 CRT:, 2 LPT:, 3 CAS:, with CF set;
; anything else is a disk's (4 .. 12) or a cartridge's ($48 on) and CF is clear. The rest is kept.
blk_dev:
                push    hl
                inc     hl
                inc     hl
                inc     hl
                inc     hl
                ld      a,(hl)
                pop     hl
                add     a,4                 ; $FC GRP:, $FD CRT:, $FE LPT:, $FF CAS:
                cp      4
                ret
; MS-BASIC's $4AFF, which a disk ROM calls (CALBAS) at the end of FILES, COPY, BLOAD and BSAVE: PTRFIL := 0,
; A = 0, Z, NC, nothing else changed (measured: evidence/xdiskentries_regs.out).
    IF BASICINT_PINS
                ds      $4AFF - 4 - $, $00
    ENDIF
; out_scr -- PRINT goes to the screen again, and no file is in use: PRTFLG and PTRFIL := 0. A = 0, the rest kept.
out_scr:
                xor     a
                ld      (PRTFLG),a
ms_xora:                                    ; $4AFF
                xor     a
                ld      (PTRFIL),a
                ld      (PTRFIL+1),a
                ret
; two strings: the word that keeps the left one is on the stack
cl_red_str:
                call    str_only            ; the right side must be one too
                pop     hl
                call    str_resolve         ; HL = the left descriptor, where it is now
                ld      de,(STRPTR)
                ; both are used up: the newer temporary goes first (only the stack entry
                ; and the heap's edge move, the bytes stay)
                call    str_release_top
                ld      (STRPTR),hl
                call    str_release_top
                jp      str_cmp_bits        ; A = the actual relation bit; BC kept
; AND OR XOR EQV IMP MOD \, C = the id
cl_red_int:
                push    bc
                call    fac_to_int_strict_reset ; DE = the right operand; FACTYP := 2
                pop     bc
                ld      a,c
                ld      b,0
                ld      hl,cl_leaf-16
                add     hl,bc
                add     hl,bc
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the leaf
                pop     hl                  ; HL = the left operand
                cp      MOD_TOKEN-GT_TOKEN
                jp      c,lg_apply
                push    bc
                ld      b,d
                ld      c,e                 ; BC = the divisor
                ex      de,hl               ; DE = the dividend
                ; z80flow: targets signed_mod_de_bc signed_div_de_bc
                ret

; --- shift: B = the incoming code, C = its id, HL = the top (it goes back) --
; On the stack, the first pushed first: cl_after, where the operator's result goes; op_rel2 for a comparison, which turns
; the relation found into -1 or 0; the left operand; the routine that reduces it; the entry.
cl_shift:
                push    hl
                ld      hl,cl_after
                push    hl
                ld      a,c
                cp      AND_TOKEN-GT_TOKEN
                jr      nc,cl_sh_int
                cp      PLUS_TOKEN-GT_TOKEN
                jr      c,cl_sh_rel
                inc     ix                  ; past the operator
; the left operand under its type: 4 bytes for an integer, 6 for a single, 10 for a double. FACTYP := 2.
; Evidence: evidence/arithnest_run.out.
cl_sh_val:
                ld      a,(FACTYP)
                cp      2
                jr      nz,csv_fac
                push    de
                push    af
csv_num:
                ld      hl,cl_red_num
cl_sh_entry:
                push    hl
                push    bc                  ; [entry]
                jp      cl_opnd
csv_fac:
                cp      3
                jp      z,cl_lhs_str
                cp      5
                jr      c,csv_sgl           ; single: FAC+0..3 only
                ld      hl,(FAC+6)
                push    hl
                ld      hl,(FAC+4)
                push    hl
csv_sgl:
                ld      hl,(FAC+2)
                push    hl
                ld      hl,(FAC+0)
                push    hl
                push    af
                call    set_factyp2
                jr      csv_num
cl_sh_int:
                ; AND OR XOR EQV IMP MOD \: strict int16 -- the lhs is converted now and
                ; FACTYP reset, so a float does not leak into the rhs.
                push    bc                  ; the conversion clobbers HL and C
                call    fac_to_int_strict_reset
                pop     bc
                inc     ix                  ; past the operator
                push    de
                ld      hl,cl_red_int
                jr      cl_sh_entry
cl_sh_rel:
                ; rel := arith { relop arith }; the compound forms (<=, >=, <>)
                ; arrive as two relop tokens and are merged. A comparison yields
                ; -1 / 0, a signed compare for int16, a float compare after
                ; widening for any float (spec §10.1: `40000=40000!` is -1).
                ld      hl,op_rel2
                push    hl
                add     a,GT_TOKEN          ; A = the relop again
                call    relop_bit           ; B = its bit
                ld      c,b
                call    ixsp                ; past this char, then skip spaces
                call    relop_bit           ; a second relop?
                jr      nc,csr_go
                ld      a,c
                or      b
                ld      c,a                 ; merge the two relation bits
                inc     ix
csr_go:
                set     4,c                 ; C = $10 | the bits
                ld      b,CL_REL
                jr      cl_sh_val

; cl_leaf (each operator's leaf by id) is pure data read only by `ld hl,cl_leaf-6`; it
; lives in basic/field.asm.

; cl_lvtab: the evaluator's precedence code of each binary operator, indexed by
; token - GT_TOKEN ($EE..$FC), read once per operand with an absolute
; `ld hl,cl_lvtab`. The CL_* codes are defined at the climber above.
cl_lvtab:
                db      CL_REL              ; $EE >
                db      CL_REL              ; $EF =
                db      CL_REL              ; $F0 <
                db      CL_ADD              ; $F1 +
                db      CL_ADD              ; $F2 -
                db      CL_MUL              ; $F3 *
                db      CL_MUL              ; $F4 /
                db      CL_POW              ; $F5 ^
                db      CL_AND              ; $F6 AND
                db      CL_OR               ; $F7 OR
                db      CL_XOR              ; $F8 XOR
                db      CL_EQV              ; $F9 EQV
                db      CL_IMP              ; $FA IMP
                db      CL_MOD              ; $FB MOD
                db      CL_IDIV             ; $FC integer division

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
; analysed inside each caller, so the table lines below can tell them apart
; z80flow: inline
lg_go:          push    bc
                ; BC = a cl_leaf row of cl_red_int's, through lg_apply: AND OR XOR EQV IMP
                ; z80flow: table cl_leaf 5 in=lg_apply
                ret                         ; jump to (BC); the leaf rets to us

lg_and:         and     e
                ret
lg_or:          or      e
                ret
lg_xor:         xor     e
                ret
lg_eqv:         xor     e
                cpl                         ; EQV = NOT (a XOR b)
                ret
lg_imp:         cpl
                or      e                   ; IMP = (NOT a) OR b
                ret

; --- relop_bit: A = token -> CF set & B = relation bit, else CF clear -------
; '<' -> 1 (less), '=' -> 2 (equal), '>' -> 4 (greater).
relop_bit:
                cp      LT_TOKEN
                jr      z,rb_lt
                cp      EQ_TOKEN
                jr      z,rb_eq
                cp      GT_TOKEN
                jr      z,rb_gt
                or      a                   ; CF clear -> not a relop
                ret
rb_lt:
                ld      b,1
                scf
                ret
rb_eq:
                ld      b,2
                scf
                ret
rb_gt:
                ld      b,4
                scf
                ret

; --- cmp16_bits: signed compare HL(lhs) vs DE(rhs) -> A = 1/2/4 -------------
; 1 = lhs<rhs, 2 = equal, 4 = lhs>rhs. Clobbers A, HL, flags (DE preserved).
;
; Lives in basic/float-arith.asm (page-0 low region), so the page-0 float core can reach it
; while main-ROM page 1 is switched out; callers here resolve to it by label.

; --- ev_sp: skip spaces, TABs and LFs in the IX stream ----------------------
; Returns A = the first other byte, with the flags of `cp ' '` (always NZ). All 36
; call sites (this file, basic/str-engine.asm, basic/usr.asm) rely on that and do not
; reload (ix+0). `make redundant-load-check` proves the shape mechanically and fails on
; any `call ev_sp` that still reloads; it cannot see an exit that returns another value
; in A, so keep the single `ret nz` exit.
; Evidence: tools/redundant_load_sweep.py.
ev_sp:
                ld      a,(ix+0)
                cp      10+1
                jr      c,evs_low
evs_cp:
                cp      ' '
                ret     nz
evs_inc:
                inc     ix
                jr      ev_sp
evs_low:
                cp      9
                jr      nc,evs_inc
                jr      evs_cp

ev_f_pos:                                   ; unary '+': consume it, the operand is the next factor
                inc     ix                  ; falls into ev_f
; --- ev_f: factor ----------------------------------------------------------
; Decodes the crunched tokens: constant tokens carry their binary value; '(' / ')' stay
; verbatim; PEEK is $FF $97; a bare upcased letter is a variable; unary minus is MINUS_TOKEN.
ev_f:
                call    stk_guard           ; refuses to recurse below the stack floor
evf_at:
                ld      a,(ix+0)
                ; A name (`A`..`Z`, upper case in the crunched text) or a one-digit token
                ; ($11..$1A) is the commonest factor; neither range meets any value the chain
                ; below tests, so they skip it, and the blank test too.
                cp      'Z'+1
                jr      nc,eff_chain        ; tokens, lower case: the chain
                cp      'A'
                jp      nc,ev_f_name
                cp      INT_DIGIT_BASE+10
                jr      nc,eff_sp
                cp      INT_DIGIT_BASE
                jp      nc,ev_f_digit
                cp      9
                jr      z,eff_blank
                cp      10
                jr      z,eff_blank
eff_sp:
                cp      ' '
                jr      nz,eff_chain
eff_blank:
                inc     ix
                jr      evf_at
eff_chain:
                ; A factor can never begin with ')' or ',': ev_f is reached only where a factor
                ; is required, so such a delimiter is a Syntax error (`SQR()`, `()`, `(5+)`,
                ; `(,)`; docs/spec-basic-empty-expr-syntax-error.md).
                cp      ')'
                jp      z,ev_f_empty
                cp      ','
                jp      z,ev_f_empty
                cp      MINUS_TOKEN         ; unary minus
                jp      z,ev_f_neg
                cp      PLUS_TOKEN          ; unary plus
                jr      z,ev_f_pos          ; handled just above ev_f
                jp      ec_paren            ; skip the FRMEVL entry
                ; FRMEVL, the MS-BASIC expression evaluator entry, for code outside BASIC (a
                ; Disk BASIC handler evaluates its arguments through it). zb_frmevl
                ; (basic/files.asm) returns the reference's DAC / VALTYP shapes.
                ; $4C5F: `=` and then an expression, for a disk ROM's LSET and RSET.
    IF BASICINT_PINS
                ds      $4C5F - $, $00
                rst     $08                 ; SYNCHR
                db      EQ_TOKEN
    ENDIF
                ds      $4C64 - $, $00
frmevl_ent:     jp      zb_frmevl           ; fixed address $4C64
ec_paren:
                cp      '('
                jp      z,ev_f_paren
                cp      '"'
                jp      z,ev_f_lit
                cp      PEEK_PREFIX         ; $FF -> PEEK / VPEEK / INP function token
                jp      z,ev_f_ff
                cp      USR_TOKEN           ; $DD USR .. $ED POINT: in ev_optab
                jr      c,ec_low
                cp      POINT_TOKEN+1
                jp      c,ev_f_tok
ec_low:
                ; $0B..$0E are one family in the crunched stream: a token followed by a 2-byte
                ; little-endian value ($0B &O, $0C &H, $0D line address, $0E line number). One
                ; range test covers all four. $0E is needed because `IF ERL=100` puts a line-
                ; number reference inside an ordinary expression. $0D (the post-RUN address
                ; form) is never emitted, so that arm is unreachable but rides along with the
                ; range.
                ; Evidence: docs/spec-basic-lnref.md §3.2;
                ; docs/lnref-msx1-characterization.md §1.3.
                cp      OCT_TOKEN           ; below $0B -> not a 2-byte literal
                jr      c,ev_f_notword
                cp      LINENO_TOKEN+1      ; $0B..$0E -> 2-byte LE value
                jp      c,ev_f_word
ev_f_notword:
                cp      INT2_TOKEN          ; $1C -> 2-byte LE value
                jp      z,ev_f_word
                cp      INT1_TOKEN          ; $0F -> 1-byte value
                jp      z,ev_f_byte
                cp      SNG_TOKEN           ; $1D -> single float literal (basic/float.asm)
                jp      z,ev_f_float
                cp      DBL_TOKEN           ; $1F -> double float literal
                jp      z,ev_f_float
                cp      INT_DIGIT_BASE      ; $11
                jr      c,ev_f_var
                cp      $1A+1               ; $11..$1A -> digit token
                jp      c,ev_f_digit        ; jp: out of jr range
                ; fall through: letter -> variable (or error)
ev_f_var:
                call    is_letter           ; must start with a letter (A = (ix+0), from ev_sp)
                jr      nc,ev_f_nonlet      ; not a letter: an ASCII number, else missing operand
ev_f_name:
                push    ix
                pop     hl                  ; HL = cursor
                call    var_name_key        ; BC = key, HL past the (multi-char) name
                ld      a,(VARTYPE)         ; its type, by suffix or DEFtype
                cp      DEFTBL_STR
                jp      z,ev_f_svar         ; a string variable or element (basic/strvar.asm)
                ld      a,(hl)
                cp      '('
                ; Evidence: docs/archive/spec-basic-arrays.md §9.4/§10.
                jp      z,ev_f_arr          ; array element: a '(' right after a plain name is a subscript,
                                            ; never a function call (ev_f reaches here only for a plain letter)
                push    hl
                pop     ix                  ; IX = advanced cursor
                ld      a,(VARTYPE)
                jp      var_load_fac        ; FAC/FACTYP=type, DE=int16 (tail call)
; ev_f_tmm: Type mismatch, for an operand of the wrong type.
ev_f_tmm:
                ld      e,13
                jr      ev_f_raise
; ev_f_ifc: Illegal function call, for an operand that parsed cleanly but is out of range
; (CVI of a string shorter than the integer).
ev_f_ifc:
                ld      a,5
                jp      raise_now
; --- ev_f_nonlet: a factor that is not a letter -- a number in plain text, or missing ---
; A number is plain text where the tokeniser takes it for part of a name (`OPEN"X"AS 1`), as `&B101`, and in a DRAW or
; PLAY string (`O=A(1.6);`). The references read it with the reader VAL has: a fraction, an exponent and a type character too.
; Evidence: evidence/rawnum_probe.out.
ev_f_nonlet:
                jp      ev_f_nonlet_far     ; handles `&` and NOT (basic/files.asm)
evnl_digits:
                sub     '0'
                cp      10
                jr      nc,evnl_miss
evnl_fin:
                push    ix
                pop     hl
                ld      b,255               ; it ends at a character that cannot be in it
                ld      a,SHOP_VAL
                call    sh_go_g             ; DE, the type, FAC as VAL; HL = behind it
                push    hl
                pop     ix
                ret     z
                jp      raise_now8          ; Overflow, or a bare `&`
evnl_miss:
                ld      a,(ix+0)            ; the test below reads the byte in A
                ; Reached only from ev_f_var's is_letter failure, with A = the offending byte
                ; (is_letter restores it). A factor was required and what is here cannot start
                ; one.
; Evidence: docs/spec-basic-missop.md §5/§13 (Missing operand at every such slot, both references).

                ; Missing operand (ERR 24) is for an empty slot: end of line or ':'. Anything
                ; else sitting there is a syntax error (`X=*5`, `X=TO`, `X=PRINT`). `X=ELSE`
                ; is the empty case: ELSE is tokenised as `:ELSE`, so the slot sees a colon.
                ; Evidence: docs/spec-basic-missopbound.md (measured on both references).
                ld      e,ERRNO_MISSOP      ; default: the slot is empty
                or      a
                jr      z,ev_f_raise        ; end of line
                cp      COLON
                jr      z,ev_f_raise        ; end of statement
                ld      e,2                 ; something is here: syntax error, as ev_f_empty
                jr      ev_f_raise

; ev_f_empty: an empty parenthesised/argument expression is a Syntax error (the VG-8020 stops
; there, so a later USR does not run).
ev_f_empty:
                ; Evidence: evidence/deferr3_run.out.
                ld      a,2
                jp      raise_now
; --- stk_guard: the evaluator's stack floor -----------------------------------
; Called first in ev_f, which every unbounded expression recursion passes through (a
; parenthesis, a function argument, a unary minus, NOT, each operand after a pending
; operator).
; in: nothing. out: returns (CF set) while SP is more than STK_EVAL_RESERVE above
; STREND (the first free byte above the arrays). Clobbers HL and F only; BC is
; preserved because callers such as ex_sound keep a register number in C across `call eval`.
;
; Why: the machine stack descends from the pool's frontier into the free gap, and the
; other floor (FOR_ROOM, GOSUB_ROOM) is tested only when a frame is pushed,
; not while an expression recurses. Deep nesting (20 parentheses reach 756 B below the
; frontier, 32 nested ABS 1332 B) would overwrite an array DIM'd to the edge. The
; VG-8020 checks as it recurses and raises Out of memory at 24 nested ABS.
;
; A refusal raises Out of memory; the raise resets SP, so nothing is unwound.
;
; The reserve (STK_EVAL_RESERVE, basic/sysvars.inc) need hold
; only what runs below a factor that passed, the deepest leaf (a transcendental, a
; overflow ROM tenant's CALSLT frames) plus an interrupt.
; Evidence: evidence/stackcorrupt_run.out, evidence/stackhw_run.out.
stk_guard:
                ld      hl,(STREND)
                push    bc
                ld      bc,STK_EVAL_RESERVE
                add     hl,bc               ; HL = floor + reserve; CF = 0 (STREND is far below $FF80)
                pop     bc                  ; (POP touches no flag)
                sbc     hl,sp               ; CF iff SP is above it: room to recurse
                ret     c
                jp      out_of_memory
ev_f_raise:                                 ; shared tail: E = the ERR number to raise
                ld      a,e
                jp      raise_now

; --- ev_f_errfn / ev_f_erlfn: ERR / ERL -> DE --------------------------------
; Single-byte value tokens with no operand bytes: read a RAM cell, widen to DE, step one
; Evidence: docs/spec-basic-error-handling-s2a-packet.md §3/(f).
; token; eval's FACTYP=2 on entry already gives these the right numeric domain.
ev_f_errfn:                                 ; ERR -> ERRFLG (1 B) widened to DE
                ld      a,(ERRFLG)
ev_ret_e_ix:                                ; shared tail of ev_f_digit and ev_f_byte: DE = A, step past the token
                ld      e,a
                ld      d,0
                inc     ix
                ret
ev_f_erlfn:                                 ; ERL -> ERRLIN (word), widened to FAC
                ; 0..65535, 65535 for a typed line: a single, as every unsigned answer
                ld      hl,(ERRLIN)
                jr      ev_f_uword
; Evidence: docs/spec-basic-time.md §3.2.
; ev_f_time: TIME, JIFFY as an unsigned word; shares ev_f_uword with ERL. `ld hl,(JIFFY)`
; is two byte reads and the timer ISR can tick between them ($00FF seen as $01FF), so
; interrupts are off around it.
; Evidence: docs/cursor-vg8020-characterization.md §2 (measured on the VG-8020).
; ev_f_csrlin: CSRLIN, the 0-based cursor row (CSRY is 1-based). A bare pseudo-variable
; with no argument, so `CSRLIN(0)` is CSRLIN followed by a separate parenthesised item
; and prints both. set_factyp2 marks the result an int: a factor that returns int16
; in DE must also set FACTYP, or a float left in FAC by a previous operand leaks into
; its type.
ev_f_csrlin:
                ld      a,(CSRY)
                dec     a
                ld      e,a
                ld      d,0
                inc     ix
                jp      set_factyp2
ev_f_time:
                di
                ld      hl,(JIFFY)
                ei
ev_f_uword:                                 ; HL = 0..65535 -> a single
                call    uhl_sng
                inc     ix
                ret

; constant decoders --------------------------------------------------------
ev_f_digit:                                 ; $11..$1A -> value 0..9 (A = the token:
                sub     INT_DIGIT_BASE      ; ev_f's cp chain leaves it there)
                jr      ev_ret_e_ix
ev_f_byte:                                  ; $0F,<byte>
                inc     ix
                ld      a,(ix+0)
                jr      ev_ret_e_ix
ev_f_word:                                  ; $0C/$1C,<word LE>
                ld      e,(ix+1)            ; value low
                ld      d,(ix+2)            ; value high
                inc     ix
                inc     ix
                inc     ix                  ; past the token and its word
                ret

; --- ev_f_float: SNG_TOKEN/DBL_TOKEN factor -> FAC/FACTYP ------
; Copies the token's 4 (single) / 8 (double) value bytes into FAC, sets FACTYP
; (4/8).
ev_f_float:                                 ; A = SNG_TOKEN ($1D) / DBL_TOKEN ($1F)
    IF DBL_TOKEN-SNG_TOKEN != 2
                db      EV_F_FLOAT_NEEDS_DBL_TOKEN_EQ_SNG_TOKEN_PLUS_2
    ENDIF
                sub     SNG_TOKEN-2         ; 2 / 4
                add     a,a                 ; 4 / 8: FACTYP AND the value byte count
                ld      b,a                 ; B = copy count
                ld      (FACTYP),a
                inc     ix                  ; past the token
                ld      hl,FAC
eff_cp:
                ld      a,(ix+0)
                ld      (hl),a
                inc     hl
                inc     ix
                djnz    eff_cp
                ret

; --- ev_f_pos: unary plus is the identity ----------------------------
; Consumes the token and re-enters ev_f: the operand is just the next factor.
; (Unary minus calls ev_pw instead, because `^` binds tighter than negation:
; -2^2 = -4.) `A=++1` re-enters repeatedly; IX advances past a token each time,
; so the recursion is bounded by the line. It is the identity on a string too.
; Evidence: unary plus measured on both references, all ten rows agree.

; Evidence: evidence/uplus_probe.py.
ev_f_neg:
                inc     ix
                call    ev_pw               ; DE = operand (`^` binds tighter
                                            ; than unary minus: -2^2=-4 and
                                            ; 2^-3^2=2^-(3^2) fall out)
                call    neg_de_hl           ; HL = 0 - operand. P/V is set only for
                                            ; the int16 operand $8000, which is its
                                            ; own negation: 0-(-32768) = +32768 is
                                            ; out of range
                push    af                  ; carry P/V across the FACTYP read --
                                            ; `cp 2` overwrites it with parity
                ex      de,hl
                call    factyp_is2
                jr      nz,evfn_flt
                pop     af
                ret     po                  ; int, no overflow -> DE is the answer
                jp      sng_32768           ; int $8000: the true value is +32768,
                                            ; which fits no int16: a single
                                            ; (measured: docs/fixpoint8000-msx1-sweep.md §4.6)
evfn_flt:
                cp      3                   ; A = FACTYP
                jp      z,ev_f_tmm          ; -"A"
                pop     af
                jp      flt_neg             ; float: the sign lives in FAC

ev_f_paren:
                inc     ix                  ; '('
                call    ev_logic            ; DE = inner value (full expression)
ev_close:                                   ; the `)` must follow; IX past it
                call    ev_sp
                cp      ')'
                jp      nz,ev_f_empty
                inc     ix
                ret

; --- the operand tokens ---------------------------------------------------------
; Each has an arm in ev_optab (basic/str-engine.asm), entered with IX behind what was read and A = the row. An arm leaves
; an integer in DE under FACTYP 2, a float in FAC under 4 or 8, or a string at STRPTR under 3.
; The functions of one argument, SGN .. MKD$, are entered behind their `)`, with the argument as eval leaves it: here is the
; one place that reads it. Every one of them costs the same stack, 10 bytes, as on the references.
; Evidence: evidence/frestack_probe.out.
ev_f_tok:                                   ; A = $DD..$ED, IX on it
                sub     USR_TOKEN-EV_FF_N   ; its row follows the functions'
                jr      ev_disp
ev_f_ff:
                inc     ix                  ; skip the $FF prefix
                ld      a,(ix+0)            ; the function selector byte
                sub     LEFTD_TOKEN         ; the first of them
                cp      EV_FF_N
                jp      nc,ev_f_empty       ; no function: Syntax error
                cp      SGN_TOKEN-LEFTD_TOKEN
                jr      c,ev_disp           ; LEFT$, RIGHT$ and MID$ read their own
                push    af
                call    ixsp_paren_req
                call    ev_f_paren
                pop     af
ev_disp:                                    ; keeps DE
                ld      l,a
                ld      h,0
                add     hl,hl
                ld      bc,ev_optab
                add     hl,bc
                ld      c,(hl)
                inc     hl
                ld      b,(hl)
                push    bc
                ; z80flow: table ev_optab 65
                ret                         ; to the arm

; fn_num: a number is wanted. Z = an integer, in DE; a string is Type mismatch.
fn_num:
                call    factyp_is2
                ret     z
                cp      3
                ret     nz
                jp      type_mismatch_set
; fn_max: A = E = the argument, below B; else Illegal function call.
fn_max:
                push    bc
                call    get_byte_arg
                pop     bc
                cp      b
                ret     c
                jp      gb_illegal
; fn_chan: A = E = the argument, a file's number; D = 0, FACTYP 2.
fn_chan:
                call    get_byte_arg
                call    set_factyp2
                jp      fch_check           ; 5 / 59 / 52

fn_peek:
                call    fac_to_int_addr
                ld      a,(de)
                jr      ev_ret_e
; POS and LPOS: the screen's and the printer's column, from 0. The argument is a dummy of either type: POS(-1) and POS("A")
; answer, an error inside it is raised. TTYPOS is BASIC's own column: CLS and SCREEN leave it alone, WIDTH clears it.
; Evidence: evidence/screencsr_measure.out, docs/lptverb-msx1-characterization.md §3.
fn_pos:
                ld      a,(TTYPOS)
                jr      ev_ret_e
fn_lpos:
                ld      a,(LPTPOS)
                jr      ev_ret_e
fn_vpeek:
    IF DEFINED MSX2_BASIC
                call    fn_num
                jr      nz,fvp_sub
                ld      (DAC+2),de          ; an integer goes in DAC as well
fvp_sub:
                push    ix
                ld      ix,$0175
                call    $015F               ; EXTROM: the byte to DAC, VALTYP
                jp      usr_ret
    ELSE
                call    get_vram_arg        ; DE = 0..16383, as VPOKE
                ex      de,hl
                call    RDVRM
                jr      ev_ret_e
    ENDIF
    IF I1_RESIDENT
; STICK(n) and STRIG(n), over the BIOS entries GTSTCK and GTTRIG, which keep no register.
; Evidence: docs/spec-basic-input-devices.md §5/§6, docs/spec-traps-t2-strig.md §4.
; DI/EI: reading triggers 1..4 latches PSG register 15 and then reads 14, and the
; VBLANK ISR calls GTTRIG too (the STRIG event poll). A frame interrupt between
; this call's latch and its read would be answered by the ISR's own selection.
fn_stick:                                   ; 0 = centred, else 1..8 clockwise
                ld      b,3                 ; 0 the cursor keys, 1 and 2 the ports
                call    fn_max
                push    ix
                di
                call    GTSTCK
                ei
                pop     ix
                jr      ev_ret_e
fn_strig:                                   ; 0 not pressed, -1 pressed
                ld      b,5                 ; 0 the space bar, 1..4 the buttons
                call    fn_max
                push    ix
                di
                call    GTTRIG
                ei
                pop     ix
    ENDIF
fn_truth:                                   ; $00 / $FF -> 0 / -1
                ld      e,a
                ld      d,a
                jp      set_factyp2
fn_inp:
                call    fac_to_int_addr
                ld      b,d
                ld      c,e                 ; BC = port (in (a),(c) reads from BC)
                in      a,(c)
ev_ret_e:                                   ; the answer is A, 0..255
                ld      e,a
                ld      d,0
                jp      set_factyp2
    IF BASICINT_PINS
; Fixed entry $4EF8: some machine-code programs `ret` into this address of the
; reference's BIOS area and rely on its behaviour: one stack word taken, DE and HL
; swapped, A = NOT(A - C) with SUB-then-CPL flags, BC / IX / IY kept, no work-area
; cell written (measured black-box on the VG-8020).
; Evidence: evidence/biosint2_probe.py.
                ds      $4EF8 - $, $00
basicint_4ef8:
                ex      de,hl
                sub     c
                cpl
                ret
    ENDIF
fn_eof:                                     ; EOF(n): -1 at end of the input file n
                ; The disk ROM says whether the file's next byte is the end (fat_io_eof, H.EOF), asked with its
                ; block: PTRFIL stays what it is, as on the references (a PRINT#1,EOF(2) goes on in file 1).
                call    fn_chan             ; 5 / 59 / 52
                call    fch_mode_class      ; device/cassette channels have no length
                ; An open device channel is a function-domain error, not a syntax one:
                ; `OPEN"CRT:"FOR OUTPUT AS#1:A=EOF(1)` is ERR 5. A tape opened FOR
                ; INPUT answers EOF on the CF-3300 (0, 0, then -1 after the last line).
                ; Evidence: evidence/eofcas_run.out.
                jr      c,eof_dev
                ld      c,4
                call    ext_fn              ; a cartridge's file answers itself
                ; A disk channel answers EOF only when it is open FOR INPUT:
                ; OUTPUT, APPEND and RANDOM are Bad file mode (61), trappable (CF-3300).
                ; A = the mode, INPUT = 1. INPUT$'s own 61
                ; raise is the tail.
                ; Evidence: evidence/eofmode_run.out.
                dec     a
                jp      nz,sid_badmode
                call    fat_io_eof          ; H.EOF: DAC+2 = -1 at the end (a Ctrl-Z next
                                            ; counts), else 0. Only mode 1 gets here
                ld      a,(FAC+3)
                add     a,a                 ; CF = at the end
eof_answer:
                sbc     a,a
                inc     a                   ; Z iff at the end
                ld      de,0
                ret     nz                  ; bytes remain -> not EOF -> 0
                dec     de                  ; all delivered -> EOF -> -1 ($FFFF)
                ret
fn_lof:                                     ; LOF(n): length of open input file n
                ; The size comes from the disk ROM's H.LOF, which answers it from the
                ; file's FCB (+16..19), every disk mode alike.
                ; Evidence: measured on the CF-3300 (LOF is a double: PUT#1,300 then LOF(1) prints 76800).
                ; The result is a DOUBLE carrying the whole 32-bit size, not its low
                ; 16 bits: a 65280-byte file must read 65280 rather than -256, and
                ; LOF(1)/7 prints 14 significant digits. The handler leaves it in DAC.
                ; Evidence: evidence/loftype_probe.py.
                call    fn_chan
                ld      c,6                 ; din_call op 6: LOF
ev_ff_field:                                ; C = the din_call op (6 LOF, 8 LOC)
                call    fch_mode_class      ; device/cassette channels have no length
                jp      c,ev_f_ifc          ; ERR 5, as fn_eof above
                call    ext_fn
                ld      (FAC+2),de          ; DAC+2 = the file number (fch_check's), VALTYP 2:
                call    set_factyp2         ; MS-BASIC's shape, where a disk ROM's handler reads
                                            ; it (the NMS 1200's, through CONINT at $521F)
                ld      a,c                 ; HL = the block (ext_fn)
                call    din_call            ; H.LOF / H.LOC: DAC = the value, a double
                jp      fac_is_dbl

fn_loc:                                     ; LOC(n)
                ; LOC is the disk ROM's H.LOC in every mode: the random record of the
                ; file's FCB (+33..35), the last GET / PUT record of a random file, the
                ; bytes read into the record for an input file (256 after the first line
                ; of a 1,293 B one) and the bytes written in whole records for an output
                ; one. A double at every value, as LOF.
                ; Evidence: evidence/AE_outfam_acc.out (row eofloc).
                call    fn_chan
                ld      c,8                 ; din_call op 8: LOC
                jr      ev_ff_field
; --- VARPTR(#n): the address of file n's block, #0's too, open or not. IX on the `#` ------
; Fixed-stride blocks (ms_blk); the base is machine-specific, as the variable form's is. A number past MAXFILES is 52.
varptr_chan:
                call    ev_f_paren
                call    get_byte_arg
                call    set_factyp2
                ld      a,e
                or      a
                call    nz,fch_check_nz
                call    ms_blk              ; HL = file A's block
                ex      de,hl
                ret
eof_dev:                                    ; A = the mode, HL = the block, not a disk's
                ; Only a tape open FOR INPUT has an end: its next byte is read and given back.
                dec     a
                jp      nz,ev_f_ifc
                call    blk_dev
                cp      3
                jp      nz,ev_f_ifc
                push    ix                  ; IX: the evaluator's token cursor
                call    cas_get
                call    nc,cas_hold
                pop     ix
                jr      eof_answer
fn_cvs:         ld      c,4
                jr      fn_cv
fn_cvd:         ld      c,8
                jr      fn_cv
fn_cvi:         ld      c,2                 ; CVI(s$): integer from s$'s first 2 bytes
fn_cv:
                ld      a,(FACTYP)
                cp      3
                jr      nz,dsk_badtype      ; a number
                ; --- CVI/CVS/CVD belong to the DISK ROM ---------------------
                ; Evidence: docs/disk/disk-code-home.md §3.
                ; Sited after the operand and the `)` so a malformed call reports
                ; its own syntax error first.
                ; IX is the token cursor and the call crosses slots: CALSLT is
                ; documented to affect IX, and the unclaimed path is a bare `ret`
                ; that would hide it until a disk was present.
                ; The hook is called as MS-BASIC calls it: VALTYP 3 and DAC+2 = the
                ; string's descriptor. The handler frees the string (FRESTR), converts,
                ; and leaves by the function exit with the number in DAC / VALTYP: it
                ; drops the word under its call frame and returns to the next one.
                ; Unclaimed the cell is a bare `ret` that takes ev_cv_none: no disk ROM,
                ; Illegal function call. The length check runs first, as the reference's
                ; handler raises the same 5 for a string shorter than the width.
                ; Evidence: docs/archive/disk/disk-basic-hooks.md, "Entry", "The three exits".
                ld      hl,(STRPTR)
                ld      a,(hl)              ; descriptor length
                cp      c                   ; fewer bytes than the width:
                jp      c,ev_f_ifc          ; ERR 5
                ld      (FAC+2),hl          ; DAC+2 = the descriptor; VALTYP is 3
                push    ix
                push    bc                  ; C = the width, and the verb's identity
                ld      hl,H_CVI
                ld      a,c
                cp      2
                jr      z,ev_cv_hook
                ld      hl,H_CVS
                cp      4
                jr      z,ev_cv_hook
                ld      hl,H_CVD
ev_cv_hook:
                ld      de,ev_cv_back
                push    de                  ; where the function exit returns
                ld      de,ev_cv_none
                push    de                  ; the word it drops; unclaimed, the cell's `ret` takes it
                ; HL = the CVI / CVS / CVD hook cell, by width
                ; z80flow: targets H_CVI H_CVS H_CVD
                jp      (hl)
; dsk_badtype -- MKI$ and its kin on a string, CVI and its kin on a number: Type mismatch with a disk ROM,
; and Illegal function call without one, as any call of them is. (The references leave the type to the disk ROM's
; handler; zerobas's disk ROM counts on this test.) Evidence: evidence/mkcv_type.out.
dsk_badtype:
                ld      a,(H_CVI)
                cp      $C9                 ; unclaimed: no disk ROM
                jp      z,ev_f_ifc
                jp      type_mismatch_set
ev_cv_none:
                pop     de                  ; ev_cv_back, which nobody took
                pop     bc
                pop     ix
                jp      ev_f_ifc            ; no disk ROM -> Illegal function call
ev_cv_back:
                ei                          ; a CALLF returns DI
                pop     bc
                pop     ix
                ; CVI: VALTYP 2, the integer at DAC+2; CVS / CVD: VALTYP 4 / 8, the value in DAC
                bit     1,c                 ; C = 2 (CVI) has bit 1; 4 / 8 do not
                ret     z                   ; a float
                ld      de,(FAC+2)          ; the integer
                ret

; --- FRE(n) / FRE(s$): free memory -----------------------------------
; The argument is a dummy; its type chooses: a string asks for the free string space, collecting garbage first, a number
; for what is free between the variables and the stack. That is the live stack: a bracket, a waiting operator or a function
; around FRE is missing from the answer. Our evaluator holds what the references' does, so the stack pointer is all it takes.
; Evidence: docs/spec-basic-frelive.md, evidence/frestack_probe.out.
fn_fre:
                call    factyp_is2
                cp      3
                jr      z,fre_pool
                ld      hl,0
                add     hl,sp
                ld      de,(STREND)
                sbc     hl,de               ; CF = 0; the stack stays above STREND (stk_guard)
fre_done:
                jp      uhl_sng
fre_pool:
                ld      a,SHOP_FRE
                call    sh_go_g             ; HL = the string space's free bytes
                jr      fre_done

    IF I2_RESIDENT
; --- PDL(n) / PAD(n): analog input devices ------------------------------
; Evidence: docs/spec-basic-input-devices.md §9.
; Thin wrappers over C-BIOS's GTPDL ($00DE) / GTPAD ($00DB), which keep no register.
fn_pdl:                                     ; PDL(n): 0..255 paddle dial position
                ld      b,13                ; 1..12
                call    fn_max
                or      a
                jp      z,gb_illegal
                push    ix
                call    GTPDL
                pop     ix
                jp      ev_ret_e
fn_pad:                                     ; PAD(n): touch panel read
                ld      b,8                 ; 4 * the device + 0..3
                call    fn_max
                push    ix
                push    af
                call    GTPAD
                pop     bc
                pop     ix
                ; Sense (0/4) and button (3/7) are $00/$FF, 0/-1 in BASIC as STRIG's; X (1/5) and Y (2/6) are 0..255.
                bit     0,b
                jr      z,fpa_even
                bit     1,b
                jr      z,fpa_xy
                jr      fpa_truth
fpa_even:
                bit     1,b
                jr      nz,fpa_xy
fpa_truth:
                jp      fn_truth
fpa_xy:
                jp      ev_ret_e
    ENDIF

; =============================================================================
; Evidence: docs/spec-basic-math-pack.md §9.
; ABS/SGN/INT/FIX/CINT/CSNG/CDBL: thin wrappers over basic/float-arith.asm and
; basic/dacmath.asm.
; =============================================================================

; --- the functions the overflow ROM computes, on DAC as a double: C = the entry's low byte. The answer is a double.
; ATN, SIN, COS, TAN and RND take any number (RND reads its argument itself); SQR, LOG and EXP test theirs here, since A
; does not come back from a tenant.
; Evidence: docs/mathpack.md §2, docs/spec-basic-math-pack.md §10.5.
fn_atn:
                ld      c,low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_ATN)
                jr      fn_math
fn_sin:
                ld      c,low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_SIN)
                jr      fn_math
fn_cos:
                ld      c,low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_COS)
                jr      fn_math
fn_tan:
                ld      c,low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_TAN)
                jr      fn_math
fn_rnd:
                ld      c,low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_RND)
fn_math:
                push    bc
                call    dac_dbl
                pop     bc
fn_tenant:
                push    ix                  ; the cursor: a tenant keeps no register
                ld      b,(OVF_ENTRY_BASE_P1) >> 8
                push    bc
                pop     ix
                jp      cpow_tail           ; basic/float-arith.asm: ovf_call, pop ix, FACTYP 8
fn_sqr:
                call    dac_dbl
                ld      c,low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_SQR)
fsq_sign:
                ld      a,(DAC)
                or      a
                jp      p,fn_tenant
fsq_domain:
                ld      a,5
                jp      raise_now8          ; SQR(-x), LOG(0) and LOG(-x): VALTYP 8
fn_log:
                call    dac_dbl
                ld      c,low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_LOG)
                ld      a,(DAC)
                or      a
                jr      nz,fsq_sign
                jr      fsq_domain
; EXP(x) with |x| >= 1000 never reaches the tenant, whose table ends there: Overflow, or 0 for a negative x. The references
; answer Overflow for EXP(-200) too, where the true answer is 0: a difference kept on purpose (docs/mathpack.md §4).
; Evidence: evidence/ngram14_probe.py.
fn_exp:
                call    dac_dbl
                ld      c,low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_EXP)
                ld      a,(DAC)
                add     a,a                 ; CF = the sign; the exponent byte is 64 + the digits before the point
                cp      2*68
                jr      c,fn_tenant
                ld      a,(DAC)
                or      a
                jp      m,raf_zero_ok       ; 0
                ld      a,6
                jp      raise_now           ; Overflow
; one page for all eight: the entry's high byte is one constant
    IF ((OVF_ENTRY_BASE_P1 + 3*OVF_IDX_RND) >> 8) - (OVF_ENTRY_BASE_P1 >> 8)
                db      THE_MATH_ENTRIES_CROSS_A_256B_PAGE
    ENDIF

; --- instr_search: the place of one string in another ------------------------------
; in:  HL = the descriptor of the string searched, DE = of the one looked for,
;      C = the first place to try, 1..255.
; out: HL = the place, 1 = the first character, or 0. An empty string is found at C if the
;      other one has a character there. Clobbers A, B, C, D, E, IX.
instr_search:
                ld      a,(hl)
                sub     c
                jr      c,is_zero           ; it ends before place C
                inc     a
                ld      b,a                 ; B = the characters from place C on
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ld      a,(de)
                or      a
                jr      z,is_empty
                push    hl                  ; [the first character's address]
                push    de
                pop     ix                  ; (ix+0) = the length looked for
                ld      a,b
                ld      b,0
                add     hl,bc
                dec     hl                  ; HL = place C
                sub     (ix+0)
                jr      c,is_none
                inc     a
                ld      c,a                 ; BC = the places left to try
                ld      e,(ix+1)
                ld      d,(ix+2)
is_scan:
                ld      a,(de)
                cpir                        ; the next place with its first character
                jr      nz,is_none
                push    hl
                push    de
                push    bc
                ld      b,(ix+0)
                jr      is_next
is_cmp:
                ld      a,(de)
                cp      (hl)
                jr      nz,is_differ
                inc     hl
is_next:
                inc     de
                djnz    is_cmp
                pop     bc
                pop     de
                pop     hl                  ; HL = one past the place
                pop     de
                or      a
                sbc     hl,de
                ret
is_differ:
                pop     bc
                pop     de
                pop     hl
                ld      a,b
                or      c
                jr      nz,is_scan
is_none:
                pop     hl
is_zero:
                ld      hl,0
                ret
is_empty:
                ld      l,c
                ld      h,a
                ret

; --- evconv_pack_same_type: the end of INT and FIX: DAC holds the integer part, FACTYP is
; the argument's. Clobbers A, B, C, D, E, H, L.
evconv_pack_same_type:
                ld      a,(FAC)
                and     $7F
                ret     nz
ecpst_zero:                                 ; shared tail: FAC := float zero, DE = 0
                xor     a                   ; entered from var_load_fac (unset float)
                ld      (FAC),a
                jp      ret_de0


; --- fn_abs: ABS(x) -> |x|, same FACTYP as x ---
; Int path: magnitude; -32768's fits no int16 and is a single (int_pos). Float path: clear FAC's
; sign bit in place (0's is already clear); FACTYP untouched.
fn_abs:
                call    fn_num
                jr      nz,evabs_float
                ex      de,hl
                call    abs16
                ex      de,hl
                jp      int_pos             ; basic/float-arith.asm
evabs_float:
                ld      a,(FAC)
                or      a
                ret     z                   ; zero: nothing to clear, DE already 0
                and     $7F
                ld      (FAC),a
                ret

; --- fn_sgn: SGN(x) -> -1/0/+1, always int (FACTYP:=2) ---
fn_sgn:
                call    fn_num
                jr      z,evsgn_int
                ld      a,(FAC)
                or      a
                jr      z,evsgn_zero
                and     $80
                jr      z,evsgn_pos
                jr      evsgn_neg
evsgn_int:
                ld      a,d
                or      e
                jr      z,evsgn_zero
                ld      a,d
                and     $80
                jr      z,evsgn_pos
evsgn_neg:
                ld      de,$FFFF
                jr      evsgn_done
evsgn_pos:
                ld      de,1
                jr      evsgn_done
evsgn_zero:
                ld      de,0
evsgn_done:
                jp      set_factyp2

; --- fn_int: INT(x) -> floor toward -infinity, same FACTYP as x ---
; fp_trunc truncates toward 0; if a fraction was dropped and x was negative, one
; more subtraction of 1 makes it a floor.
fn_int:
                call    fn_num
                ret     z                   ; already int: INT(x)=x
                call    dac_dbl
                ld      a,(DAC)
                push    af                  ; [the sign]
                call    fp_trunc            ; CF set iff a fraction was dropped
                pop     bc
                jr      nc,evconv_pack_same_type
                bit     7,b
                jr      z,evconv_pack_same_type ; positive: truncate == floor already
                jr      evmc_sub1           ; negative + fraction dropped: floor = trunc-1

; --- fn_fix: FIX(x) -> truncate toward 0, same FACTYP as x ---
; Never needs INT's adjustment.
fn_fix:
                call    fn_num
                ret     z
                call    dac_dbl
                call    fp_trunc            ; CF ignored -- FIX never adjusts
                jp      evconv_pack_same_type

; --- evmc_sub1: DAC (INT's truncated result) -= 1, preserving FACTYP ---
; fp_sub leaves a double, so a single argument's result is made a single again.
evmc_sub1:
                ld      a,(FACTYP)
                ld      (MC_TYPE),a
                ld      hl,ARG
                ld      de,1
                call    dbl_int
                call    fp_sub
                ld      a,(MC_TYPE)
                cp      8
                ret     z
                jp      dac_sng

; CINT, CSNG and CDBL are the conversions themselves (ev_optab): fac_to_int_strict_reset, fac_to_sng, fac_to_dbl.
; CINT truncates toward 0 (CINT(2.9) = 2, CINT(-32768.6) = -32768), as \, MOD, AND and NOT take their operands.
; Evidence: docs/concepts/numbers.md (the strict int16 domain).

    IF BASICINT_PINS
; $517A: DAC to the type in A (2 integer, 4 single, 8 double), for a disk ROM's MKI$ / MKS$ / MKD$.
                ds      $517A - $, $00
                jp      ms_docnv
    ENDIF

                include "basic/pubent-getbyt.inc"

; --- ev_f_varptr: VARPTR(<var>) -> address of the variable's value field ---
; Returns the address of the 2-byte value cell in zerobas's own variable table
; (VARTAB), not the reference ROM's variable-area address (a documented divergence,
; PROVENANCE.md): a loader stub that pokes through VARPTR sees a valid, writable
; 16-bit cell.
;
; An unset scalar is `Illegal function call` (measured on the VG-8020 and the CF-3300), so the scalar path
; finds and never allocates. The array-element form is untouched: `VARPTR(A(1))`
; still auto-dims on read, as ev_f_arr and the references do.
ev_f_varptr:
                call    ixsp_open
                ; A bare `VARPTR` / `VARPTR(` or a non-variable argument is Syntax
                ; error (2) on both references.
                cp      '#'
                jp      z,varptr_chan
                call    is_letter           ; the argument must be a variable name
                jp      nc,ev_f_empty
                push    ix
                pop     hl                  ; HL = cursor at the name
                ; VARPTR(A$) must return the string descriptor address ([len][ptr],
                ; entry+3 of the stride-6 string-scalar layout), not a numeric entry.
                call    var_name_key        ; BC = key, HL past the name
                push    hl
                pop     ix                  ; IX = advanced cursor
                ld      a,(VARTYPE)
                ; Array-element form? A '(' right after a plain name is a subscript
                ; list (the disambiguation ev_f_var uses to reach ev_f_arr): resolve
                ; the element address via ary_op0_resolve (RESOLVE, auto-dim on read,
                ; as ev_f_arr does minus the FAC load). Type is held in E across the
                ; '(' peek, which clobbers A.
                ld      e,a                 ; E = resolved type
                ld      a,'('
                cp      (hl)                ; HL = IX (push hl / pop ix above)
                ld      a,e                 ; A = type, either way (LD touches no flag)
                jr      z,vptr_arr          ; subscript -> array element
                call    var_find_typed      ; FIND, never allocate
                                            ; BC,A -> CF/HL as var_alloc_or_find; guards
                                            ; IX too. NC = not set; cannot raise
                jr      nc,vptr_unset       ; unset -> Illegal function call
                inc     hl
                inc     hl
                inc     hl                  ; HL = value field (entry+3)
                ex      de,hl               ; DE = the value-field address
                jp      ev_close            ; without its `)` a Syntax error
vptr_arr:
                ; HL is still the cursor at '(' (nothing since var_name_key has touched
                ; it), BC = key, A = E = type.
                call    ary_op0_resolve     ; HL = cursor past ')', DE = elem addr; a bad
                                            ; subscript raises (subscript out of range,
                                            ; illegal function call, syntax error)
                push    hl
                pop     ix                  ; IX = cursor (ev_f_var's return contract)
                ; VARPTR yields an int16 address in DE, so FACTYP must be int. The
                ; scalar path has that from eval()'s entry, but this path runs a nested
                ; eval() for the subscripts, which leaves FACTYP as the subscript's type
                ; (a non-literal subscript leaves 8 with its value in FAC, and consumers
                ; then read FAC and ignore DE). Re-assert int after the resolve.
                ; set_factyp2, so that
                ; `grep set_factyp2` lists every factor that returns an int.
                call    set_factyp2      ; FACTYP := 2 (clobbers A only)
                jp      ev_close
vptr_unset:
                ; Unset scalar: the reference answers Illegal function call.
                ; Evidence: docs/spec-basic-evferr.md §7.
                ; The closing ')' is checked first: `A=VARPTR(B` with B unset is ERR 2
                ; on both references, which resolve the scalar only once the form is
                ; known to be well formed. The array arm differs on purpose: its
                ; out-of-range subscript is evaluated while parsing, so
                ; `DIM Z(2):A=VARPTR(Z(9)` is ERR 9 and outranks the missing ')'.
                call    ev_close
                ld      e,5
                jp      ev_f_raise

; --- ev_f_base: stub, assembled only when graphics is not resident ---
; The shipping BASE(n) is ev_f_base in basic/graphics.asm; `IF !G8_RESIDENT`
; Evidence: docs/spec-basic-graphics-g8.md §4.1 (the table matches the reference's, measured on both).
; selects the stub below instead.
    IF !G8_RESIDENT
ev_f_base:
                call    ixsp_paren_req
                call    ev_f_paren          ; evaluated and discarded
                jp      ret_de0             ; BASE is left out: a 0 result (no fabricated address)
    ENDIF

; --- mul16: HL = (HL * DE) low 16 bits -------------------------------------
; Shift-add, MSB-first over 16 iterations. Clobbers A, BC, DE, HL.
mul16:
                ld      b,h
                ld      c,l                 ; BC = multiplicand
                ld      hl,0                ; product
                ld      a,16
mul_lp:
                add     hl,hl               ; product <<= 1
                ex      de,hl
                add     hl,hl               ; multiplier <<= 1, CF = old MSB
                ex      de,hl               ; (ex does not affect flags)
                jr      nc,mul_skip
                add     hl,bc               ; bit set -> product += multiplicand
mul_skip:
                dec     a
                jr      nz,mul_lp
                ret

; --- (removed) div_de_bc / mod_de_bc / div_zero ---
; `/` is float division and `\` / MOD reach udiv16 by their own paths, so the
; unsigned 16-bit front-ends are gone. udiv16 below stays: it has live callers.

; --- udiv16: DE / BC -> DE = quotient, HL = remainder ----------------------
; Restoring division: shift the dividend (DE) left into the remainder (HL) one
; bit at a time, subtracting the divisor when it fits and setting the quotient
; bit in DE's vacated low end. Counter in A (untouched by the body). 16 steps.
udiv16:
                ld      hl,0                ; remainder
                ld      a,16
udiv_lp:
                sla     e
                rl      d                   ; DE <<= 1; CF = old bit15
                adc     hl,hl               ; HL = HL<<1 | CF (32-bit shift of HL:DE)
                or      a                   ; clear CF for the trial subtract
                sbc     hl,bc               ; HL -= divisor; CF set if it didn't fit
                jr      nc,udiv_fit
                add     hl,bc               ; restore remainder (divisor too big)
                jr      udiv_next           ; quotient bit stays 0
udiv_fit:
                inc     e                   ; set the quotient's low bit
udiv_next:
                dec     a
                jr      nz,udiv_lp
                ret

; ixsp_paren_req (basic/str-engine.asm): `(` is required, else Syntax error; Z on return.
; --- ixsp_paren: ixsp, then "is it `(`?" -- Z iff '(' is next ---
; A and the flags are what `call ixsp / cp '('` left.
ixsp_paren:
                call    ixsp
                cp      '('
                ret

; --- set_factyp2 / factyp_is2: the two FACTYP idioms as calls ---
; set_factyp2 returns with A = 2 (FACTYP := 2); factyp_is2 returns A = FACTYP and
; Z iff it is 2.
set_factyp2:
                ld      a,2
                ld      (FACTYP),a
                ret
factyp_is2:
                ld      a,(FACTYP)
                cp      2
                ret

; --- ixsp_open: `(` required, then past it and its blanks ---
; NZ: ixsp_unwind raises the Syntax error. Z: falls into ixsp.
ixsp_open:
                call    ixsp_paren
                jp      nz,ixsp_unwind
; --- ixsp: step the evaluator cursor, then skip blanks ---
; `inc ix / call ev_sp` as a call. Frame-neutral and flag-transparent: `ret` after
; `call ev_sp` disturbs neither A nor the flags, so each site sees what it saw
; open-coded (most go straight on to `cp '('`). Nothing jumps outward, so there is
; no frame to discard.
ixsp:
                inc     ix
                jp      ev_sp
