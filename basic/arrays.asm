; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; arrays.asm -- BASIC arrays: DIM, ERASE, the subscript list and element assignment (docs/keywords/DIM.md).
;   - ary_parse_call: the subscript list in parentheses, shared by DIM and by every use of an element; it
;     hands the values to ary_apply (basic/files.asm), which finds or makes the array.
;   - ex_dim, ex_erase, ex_let_arr, ex_let_arr_str, ev_f_arr, str_eval_arr: the statements and operands.
;   - vars_reset / vars_empty: no variables and no arrays, whenever the program area moves.
;   - a few error and abort routines in this region: err_syntax, err_no_resume and fre_abort_low.
; The table itself is made and searched in basic/varfind.asm (which describes its layout), basic/files.asm,
; basic/input.asm and basic/vars.asm.
;
; Clean-room: the behaviour follows the public MSX-BASIC language reference and black-box measurements on the
; VG-8020 (docs/keywords/DIM.md, evidence/vartab_run.out).


; --- the arrays arc's message strings (err_msgtab) ----------------------------
; Array errors use the reference's wording ("Subscript out of range" /
; "Redimensioned array" / "Illegal function call"): the array error surface is exact text
; (docs/concepts/errors.md), and basic_probe_arrays.py compares the screen
; tail with the VG-8020 byte for byte. A negative subscript is an Illegal function
; call too.
; (docs/spec-basic-msgenc-carve.md §4.4)
err_illegal_fn_arr:
                db      "Illegal function call",0
; No room for a variable, an array or a program line. (No room for a string's
; characters is Out of string space, ERR 14.) Capitalised like the rest of the array error surface
; (VG-8020: DIM X(5000) -> "Out of memory"). program.asm's err_mem is an
; alias of this string, so store_line's crunch-time OOM prints the same text.
err_mem_arr:
                db      "Out of memory",0
; Referenced by absolute address from err_msgtab.
err_syntax:
                db      "Syntax error",0

; --- e21_no_resume: ERR 21 "no resume" -- the run fell off the END of the ----
; program while still owing a RESUME. docs/spec-basic-err21-no-resume.md §3.2.
; Reached only by `jp nz` from rp_lp's $0000-link exit (basic/program.asm), at
; the run loop's own depth, with ONEFLG != 0 and CURLINE = the address of the
; $0000 end marker. Never returns except on the direct-mode arm, whose `ret`
; is the run loop's own exit `ret` (same depth).
;
; It does not go through raise_error: raise_error ends in ra_abort, which
; records SAVTXT (the failing statement) as the CONT resume point. After this
; abort the reference's CONT reprints nothing, so the resume point is the
; fall-off position, the ordinary `HL = 0 / CONTLINE = the marker` record the
; silent arm makes. The trap decision raise_error would add is inert anyway:
; ONEFLG != 0 is the raise condition, so raise_error_hl would force-abort
; every time.
e21_no_resume:
                ld      hl,0                ; the fall-off resume point, recorded
                call    cont_record         ; here, while CURLINE is still the
                                            ; marker, before the walk moves it
                ; Direct mode raises nothing (spec §2.2): a typed line ends by
                ; falling through dir_line's own $0000 link into this exit
                ; (basic/program.asm rp_notend), so without this gate every
                ; benign line typed at a `Break in <handler>` prompt would abort
                ; with "no resume". cont_record already no-oped on this arm, so
                ; the `ret` here leaves the run loop as the silent arm's tail
                ; call does.
                ld      a,(DIRECTF)
                or      a
                ret     nz
                ; CURLINE := the last stored line, which is what ERL and the
                ; " in <line>" suffix both name, not the handler's line
                ; (spec §2.1(1): handler at 100, line 110 after it -> `No RESUME
                ; in 110`; `100 GOTO 200` -> `in 200`).
                ;
                ; Same link chain find_line_bc walks, stopping at the same $0000
                ; terminator, which is the cell CURLINE points at, so the walk
                ; cannot miss. BC trails HL by one line and is pre-seeded, so an
                ; empty program (unreachable: RUN clears ONEFLG) still writes a
                ; defined value.
                ld      hl,(TXTTAB)  ; program start (a cartridge program sits at TEXT+1)
                ld      b,h
                ld      c,l
e21_walk:
                ld      e,(hl)              ; DE = this line's link
                inc     hl
                ld      d,(hl)
                dec     hl                  ; HL = this line's link-field address
                ld      a,d
                or      e
                jr      z,e21_last          ; HL is the terminator -> BC is the last line
                ld      b,h                 ; BC := this line, then step HL to the next
                ld      c,l
                ex      de,hl
                jr      e21_walk
e21_last:
                ld      (CURLINE),bc
                ld      a,21
                call    seterr_rec          ; sets ERL := that line (run mode; the gate
                                            ; above proved DIRECTF==0)
                ld      hl,err_no_resume    ; falls into fre_abort_low, which clears
                                            ; ONEFLG on the way through, then prints
                                            ; the message and " in <line>"
; --- fre_abort_low: the PRDEST-zero + fresh-line + print tail of ------------
; raise_error (interp.asm page 1 jumps here). The
; reference starts every runtime error message at column 0: if the aborted
; statement left the cursor mid-line (e.g. `PRINT"[";B(-1)` printed the `[`),
; it emits a CRLF first; at column 0 it prints no blank line (as the
; VG-8020 does; basic_probe_arrays.py). CSRX is the 1-based cursor column.
; In: HL = message string.  pchar preserves all registers.
fre_abort_low:
                ; The abort is depth-independent, like the trap branch in
                ; raise_error_hl (docs/spec-basic-abort-depth.md §4). Errors
                ; raised one `call` deeper than the statement handler
                ; (get_byte_arg, get_vram_arg, fac_to_int_addr, the ev_ff_arg
                ; leaves) must not `ret` into the helper's caller, so SP is
                ; reset to SAVSTK here.
                ;
                ; The `ret` at the end of the print tail is then exactly right in
                ; both modes: run_prog and dl_cmd each `ld (SAVSTK),sp`
                ; immediately before entering the run loop, and the loop's normal
                ; exit is a `ret` at that same depth. So this reset plus the
                ; tail's `ret` is the ordinary end-of-RUN / end-of-line exit,
                ; taken early. (rp_lp reaches its exit by `jp cont_record`, a
                ; tail call, so cont_record's `ret` is that loop-exit `ret`.)
                ;
                ; Reset first, before the message is printed: the printing
                ; routines push and pop below the new SP and never touch the word
                ; at it, which is the return address the tail consumes.
                ld      sp,(SAVSTK)
                ; An untrapped abort stops the music (run and direct mode alike,
                ; hence here in the funnel); a trapped error does not, and that
                ; branch left at raise_error_hl already. HL (the message) is
                ; preserved by the call. Both references
                ; (docs/spec-basic-gicini.md).
                call    psg_silence
                ; ENDFLAG := 1 is the `inc a` after PRDEST below: an untrapped
                ; runtime error aborts the RUN, so the run loop's post-`call exec`
                ; ENDFLAG check (program.asm rp_exec) unwinds to the REPL. This is
                ; the single abort funnel; the program.asm/interp.asm error sites
                ; `jp fre_abort_low`. Harmless in direct mode (run_prog + ex_cont
                ; re-clear ENDFLAG before any run). (docs/spec-basic-error-handling.md)
                xor     a
                ; An abort ends the handler context; otherwise ONEFLG would stay
                ; 1 back to the prompt and the next error would force-abort
                ; instead of trapping (measured against the VG-8020;
                ; docs/spec-basic-oneflg-reset-scope.md §4).
                ; Unconditional on purpose, no DIRECTF gate: a direct-mode error
                ; also kills the handler context of a merely suspended run (the
                ; reference then reports "RESUME without error in <line>" from
                ; inside the CONTinued handler). Raisers that never set the flag
                ; store an already-0 value, a no-op.
                ld      (ONEFLG),a
                ld      (PRDEST),a          ; error text always goes to the screen
                inc     a                   ; A = 1
                ld      (ENDFLAG),a         ; the run stops
                ld      a,(CSRX)
                cp      2                   ; CSRX is 1-based: 1 = column 0; carry is
                                            ; also set for 0, which never occurs on
                                            ; hardware but does in the host test
                                            ; harness (zeroed RAM, no screen) and
                                            ; must not add a leading CRLF there
                                            ; Evidence: tests/msxtest.py.
                call    nc,print_crlf       ; mid-line (CSRX>=2) -> fresh line first
                ; A run-mode error appends " in <line>"; a direct-mode error
                ; prints unchanged (docs/spec-basic-error-handling.md §5.4; DIRECTF
                ; derivation: docs/spec-basic-direct-ctrl.md §5). The line named is ERRLIN, not the current
                ; one, and ERRLIN also decides whether one is named: the two
                ; agree except for a bad DATA item, which the VG-8020 reports in
                ; the DATA line (`Syntax error in 20` from line 30, also from a
                ; `READ A` typed at the prompt). record_errline writes ERRLIN =
                ; 65535 for every other direct-mode error, so that value is the
                ; "no line" test. A re-raise (`ON ERROR GOTO 0`) keeps the
                ; original ERRLIN and printed that line already. The body is
                ; printed first (print_msg_stopcr is the body alone, without the
                ; CRLF print_msg would add), so ERRLIN is read afterwards.
                ; (docs/spec-basic-msgenc-carve.md §4.2/§4.3)
                ; Evidence: evidence/readerl_run.out.
                call    print_msg_stopcr
                ld      hl,(ERRLIN)
                ld      a,h
                and     l
                inc     a                   ; Z iff ERRLIN = 65535
                jp      nz,print_in_hl      ; " in <ERRLIN>" + CRLF (program.asm)
                jp      print_crlf          ; no line: the CRLF print_msg would add

; The reference's ERR 21 text. err_msgtab entry 21 (basic/missing.asm) points
; here, which also makes `ERROR 21` print it.
err_no_resume:  db      "No RESUME",0


; --- vars_reset: no variables and no arrays ---------------------------------
; The variables begin right after the program, so whenever PRGEND moves (every
; program edit) they are gone. Like stock MSX-BASIC, a program edit clears them all.
; Callers: new_prog and new_prog_quiet (basic/files.asm), run_prog, clr_done,
; relink (here and in the sub-ROM lineedit tenant).
; Also resets the string heap (heap_reset, basic/str-engine.asm): the whole
; chain (scalars, string scalars, arrays) is wiped, so nothing live can hold a
; reference into the heap and it is reclaimed at once. clear_vars (vars.asm)
; makes the same call, so run_prog/ex_clear see it twice (idempotent);
; relink and a standalone new_prog (LOAD) call vars_reset without clear_vars.
; Clobbers A, B, C, H, L.
vars_reset:
                ; Clearing the variable world disarms `ON ERROR` (VG-8020, 14
                ; cases; docs/spec-basic-onelin-reset-scope.md §3/§4): RUN, NEW,
                ; CLEAR (direct or in-run, MAXFILES too: it ends `jp clr_done`)
                ; and every program edit disarm; DIM, string traffic, a plain
                ; direct statement and a STOP/CONT suspension do not. That is
                ; exactly this routine's callers, which is why the zero lives
                ; here and not in clear_vars: a program edit never reaches
                ; clear_vars. It is not an invalidation of a stale link address:
                ; the reference disarms on an append that moves nothing. Placed at
                ; the head so DIM/string traffic cannot reach it on its own.
                ld      hl,0
                ld      (ONELIN),hl
                ; The DATA cursor obeys the same rule (the reference also resets
                ; it on CLEAR and on a program edit). State 3 means "unpositioned,
                ; from the program top"; `read_one_value` (sub ROM) resolves it,
                ; so RESTORE's own 0 + RESTORE_LINE contract is untouched.
                ; Evidence: evidence/kwt3_datareset.py.
                ld      a,3
                ld      (DATASTATE),a
                call    heap_reset
                ld      hl,(PRGEND)
                inc     hl
                inc     hl                  ; HL = PRGEND+2 (empty scalar region)
; vars_empty: HL = where the variables begin -> there are none, and no arrays.
vars_empty:
                ld      (VARTAB),hl
                ld      (ARYTAB),hl
                ld      (STREND),hl
                ret

; --- ary_parse_call: BC = the name, D = the type, E = the op (0 use, 1 DIM), HL at the '(' ---
; Evaluates the subscript list and applies it (ary_apply, basic/files.asm): out as there.
; Each subscript is stored as `\` and MOD convert theirs (rounded toward zero; past an integer is
; Overflow), and a negative one is Illegal function call at once, before the next is read, as on the
; VG-8020 (`A(-1,1/0)`). A malformed list is Syntax error.
; A subscript can itself use an array, so the values and the name stay on the stack until the ')';
; only then are the ARY_ cells written. Any number of dimensions fits. An error resets the stack.
; Stack between two subscripts: [count], the values with the last on top, [name], [type:op], [return].
; Clobbers A, BC, IX.
; Evidence: evidence/vartab_run.out.
ary_parse_call:
                push    de
                push    bc
                ld      b,0
                push    bc                  ; the count
apsub_lp:
                call    inc_eval            ; past the '(' or ','
                push    hl
                call    fac_to_int_strict   ; DE = the subscript
                pop     hl
                bit     7,d
                jp      nz,ev_f_ifc
                pop     bc
                push    de
                inc     b                   ; (a line holds far fewer than 256)
                push    bc
                call    skip_comma
                jr      z,apsub_lp
                cp      ')'
                jp      nz,ev_f_empty
                inc     hl
                ld      (ARY_CUR),hl
                pop     bc
                jp      ary_apply

; --- vnk_paren: var_name_key, then skip_spaces / cp '(' ------------------------
; DIM, ERASE and tgt_parse (vars.asm) all ask "is a `(` next, spaces aside?"
; right after the name. Out: as var_name_key (BC = key, VARTYPE) + A = the
; first non-space, HL on it, Z iff '('. No stack use, no error exit.
vnk_paren:
                call    var_name_key
                call    skip_spaces
                cp      '('
                ret
; --- ex_dim: DIM statement. HL enters on the DIM token. ---------------------
; For each comma-separated NAME[(b0[,b1...])]: parse the name (a `$` string name
; is live: docs/spec-basic-arrays-slice3-strings.md §5.2), then the bound
; list via ary_parse_call (a DIM bound list has the same shape as a subscript
; list), which also makes the array. Loops on ','.
; An item with no `(` is accepted and ignored: it creates nothing, so
; `DIM A:DIM A(2)` reports no Redimensioned array (as both references;
; docs/spec-basic-dimbare.md). Only
; the missing bound list is tolerated: `DIM A,`, a bare `DIM`, `DIM 1` and
; `DIM $` still raise a syntax error and `DIM A(` still raises ERR 24.
;
ex_dim:
                inc     hl                  ; past the DIM token
ed_lp:
                call    req_letter          ; a name, or Syntax error
                call    vnk_paren           ; BC = the name, (VARTYPE) = its type
                jr      nz,ed_next          ; no bound list: nothing is made
                ld      a,(VARTYPE)
                ld      d,a
                ld      e,1                 ; op = DIM
                call    ary_parse_call
ed_next:                                    ; list continuation; also reached by an
                                            ; item with no bound list
                call    skip_comma
                jr      nz,ed_done
                inc     hl
                jr      ed_lp
ed_done:
                jp      exec_stmt

; --- ex_erase: ERASE statement. HL enters on the ERASE token. --------------
; docs/spec-basic-arrays-slice2-erase.md §4.1.
; For each comma-separated bare NAME (no bound/subscript list): parse the
; name and type with var_name_key, then ary_erase (basic/files.asm). Two kinds of error:
;   Syntax error: no name where one is expected (bare ERASE, a stray comma, a digit), or a `(` after
;     the name (`ERASE A(1)`);
;   Illegal function call: no array by that name and type.
; Left to right, first bad name wins: names already processed stay erased.
;
ex_erase:
                inc     hl                  ; past the ERASE token
ee_lp:
                call    req_letter          ; CF set = letter. This one peek covers
                                            ; every Tier-A "no name where a name is
                                            ; expected" case: bare ERASE (EOL), a
                                            ; leading/trailing/double comma, and a
                                            ; numeric argument (digit)
                call    vnk_paren           ; BC=key, HL past name; (VARTYPE) = 2/4/8, or
                                            ; DEFTBL_STR for a `$` name and a DEFSTR-bare
                                            ; one alike; also skip_spaces / cp '('
                jr      z,ee_synerr         ; Tier A: `ERASE A(` -- subscript form
                push    hl
                ld      a,(VARTYPE)
                call    ary_erase
                pop     hl
                call    skip_comma
                jr      nz,ee_done
                inc     hl
                jr      ee_lp               ; next name
; An alias of ed_done, not a second copy (position-independent by
; tools/dupspan_indep.py); every call site keeps the name.
ee_done         equ     ed_done
ee_synerr_pop:                              ; ex_def_err (usr.asm) aliases this and
                pop     af                  ; still arrives with AF pushed; ERASE
ee_synerr:                                  ; itself pushes nothing
                jp      stmt_error

; asw_wb_int: reached only as vars.asm's `vsf_wb_int`; the array store itself
; is ary_store_write in basic/program.asm.
asw_wb_int:
                ld      de,(VS_INT_VAL)     ; the coerced value
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ret

; --- ex_let_arr: array-element assignment  A(i[,j...]) = <expr> -----------
; BC=key, (VARTYPE)=type, HL=cursor at '(' on entry (reached from ex_let,
; interp.asm, right after var_name_key). Resolves the element address via
; ary_op0_vt before evaluating the right side, so a right side that uses arrays
; itself can reuse the ARY_ cells without disturbing the resolved target. Then
; coerces+stores like the scalar path (var_store_fac's contract, mirrored by
; ary_store_write).
;
; The RHS `eval` can allocate a scalar, and a scalar allocation shifts the
; whole array region up by the entry's size, so the resolved element address
; would go stale. Everything at or above ARYTAB shifts by exactly the amount
; ARYTAB moves, so the address is corrected by the before/after ARYTAB delta:
; ary_snapshot_offset / ary_apply_offset (basic/vars.asm, page 1) do the work.
; No current expression allocates a scalar (VARPTR only finds, as the VG-8020; LET/FOR
; create their target before the right side); the correction stays as a guard
; (docs/spec-basic-arrays-slice4b-scalar-reloc.md §13a).
ex_let_arr:
                call    ary_op0_vt     ; HL=cursor, DE=elem_addr
                ; z80flow: depth 0
                call    ary_snapshot_offset ; push [OFFSET]=ARYTAB-ADDR
                                            ; (page 1); HL=cursor preserved
                ld      a,(ARY_TYPE)
                push    af                  ; [TYPE]
                call    skip_eq             ; skip_spaces + cp EQ_TOKEN
                jp      nz,ela_err
                call    inc_eval            ; DE=RHS value, HL=cursor advanced
                                            ; [TYPE],[OFFSET] are not popped on an
                                            ; error: raise_error re-bases SP
                pop     af                  ; TYPE
                ex      (sp),hl             ; [CURSOR] takes [OFFSET]'s slot; HL=OFFSET
                push    hl                  ; [OFFSET] back on top for the apply
                call    ary_apply_offset    ; pops [OFFSET]; HL = the CORRECTED element
                                            ; address (DE holds the live RHS value/FAC,
                                            ; untouched, which ary_store_write reads)
                call    ary_store_write     ; HL=elem addr,A=type; DE/FAC=RHS -> writes
                pop     hl                  ; [CURSOR] restored (it rode the stack)
ela_done:                                   ; (ex_let_arr_str's exits join here by jr)
                jp      exec_stmt
; ela_err lives in basic/vars.asm (page 1), reached via the `jp` above (out of
; `jr` range). It discards exactly two stack words, [TYPE] and [OFFSET].

; --- ev_f_arr: array-element rvalue  A(i[,j...])  --------------------------
; BC=key, (VARTYPE)=type, HL=cursor at '(' on entry (reached from ev_f_var,
; expr.asm, right after var_name_key; ev_f reaches ev_f_var only for a plain
; letter, never a function token, so a '(' after a plain name is a subscript).
; Resolves via ary_op0_vt (op=RESOLVE, auto-dim on read), then loads
; FAC/FACTYP and the DE int16 fast path like var_load_fac's value-field read.
; An error in a subscript or in the resolve raises and does not return here.
ev_f_arr:
                call    ary_op0_vt     ; HL=cursor, DE=elem_addr
                push    hl
                pop     ix                  ; IX = cursor (ev_f_var's return contract)
                ex      de,hl               ; HL = elem addr = the value field (DE dead)
                ld      a,(ARY_TYPE)
                jp      vlf_value           ; var_load_fac's value-field read:
                                            ; FACTYP, then DE = int16 or FAC + flt_to_int16

; =============================================================================
; String arrays (docs/spec-basic-arrays-slice3-strings.md).
; A string element is a 3-byte descriptor, stored like a string variable's. What is
; here is the glue at the two dispatch sites, reached from page-1 call sites through a
; `$`-name-followed-by-`(` peek (interp.asm's ex_let_str, basic/strvar.asm's
; str_eval_one), both built on
; ary_op0_resolve.
; =============================================================================

; --- ary_op0_resolve: BC=key, A=type, HL=cursor at '(' -> resolves an ------
; array element address (op=0 RESOLVE, auto-dim on first touch). Shared by
; every resolve-then-something site: ex_let_arr (TYPE=VARTYPE) and
; ex_let_arr_str/str_eval_arr (a string).
; Out: HL=cursor, DE=element address (== ARY_ADDR). An error raises.
; Clobbers A,B,C,D,E,H,L,IX.
; It must CALL ary_parse_call, not fall into it: one call frame less under
; every array reference shifts the out-of-memory edge by 2 B (the VG-8020
; refuses there). The `ary_op0_vt` entry (type = (VARTYPE)) falls into it and
; keeps that depth.
ary_op0_vt:                                 ; the same, type = (VARTYPE) (ex_let_arr, ev_f_arr)
                ld      a,(VARTYPE)
ary_op0_resolve:
                ld      d,a                 ; TYPE
                ld      e,0                 ; op = 0 (RESOLVE, auto-dim)
                call    ary_parse_call
                ret

; --- ex_let_arr_str: string array-element assignment  S$(i[,j...])=<expr$> -
; BC=key, HL=cursor at '(' on entry (reached from ex_let_str, interp.asm,
; right after var_name_key; a `$` name followed by '(' is a subscript, the
; string sibling of the ex_let_arr / ev_f_arr disambiguation). Resolves
; elem_addr via ary_op0_resolve (type=1) BEFORE evaluating the RHS: the RHS's
; str_eval may itself resolve a nested array element through str_eval_arr,
; which clobbers the shared ARY_KEY/ARY_TYPE/ARY_NIDX/ARY_IDXP/ARY_ADDR param
; block. So the LHS element address is kept on the stack, not in RAM, across
; str_eval (the same hazard and fix as ex_let_arr). Once the RHS is stable
; (STRPTR set, no further array engine calls to race), the LHS address is
; re-published as ARY_ADDR and op=3 (COPY_STR) does the copy; it must run
; strictly after the RHS is done, never fused with the resolve.
;
; Like ex_let_arr, a VARPTR sub-argument in the RHS (S$(0)=MID$(A$,VARPTR(B)))
; can allocate a scalar during str_eval and shift the array region, so the
; address is guarded by ary_snapshot_offset / ary_apply_offset (basic/vars.asm,
; page 1): one [OFFSET] word on the stack.
ex_let_arr_str:
                ld      a,DEFTBL_STR
                call    ary_op0_resolve     ; HL=cursor, DE=elem_addr
                call    ary_snapshot_offset ; push [OFFSET] -- guarded across str_eval
                call    skip_eq             ; skip_spaces + cp EQ_TOKEN
                jp      nz,elas_err
                call    str_eval_next       ; past '=', STRPTR -> RHS
                                            ; descriptor, HL advanced, CF=ok
                jp      nc,elas_typecheck   ; not a string operand: a valid NUMERIC RHS
                                            ; is Type mismatch, junk stays syntax
                                            ; error (basic/missing.asm); [OFFSET] is
                                            ; still on the stack and elas_typecheck
                                            ; pops it
                call    ary_apply_offset_hl_sub ; pops [OFFSET]; HL=cursor
                                            ; PRESERVED (str_eval's own advance),
                                            ; DE = the CORRECTED elem_addr
                push    hl
                ex      de,hl
                call    let_ref_at          ; the scalar LET's store (basic/str-engine.asm)
                pop     hl
                jr      ela_done            ; ex_let_arr's exec_stmt tail
; elas_err lives in basic/vars.asm (page 1), reached via `jp` above (out of `jr` range); it
; discards exactly one stack word ([OFFSET]).

; --- str_eval_arr: string array-element rvalue  S$(i[,j...]) ---------------
; BC=key, HL=cursor at '(' on entry (reached from str_eval_one, basic/
; strvar.asm, right after var_name_key; a `$` name followed by '(' is a
; subscript: str_eval_one's variable case is reached only for a plain `$` name,
; never a string function token). Resolves via ary_op0_resolve (type=1,
; auto-dim on read), then sets STRPTR = elem_addr directly and joins
; str_eval_ok: the element already is a valid [len][bytes] descriptor, so every
; string consumer reads it in place (zero-copy, as an in-place STRTAB
; descriptor). A subscript error raises inside ary_op0_resolve.
str_eval_arr:
                ld      a,DEFTBL_STR
                call    ary_op0_resolve     ; HL=cursor, DE=elem_addr
                ld      (STRPTR),de
                jp      str_eval_ok

; =============================================================================
; DEFSTR/numeric type boundary (docs/spec-basic-deftbl-strcode.md §4)
; =============================================================================
; A DEFtbl code (namespace P: 2/3/4/8, sysvars.inc DEFTBL_STR) and a variable-
; chain type code (namespace C: 2/4/8 numeric, 1 string) are different
; alphabets that overlap on the numeric values. Passing a P code into a C
; position unchecked works only while P's string code equals C's (both 1).
; The checked crossing below: a STRING default is not a numeric type, and
; reaching it with one is ERR 13, as both references answer (spec §3).
;
; Sited in the low region because its caller is in page 1 (the two are co-mapped
; slot-0 pages, so a leaf like this moves between them freely and an ordinary
; in-slot `call` reaches it).
;
; Raising from here is depth-independent: fre_abort_low resets SP from SAVSTK as
; its first act (interp.asm ra_abort), so a caller with its text cursor still
; pushed is safe. Same contract ex_for's `jp z,type_mismatch_error` relies on.
;
; Clobbers A and flags ONLY. BC/DE/HL survive, which ev_f_var needs (HL = the
; advanced cursor).

; --- check_vartype_num: (VARTYPE) must not be a string default ---------------
; For ev_f_var (basic/expr.asm), a variable read in a NUMERIC context. Called
; before the `cp '('` dispatch, so one check covers the scalar road and the
; array-element road (ev_f_arr). It reads (VARTYPE) itself rather than taking
; A, so page 1 pays 3 bytes for the guard instead of 6. var_name_key writes
; DEFTBL_STR for a `$` name, so `B=1+A$` is Type mismatch rather than a silent
; read of the numeric `A`.
check_vartype_num:
                ld      a,(VARTYPE)         ; var_name_key's resolved type
                cp      DEFTBL_STR
                jp      z,type_mismatch_error   ; ERR 13 -- a string default is not
                                                ; a numeric type (both references)
                ret
