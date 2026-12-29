; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; arrays.asm -- BASIC arrays: DIM, ERASE, the subscript list and element assignment (docs/keywords/DIM.md).
;   - ary_parse_call: the subscript list in parentheses, shared by DIM and by every use of an element; it
;     hands the values to ary_apply (basic/files.asm), which finds or makes the array.
;   - ex_dim, ex_erase, ex_let_arr, ex_let_arr_str, ev_f_arr, str_eval_arr: the statements and operands.
;   - a few error and abort routines in this region: err_syntax, err_no_resume and fre_abort_low.
; The table itself is made and searched in basic/varfind.asm (which describes its layout), basic/files.asm,
; basic/input.asm and basic/vars.asm.
;
; Clean-room: the behaviour follows the public MSX-BASIC language reference and black-box measurements on the
; VG-8020 (docs/keywords/DIM.md, evidence/vartab_run.out).


; --- fre_abort_low: the end of raise_error (interp.asm page 1 jumps here): an error's
; message, on a fresh line.
; The abort is depth-independent, like the trap branch in raise_error_hl
; (docs/spec-basic-abort-depth.md §4): an error raised one `call` deeper than the
; statement handler must not `ret` into the helper's caller, so SP goes back to SAVSTK.
fre_abort_low:
                ld      sp,(SAVSTK)
                ; An abort ends the handler context; otherwise ONEFLG would stay
                ; 1 back to the prompt and the next error would force-abort
                ; instead of trapping (measured against the VG-8020;
                ; docs/spec-basic-oneflg-reset-scope.md §4).
                ; Unconditional on purpose, no test for a typed line: a direct-mode error
                ; also kills the handler context of a merely suspended run (the
                ; reference then reports "RESUME without error in <line>" from
                ; inside the CONTinued handler). Raisers that never set the flag
                ; store an already-0 value, a no-op.
                call    oneflg_0
                ; The line named is ERRLIN, not the current one: a bad DATA item is reported in the DATA
                ; line, and a re-raise (`ON ERROR GOTO 0`) names the original one. $FFFF = a typed line,
                ; which is not named.
                ; Evidence: evidence/readerl_run.out.
                call    out_scr             ; the screen, on a new line, before the hooks: a disk ROM prints its text at H.ERRP
                call    ms_crdonz
                call    err_text
                ld      de,(ERRLIN)
; --- say_in_line: HL = a message, DE = a line ($FFFF: none) -> " in <line>" behind it, and back to the prompt ---
; do_break (basic/program.asm) ends here too, both on a new line. The beep is part of the message, a CHR$(7): in front of it on the MSX1
; references and behind it on the MSX2 ones. It ends in GICINI, so it also stops the music and resets
; PLAY's settings.
; Evidence: evidence/errbeep_probe.out.
say_in_line:
                push    de
                call    H_ERRF              ; its handler may put another text in HL, as on the references
    IF NOT DEFINED MSX2_BASIC
                ld      a,7
                rst     $18
                call    print_string
    ELSE
                call    print_string
                ld      a,7
                rst     $18
    ENDIF
                pop     hl
                call    print_in_line       ; " in <line>"
                jp      repl


; --- ary_parse_call: BC = the name, D = the type, E = the op (0 use, else DIM), HL at the '(' ---
; Evaluates the subscript list and applies it (ary_apply, basic/files.asm): out as there.
; Each subscript is stored as `\` and MOD convert theirs (rounded toward zero; past an integer is
; Overflow), and a negative one is Illegal function call at once, before the next is read, as on the
; VG-8020 (`A(-1,1/0)`). A malformed list is Syntax error.
; A subscript can itself use an array, so the values and the name stay on the stack until the ')';
; only then is DIMFLG written. Any number of dimensions fits. An error resets the stack.
; Stack between two subscripts: [count], the values with the last on top, [name], [type:op], [return].
; Clobbers A, BC, IX.
; Evidence: evidence/vartab_run.out.
ary_op0_vt:                                 ; an element of the array BC of type (FACTYP), HL on the `(`
                ld      a,(FACTYP)
                ld      d,a
                ld      e,0                 ; not DIM: makes the array on its first use
ary_parse_call:
                push    de
                push    bc
                ld      b,0
                push    bc                     ; the count
                inc     hl                      ; past the '('
apsub_lp:
                call    eval_int16_checked  ; DE = the subscript
                call    de_posint           ; (not ms_posint: FRE in a subscript counts the stack)
                pop     bc
                push    de
                inc     b                   ; (a line holds far fewer than 256)
                push    bc
                call    skip_comma
                jr      z,apsub_lp
                cp      ']'
                jr      z,apsub_end
                rst     $08
                db      ')'
                db      $FE                 ; cp n: past the rst
apsub_end:
                rst     $10
                ex      de,hl               ; DE = the text cursor
                pop     bc
                jp      ary_apply

; --- vnk_paren: var_name_key, then skip_spaces / cp '(' ------------------------
; DIM and ptr_get (vars.asm) all ask "is a `(` next, spaces aside?"
; right after the name. Out: as var_name_key (BC = key, FACTYP) + A = the
; first non-space, HL on it, Z iff '('. No stack use, no error exit.
vnk_paren:
                call    var_name_key
                call    skip_spaces
; Z: A opens a list of subscripts, `(` or `[`; its end is `)` or `]`, whichever it began with. Evidence: evidence/arrbracket_probe.out.
arr_open:
                cp      '('
                ret     z
                cp      '['
                ret
; --- fn_int: INT(x) -> floor toward -infinity, same FACTYP as x ---
; fp_trunc truncates toward 0; if a fraction was dropped and x was negative, one
; more subtraction of 1 makes it a floor.
fn_int:
                call    num_only
                ret     m                   ; already int: INT(x)=x
                ld      a,(DAC)
                push    af                  ; [the sign]
                call    fix_real            ; CF set iff a fraction was dropped
                pop     bc
                ret     nc
                bit     7,b
                ret     z                   ; positive: truncate == floor already
                ld      a,(FACTYP)          ; negative and a fraction dropped: one less
                push    af
                call    math_steps
                db      M_SUB+K_ONE,0
                pop     af
                ld      (FACTYP),a          ; six digits hold a single's floor: nothing to round
                ret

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

; --- ex_erase: ERASE statement. HL enters on the ERASE token. --------------
; docs/spec-basic-arrays-slice2-erase.md §4.1.
; For each comma-separated bare NAME (no bound/subscript list): parse the
; name and type with var_name_key, then ary_erase (basic/files.asm). Two kinds of error:
;   Syntax error: no name where one is expected (bare ERASE, a stray comma, a digit), or anything but a
;     comma after the name: `ERASE A(1)` erases A first, as on the VG-8020 (evidence/before_error.out);
;   Illegal function call: no array by that name and type.
; Left to right, first bad name wins: names already processed stay erased.
;
ex_erase:
                call    req_letter          ; CF set = letter. This one peek covers
                                            ; every Tier-A "no name where a name is
                                            ; expected" case: bare ERASE (EOL), a
                                            ; leading/trailing/double comma, and a
                                            ; numeric argument (digit)
                call    var_name_key        ; BC=key, HL past name; (FACTYP) = 2/4/8, or
                                            ; DEFTBL_STR for a `$` name and a DEFSTR-bare
                                            ; one alike
                push    hl
                call    ary_erase
                pop     hl
                call    skip_comma
                jr      z,ex_erase          ; next name
                ret

; --- str_eval_arr: a string array element as an operand ---------------------
; BC = key, HL = the cursor at `(` (from ev_f_svar, basic/strvar.asm). STRPTR := the element,
; which is a descriptor already: every consumer reads it in place. A subscript error
; raises inside ary_op0_vt.
str_eval_arr:
                call    ary_op0_vt          ; HL=cursor, DE=elem_addr
                ld      (STRPTR),de
                jp      str_is
