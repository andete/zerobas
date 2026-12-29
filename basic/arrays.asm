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

evabs_float:
                ld      a,(FAC)
                and     $7F
                ld      (FAC),a
                ret

; ext_fn -- EOF, LOF, LOC or FPOS of file E (D = 0), C = din_len's op (4, 6, 8; 2 for FPOS). A cartridge's file: its
; answer is the function's value, and this does not return to its caller. Another one: HL = its block; AF, C, DE kept.
ext_fn:
                push    af
                ld      a,e
                call    ms_blk
                call    blk_ext
                jr      c,exf_go
                pop     af
                ret
exf_go:
                pop     af
                pop     af                  ; the caller
                ld      (DAC+2),de
                call    set_factyp2
                ld      a,18
                sub     c                   ; 14, 12, 10
                call    ext_call
                jp      usr_value           ; the value in DAC, by VALTYP

; Placed here to fill the pad ahead of the $3297 pin: a self-contained wrapper
; entered only by `call`; basic/float-arith.asm has the other copy in its ELSE arm.
; Evidence: tools/pin_plan.py.
eval_addr:
                call    eval_any            ; a string is refused after H.FRQI, as on the references
                push    hl
                call    fac_to_int_addr
                pop     hl
                ret

; inp_question -- `? ` and the typed line. Out: HL = the comma in front of it, Z: nothing but blanks. Does not come back
; from Ctrl-C and Ctrl-STOP.
inp_question:
                call    inp_qinlin          ; basic/basicrom.asm
                push    hl
                rst     $10
                or      a
                pop     hl
                ret

; --- ex_tron / ex_troff: TRON | TROFF ---------------------------------------
; A one-byte flag and one hook. Neither takes an argument: `TRON 1` and `TROFF 1`
; are Syntax errors (measured) because the cursor is left on the argument and
; exec_stmt's no-entry path rejects it.
ex_tron:
                ld      a,175               ; TRCFLG's TRON value (measured, VG-8020)
                jr      tr_set
ex_troff:
                xor     a
tr_set:
                ld      (TRACEFLAG),a
                ret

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
