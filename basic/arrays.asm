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
; A statement handler: page 1 is always BASIC's when it runs, and ex_on / ex_ff_stmt reach it by `jp`.
; --- STRIG(n) ON | OFF | STOP -----------------------------------------------------
ex_strig_stmt:
                rst     $08
                db      '('
                call    eval_byte_arg
                cp      5                   ; triggers 0..4
                jp      nc,err_illegal       ; STRIG(5..255) -> ERR 5
                add     a,ZTI_STRIG0
                push    af
                rst     $08
                db      ')'
                pop     af
                call    tt_entry_paren      ; HL = the entry, DE = the cursor, A = the state
                jp      trap_state_done     ; set_state, then the rest of the line

; --- sub_first ---------------------------------------------------------------
; The key scan on (SCNCNT := 1). interp.asm calls it just before the boot scan runs the cartridges' INITs.
; Evidence: probes/bios/biosl/b5sound.asm.
sub_first:
                ld      a,1                 ; key scan on from here
                ld      (SCNCNT),a
                ld      a,$F1               ; TRGFLG idle (triggers and space released), as
                ld      ($F3E8),a           ; the VG-8020 has it when a cartridge starts (its
                                            ; boot has scanned by then; ours scans from
                                            ; here; docs/bios/INITIO.md case XI 1)
                ld      a,11                ; PSG R11 = $0B, as the VG-8020 has it when a
                out     ($A0),a             ; cartridge starts; its GICINI does not write
                out     ($A1),a             ; R11, so it is set once, at boot. Register
                                            ; and value are both 11. No PSG writer runs
                                            ; from the interrupt yet.
                ret

; --- ex_cont: CONT statement -- resume a STOPped / broken program ------------
; If a CONT resume point is live (recorded by cont_record at the last run stop,
; and not invalidated by RUN / NEW / CLEAR / a program edit), restore CURLIN and
; go on at OLDTXT. Otherwise report "Can't CONTINUE".
; Reached as a direct-mode statement from the REPL.
; CONT does not consume the resume point (docs/spec-basic-cont-record.md §2.1): a second bare CONT
; re-resumes the
; same point, and after a run that has finished that point is the $0000 end
; marker, so it resumes past the end, runs nothing and returns silently to Ok.
ex_cont:
                ld      hl,(OLDTXT)
                ld      a,h
                or      l
                jr      z,ex_cont_no        ; nothing to continue
                ; The control stack is as the run left it. go_stmt drops what is after CONT on the typed
                ; line, as the VG-8020 does.
                ld      de,(OLDLIN)
                ld      (CURLIN),de
                jp      go_stmt
ex_cont_no:
                ld      a,17                ; Can't CONTINUE, an ordinary error, typed or not
                jp      raise_error         ; (as the VG-8020). Evidence: evidence/contusr_run.out.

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
