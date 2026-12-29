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
ex_lfiles:
                ld      bc,err_illegal
                push    bc
                ld      a,1                 ; (`ld` keeps CHRGTR's flags)
                ld      (PRTFLG),a          ; the disk ROM prints through OUTDO
                jp      H_FILE
; ===========================================================================
; Sequential file channel. Verbs:
;   OPEN "name" FOR INPUT  AS #n       open the named file for sequential read
;   OPEN "name" FOR OUTPUT AS #n       create/truncate the file for sequential write
;   OPEN "name" FOR APPEND AS #n       open it for writing at its end
;   LINE INPUT #n, A$                  read one line (to CR) into a string var
;   INPUT #n, v[,v...]                 read fields (to ',' or CR) into numeric or
;                                      string variables
;   PRINT #n, <items>                  write PRINT-formatted items to the file
;   CLOSE [#n]                         close the channel
; PRINT# reuses the screen PRINT item loop, whose bytes `pchar` (basic/print.asm)
; sends to the file PTRFIL names. Every disk channel's
; bytes live in disk.rom (its FCB, one row per channel).
;
; Clean-room: original code; verb *semantics* + the FCB-by-name / sequential
; read+write model from the public MSX-BASIC language reference and the black-box
; CF-3300 DSKIO trace (file-channel-protocol.md §2/§3); the byte stream reuses
; fat.asm. No disassembly. See basic/PROVENANCE.md §file channel.
;
; Divergences (own design, quarantined; documented in PROVENANCE.md):
;   * up to FCH_CEIL channels open at once (FCH_CEIL is 15, the reference's
;     ceiling). Channel numbers are range-checked to MAXF. MAXFILES charges
;     267 B of FRE(0) a channel, the reference's figure
;     (evidence/fcbs12_chancost.out).
;   * a value longer than STRMAX is truncated (the string layer's own limit).

; --- ex_return: RETURN [<line>] -----------------------------------------------
; The newest GOSUB frame, with every FOR opened since, goes, and the program goes on where it says. With no GOSUB the
; FORs go all the same and it is RETURN without GOSUB, whatever follows the word. `RETURN <line>` reads its line after
; that, as GOTO does, so an error in it is in RETURN's own line and finds the frame gone (as both references).
ex_return:
                call    H_RETU
                push    hl
                ld      hl,(SAVSTK)
                ld      de,FOR_FRAME
ret_walk:
                ld      a,(hl)
                cp      FOR_TOKEN
                jr      nz,ret_found
                add     hl,de
                jr      ret_walk
ret_found:
                ld      (SAVSTK),hl
                sub     GOSUB_TOKEN
                ld      a,3                 ; RETURN without GOSUB: the end of the stack, a zero
                jp      nz,raise_error
                pop     bc                  ; BC = RETURN's own text
                ld      sp,hl               ; the frame is on this stack, and it goes: nothing below it is needed any more
                inc     sp
                pop     hl                  ; the trap's entry, or 0
                ld      a,h
                or      l
                call    nz,trap_return_check
                pop     de                  ; DE = the line
                pop     hl                  ; where to go on
                ld      (SAVSTK),sp
                push    hl
                ld      h,b
                ld      l,c
                dec     hl
                rst     $10                 ; Z iff the statement ends here
                jp      nz,ex_goto
                ld      (CURLIN),de
                pop     hl
                jp      go_stmt

fpw_half:                                   ; y := y / 2, CF = its lowest bit
                ld      hl,MATH_N+1
                srl     (hl)
                dec     hl
                rr      (hl)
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
