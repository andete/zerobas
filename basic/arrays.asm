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
                call    out_scr             ; to the screen, on a new line, before the hooks
                call    ms_crdonz
                ld      a,(ERRFLG)
                ld      e,a
                xor     a
                ld      d,a
                ld      hl,err_texts
                call    H_ERRP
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
                push    hl
                call    txt_mode            ; only now: at the hooks a graphics screen is still up. Evidence: evidence/errmode_probe.out.
                pop     hl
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

; --- vnk_paren: var_name_key, then cp '(' ------------------------
; DIM and ptr_get (vars.asm) all ask "is a `(` next, spaces aside?"
; right after the name. Out: as var_name_key (BC = key, FACTYP) + A = the
; first non-space, HL on it, Z iff '('. No stack use, no error exit.
req_name_p:                                 ; a letter must be next
                call    req_letter
vnk_paren:
                call    var_name_key
arr_at:                                     ; the same for the character at HL
                ld      a,(hl)
; Z: A opens a list of subscripts, `(` or `[`; its end is `)` or `]`, whichever it began with. Evidence: evidence/arrbracket_probe.out.
                cp      '('
                ret     z
                cp      '['
                ret
; exc_tape -- exc_hook's for the tape: B = the function, HL = the block, C = the byte to write.
exc_tape:
                ld      a,b
                cp      8
                jp      z,cas_get           ; the next byte
                cp      6
                jp      z,cas_wbyte_c
                cp      14
                jp      z,ext_eof2
                cp      2
                jp      z,ext_close
                jp      err_illegal         ; LOC, LOF, FPOS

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

; dac_below: CF := |DAC| < .nn, A = nn packed
dac_below:
                ld      hl,(DAC)            ; L = the lead byte, H = two digits
                ld      b,a
                ld      a,l
                and     $7F
                cp      64
                ret     nz                  ; another scale tells
                ld      a,h
                cp      b
                ret

; mid_own: a READ string is in the DATA text, below the variables. MID$ does not write there, as on the VG-8020: a second READ
; gives the old text, and LIST shows it. So such a string gets a copy in the string space first (no room: Out of string space).
; DE = the string. Keeps HL.
mid_own:
                push    hl
                push    de
                ex      de,hl
                call    desc_in_text
                pop     de
                ld      h,d
                ld      l,e
                call    z,str_store
                pop     hl
                ret
; ===========================================================================
; String functions: HEX$/OCT$/SPACE$ (Group A, $FF-
; prefixed), STRING$ ($E3, Group B) and INSTR ($E5, Group C), per
; docs/spec-basic-string-functions.md. Group A mirrors CHR$/STR$ above; Group B/C
; are single-byte reserved-word tokens. All are reached through ev_optab.
;
; Clean-room: original code. Verb semantics (unsigned-16 HEX$/OCT$ text, STRING$
; numeric-code-vs-string-first-byte dual form, INSTR 1-based search) are from the
; public MSX-BASIC language reference, checked black-box on the Philips VG-8020.
; The STRMAX clamp / negative-length error are zerobas's own design. No
; disassembly.
; ===========================================================================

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
                call    req_name            ; CF set = letter. This one peek covers
                                            ; every Tier-A "no name where a name is
                                            ; expected" case: bare ERASE (EOL), a
                                            ; leading/trailing/double comma, and a
                                            ; numeric argument (digit)
                                            ; BC=key, HL past name; (FACTYP) = 2/4/8, or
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
