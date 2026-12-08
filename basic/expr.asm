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
; LOF, LOC, FRE, CVI / CVS / CVD, and through ev_ff_mathconv ABS, SGN, INT, FIX,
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
; Preserves the caller's IX. Clobbers A, BC, DE, HL.
eval:
                push    ix
                push    hl
                pop     ix                  ; IX = cursor
                call    set_factyp2         ; FACTYP = 2 (int) on entry
                call    ev_logic            ; lowest precedence layer
eval_tail:
                push    ix
                pop     hl                  ; HL = cursor (advanced)
                pop     ix
                ret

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
; 3..14, the index into cl_leaf); NOT 15; a relational $10 | its requested relation
; bits (1 <, 2 =, 4 >).
; Evidence: stack cost as the VG-8020 holds it, docs/spec-basic-deepexpr-guard.md §5.3.
; Stack cost per pending construct: `(` 6 B; AND OR XOR EQV IMP MOD \ 4 (entry + lhs);
; NOT 2; + - * / ^ and a relational the entry plus the typed frame push_lhs_frame sizes
; by the lhs type (6 B int16, 8 single, 12 double).
; Evidence: probes/basic/basic_probe_logicops.py, scratchpad/evalslope_after.out,
;   scratchpad/evalslope_typed.out, scratchpad/stackcorrupt_r84.out.
CL_IMP          equ     2                   ; the codes, 2 x the level (loosest 1)
CL_EQV          equ     4
CL_XOR          equ     6
CL_OR           equ     8
CL_AND          equ     10
CL_NOT          equ     12                  ; a prefix: never looked up, only pushed
CL_REL          equ     14
CL_ADD          equ     16
CL_MOD          equ     18
CL_IDIV         equ     20
CL_MUL          equ     22
CL_POW          equ     26                  ; (24 is unary minus's level: ev_pw)
CL_ID_NOT       equ     15                  ; NOT's entry id

; --- NOT: a prefix, an entry and no frame -----------------------------------
; A NOT chain grows the stack with no ev_f in between (2 B each), so it tests the room
; itself, inline: stk_guard leaves by dropping its own return address into its caller,
; and nothing calls this. The floor is stk_guard's (+2: it tests 2 B under its call
; site). On a refusal it leaves as a failed factor would: FPERR_OOM deferred, DE = 0,
; the $DD landmark, IX still on the NOT.
; Evidence: tests/test_evalslope.py.
cl_not:
                ld      hl,(CTLLIM)
                ld      bc,STK_EVAL_RESERVE+2
                add     hl,bc               ; CF = 0: CTLLIM is far below $FF80
                sbc     hl,sp               ; CF iff SP is above the floor + reserve
                jr      nc,cl_not_oom
                inc     ix
                ld      hl,CL_NOT*256+CL_ID_NOT
                push    hl                  ; [entry]
                jr      cl_opnd_lo          ; unary, right-assoc (NOT NOT x)
cl_not_oom:
                call    stk_oom             ; E = FPERR_OOM: ERR 7 deferred, DE = 0, $DD
                jr      cl_after

; --- a string comparison: ev_rel_str (str-engine.asm) -----------------------
; Its result is a number, so the chain goes on (`"A" = "A" = -1` is -1), but only at the
; relational level and looser: an arithmetic operator after it ends the expression
; (`"A"="B"-1` stops at the `-`). Both exits of ev_rel_str return here.
cl_str:
                pop     af                  ; drop the [guard]
                call    ev_rel_str          ; DE = -1 / 0 (or 0, ERR 13 deferred)
cl_after_rel:                               ; ... the relational level and looser
                call    ev_sp
                cp      PLUS_TOKEN
                jr      c,cl_after_tok      ; a relop, or no operator
                cp      AND_TOKEN
                jr      c,cl_rel_none       ; + - * / ^
                cp      MOD_TOKEN
                jr      c,cl_after_tok      ; AND OR XOR EQV IMP
cl_rel_none:                                ; MOD \ (and $FD+: no operator anyway)
                xor     a                   ; a token that is no operator
                jr      cl_after_tok

; --- entry points: push the sentinel, then the operand ----------------------
; ev_logic: a full expression. ev_e: the arithmetic levels only (str-engine's
; numeric argument). ev_pw: `^` only -- unary minus's operand, so -2^2 = -4 and
; 2^-3^2 = 2^-(3^2) fall out.
ev_pw:
                ld      h,CL_POW-1          ; only `^` joins
                jr      cl_hi
ev_e:
                ld      h,CL_ADD-1          ; + - and tighter join
cl_hi:
                push    hl                  ; [sentinel]
                jr      cl_opnd_hi
ev_logic:
                ld      h,1                 ; every level joins (IMP is 2)
                push    hl                  ; [sentinel]
; An operand where NOT and a string comparison may begin: expression start, a
; logical operator's right side, NOT's own operand.
cl_opnd_lo:
                call    ev_sp
                cp      NOT_TOKEN
                jr      z,cl_not
                ; A name is scanned once: var_name_key's VARTYPE tells a string name (probe
                ; below, IX untouched) from a numeric one (straight to ev_f_keyed, basic/files.asm).
                cp      'Z'+1
                jr      nc,clo_probe
                cp      'A'
                jr      c,clo_probe
                push    ix
                pop     hl
                call    var_name_key        ; BC = key, HL past the name, VARTYPE
                ld      a,(VARTYPE)
                cp      DEFTBL_STR
                jr      z,clo_strkey
                push    hl
                pop     ix                  ; IX = past the name
                call    ev_f_keyed
                jr      cl_after
clo_strkey:                                 ; a string name, already keyed
                push    ix                  ; [guard], as at clo_probe
                call    str_eval_keyed      ; basic/files.asm (BC = key, HL past the name)
                jr      c,cl_str
                pop     ix
                jr      cl_opnd_hi
clo_probe:
                ; Probe the operand for a string before committing to the numeric parse.
                ; str_eval's sub-paths (str_fn_left/right/mid, str_concat_tail, str_fn_string)
                ; can CALSLT, which loads IX, and then return NC on a malformed operand; a
                ; numeric parse from that IX would read garbage (PRINT LEFT$("AB")). So IX is
                ; guarded across the probe and restored on the NC (numeric) fall-through; the
                ; CF (string) path drops the guard, since ev_rel_str re-derives IX from HL.
                push    ix                  ; [guard]
                call    str_eval_ix         ; CF: a string; STRPTR -> its descriptor
                jr      c,cl_str
                pop     ix
; An operand where neither may: after + - * / ^ MOD \ and a relational.
cl_opnd_hi:
                call    ev_f                ; DE / FAC = the operand
cl_after:
                call    ev_sp               ; A = the next token
cl_after_tok:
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
                jr      c,cl_shift          ; the top binds looser: shift
                rra
                ; sentinel test: every operator entry pushed by cl_shift / cl_sh_int / cl_sh_rel
                ; has an even code (cl_lvtab), the caller's sentinel an odd one, so this ret is
                ; taken exactly at the routine's entry depth
                ; z80flow: depth 0
                ret     c                   ; the sentinel: the token is our caller's
; --- reduce the top entry: its left operand is under it, the right is in hand
                ld      a,l
                cp      $10
                jr      nc,cl_red_rel
                cp      8
                jr      nc,cl_red_int
                ; + - * / ^: the typed frame is on top, as combine_* expect (see
                ; push_lhs_frame); reached by a direct call, so it sits under the two return
                ; addresses they expect.
                add     a,a
                ld      c,a
                ld      b,0
                ld      hl,cl_leaf-6
                add     hl,bc
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = combine_*
                call    lg_go               ; DE / FAC = lhs OP rhs
                jp      cl_after            ; `jp`, not `jr`: 2 T faster when taken
cl_red_rel:                                 ; L = $10 | the requested bits
                ld      c,l
                call    combine_cmp         ; pops the frame + lhs; A = the actual relation bit (1/2/4);
                                            ; FACTYP := 2; BC kept
                ld      de,0                ; false = 0
                and     c                   ; requested AND actual (bit 4 is never in A)
                jr      z,cl_after
                dec     de                  ; true = -1
                jr      cl_after
cl_red_int:                                 ; A = L: 8..14 AND..\, 15 NOT
                cp      CL_ID_NOT
                jr      z,cl_red_not
                push    hl                  ; [entry]: the conversion clobbers HL, C
                call    fac_to_int_strict_reset ; the rhs -> int16, FACTYP := 2
                pop     hl
                ld      a,l
                add     a,a
                ld      c,a
                ld      b,0
                ld      hl,cl_leaf-6
                add     hl,bc
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the leaf
                cp      2*(MOD_TOKEN-GT_TOKEN)
                jr      nc,cl_red_div
                pop     hl                  ; HL = lhs (already int16, at the shift)
                call    lg_apply            ; DE = lhs OP rhs
                jp      cl_after            ; `jp`, as above
cl_red_div:                                 ; MOD / \: DE = dividend, BC = divisor
                ld      h,b
                ld      l,c                 ; HL = signed_mod_de_bc / signed_div_de_bc
                ld      b,d
                ld      c,e
                pop     de
                call    cl_jphl
                jr      cl_after
cl_red_not:                                 ; no frame: B, C (the incoming token) survive the
                ld      a,(FACTYP)          ; conversion, and the loop goes straight back to cl_cmp
                cp      2
                jr      z,cl_not_int        ; an int16 operand (all but the innermost NOT) skips it
                push    bc
                call    fac_to_int_strict_reset
                pop     bc
cl_not_int:
                ld      a,e
                cpl
                ld      e,a
                ld      a,d
                cpl
                ld      d,a                 ; DE = ~DE (ones complement)
                jr      cl_cmp
; reached only from cl_red_div with HL = the MOD / \ leaf (cl_leaf rows 13, 14)
; z80flow: targets signed_mod_de_bc signed_div_de_bc
cl_jphl:
                jp      (hl)

; --- shift: B = the incoming code, C = its id, HL = the top (it goes back) --
cl_shift:
                push    hl
                ld      a,c
                cp      AND_TOKEN-GT_TOKEN
                jr      nc,cl_sh_int
                cp      PLUS_TOKEN-GT_TOKEN
                jr      c,cl_sh_rel
                ; + - * / ^: the lhs and its typed frame, contiguous (combine_*
                ; pop them as ONE frame), the entry above them
                inc     ix                  ; past the operator
                call    push_lhs_frame      ; the lhs frame, sized by its type
                                            ; (DE / FAC); FACTYP := 2 (BC kept)
                push    bc                  ; [entry]
                jp      cl_opnd_hi
cl_sh_int:
                ; AND OR XOR EQV IMP MOD \: strict int16 -- the lhs is converted now and
                ; FACTYP reset, so a float does not leak into the rhs.
                push    bc                  ; the conversion clobbers HL and C
                call    fac_to_int_strict_reset
                pop     bc
                inc     ix                  ; past the operator
                push    de                  ; [lhs]
                push    bc                  ; [entry]
                ld      a,b
                cp      CL_NOT
                jp      c,cl_opnd_lo        ; a logical rhs may start with NOT / a string
                jp      cl_opnd_hi          ; MOD / \ (integer division)
cl_sh_rel:
                ; rel := arith { relop arith }; the compound forms (<=, >=, <>)
                ; arrive as two relop tokens and are merged. A comparison yields
                ; -1 / 0, a signed compare for int16, a float compare after
                ; widening for any float (spec §10.1: `40000=40000!` is -1).
                ld      a,c
                add     a,GT_TOKEN          ; A = the relop again
                call    relop_bit           ; B = its bit
                ld      c,b
                call    ixsp                ; past this char, then skip spaces
                call    relop_bit           ; a second relop?
                jr      nc,cl_rel_rhs
                ld      a,c
                or      b
                ld      c,a                 ; merge the two relation bits
                inc     ix
cl_rel_rhs:
                ; The lhs is numeric (a string lhs took cl_str), so probe the rhs for a string
                ; before the numeric parse reads it; otherwise ev_f_var would silently read A$'s
                ; numeric shadow cell instead of erroring (`5 < A$`). IX is guarded as at the lhs
                ; probe, restored on both exits. A USR rhs skips the probe: the lhs is still only
                ; in FAC here, so running the USR inside the probe would lose it
                ; (`PRINT 1.5<USR(5)`); a string result is 13 either way via ev_usr_num.
                call    ev_sp
                cp      USR_TOKEN
                jr      z,cl_rel_num
                push    bc
                push    de
                push    ix                  ; [bc][de][guard]
                call    str_eval_ix
                pop     ix
                pop     de
                pop     bc
                jr      c,cl_rel_mm         ; string rhs, numeric lhs: type mismatch
cl_rel_num:
                call    push_lhs_frame      ; the lhs frame (FACTYP := 2)
                ld      b,CL_REL
                set     4,c                 ; L = $10 | the bits
                push    bc                  ; [entry]
                jp      cl_opnd_hi          ; rel's rhs is arithmetic
cl_rel_mm:
                call    type_mismatch_set   ; DE = 0, the deferred ERR 13 (str-engine.asm)
                jp      cl_after_rel        ; ...and the relational level is over

; cl_lvtab (the code of each binary operator by token - GT_TOKEN) is pure data read only
; by `ld hl,cl_lvtab`; it lives in basic/islands.asm.
; cl_leaf (each operator's leaf by id) is pure data read only by `ld hl,cl_leaf-6`; it
; lives in basic/field.asm.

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
                ; BC = a cl_leaf row: the climber's typed reduce (+ - * / ^) uses rows 0-4;
                ; cl_red_int, through lg_apply, rows 5-9 (AND OR XOR EQV IMP)
                ; z80flow: table cl_leaf 5 in=ev_logic,ev_e,ev_pw,evl_slhs
                ; z80flow: table cl_leaf+10 5 in=lg_apply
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

; --- ev_sp: skip spaces in the IX stream -----------------------------------
; Returns A = the first non-space byte, with the flags of `cp ' '` (always NZ). All 36
; call sites (this file, basic/str-engine.asm, basic/usr.asm) rely on that and do not
; reload (ix+0). `make redundant-load-check` proves the shape mechanically and fails on
; any `call ev_sp` that still reloads; it cannot see an exit that returns another value
; in A, so keep the single `ret nz` exit.
; Evidence: tools/redundant_load_sweep.py.
ev_sp:
                ld      a,(ix+0)
                cp      ' '
                ret     nz
                inc     ix
                jr      ev_sp

ev_f_pos:                                   ; unary '+': consume it, the operand is the next factor
                inc     ix                  ; falls into ev_f
; --- ev_f: factor ----------------------------------------------------------
; Decodes the crunched tokens: constant tokens carry their binary value; '(' / ')' stay
; verbatim; PEEK is $FF $97; a bare upcased letter is a variable; unary minus is MINUS_TOKEN.
ev_f:
                call    stk_guard           ; refuses to recurse below the stack floor
                call    ev_sp
                ; A name (`A`..`Z`, upper case in the crunched text) or a one-digit token
                ; ($11..$1A) is the commonest factor; neither range meets any value the chain
                ; below tests, so they skip it.
                cp      'Z'+1
                jr      nc,eff_chain        ; tokens, lower case: the chain
                cp      'A'
                jp      nc,ev_f_var
                cp      INT_DIGIT_BASE+10
                jr      nc,eff_chain
                cp      INT_DIGIT_BASE
                jp      nc,ev_f_digit
eff_chain:
                ; A factor can never begin with ')' or ',': ev_f is reached only where a factor
                ; is required, so such a delimiter is a missing operand -> deferred syntax error
                ; (`SQR()`, `()`, `(5+)`, `(,)`; docs/spec-basic-empty-expr-syntax-error.md).
                cp      ')'
                jp      z,ev_f_empty
                cp      ','
                jp      z,ev_f_empty
                cp      MINUS_TOKEN         ; unary minus
                jp      z,ev_f_neg
                cp      PLUS_TOKEN          ; unary plus
                jr      z,ev_f_pos          ; handled just above ev_f
                jr      ec_paren            ; skip the FRMEVL entry
                ; FRMEVL, the MS-BASIC expression evaluator entry, for code outside BASIC (a
                ; Disk BASIC handler evaluates its arguments through it). zb_frmevl
                ; (basic/files.asm) returns the reference's DAC / VALTYP shapes.
                ds      $4C64 - $, $00
frmevl_ent:     jp      zb_frmevl           ; fixed address $4C64
ec_paren:
                cp      '('
                jp      z,ev_f_paren
                cp      PEEK_PREFIX         ; $FF -> PEEK / VPEEK / INP function token
                jp      z,ev_f_ff
                cp      USR_TOKEN           ; $DD -> USR[n](arg) function
                jp      z,ev_usr_num        ; 13 on a string result
                cp      FN_TOKEN            ; $DE -> FN<name>[(args)]
                jp      z,ev_fn
                cp      VARPTR_TOKEN        ; $E7 -> VARPTR(var) function
                jp      z,ev_f_varptr
                cp      BASE_TOKEN          ; $C9 -> BASE(n) function
                jp      z,ev_f_base
                cp      INSTR_TOKEN         ; $E5 -> INSTR([p,]a$,b$); single-byte token, not $FF-prefixed
                jp      z,ev_f_instr
                ; Evidence: docs/spec-basic-error-handling-s2a-packet.md §3/(f).
                ; ERR / ERL: single-byte value tokens, same shape as VARPTR/BASE/INSTR above.
                cp      ERR_TOKEN           ; $E2 -> ERR (last error's MSX ERR code)
                jp      z,ev_f_errfn        ; `jp`, not `jr`: the target is out of relative range
                cp      ERL_TOKEN           ; $E1 -> ERL (last error's line, 65535=direct)
                jp      z,ev_f_erlfn
                cp      TIME_TOKEN          ; $CB -> TIME (JIFFY as an UNSIGNED word)
                jp      z,ev_f_time
                cp      CSRLIN_TOKEN        ; $E8 -> CSRLIN (0-based cursor row)
                jp      z,ev_f_csrlin       ; every arm of this chain is a `jp`: it is at its `jr` range
                ; ATTR$ ($E9) is tokenised and then refused on sight: ERR 5 on both references,
                ; bare or with an argument. `ev_f_attr` is a 0-byte `equ` alias of `gb_illegal`;
                ; sited next to CSRLIN because the tokens are adjacent.
                cp      ATTR_TOKEN          ; $E9 -> ATTR$, tokenised then ERR 5
                jp      z,ev_f_attr
                cp      POINT_TOKEN         ; $ED -> POINT(x,y) (graphics G2, graphics.asm)
                jp      z,ev_f_point
                cp      PLAY_TOKEN          ; $C1 -> PLAY(n) background-queue status
                jp      z,ev_f_play
    IF G8_RESIDENT
                cp      VDP_TOKEN           ; $C8 -> VDP(n) (graphics G8, graphics.asm)
                jp      z,ev_f_vdp
    ENDIF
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
                push    ix
                pop     hl                  ; HL = cursor
                call    var_name_key        ; BC = key, HL past the (multi-char) name
                ; Evidence: docs/spec-basic-deftbl-strcode.md §4 F3 (ERR 13 on both references).
                ; A DEFSTR'd unsuffixed name is a string, and as a numeric factor it is ERR 13.
                ; The probe in cl_opnd_lo catches only the top of an operand (`B=1+S` would read
                ; 0), so check here, before the '(' dispatch so that ev_f_arr is covered too.
                ; Clobbers A only.
                call    check_vartype_num
                ld      a,(hl)
                cp      '('
                ; Evidence: docs/spec-basic-arrays.md §9.4/§10.
                jp      z,ev_f_arr          ; array element: a '(' right after a plain name is a subscript,
                                            ; never a function call (ev_f reaches here only for a plain letter)
                push    hl
                pop     ix                  ; IX = advanced cursor
                ld      a,(VARTYPE)         ; resolved type from var_name_key
                jp      var_load_fac        ; FAC/FACTYP=type, DE=int16 (tail call)
; ev_f_tmm: deferred FPERR 10 (type mismatch) for a string function given a non-string
; argument (LEN(5), ASC(5), VAL(5)): str_eval returned NC with FPERR clean. First error
; wins, so an inner error (LEN(LEFT$("AB")) is already a syntax error) is kept.
ev_f_tmm:
                ld      e,10
                jr      ev_f_defer
; ev_f_ifc: deferred FPERR 3 (illegal function call) for an operand that parsed cleanly
; but is out of range (INSTR p<1, ASC("")). Raised at once; DE = 0.
ev_f_ifc:
                ld      a,3
                jp      raise_now           ; at once
; --- ev_f_nonlet: a factor that is not a letter -- an ASCII number, or missing ---
; A number that follows a letter run and a space stays ASCII in the stored line (the
; tokeniser takes digits after letters as part of a name: `OPEN"X"AS 1`), and the
; CF-3300 reads it as a number: `AS 1` opens #1, `AS 1+1` opens #2. So an ASCII digit
; run is a decimal integer factor: digits only, wrapping at 16 bits; an ASCII `1.5` or
; `1E3` reads its leading digits and stops. Only an untokenised word leaves a factor
; starting there (OPEN's `AS`).
; Evidence: scratchpad/asnum_crunch.py.
ev_f_nonlet:
                jp      ev_f_nonlet_far     ; handles `&` and NOT (basic/files.asm)
evnl_digits:
                sub     '0'
                cp      10
                jr      nc,evnl_miss
                ld      de,0
evnl_lp:
                ld      h,d
                ld      l,e
                add     hl,hl
                add     hl,hl
                add     hl,de
                add     hl,hl               ; HL = DE * 10
                ld      e,a
                ld      d,0
                add     hl,de
                ex      de,hl               ; DE = DE * 10 + the digit
                inc     ix
                ld      a,(ix+0)
                sub     '0'
                cp      10
                jr      c,evnl_lp
                ret                         ; DE = the value, IX past the digits
evnl_miss:
                ld      a,(ix+0)            ; ev_f_missop reads the byte in A
                ; falls into ev_f_missop
                ; Reached only from ev_f_var's is_letter failure, with A = the offending byte
                ; (is_letter restores it). A factor was required and what is here cannot start
                ; one. Same `ld e,<code> / jr ev_f_defer` idiom as ev_f_tmm / ev_f_ifc.
; Evidence: docs/spec-basic-missop.md §5/§13 (Missing operand at every such slot, both references).
ev_f_missop:
                ; A string literal here is a type mismatch (`5+"AB"`, `-"AB"`), not a missing
                ; operand. A literal carries no pending fault, so there is nothing to evaluate
                ; first; ev_f_defer keeps the first error, so `(0*(1/0)+1)+"AB"` stays Division
                ; by zero. Sited here, not in the dispatch chain, whose `jr` arms it would
                ; push out of range.
                ; Evidence: docs/spec-basic-numstr.md (ERR 13 on both references).
                cp      '"'
                jr      z,ev_f_tmm          ; -> ERR 13
                ; Missing operand (ERR 24) is for an empty slot: end of line or ':'. Anything
                ; else sitting there is a syntax error (`X=*5`, `X=TO`, `X=PRINT`). `X=ELSE`
                ; is the empty case: ELSE is tokenised as `:ELSE`, so the slot sees a colon.
                ; Evidence: docs/spec-basic-missopbound.md (measured on both references).
                ld      e,FPERR_MISSOP      ; default: the slot is empty
                or      a
                jr      z,ev_f_defer        ; end of line
                cp      COLON
                jr      z,ev_f_defer        ; end of statement
                ld      e,4                 ; something is here: syntax error, as ev_f_empty
                jr      ev_f_defer

; ev_f_empty: an empty parenthesised/argument expression is a syntax error, raised at once
; (the VG-8020 stops at a syntax fault inside an expression, so a later USR does not
; run). DE = 0.
ev_f_empty:
                ; Evidence: scratchpad/deferr3_run.out.
                ld      a,4
                jp      raise_now
; --- stk_guard: the evaluator's stack floor -----------------------------------
; Called first in ev_f, which every unbounded expression recursion passes through (a
; parenthesis, a function argument, a unary minus, each operand after a pending
; operator). A NOT chain, the other place the stack grows with no factor in between,
; tests the same floor inline in cl_not. stk_oom is the refusal's tail, shared with
; cl_not; it falls into ev_f_defer, so the two stay adjacent.
; in: nothing. out: returns (CF set) while SP is more than STK_EVAL_RESERVE above
; CTLLIM (= ARYEND+2, the arrays' first free byte). Clobbers HL and F only; BC is
; preserved because callers such as ex_sound keep a register number in C across `call eval`.
;
; Why: the machine stack descends from the pool's frontier into the free gap, and the
; other floor (ctl_alloc's static 256 B margin) is tested only when a frame is pushed,
; not while an expression recurses. Deep nesting (20 parentheses reach 756 B below the
; frontier, 32 nested ABS 1332 B) would overwrite an array DIM'd to the edge. The
; VG-8020 checks as it recurses and raises Out of memory at 24 nested ABS.
;
; The stop is a deferred error, not an unwind (the evaluator has no mid-expression
; abort): the guard drops its own return address -- the word under it is the return
; point of whoever entered ev_f -- and leaves as a failed factor would: FPERR_OOM
; deferred (first error wins), DE = 0, no deeper call. The levels above unwind normally.
;
; The reserve (STK_EVAL_RESERVE, basic/sysvars.inc) is not ctl_alloc's 256: it need hold
; only what runs below a factor that passed, the deepest leaf (a transcendental, a
; sub-ROM tenant's CALSLT frames) plus an interrupt.
; Evidence: scratchpad/stackcorrupt_run.out, scratchpad/stackhw_run.out.
stk_guard:
                ld      hl,(CTLLIM)
                push    bc
                ld      bc,STK_EVAL_RESERVE
                add     hl,bc               ; HL = floor + reserve; CF = 0 (CTLLIM is far below $FF80)
                pop     bc                  ; (POP touches no flag)
                sbc     hl,sp               ; CF iff SP is above it: room to recurse
                ret     c
                pop     hl                  ; drop our return: leave AS the factor
stk_oom:
                ld      e,FPERR_OOM         ; -> ERR 7 at the statement boundary; falls into ev_f_defer
ev_f_defer:                                 ; shared tail: E = FPERR code to defer
                ld      a,e
                ; first error wins: an earlier hard error in the argument (div0, overflow,
                ; illegal) is kept over this rejection (SIN(1/0,2) is Division by zero).
                call    penderr_set
                ; fall into ev_f_err for the $DD landmark.
ev_f_err:                                   ; the silent landmark, reached only by fall-through from ev_f_defer
                ; Keep it fall-through only: a jump here would make a factor fail with no
                ; error code.
                ; Evidence: docs/spec-basic-evferr.md.
                jp      errmark_ret0        ; expression error marker, DE = 0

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
                ; Not the plain int16 path of ev_f_digit/byte/word: ERRLIN is an unsigned word
                ; 0..65535 (a line number can exceed 32767, and the direct-mode sentinel is
                ; 65535), which would print negative through the signed int16 PRINT path. It is
                ; promoted to float as ABS(-32768) is (evabs_float, basic/float-arith.asm):
                ; widen_uint_to into ARGA, then round_and_finalize (FACTYP := 8, so PRINT takes
                ; the float path).
                ld      hl,(ERRLIN)
                jr      ev_f_uword
; Evidence: docs/spec-basic-time.md §3.2.
; ev_f_time: TIME, JIFFY as an unsigned word; shares ev_f_uword with ERL. `ld hl,(JIFFY)`
; is two byte reads and the timer ISR can tick between them ($00FF seen as $01FF), so
; interrupts are off around it.
; Evidence: docs/cursor-vg8020-characterization.md §2 (measured on the VG-8020).
; ev_f_csrlin: CSRLIN, the 0-based cursor row (CSRY is 1-based). A bare pseudo-variable
; with no argument, so `CSRLIN(0)` is CSRLIN followed by a separate parenthesised item
; and prints both. flt_int_result marks the result an int: a factor that returns int16
; in DE must also set FACTYP, or a float left in FAC by a previous operand leaks into
; its type.
ev_f_csrlin:
                ld      a,(CSRY)
                dec     a
                ld      e,a
                ld      d,0
                inc     ix
                jp      flt_int_result
ev_f_time:
                di
                ld      hl,(JIFFY)
                ei
ev_f_uword:                                 ; HL = an unsigned 0..65535 -> FAC (double)
                ex      de,hl               ; DE = the unsigned magnitude
                ld      hl,ARGA
                xor     a                   ; sign = positive (neither source is negative)
                call    widen_uint_to
                call    round_and_finalize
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

; --- ev_f_float: SNG_TOKEN/DBL_TOKEN factor -> FAC/FACTYP + DE ------
; Copies the token's 4 (single) / 8 (double) value bytes into FAC, sets FACTYP
; (4/8), and returns DE = the value rounded to int16 (flt_to_int16), so int
; consumers work unchanged. A float in an int context rounds silently.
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
                jp      flt_to_int16        ; DE = rounded int16 (0 if out of range)

; --- ev_f_pos: unary plus is the identity ----------------------------
; Consumes the token and re-enters ev_f: the operand is just the next factor.
; (Unary minus calls ev_pw instead, because `^` binds tighter than negation:
; -2^2 = -4.) `A=++1` re-enters repeatedly; IX advances past a token each time,
; so the recursion is bounded by the line.
; A string operand (`B$=+"X"`, `PRINT +A$`) never reaches this arm: the string
; evaluator dispatches on the first byte and has no PLUS_TOKEN case, so the line
; falls to the numeric path and reports Type mismatch (ERR 13).
; Evidence: unary plus measured on both references, all ten rows agree.

; Evidence: scratchpad/uplus_probe.py.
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
                jp      evabs_esc           ; int $8000: the true value is +32768,
                                            ; which escapes int16 -> promote to a
                                            ; double, as ABS(-32768%), -32768\-1 and
                                            ; -32768*-1 do
                                            ; (measured: docs/fixpoint8000-msx1-sweep.md §4.6)
evfn_flt:
                pop     af
                jp      flt_neg             ; float: the sign lives in FAC, and DE's
                                            ; int16 view is already 0-operand

ev_f_paren:
                inc     ix                  ; '('
                call    ev_logic            ; DE = inner value (full expression)
                call    ev_sp
                cp      ')'
                ; A missing ')' takes the checked deferred syntax error (FPERR=4)
                ; via ev_f_empty; the bare ERRMARK ev_f_err is read by nothing on
                ; this path, so `A=(1+2` would complete silently.
                ; (docs/spec-basic-evferr.md; both references say Syntax error.)
                jp      nz,ev_f_empty
                inc     ix
                ret

; --- ev_f_ff: a $FF-prefixed function token (PEEK / VPEEK / INP ...) --------
; All take a single parenthesised expression and differ only in how the
; argument is used. We parse "( <expr> )" once, then read from RAM (PEEK), VRAM
; (VPEEK), a Z80 port (INP), etc. The second token byte selects the read.
ev_f_ff:
                inc     ix                  ; skip the $FF prefix
                ld      a,(ix+0)            ; the function selector byte
                ; Every $FF function here except CVI/CVS/CVD/FRE/POS/LPOS takes one
                ; parenthesised numeric argument, so membership is a set test:
                ; scan the selector table with cpir. cpir preserves A, and neither
                ; HL nor BC is live here (ev_ff_arg's first act is `ld c,a`).
                cp      CVI_TOKEN           ; $A8 -> CVI (STRING arg: not in the set)
                jp      z,ev_ff_cvi
                cp      CVS_TOKEN           ; $A9 -> CVS (same STRING-arg body,
                jp      z,ev_ff_cvs         ; 4 bytes instead of 2)
                cp      CVD_TOKEN           ; $AA -> CVD (ditto, 8 bytes)
                jp      z,ev_ff_cvd
                cp      FRE_TOKEN           ; $8F -> FRE (EITHER type: not in the set)
                jp      z,ev_ff_fre
                cp      POS_TOKEN           ; POS / LPOS take a dummy of EITHER type
                jp      z,ev_ff_posany      ; too, so they leave the numeric set
                cp      LPOS_TOKEN
                jp      z,ev_ff_posany
                ld      hl,ev_ff_argtab
                ld      bc,ev_ff_argtab_len
                cpir
                jr      z,ev_ff_arg
                jp      ev_ff_mathconv      ; ABS/SGN/INT/FIX/CINT/CSNG/CDBL, else
                                            ; LEN/ASC/VAL (string->number), else ev_f_err
; ev_ff_argtab (+ ev_ff_argtab_len): pure data in basic/islands.asm.
ev_ff_arg:
                ld      c,a                 ; C = selector (survives the parse)
                call    ixsp_paren_req
                ; Evidence: the Syntax error measured on the VG-8020 for PEEK / VPEEK / INP / EOF / LOF alike.
                ; A missing argument list (`PRINT PEEK`, `PEEK 100`) must raise a
                ; Syntax error: ev_f_empty defers it so the statement's
                ; check_expr_errors aborts.
ev_ff_arg_in:                               ; VARPTR(#n) joins here with IX on the
                                            ; `#` and C = VARPTR_TOKEN
                inc     ix
                push    bc                  ; guard the selector across the eval
                call    ev_logic            ; DE = argument (full expression)
                pop     bc
                call    evsp_close
                inc     ix
                ; Checked int coercion for PEEK/INP (address domain) and VPEEK
                ; (VRAM 0..16383): the argument's FAC/FACTYP is still its own type
                ; here (flt_int_result below forces int), so re-coerce it checked
                ; and abort inline on an out-of-domain argument. This must not
                ; defer: the reference overflows at the function even where no
                ; statement-boundary FPERR check runs (FOR bounds -> ERR 6).
                ; fac_to_int_addr/_strict clobber C, so the selector is guarded for
                ; the read dispatch (abort paths leave BC on the stack; SAVSTK
                ; resets SP). EOF/LOF/DSKF keep their own channel handling.
                push    bc
                ld      a,c
                cp      VPEEK_TOKEN
                jr      z,ev_ff_ckvram
                cp      INP_TOKEN
                jr      z,ev_ff_ckaddr
                cp      PEEK_TOKEN
                jr      z,ev_ff_ckaddr
    IF I1_RESIDENT
                ; STICK/STRIG/PDL/PAD: the device index is a small non-negative
                ; byte, so get_byte_arg is the right checked coercion (truncate
                ; toward zero, ERR 6 outside int16, ERR 5 if negative or >255);
                ; only the per-function bound is left to test: STICK 0..2,
                ; STRIG 0..4, PDL 1..12, PAD 0..7.
                cp      STICK_TOKEN
                jr      z,ev_ff_ckstick
                cp      STRIG_TOKEN
                jr      z,ev_ff_ckstrig
    IF I2_RESIDENT
                cp      PDL_TOKEN
                jr      z,ev_ff_ckpdl
                cp      PAD_TOKEN
                jr      z,ev_ff_ckpad
    ENDIF
                jr      ev_ff_ckdone        ; PEEK/VPEEK/INP/EOF/LOF/DSKF: no byte domain
ev_ff_ckstrig:
                call    get_byte_arg        ; A = E = index (D = 0)
                cp      5                   ; STRIG: 0..4
                jr      ev_ff_ckdom
ev_ff_ckstick:
                call    get_byte_arg
                cp      3                   ; STICK: 0..2
                jr      ev_ff_ckdom
    IF I2_RESIDENT
ev_ff_ckpad:
                call    get_byte_arg
                cp      8                   ; PAD: 0..7
                jr      ev_ff_ckdom
ev_ff_ckpdl:
                call    get_byte_arg
                ; PDL's domain excludes 0, but a string argument coerces to 0 with
                ; a deferred error pending, and the reference reports that one
                ; (ERR 13), so the ERR 5 domain check must not preempt it. Any
                ; pending code qualifies (`PDL(1/0)` has the same shape).
                ; STICK/STRIG/PAD accept 0, so their deferred fault surfaces alone.
                ld      a,(FPERR)
                or      a
                jr      nz,ev_ff_ckdone
                ld      a,e                 ; the byte get_byte_arg left in E
                dec     a                   ; PDL 1..12 -> 0..11 (0 -> $FF -> illegal)
                cp      12
    ENDIF
ev_ff_ckdom:
                jp      nc,gb_illegal       ; -> ERR 5 illegal function call
                jr      ev_ff_ckdone
    ELSE
                jr      ev_ff_ckdone
    ENDIF
ev_ff_ckaddr:                             ; PEEK/INP: address domain, Overflow beyond
                call    fac_to_int_addr     ; DE=checked addr; FPERR=1 outside 0..65535 wrap
                call    check_fperr_only    ; -> ERR 6 (aborts; else returns clean)
                jr      ev_ff_ckdone
ev_ff_ckvram:                               ; VPEEK: VRAM 0..16383 (the shared get_vram_arg
                call    get_vram_arg        ; leaf, as VPOKE:
                                            ; DE=checked addr; ERR 6 >int16 / ERR 5 outside)
ev_ff_ckdone:
                pop     bc                  ; C = selector restored for the read dispatch
                call    flt_int_result      ; the function returns an int even if its
                ld      a,c                 ; dispatch on the selector
                cp      VARPTR_TOKEN        ; VARPTR(#n), which joined at ev_ff_arg_in
                jp      z,ev_ff_varptrch    ; with this selector. First in the chain:
                                            ; LOF's `jr` below has no slack, so no
                                            ; byte may sit between it and its target
                cp      VPEEK_TOKEN
                jr      z,ev_ff_vpeek
                cp      INP_TOKEN
                jr      z,ev_ff_inp
                cp      EOF_TOKEN
                jp      z,ev_ff_eof         ; `jp`: the $4EF8 pin pad between grows with
                                            ; every byte saved ahead of it
                cp      LOF_TOKEN
                jp      z,ev_ff_lof         ; `jp`: the LOC test below sits between
                                            ; this and its target, and the $4EF8 pin
                                            ; moves the layout (`jr` was refused as
                                            ; out of range)
                cp      LOC_TOKEN
                jp      z,ev_ff_loc         ; `jp`: ev_ff_loc's body sits past jr range,
                                            ; as ev_ff_dskf below
                cp      DSKF_TOKEN
                ; The dispatch rows below push ev_ff_dskf out of jr range.
                jp      z,ev_ff_dskf
    IF I1_RESIDENT
                cp      STICK_TOKEN
                jr      z,ev_ff_stick
                cp      STRIG_TOKEN
                jr      z,ev_ff_strig
    ENDIF
    IF I2_RESIDENT
                ; PDL/PAD bodies live at the ev_f_ff tail (after CVI), reached by jp.
                cp      PDL_TOKEN
                jp      z,ev_ff_pdl
                cp      PAD_TOKEN
                jp      z,ev_ff_pad
    ENDIF
                ; PEEK: read one byte of RAM at the address in DE.
                ex      de,hl               ; HL = address
                ld      e,(hl)              ; read one byte
                ld      d,0                 ; PEEK yields 0..255
                ret
ev_ff_posany:
                ; The dummy is evaluated but its TYPE is not checked: POS("A"),
                ; POS(A$) and LPOS("A") answer like POS(0), while an error inside
                ; the argument (POS(1/0), POS(CHR$(300))) still raises. FRE's
                ; shape: try a string, else re-read the same text as numeric.
                ; Evidence: measured on the VG-8020.
                ld      c,a                 ; C = selector
                push    bc
                call    ixsp_open           ; '(' required (bare POS -> 2)
                push    ix                  ; guard the cursor for the numeric retry
                call    str_eval_ix         ; a STRING argument?
                jr      nc,epa_num
                pop     ix                  ; drop the guard; take str_eval's cursor
                push    hl
                pop     ix
                jr      epa_close
epa_num:
                pop     ix                  ; the same text, as a number (DISCARDED)
                call    ev_logic
epa_close:
                call    evsp_close
                inc     ix
                pop     bc
                ld      a,c
                cp      POS_TOKEN
                jr      nz,ev_ff_lpos
ev_ff_pos:                                 ; POS(n): the cursor COLUMN, 0-based.
                ; The argument is a true dummy, not a selector: POS(-1) must not
                ; raise, so POS is absent from the ev_ff_ck* chain on purpose.
                ; The parentheses are still required (ev_ff_arg's missing-'(' path).
                ; The source is BASIC's print column TTYPOS, not the screen
                ; cursor: CLS and SCREEN home the cursor and leave TTYPOS alone;
                ; WIDTH resets it (measured on the VG-8020).
                ; Evidence: scratchpad/screencsr_measure.out.
                ld      a,(TTYPOS)          ; 0-based already
                jr      ev_ret_e            ; DE = A (0..255)
ev_ff_lpos:                                 ; LPOS(n): the PRINTER column, 0-based.
                ; Evidence: docs/lptverb-msx1-characterization.md §3 (each rule re-measured, not inherited).
                ; As POS: the argument is parsed and discarded, LPOS is absent
                ; from the ev_ff_ck* domain chain on purpose (`LPOS(-1)` must not
                ; raise), and the parentheses are required.
                ;
                ; The source is LPTPOS, not CSRX. On a fresh machine both columns
                ; are 0, so only a row that moves the printer column tells a
                ; correct body from a copy of ev_ff_pos.
                ;
                ; No `dec a`: LPTPOS is already 0-based, where CSRX is 1-based.
                ld      a,(LPTPOS)
                jr      ev_ret_e            ; DE = A (0..255)
ev_ff_vpeek:                                ; VPEEK: read one byte of VRAM (DE = addr)
                ex      de,hl               ; HL = VRAM address (RDVRM wants it here)
                call    RDVRM               ; A = VRAM[HL]; makes no register guarantees
                jr      ev_ret_e            ; DE = A (0..255)
    IF I1_RESIDENT
; --- STICK(n) / STRIG(n): input devices ------------------------------
; Evidence: docs/spec-basic-input-devices.md §5/§6; the behaviour matches the VG-8020 measurement.
; Thin wrappers over the published BIOS entries GTSTCK / GTTRIG. Entered with
; E = the already-range-checked device index.
;
; Both entries are documented "Registers: All", so the token cursor IX is
; guarded across the call (keeps this BIOS-agnostic).
;
; Evidence: docs/spec-traps-t2-strig.md §4.
; DI/EI: reading triggers 1..4 latches PSG register 15 and then reads 14, and the
; VBLANK ISR calls GTTRIG too (the STRIG event poll). A frame interrupt between
; this call's latch and its read would be answered by the ISR's own selection.
; The BIOS read is short, so the interrupt-off window is tiny.
ev_ff_stick:                                ; STICK(n): 0 = centred, else 1..8 clockwise
                ld      a,e                 ; A = device (0 cursor keys, 1/2 ports)
                push    ix
                di
                call    GTSTCK
                ei
                pop     ix
                jr      ev_ret_e            ; DE = A (0..255) -- direction is 0..8, never negative
ev_ff_strig:                                ; STRIG(n): 0 not pressed, -1 pressed
                ld      a,e                 ; A = trigger (0 space, 1..4 buttons)
                push    ix
                di
                call    GTTRIG
                ei
                pop     ix
                ld      e,a                 ; BIOS returns $00 / $FF, and copying it
                ld      d,a                 ; into BOTH halves yields 0 / -1 ($FFFF)
                ret                         ; -- the BASIC truth convention, free
    ENDIF
ev_ff_inp:                                  ; INP: read one Z80 port (DE = port)
                ld      b,d
                ld      c,e                 ; BC = port (in (a),(c) reads from BC)
                in      a,(c)               ; A = port input
ev_ret_e:                                   ; the shared `DE = A` return
                ld      e,a
                ld      d,0                 ; INP yields 0..255
                ret
    IF BASICINT_PINS
; Fixed entry $4EF8: some machine-code programs `ret` into this address of the
; reference's BIOS area and rely on its behaviour: one stack word taken, DE and HL
; swapped, A = NOT(A - C) with SUB-then-CPL flags, BC / IX / IY kept, no work-area
; cell written (measured black-box on the VG-8020).
; Evidence: scratchpad/biosint2_probe.py.
                ds      $4EF8 - $, $00
basicint_4ef8:
                ex      de,hl
                sub     c
                cpl
                ret
    ENDIF
ev_ff_eof:                                  ; EOF(n): -1 at end of the input file n
                ; Make channel n (DE = arg) the live one, then ask disk.rom whether
                ; its next byte is the end (fat_io_eof, H_CHIN op 2). fch_select is a
                ; store and a table read (no context switch), and fat_io_eof guards
                ; IX -- the evaluator's token cursor; HL/BC/A are clobbered (the
                ; factor caller tolerates that, like PEEK). A bad channel number is
                ; a function error.
                call    fch_check           ; 5 / 59 / 52. `EOF(0)` is channel 0,
                                            ; which fch_check sends to
                                            ; err_notopen_raise (59) before the
                                            ; class test below runs
                call    fch_mode_class      ; device/cassette channels have no length
                ; An open device channel is a function-domain error, not a syntax
                ; one: `OPEN"CRT:"FOR OUTPUT AS#1:A=EOF(1)` is ERR 5. ev_f_ifc is
                ; the deferred FPERR=3 -> ERR 5 idiom.
                ; A tape opened FOR INPUT answers EOF on the CF-3300 (0, 0, then -1 after the
                ; last line). So every non-disk channel goes to the seqio tenant's
                ; op 6 with its mode in H: a CAS: input channel peeks the tape,
                ; any other keeps ev_f_ifc's answer (the tenant sets the same
                ; deferred FPERR=3, first error wins, and EOF reads 0). Never
                ; fch_select one: a cassette channel owns no FCB row for disk.rom
                ; to read.
                ; Evidence: scratchpad/eofcas_run.out.
                jr      nc,eof_dev
                ; A disk channel answers EOF only when it is open FOR INPUT:
                ; OUTPUT, APPEND and RANDOM are Bad file mode (61), trappable (CF-3300).
                ; A = FCH_MODES[E] (fch_mode_class), INPUT = 1. INPUT$'s own 61
                ; raise is the tail.
                ; Evidence: scratchpad/eofmode_run.out.
                dec     a
                jp      nz,sid_badmode
                call    fch_select_e
                call    fat_io_eof         ; CF = at the end -- Ctrl-Z NEXT counts.
                                            ; Only mode 1 gets here (the 61 above)
eof_answer:
                sbc     a,a
                inc     a                   ; Z iff at the end
                ld      de,0
                ret     nz                  ; bytes remain -> not EOF -> 0
                dec     de                  ; all delivered -> EOF -> -1 ($FFFF)
                ret
ev_ff_lof:                                  ; LOF(n): length of open input file n
                ; The size comes from disk.rom, which answers it from the channel's
                ; FCB row (H_CHIN op 6: the size, +16..19) in DE:HL, every disk
                ; mode alike.
                ; Evidence: measured on the CF-3300 (LOF is a double: PUT#1,300 then LOF(1) prints 76800).
                ; The result is a DOUBLE carrying the whole 32-bit size, not its low
                ; 16 bits: a 65280-byte file must read 65280 rather than -256, and
                ; LOF(1)/7 prints 14 significant digits. The dispatcher's
                ; flt_int_result already set FACTYP=2 and this tail overrides it:
                ; publish a float, refresh DE via flt_to_int16, as every ev_f_*
                ; factor does.
                ; Evidence: scratchpad/loftype_probe.py.
                call    fch_check           ; 5 / 59 / 52 -- see ev_ff_eof above,
                                            ; including why channel 0 never
                                            ; reaches the class test
ev_ff_lof_checked:                          ; LOC joins here for a sequential channel
                ld      c,6                 ; H_CHIN op 6: LOF
ev_ff_field:                                ; C = the H_CHIN op to answer
                call    fch_mode_class      ; device/cassette channels have no length
                jp      nc,ev_f_ifc         ; ERR 5, as ev_ff_eof above
                ld      a,e                 ; (fch_mode_class keeps C)
                ld      (FCH_ACTIVE),a      ; the channel live: disk.rom reads it -- and
                                            ; it STAYS live, so
                                            ; `INPUT #1,A$(LOF(2))` still meets #2
                ld      a,c
                call    din_call            ; DE:HL = the value, unsigned 32-bit;
                                            ; IX kept
                ld      a,h
                or      l
                or      d
                or      e
                jr      nz,lof_nz
                jp      ecpst_fac0          ; 0: the int 0 flt_int_result already typed
                                            ; (A is 0 here)
lof_nz:
                ; The digit work is the SUBROM_IDX_LOFU32 tenant (sub/lofu32.asm);
                ; only the call, the pack and the tail stay here. DE:HL ride into
                ; it untouched (sr_inl0 parks HL, subrom_call and CALSLT pass both).
                ; IX is the evaluator's token pointer here, but subrom_call takes
                ; the entry address in IX and CALSLT clobbers it, so it is saved
                ; across the call or the evaluator would resume parsing inside the
                ; sub-ROM table.
                push    ix
                call    sr_inl1             ; ARGA := the size, unpacked; CF=1 iff
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_LOFU32) ; page 1
                pop     ix                  ;   the sub-ROM is absent (flags survive)
                jp      c,subrom_absent_error ; reduced build w/o sub-ROM, as evmc_sqr
                call    arga_pack_fac       ; ARGA -> FAC as a double (14 digits, exact)
                jp      fac_dbl_int16       ; FACTYP := 8, then refresh DE: the silent
                                            ; address-domain contract every ev_f_* tail
                                            ; keeps

ev_ff_loc:                                  ; LOC(n)
                ; Evidence: measured on the CF-3300 (RANDOM: last GET/PUT record; sequential: the file size).
                ; On a RANDOM channel LOC is the record number of the last GET/PUT;
                ; on a SEQUENTIAL channel it is constant at the file size, i.e.
                ; LOF's value. So mode 4 (RANDOM) reads the row's random record
                ; (op 8); any other open mode falls into ev_ff_lof below. Same
                ; channel checks as LOF; the closed/device faces are LOF's.
                ; Evidence: scratchpad/loc_probe.py.
                call    fch_check           ; 5 / 59 / 52, as LOF
                call    fch_modes_ptr       ; HL = &FCH_MODES[E]
                ld      a,(hl)
                cp      4                   ; RANDOM (basic/files.asm: mode = 4)
                jr      z,loc_op            ; op 8 too, below
                ; A disk OUTPUT/APPEND channel (DOUT_MODE) has its own FCB, and LOC
                ; is its random record (bytes in whole records written), which is
                ; not LOF on an APPEND channel (6 B file: LOF 6, LOC 0). disk.rom
                ; reads it from the FCB (H_CHIN op 8, +33..35).
                ; Evidence: scratchpad/applof_run.out.
                cp      DOUT_MODE
                jr      nz,ev_ff_lof_checked ; sequential/device: LOC == LOF
                ; RANDOM joins here. Its LOC is the row's random record too
                ; (+33..34), read UNSIGNED so record 65535 (`PUT #1,-1`) prints
                ; 65535, not -1. LOC is a double at every value, as lof_nz makes it.
loc_op:
                ld      c,8                 ; H_CHIN op 8: LOC
                jr      ev_ff_field
; --- ev_ff_varptrch: VARPTR(#n) -- the address of channel n's FCB ------------
; Answers the address of the channel's 265 B FCB (9 header + the 256 B record),
; strided 265 apart, which is fch_ctx_addr's answer (the base is
; machine-specific, as the variable form's is).
; The channel takes the verbs' one rule (fch_check: 5 / 59 / 52, as on both references). An unopened
; channel answers its address: no mode test.
; fch_ctx_addr is a CALSLT and IX is the evaluator's token cursor, so IX is saved
; across it (as in lof_nz).
ev_ff_varptrch:
                call    fch_check_d         ; 5; Z on #0 -- FCB #0 is an
                call    nz,fch_check_nz     ; address too, so
                                            ; only #1.. take the 52 range test
                push    ix
                call    fch_ctx_g           ; HL = channel A's block (fch_ctx_addr
                                            ; behind stk_room; a refusal reads 0
                                            ; with ERR 7 deferred)
                pop     ix
                ex      de,hl               ; DE = the address; FACTYP is already
                ret                         ; int (ev_ff_ckdone's flt_int_result)
eof_dev:                                    ; A = FCH_MODES[E], not disk.
                                            ; Past LOC on purpose: LOF's dispatch
                                            ; `jr` has no slack for a byte before it
                ; The tape is the seqio tenant's only job (a disk INPUT channel's
                ; EOF crosses to disk.rom), so its crossing is inlined here.
                ; H = the mode is the tenant's whole input.
                ld      h,a
                push    ix                  ; IX: the evaluator's token cursor
                call    sc_inl1
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_SEQIO)
                pop     ix
                ; The tenant defers ERR 5 for a non-tape device (FPERR 3), but the
                ; VG-8020 raises it at once (`A=EOF(1)+USR(0)` on CRT: / LPT:
                ; never runs the USR), so it is raised here after the tenant.
                ; Evidence: scratchpad/deferr5_run.out.
                ld      a,(FPERR)
                cp      3
                jp      z,raise_now
                ld      a,(SEQ_EOF)
                rra                         ; CF = at the end (tape); 0 otherwise
                jr      eof_answer

; fch_mode_class -- the shared channel-mode classifier. A = FCH_MODES[E]; raises
; ERR 59 "file not open" if that is 0; CF set if E is a disk file channel
; (FCH_MODES[E] < LPT_MODE), CF clear if it is a length-less device channel
; (LPT/CRT/CAS, mode >= LPT_MODE). Preserves E + IX (no CALSLT); clobbers A/HL.
; FCH_MODES[0] is unused/0, so channel 0 would raise 59 here, but every caller
; has already rejected it through fch_check.
;
; Callers:
;   * ev_ff_eof / ev_ff_lof (below): CF clear -> function error, so EOF()/LOF()
;     reject device+cassette channels (which own no FCB row: disk.rom's H_CHIN
;     ops must never be asked about one).
;   * ex_print's `PRINT #n` arm (basic/print.asm) and input_common's `#n` arm
;     (basic/files.asm, INPUT# and LINE INPUT#): they ignore CF and dispatch on
;     A themselves, but want the `or a` raise, so a not-open channel gives a
;     trappable ERR 59.
; Evidence: docs/spec-basic-chan-notopen-err59.md; measured on the CF-3300
; (a never-opened channel raises 59 and traps).
; It is sited here, beside EOF/LOF.
fch_mode_class:
                ld      a,e
                call    fch_modes_ptr       ; HL = &FCH_MODES[E] (basic/files.asm)
                ld      a,(hl)              ; A = FCH_MODES[E]
                or      a                   ; 0 = the channel is NOT OPEN.
                jp      z,err_notopen_raise ; -> ERR 59 "file not open" (trappable
                                            ; into an armed handler)
                cp      LPT_MODE
                ret                         ; CF set (A<LPT_MODE) = disk file channel
ev_ff_dskf:                                 ; DSKF(d): free clusters on the drive
                jp      ev_dskf_body        ; (basic/files.asm)
ev_ff_cvs:      ld      c,4
                jr      ev_ff_cv
ev_ff_cvd:      ld      c,8
                jr      ev_ff_cv
ev_ff_cvi:      ld      c,2                 ; CVI(s$): integer from s$'s first 2 bytes
ev_ff_cv:
                ; CVI/CVS/CVD take a STRING argument, so they cannot use
                ; ev_ff_arg's numeric ev_xor. Parse "( <string> )" by bridging the
                ; IX token cursor to the HL-based str_eval and back, then convert
                ; the resulting descriptor's bytes. (IX is reloaded from str_eval's
                ; advanced HL, so an inner eval clobbering IX is harmless.) Entered
                ; with IX on the selector byte, C = the width (2/4/8).
                call    ixsp_open
                                           ; a missing '(' defers a syntax error
                ; `CVI()` needs no test of its own: cvi_tmm evaluates the operand
                ; first, so `eval` meets the `)` and raises the syntax error itself,
                ; and first-error-wins keeps it.
                push    bc                  ; C (the width) across the operand eval
                call    str_eval_ix         ; STRPTR -> [len][bytes]; HL advanced; CF=ok
                pop     bc
                ; str_eval CALSLTs and can exit NC with garbage IX on a nested
                ; malformed string fn (CVI(LEFT$("AB")) -> silent 0) or a non-string
                ; argument, so defer rather than unwinding mid-expression. The two
                ; causes differ: `CVI(5)` is Type mismatch, `CVI(LEFT$("AB"))` is
                ; Syntax error. First-error-wins separates them: a nested malformed
                ; string fn has already set FPERR=4 and keeps it, while a plain
                ; non-string argument arrives with FPERR clean and gets 13.
                jr      nc,cvi_tmm
                push    hl
                pop     ix                  ; IX = cursor past the string operand
                call    evsp_close
                inc     ix
                ; --- CVI/CVS/CVD belong to the DISK ROM ---------------------
                ; Evidence: docs/spec-basic-nodisk.md §9.
                ; Sited after the operand and the `)` so a malformed call reports
                ; its own syntax error first.
                ; IX is the token cursor and the call crosses slots: CALSLT is
                ; documented to affect IX, and the unclaimed path is a bare `ret`
                ; that would hide it until a disk was present.
                ; The conversion is behind the hook: `hk_cv` (disk/kernel.asm)
                ; does the work and main only reads the result out of RAM, so a
                ; foreign disk ROM that claims H_CVI computes the answer itself.
                ; The checks run first so the body pointer can cross in RAM; the
                ; reorder is unobservable, since both the too-short check and the
                ; unclaimed gate raise ERR 5. The check precedes pu_deref_body
                ; turning the descriptor into a body.
                ld      hl,(STRPTR)
                ld      a,(hl)              ; descriptor length
                cp      c                   ; fewer bytes than the width -> deferred
                jp      c,ev_f_ifc          ; ERR 5
                ; Nothing is marshalled through STRSCR here: MKI$/MKS$/MKD$ stage
                ; their result there, so staging the body pointer in it would
                ; overwrite the string being converted (`CVI(MKI$(258))`).
                ; The body derefs STRPTR itself: it is the evaluator's descriptor
                ; pointer, already in RAM, and `pu_deref_body` is in the low
                ; region, callable from disk.rom by absolute address.
                ld      a,c
                ld      (FACTYP),a          ; the width IS the FACTYP code, so this
                                            ; is both how the width crosses AND the
                                            ; final type for the float arms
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
                ld      de,ev_cv_back       ; call THROUGH HL: the cell is
                push    de                  ; `F7 <slot> <lo> <hi> C9`, so its own
                or      a                   ; `ret` lands here; unclaimed it is a
                                            ; bare `ret` and lands here at once
                ; HL = the CVI / CVS / CVD hook cell, by width
                ; z80flow: targets H_CVI H_CVS H_CVD
                jp      (hl)
ev_cv_back:
                pop     bc
                pop     ix
                jp      nc,ev_f_ifc         ; no disk ROM -> Illegal function call
                ; The body ran in disk.rom and converted everything: for width 2 the
                ; two bytes are in FAC and FACTYP is 2; for 4/8 the packed value is
                ; in FAC with FACTYP already the width. No second table is needed on
                ; either side of the call, and no flt_int_result, which would only
                ; set FACTYP := 2 (the body sets FACTYP itself).
                bit     1,c                 ; C = 2 (CVI) has bit 1; 4 / 8 do not
                jp      z,flt_to_int16      ; float: tail, sets DE, returns to OUR caller
                ld      de,(FAC)            ; the int the body produced (LE)
                ret

; --- cvi_tmm: CVI's non-string decline, with the operand's own fault first ----
; Evaluate the operand, THEN defer the type mismatch: first-error-wins only splits
; `CVI(5)` from a nested fault when the inner thing already set FPERR, and
; `CVI(0*(1/0)+1)` sets nothing (`str_eval` declines without evaluating), so
; deferring first would arm the mismatch and never raise the division by zero.
; No double evaluation: nothing re-drives the operand after this point. `esa_tmm`
; wants HL on the operand; IX is still there because `str_eval_ix` copies IX to HL
; and never writes IX.
cvi_tmm:
                push    ix
                pop     hl                  ; HL = the operand cursor, unadvanced
                jp      esa_tmm             ; `call eval` + `jp ev_f_tmm`, shared

; --- FRE(n) / FRE(s$): free memory -----------------------------------
; Evidence: docs/spec-basic-binfre.md §4; measured on the VG-8020.
; The numeric argument is a dummy (FRE(0), FRE(1), FRE(-1) agree), and the string
; form is selected by the argument's TYPE, never its content (FRE(""),
; FRE("ABCDE") and FRE(A$) agree). Parentheses are required; bare FRE, FRE() and
; FRE(0,0) are Syntax errors.
;
; So the argument is accepted in EITHER type and then discarded, which is why
; this cannot join ev_ff_argtab (numeric-only) and cannot be shaped like CVI
; (string-only): it is a str_eval attempt with a numeric retry.
;
; Computed sub-side (op 15) because the array-region walk lives there. FRE(n)
; takes off what the VG-8020's evaluator holds open at this FRE (ev_fre_close -> fre_go,
; basic/main.asm).
ev_ff_fre:
                call    ixsp_open
                                           ; bare FRE -> deferred syntax error
                push    ix                  ; guard the cursor for the numeric retry:
                call    str_eval_ix         ; a STRING argument? (str_eval CALSLTs
                                            ; and can exit NC with GARBAGE IX --
                                            ; see CVI above)
                jr      nc,ev_fre_num       ; no -> re-read the same text as numeric
                pop     ix                  ; drop the guard; take str_eval's cursor
                push    hl
                pop     ix                  ; IX = past the string operand
    IF CLEARPOOL
                ld      c,15                ; op 15 = the STRING POOL's free bytes, in C
                                            ; (ev_fre_close's evsp_close is A / IX only;
                                            ;  and (ix+0) read clobber A)
    ENDIF
                jr      ev_fre_close
ev_fre_num:
                pop     ix                  ; restore the cursor str_eval consumed
                call    ev_logic            ; the ordinary numeric argument, DISCARDED
                                            ; (no domain check: FRE(-1) must not raise,
                                            ;  exactly as POS(-1) must not)
    IF CLEARPOOL
                ; The two forms answer different questions: FRE(s$) is the pool's
                ; free bytes and FRE(n) is the variable space below the pool floor.
                ld      c,17                ; op 17 = free VARIABLE space (in C)
    ENDIF
ev_fre_close:
                call    evsp_close
                inc     ix
                push    ix                  ; sh_go clobbers IX (the cursor)
    IF CLEARPOOL
                ld      a,c                 ; the op chosen above, in C -- which
                                            ; POOL to report is decided by the
                                            ; ARGUMENT'S TYPE, not here
                ; fre_go (basic/main.asm) is sh_go for FRE(s$) and sh_go plus the
                ; evaluator's stack depth for FRE(n); IX (one past FRE's `)`) is
                ; its mark.
                call    fre_go              ; HL = the free bytes
    ELSE
                ld      a,15                ; op = 15 (FREE_GAP)
                call    sh_go               ; HL = the free bytes
    ENDIF
                pop     ix
                call    flt_int_result      ; an int result even when the argument
                ex      de,hl               ;  was a float or a string (A only):
                ret                         ;  DE = the free bytes

; Entered only by label.
; Evidence: tools/pin_plan.py.
ctl_get:
                ld      a,(de)
                ld      l,a
                inc     de
                ld      a,(de)
                ld      h,a
                inc     de
                ret

    IF I2_RESIDENT
; --- PDL(n) / PAD(n): analog input devices ------------------------------
; Evidence: docs/spec-basic-input-devices.md §9.
; Thin wrappers over GTPDL ($00DE) / GTPAD ($00DB), which the zerobas-tape page-0
; patch supplies. Placed here at the ev_f_ff tail because inserting them among
; the other bodies would split forward jr's. Entered with E = the range-checked
; index. Both BIOS entries are documented "Registers: All", so IX (the evaluator's
; token cursor) is guarded across the call, as STICK/STRIG do; and because that
; contract does not promise E either, PAD saves the sub-function on the stack
; rather than re-reading E after the call.
ev_ff_pdl:                                  ; PDL(n): 0..255 paddle dial position
                ld      a,e                 ; A = paddle 1..12
                push    ix
                call    GTPDL
                pop     ix
                jp      ev_ret_e            ; DE = A (0..255), never negative
ev_ff_pad:                                  ; PAD(n): touch panel read
                ld      a,e
                and     3                   ; sub-function (before the call may clobber E)
                ld      c,a                 ; C = sub 0..3
                ld      a,e                 ; A = 4*device + sub (0..7)
                push    ix
                push    bc
                call    GTPAD
                pop     bc
                pop     ix
                ; The boolean sub-functions -- sense (0/4) and button (3/7) -- return
                ; $00/$FF, which BASIC widens to 0/-1 like STRIG (copy the byte into
                ; both halves). The coordinate sub-functions -- X (1/5), Y (2/6) --
                ; return 0..255 and zero-extend. So the widening is per sub-index.
                ld      e,a
                ld      d,a                 ; boolean widen: $FF -> -1, $00 -> 0
                ld      a,c
                cp      1
                jr      z,ev_ff_pad_coord   ; sub 1 = X
                cp      2
                jr      z,ev_ff_pad_coord   ; sub 2 = Y
                ret                         ; sub 0/3 boolean -> DE = $FFFF / $0000
ev_ff_pad_coord:
                ld      d,0                 ; zero-extend a coordinate (0..255)
                ret
    ENDIF

; =============================================================================
; Evidence: docs/spec-basic-math-pack.md §9.
; ABS/SGN/INT/FIX/CINT/CSNG/CDBL: thin wrappers over the resident page-0
; fp_*/widen_*/round_* primitives plus the fp_trunc leaf (float-arith.asm).
; =============================================================================
; --- ev_ff_mathconv: dispatch on the $FF-selector byte for ABS/SGN/INT/FIX/CINT/CSNG/CDBL/SQR/EXP/LOG ---
; Entered like ev_ff_strnum: IX on the selector byte, A = the selector. When
; nothing matches it falls into evmc_total_scan, then ev_ff_strnum (LEN/ASC/VAL),
; then ev_f_err.
ev_ff_mathconv:
                cp      ABS_TOKEN
                jp      z,evmc_abs
                cp      SGN_TOKEN
                jp      z,evmc_sgn
                cp      INT_TOKEN
                jp      z,evmc_int
                cp      FIX_TOKEN
                jp      z,evmc_fix
                cp      CINT_TOKEN
                jp      z,evmc_cint
                cp      CSNG_TOKEN
                jp      z,evmc_csng
                cp      CDBL_TOKEN
                jp      z,evmc_cdbl
                cp      SQR_TOKEN
                jp      z,evmc_sqr
                cp      EXP_TOKEN
                jp      z,evmc_exp
                cp      LOG_TOKEN
                jp      z,evmc_log
                ; ATN/SIN/COS/TAN/RND have no arm of their own; they fall into the table
                ; scan below. SQR/EXP/LOG keep theirs because each has its own domain
                ; check or magnitude disposition.

; --- evmc_total_scan: ATN/SIN/COS/TAN/RND, the five total sub-ROM math calls, table-driven ---
; Each is total over all x (no domain check, no error tail), so they share one
; body that differs only in the sub-ROM entry address. evmc_total_tab (db token,
; entry-low rows) stores only the entry's low byte; the high byte is the constant
; SUBROM_ENTRY_BASE_P1 >> 8, checked by the guard below.
;
; in: A = the $FF-selector byte.
; Evidence: tools/clone_scout.py.
EVMC_TOTAL_N    equ     5                   ; rows in evmc_total_tab
evmc_total_scan:
                ld      hl,evmc_total_tab
                ld      b,EVMC_TOTAL_N
evmc_ts_lp:
                cp      (hl)                ; selector == this row's token?
                inc     hl                  ; HL -> the row's entry-low byte
                jr      z,evmc_ts_hit
                inc     hl                  ; HL -> the next row's token
                djnz    evmc_ts_lp
                jp      ev_ff_strnum        ; not ours -> LEN/ASC/VAL, else ev_f_err
evmc_ts_hit:
                ld      l,(hl)              ; HL = SUBROM_ENTRY_BASE_P1 + 3*idx
                ld      h,SUBROM_ENTRY_BASE_P1 >> 8
                ; The prologue runs the whole expression evaluator, so no register
                ; survives it: guard the entry on the stack. push/pop leave the flags,
                ; so the prologue's Z still decides the `ret nz`; the pop must precede
                ; it, or the error exit would return into the entry address.
                ; HL = entry-low byte of the evmc_total_tab row the search stopped on
                ; z80flow: values HL evmc_total_tab 5 stride=2 offset=1 hi=$40
                push    hl
                call    evmc_prologue
                pop     hl
                ret     nz                  ; malformed/empty arg -> deferred syntax
                jp      evmc_dispatch

; evmc_total_tab (db token, entry-low rows) lives in basic/islands.asm.

; Guard: the table stores one byte per entry, so all five entries must share
; SUBROM_ENTRY_BASE_P1's 256-byte page. RND has the largest index, so checking it
; bounds the rest. On violation the db references an undefined symbol, forcing a
; named assembly error instead of a wrong dispatch address; emits nothing otherwise.
    IF ((SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_RND) >> 8) - (SUBROM_ENTRY_BASE_P1 >> 8)
                db      EVMC_TOTAL_TAB_ENTRIES_CROSS_A_256B_PAGE__STORE_FULL_ADDRESSES
    ENDIF

; --- ev_mc_arg: parse "( <numeric expr> )" from IX, positioned on the selector byte ---
; out: DE = the argument's int16 fast value, FAC/FACTYP = its real type. Unlike
; ev_ff_arg this does not force FACTYP:=2: each evmc_* picks its result type from
; the argument's. IX advanced past ')'. Clobbers as ev_xor.
ev_mc_arg:
                call    ixsp_paren_req     ; missing '(' -> deferred syntax error (FPERR=4)
                inc     ix
                call    ev_logic            ; DE = argument; FAC/FACTYP = its type
                call    evsp_close          ; unclosed `f(x` -> deferred syntax error
                inc     ix
                ret

; --- ev_mc_arg_checked: ev_mc_arg, then test for a pending deferred error ---
; Evidence: docs/spec-basic-malformed-call-syntax-error.md.
; Every evmc_* calls this and does `ret nz` at once. FPERR is nonzero iff the
; argument raised a deferred statement-abort: a missing '(' or ')', an empty
; argument (`SQR()` sets FPERR=4 in ev_f_empty yet ev_mc_arg returns normally), a
; type mismatch (`RND("A")`) or a nested hard error. The statement is then already
; aborted, so the body must not run: no domain/overflow check (it would overwrite
; FPERR=4 with the wrong message) and, for RND, no fp_rnd (it would advance the
; seed). The cell holds at most one code per statement, so a clean argument leaves
; it 0.
; out: Z iff no error pending. Clobbers only A (every evmc_* reloads it); DE/FAC/
; FACTYP as ev_mc_arg.
ev_mc_arg_checked:
                call    ev_mc_arg
                ld      a,(FPERR)
                or      a
                ret                         ; Z iff no deferred error is pending

; --- evconv_pack_same_type: pack ARGA into FAC, keeping FACTYP ---
; ARGA is already truncated by the caller (exact, no guard-digit rounding pending).
; FACTYP stays 4 (single) or 8 (double); callers handle FACTYP==2 before this.
; Refreshes DE via flt_to_int16 (silent address-domain conversion). Shared by
; evmc_int/evmc_fix. Clobbers A, B, C, D, E, H, L.
evconv_pack_same_type:
                call    arga_dig_iszero
                jr      z,ecpst_zero
                ld      a,(FACTYP)
                cp      8
                jr      z,ecpst_dbl
                call    arga_pack_single
                jp      flt_to_int16
ecpst_dbl:
                call    arga_pack_fac
                jp      flt_to_int16
ecpst_zero:                                 ; shared tail: FAC := float zero, DE = 0
                xor     a                   ; entered from var_load_fac (unset float)
ecpst_fac0:                                 ; entered from ev_f_lof's zero arm, A already 0
                ld      (FAC),a
                jp      ret_de0


; --- evmc_arg_int: the math-verb argument gate, and "is it already an int?" ---
; Shared opening of ABS, SGN, INT and FIX. It cannot be a plain subroutine in the
; obvious form: a `ret nz` inside a helper would return from the helper, not the
; verb, and the final `cp 2` leaves a Z flag that the four callers branch on
; differently. So a malformed argument is reported in CARRY and each caller keeps
; its own `ret c`.
;   out: CF set = malformed argument (the caller returns);
;        CF clear, Z = the argument is already an int16 (FACTYP == 2).
evmc_arg_int:
                call    ev_mc_arg_checked   ; deferred-error gate
                jr      nz,eai_bad          ; malformed/empty -> deferred syntax error
                jp      factyp_is2  ; CF clear; Z = already an int
eai_bad:
                scf
                ret

; --- evmc_abs: ABS(x) -> |x|, same FACTYP as x ---
; Int path: magnitude, except -32768 escapes int16 and promotes to double
; +32768.0. Float path: clear FAC's sign bit in place (0's is already clear) and
; refresh DE; FACTYP untouched.
evmc_abs:
                call    evmc_arg_int
                ret     c                   ; malformed -> deferred
                jr      nz,evabs_float
                ld      a,d
                cp      $80
                jr      nz,evabs_noesc
                ld      a,e
                or      a
                jr      nz,evabs_noesc
                ; DE == -32768: escapes int16 -> promote to double +32768.0
evabs_esc:
                ; Shared tail "result is +32768 as a float": ABS(-32768), ev_f_neg's
                ; unary minus, and the signed divide -32768\-1 in basic/float-arith.asm
                ; all overflow int16 positive.
flt_ret_32768:
                ld      hl,ARGA
                xor     a
                ld      de,32768
                call    widen_uint_to
                jp      round_and_finalize
evabs_noesc:
                ex      de,hl
                call    abs16
                ex      de,hl
                ret
evabs_float:
                ld      a,(FAC)
                or      a
                ret     z                   ; zero: nothing to clear, DE already 0
                and     $7F
                ld      (FAC),a
                jp      flt_to_int16        ; tail call: DE refreshed; FACTYP untouched

; --- evmc_sgn: SGN(x) -> -1/0/+1, always int (FACTYP:=2) ---
evmc_sgn:
                call    evmc_arg_int
                ret     c                   ; malformed -> deferred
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
                jr      evsgn_settype
evsgn_pos:
                ld      de,1
                jr      evsgn_settype
evsgn_zero:
                ld      de,0
evsgn_settype:
                jp      set_factyp2

; --- evmc_int: INT(x) -> floor toward -infinity, same FACTYP as x ---
; fp_trunc truncates toward 0; if a fraction was dropped and x was negative, one
; more subtraction of 1 makes it a floor.
evmc_int:
                call    evmc_arg_int
                ret     c                   ; malformed -> deferred
                ret     z                   ; already int: INT(x)=x
                call    arga_widen
                call    fp_trunc            ; CF set iff a fraction was dropped
                jr      nc,evmc_int_pack
                ld      a,(ARGA+FPNUM_SIGN)
                or      a
                jr      z,evmc_int_pack     ; positive: truncate == floor already
                jr      evmc_sub1           ; negative + fraction dropped: floor = trunc-1
evmc_int_pack:
                jp      evconv_pack_same_type

; --- evmc_fix: FIX(x) -> truncate toward 0, same FACTYP as x ---
; Never needs INT's adjustment.
evmc_fix:
                call    evmc_arg_int
                ret     c                   ; malformed -> deferred
                ret     z
                call    arga_widen
                call    fp_trunc            ; CF ignored -- FIX never adjusts
                jp      evconv_pack_same_type

; --- evmc_sub1: ARGA (INT's truncated result) -= 1, preserving FACTYP ---
; fp_sub always packs a double, so a single operand is re-rounded to single by
; round_single_and_pack; that is exact, since ARGA holds only integer digits
; (guard digit 0). A double operand keeps fp_sub's result. Clobbers as fp_sub +
; round_single_and_pack.
evmc_sub1:
                ld      a,(FACTYP)
                ld      (MC_TYPE),a
                ld      hl,ARGB
                xor     a
                ld      de,1
                call    widen_uint_to       ; ARGB := +1 (exact int widen)
                call    fp_sub              ; ARGA/FAC := ARGA - 1 (FACTYP forced to 8)
                ld      a,(MC_TYPE)
                cp      8
                ret     z                   ; was already double: fp_sub's result stands
                jp      round_single_and_pack  ; re-round the exact ARGA to single (tail)

; --- evmc_cint: CINT(x) -> int16, domain -32768..32767 else Overflow ---
; The VG-8020 does not round CINT: it truncates toward 0 (cint(2.9)=2,
; cint(32767.6)=32767, cint(-32768.6)=-32768). That is the strict int16
; conversion the operands of \, MOD, AND, OR, XOR and NOT already use, so
; fac_to_int_strict_reset is CINT unchanged.
; Evidence: docs/spec-basic-float-core.md §10.3 (the strict int16 domain).
evmc_cint:
                call    ev_mc_arg_checked   ; deferred-error gate
                ret     nz                  ; malformed/empty arg -> deferred syntax error
                jp      fac_to_int_strict_reset ; strict -32768..32767 domain,
                                            ; truncate toward 0; FACTYP:=2 always

; --- evmc_csng: CSNG(x) -> narrow to single, round half-up ---
; The store-coercion rule. widen_rhs_operand dispatches on the live FACTYP, so no
; int early-out is needed (an int is exact at 6 digits).
evmc_csng:
                call    evmc_prologue       ; deferred-error gate + arga_widen (shared prologue)
                ret     nz                  ; error pending
                jp      round_single_and_pack   ; its `cp a` leaves A / Z, which this tail ignores

; --- evmc_cdbl: CDBL(x) -> widen to double, exact ---
; Same composition as CSNG with the double pack; no digit loss from any source.
evmc_cdbl:
                call    evmc_prologue       ; deferred-error gate + arga_widen (shared prologue)
                ret     nz                  ; error pending
                jp      round_and_finalize   ; its `cp a` leaves A / Z, which this tail ignores

; --- evmc_sqr: SQR(x) -> non-negative square root, double ---
; Same arg-parse + widen shape as evmc_int/evmc_fix, then dispatches to fp_sqrt
; in the sub-ROM page-1 island via SUBROM_ENTRY_BASE_P1 + SUBROM_IDX_SQR. fp_sqrt
; is compute-only: it leaves FAC correct but sets neither FACTYP nor DE, so the
; evmc_dispatch tail sets FACTYP:=8 and refreshes DE via flt_to_int16. A domain
; error (x<0) raises "illegal function call" (A=3) at once through raise_now8.
; Evidence: docs/spec-basic-math-pack.md §10.5; docs/spec-basic-subrom-mathpack.md §2/§3.
evmc_sqr:
                call    evmc_prologue
                ret     nz
                ; The domain check is done here, not in the tenant: CALSLT does not
                ; preserve A, so a tenant status byte cannot come back in it. ARGA
                ; holds the widened operand; sign<>0 = negative (sign first, so -0.0
                ; errors too). x>=0 always succeeds in the tenant.
                ld      a,(ARGA+FPNUM_SIGN)
                or      a
                jr      nz,evmc_sqr_err
                ld      hl,SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_SQR
                jr      evmc_dispatch
evmc_sqr_err:
                ld      a,3
                jp      raise_now8          ; SQR(-x) / LOG(<=0): raised at once, VALTYP 8

; --- evmc_prologue / evmc_dispatch: the opening and closing shared by the math stubs ---
;
; evmc_prologue -- the opening. Returns NZ exactly when ev_mc_arg_checked does,
; with registers as it left them (nothing executes before that `ret nz`). On the
; good path `cp a` forces Z without disturbing A, and A is dead in every caller.
; Not folded into evmc_dispatch because SQR/LOG/EXP run their domain checks between
; the two halves.
;
; Every stub reaches evmc_dispatch by `jp`, not `jr`: the stubs are not contiguous
; (the SQR/LOG/EXP bodies and error tails are interleaved among them), so a `jr`
; would reach from some and not others, depending on layout.
evmc_prologue:
                call    ev_mc_arg_checked   ; deferred-error gate
                ret     nz                  ; malformed/empty arg -> deferred syntax error
                call    arga_widen
                cp      a                   ; force Z = "clean"; A untouched, and dead
                ret

; evmc_dispatch -- the closing. in: HL = SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_x.
; IX is the parser's text cursor and subrom_call/CALSLT clobbers all registers, so
; it is guarded across the call; pop leaves the flags, so CF survives to the
; subrom_absent_error test. The entry reaches IX via the stack (no ld ix,hl) and
; must be loaded after the guard push, or the guard would save the entry address
; instead of the cursor.
evmc_dispatch:
                push    ix                  ; guard the text cursor
                push    hl
                pop     ix                  ; IX = tenant entry
                jp      cpow_tail           ; tail in basic/float-arith.asm: subrom_call,
                                            ; pop ix, subrom_absent_error on CF, then
                                            ; FACTYP=8 and DE := flt_to_int16(FAC)

; --- evmc_log: LOG(x) -> natural logarithm, double ---
; Evidence: docs/spec-basic-mathpack-slice2.md §12.6.
; Same shape as evmc_sqr, with the domain check widened to x>0: the sign test
; catches x<0 (sign first, so -0.0 errors too) and a separate arga_dig_iszero test
; catches +0.0, whose sign is 0. Both go to evmc_sqr_err. Dispatches to fp_log via
; SUBROM_IDX_LOG; fp_log is compute-only, so evmc_dispatch sets FACTYP:=8 and
; refreshes DE.
evmc_log:
                call    evmc_prologue
                ret     nz
                ld      a,(ARGA+FPNUM_SIGN)
                or      a
                jr      nz,evmc_log_err
                call    arga_dig_iszero
                jr      z,evmc_log_err
                ld      hl,SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_LOG
                jr      evmc_dispatch
; Alias of evmc_sqr_err (byte-identical).
; Evidence: tools/dupspan_indep.py.
evmc_log_err    equ     evmc_sqr_err

; --- evmc_exp: EXP(x) -> e^x, double ---
; Evidence: docs/spec-basic-mathpack-slice2.md §12.6.
; EXP is total, but the tenant's table reduction needs |x|<1000, so a coarse
; magnitude test stands in for a domain error. ARGA+FPNUM_DEXP is read as a signed
; byte (a canonical dexp fits -64..63, so the high byte is pure sign extension);
; dexp>=4 <=> |x|>=1000 (a tiny x has a negative dexp, so this is a magnitude test,
; not a sign test). Positive x that large -> Overflow. Negative x that large ->
; 0 without an error, since the true answer underflows. Otherwise dispatch to
; fp_exp (SUBROM_IDX_EXP).
evmc_exp:
                call    evmc_prologue
                ret     nz
                ld      a,(ARGA+FPNUM_DEXP) ; low byte, signed (see header)
                sub     4
                jp      p,evmc_exp_huge     ; dexp-4 >= 0 <=> dexp>=4
                ld      hl,SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_EXP
                jr      evmc_dispatch
                ; Deliberate divergence, do not "fix": EXP(-huge) answers 0 where the
                ; references answer Overflow, because the references' EXP(-200)
                ; Overflow is a bug (the true answer underflows to 0). See
                ; docs/spec-basic-mathpack-slice2.md §12.9; math-acceptance asserts
                ; exp(-1000) is 0.
                ; (docs/spec-basic-ngram14.md §7 confirms §12.9 at five more arguments.)
                ; Evidence: scratchpad/ngram14_probe.py.
evmc_exp_huge:
                ld      a,(ARGA+FPNUM_SIGN)
                or      a
                jr      z,evmc_exp_overflow
                xor     a
                ld      (FAC),a             ; EXP(-huge) -> 0, not an error
                jp      fac_dbl_int16

; --- fp_mul_raise / fp_div_raise: float * and /, overflow raised at once ---
; The VG-8020 raises `1E38*1E38` and `1E38/1E-38` at once (a USR after them never
; runs). The sub-ROM math tenants reach fp_mul / fp_div with page 1 switched out,
; where an immediate raise is not possible, so the writer keeps deferring and main's
; own callers (combine_mul / combine_div_float) come through here and raise right
; after it returns. Only code 1: a pending type mismatch keeps its own timing, and
; first-error-wins means an earlier fault is what FPERR still holds.
; --- mt_back: every math tenant's way back (cpow_tail), overflow raised at once ---
; As on the VG-8020 (which raises `10^1000`, `.5^-2000` and `10^500.5` at once).
; Same for `10^1000`, `.5^-2000` and `10^500.5`: the overflow is found inside the
; tenant (fp_pow / fp_exp) with page 1 switched out, so it stays deferred there and
; is raised here once the tenant has returned. Code 1 only, as fp_mul_raise.
; Evidence: scratchpad/deferr2_run.out, scratchpad/deferr4_run.out.
mt_back:
                push    af
                ld      a,(FPERR)
                cp      1
                jr      z,fpr_raise         ; Overflow, now (FPERR already 1: it stays)
                pop     af
                jp      fac_dbl_int16

fp_mul_raise:
                call    fp_mul
                jr      fpr_check
fp_div_raise:
                call    fp_div
fpr_check:
                push    af                  ; fp_mul / fp_div's own A and flags go back
                ld      a,(FPERR)           ; unchanged when nothing is raised
                cp      1
                jr      z,fpr_raise
                pop     af
                ret
evmc_exp_overflow:                          ; EXP(huge): raise at once
                ld      a,1
fpr_raise:                                  ; A = 1 on every path here
                jp      raise_now           ; Overflow, now (FPERR already 1: it stays)

; Evidence: docs/spec-basic-mathpack-slice2.md §6/§11.5/§14.1/§14.7/§15.4 (total over all x).
; ATN / SIN / COS / TAN / RND have no stubs of their own: they are table-driven
; (evmc_total_scan). All five are total over all x and compute-only, so the one
; evmc_dispatch does the FACTYP:=8 and flt_to_int16 refresh for them.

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
                ld      c,a                 ; C = selector for ev_ff_arg's `#` form (ixsp keeps C)
                call    ixsp_open
                ; A bare `VARPTR` / `VARPTR(` or a non-variable argument is Syntax
                ; error (2) on both references. ev_f_empty raises it; ev_f_err would
                ; leave the cursor unadvanced and show nothing when no token follows.
                cp      '#'                 ; VARPTR(#n) is a channel's FCB address:
                jp      z,ev_ff_arg_in      ; the int-argument path EOF/LOF/LOC take,
                                            ; selector in C
                call    is_letter           ; the argument must be a variable name
                jp      nc,ev_f_empty
                push    ix
                pop     hl                  ; HL = cursor at the name
                ; VARPTR(A$) must return the string descriptor address ([len][ptr],
                ; entry+3 of the stride-6 string-scalar layout), not a numeric entry.
                ; var_name_key leaves VARTYPE=8 for any `$` name, so VARTYPE cannot
                ; steer the lookup; var_str_type (HL unmoved) answers string-ness
                ; directly. Its A=1/0 is held in D across var_name_key, which does not
                ; disturb D (deftbl_lookup preserves BC/DE/HL).
                call    var_str_type        ; A = 1 iff the name has a '$' suffix
                ld      d,a
                call    var_name_key        ; BC = key, HL past the name
                push    hl
                pop     ix                  ; IX = advanced cursor
                ; Resolve the type: a string (A=1 from D) uses the string-scalar entry
                ; that str_set_key/str_get_key use; otherwise VARTYPE's numeric type.
                ld      a,d
                or      a
                jr      nz,vptr_gottype     ; string: A is already 1 (from D)
                ld      a,(VARTYPE)
vptr_gottype:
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
vptr_close:
                call    evsp_close          ; array subscript with no outer ')' ->
                                            ; checked deferred FPERR=4 syntax error, not
                                            ; ev_f_err's bare ERRMARK, which PRINT/LET's
                                            ; check_expr_errors never reads
                inc     ix
                ret
vptr_arr:
                ; HL is still the cursor at '(' (nothing since var_name_key has touched
                ; it), BC = key, A = E = type.
                call    ary_op0_resolve     ; Z: HL=cursor past ')', DE=elem addr
                                            ; NZ: FPERR mapped+set (subscript out of
                                            ; range / illegal fn call / syntax error),
                                            ; HL=cursor -- both pop [CURSOR] once
                push    hl
                pop     ix                  ; IX = cursor (ev_f_var's return contract)
                ; VARPTR yields an int16 address in DE, so FACTYP must be int. The
                ; scalar path has that from eval()'s entry, but this path runs a nested
                ; eval() for the subscripts, which leaves FACTYP as the subscript's type
                ; (a non-literal subscript leaves 8 with its value in FAC, and consumers
                ; then read FAC and ignore DE). Re-assert int after the resolve; ld and
                ; call keep the flags, so the `jr z` below still reads ary_op0_resolve's
                ; result and DE is untouched. Covers the vptr_none fall-through too.
                ; flt_int_result rather than set_factyp_int_ret, so that
                ; `grep flt_int_result` lists every factor that returns an int.
                call    flt_int_result      ; FACTYP := 2 (clobbers A only)
                jr      z,vptr_close        ; Z: DE = element addr -> shared ')' tail
                                            ; NZ: fall into vptr_none -- deferred
                                            ; error (eva_deferred convention; the
                                            ; statement aborts at check_expr_errors)
vptr_none:
                jp      ret_de0     ; repack: FPERR already set on every path
                                            ; that reaches here (an ary_op0_resolve
                                            ; error), so return the deferred 0 -- no
                                            ; ')' check (it could only raise a masking
                                            ; second error)
; vptr_unset sits below vptr_none's `ret` on purpose: above it, it would capture
; vptr_arr's NZ fall-through, and the array-element error path would raise here
; instead of reaching vptr_none.
vptr_unset:
                ; Unset scalar: the reference answers Illegal function call. FPERR=3
                ; maps to ERR 5, deferred through the shared ev_f_defer tail so
                ; first-error-wins holds (a `VARPTR(Q)` inside an argument list that
                ; already faulted keeps the first error).
                ;
                ; Evidence: docs/spec-basic-evferr.md §7.
                ; The closing ')' is checked first: `A=VARPTR(B` with B unset is ERR 2
                ; on both references, which resolve the scalar only once the form is
                ; known to be well formed. The array arm differs on purpose: its
                ; out-of-range subscript is evaluated while parsing, so
                ; `DIM Z(2):A=VARPTR(Z(9)` is ERR 9 and outranks the missing ')'.
                ; Not `call vptr_close`: a factor's error path ends in `ret` to the
                ; factor's caller, so a `call` would put an extra frame between
                ; ev_f_err's `ret` and the address it means to land on.
                call    evsp_close
                ld      e,3
                jp      ev_f_defer

; --- ev_f_base: stub, assembled only when graphics is not resident ---
; The shipping BASE(n) is ev_f_base in basic/graphics.asm; `IF !G8_RESIDENT`
; Evidence: docs/spec-basic-graphics-g8.md §4.1 (the table matches the reference's, measured on both).
; selects the stub below instead.
    IF !G8_RESIDENT
ev_f_base:
                call    ixsp_paren_req
                ; Kept correct like the live sites, so the `IF !G8_RESIDENT` arm has
                ; something true to flip to under `make switch-build-check`.
                inc     ix
                call    ev_logic            ; evaluate + discard the index argument
                call    evsp_close
                inc     ix
                call    errmark_expr; BASE is descoped -> expression-error marker
                jp      ret_de0     ; ...and a 0 result (no fabricated address)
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

; --- evsp_close: the closing-paren check every one-argument factor makes ---
; Replaces `call ev_sp / cp ')' / jp nz,ev_f_empty` at each site. Sited at the end
; of the file: an insertion anywhere earlier stretches the `jr c,ev_f_digit` span,
; which is already at the limit of `jr` range.
;
; It cannot be a plain call: ev_f_empty is a deferred error that returns (it stamps
; FPERR through penderr_set, falls into ev_f_err and ends `ld de,0 / ret`; no
; raise_error, no SAVSTK reload), and at an open-coded site that `ret` went to the
; factor's caller. Behind a `call` it would return to the site, which would then
; run its next instruction (`inc ix` at most of them) as if the expression had
; closed. So on the error path the helper discards its own frame first.
; `inc sp` twice, not `pop hl` / `pop af`: the flags handed back are the `cp ')'`
; NZ (penderr_set preserves them on purpose) and DE=0 is the only value ev_f_err
; sets, so `pop af` would give callers garbage flags and `pop hl` would clobber HL.
; Two `inc sp` touch no register and no flag.
; Evidence: scratchpad/pair_carve_scout.py.
evsp_close:
                call    ev_sp
                cp      ')'
                jp      ixsp_unwind         ; closed: A=')' and Z set (as the open-coded
                                            ; sites left them); else ixsp_unwind (basic/
                                            ; str-engine.asm) discards OUR return address,
                                            ; so the deferred error returns one frame
                                            ; further out

; --- arga_widen: widen the live RHS into ARGA ---
; `ld hl,ARGA / call widen_rhs_operand` as a call. It is a tail jump, so
; widen_rhs_operand sees the same stack as when the sites called it directly and
; its own tails return to the site; there is no frame to discard. Sited at the end
; of the file for the same reason as evsp_close.
arga_widen:
                ld      hl,ARGA
                jp      widen_rhs_operand

; --- ixsp_paren_req / tgt_parse_req / arga_dig_iszero ---
; ixsp_paren_req (basic/str-engine.asm): `(` is required. Z as the pair
; `call ixsp_paren / jp nz,ev_f_empty` returned it; NZ discards the helper's own
; return address (`inc sp` twice, as evsp_close: no register, no flag) and jumps to
; ev_f_empty, whose deferred error then returns one frame further out, as the
; open-coded `jp` did.
; tgt_parse_req: the NZ exit is fp_runtime_error, which is `jr raise_error`, an
; abort that resets SP, so no frame fix is needed.
; arga_dig_iszero (basic/str-engine.asm): dig15_iszero preserves HL, so the caller
; sees HL = ARGA+FPNUM_DIG and Z.
tgt_parse_req:
                call    tgt_parse
                ret     z
                jp      fp_runtime_error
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
; NZ: the shared ixsp_unwind (its `ret z` not taken) drops OUR return, the site's
; frame, as ixsp_paren_req dropped its own, then goes to ev_f_empty. Z: falls into
; ixsp.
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
