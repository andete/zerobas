; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; arrays.asm -- BASIC arrays, DIM and ERASE (main-ROM glue half).
; docs/spec-basic-arrays.md §10. The array engine (ary_find/ary_alloc/
; ary_resolve, the descriptor walk, offset arithmetic, bound checks, DIM
; allocation) lives in the sub-ROM page-0 tenant sub/arrays.asm
; (SUBROM_IDX_ARY), a pure-RAM leaf that calls nothing resident in the main
; ROM. This file keeps the parts that must see the main ROM's `eval`/var
; machinery (page-0 low region, switched out while the tenant runs) or FAC:
;   - ex_dim: parses `NAME(b0[,b1...])[,...]`, `eval`s each bound, then
;     dispatches to the tenant (op=DIM) for the allocation.
;   - ex_let_arr / ev_f_arr: parse + `eval` each subscript, dispatch to the
;     tenant (op=RESOLVE, auto-dim on read) for the element address, then do
;     the FAC<->element copy and type coercion (reusing var_store_fac/
;     var_load_fac's value-field codec).
;   - vars_reset / ary_reset: vars_reset re-anchors ARYTAB=PRGEND+2 (the
;     scalar region), then falls into ary_reset, which rewrites the "no
;     arrays" sentinel at ARYTAB, whenever the program area is rebased
;     (docs/spec-basic-arrays-slice4b-scalar-reloc.md §3b). Pure RAM, so it
;     stays main-side rather than going through the sub-ROM.
;   - ary_parse_call: the shared "eval a comma-separated int-expr list in
;     parens, publish the param block and call the engine" front end, used by
;     ex_dim (bound list) and ex_let_arr/ev_f_arr (subscript list, via
;     ary_op0_resolve). The subscripts stay on its own stack frame, so the
;     engine call must happen inside it.
;   - ex_erase (ERASE), ex_let_arr_str and str_eval_arr (string array elements),
;     check_vartype_num, and ary_errmap (engine error codes to FPERR codes).
;   - a few error and abort routines in this region: err_syntax,
;     err_no_resume, fre_abort_low and fperr_test.
;
; Clean-room: array semantics are oracle-locked to the public MSX-BASIC
; language reference + the VG-8020 black-box capture (spec §4.1/§5); the
; descriptor layout (owned by sub/arrays.asm) is zerobas's own design. See
; sub/arrays.asm's own header and PROVENANCE.md.


; --- the arrays arc's message strings (fp_runtime_error / fre_msgtab) --------
; Array errors use the reference's capitalised wording ("Subscript out of
; range" / "Redimensioned array" / "Illegal function call"), not the lowercase
; house style of the shared messages: spec §9.5 pins the array error surface
; as exact text and the §9.7 differential compares the screen tail with the
; VG-8020 byte for byte. A negative subscript therefore gets its own FPERR
; code (8) and string here instead of the shared lowercase FPERR=3.
; (docs/spec-basic-msgenc-carve.md §4.4)
err_illegal_fn_arr:
                db      "Illegal function call",0
; FPERR=6 (fre_msgtab entry 6) is set only by ary_errmap entry 4, the
; allocation OOMs: DIM, auto-dim and the scalar insert (scv_oom). A string-body
; OOM raises its own code 5 -> ERR 14, so this text is reached only when
; variable space ran out. Capitalised like the rest of the §9.5 surface
; (VG-8020: DIM X(5000) -> "Out of memory"). program.asm's lowercase err_mem
; (store_line's crunch-time OOM) is printed directly, never via FPERR.
err_mem_arr:
                db      "Out of memory",0
; Referenced by absolute address from interp.asm's stmt_error and fre_msgtab
; entry 4.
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
; fp_runtime_error/type_mismatch_error (interp.asm page 1 jumps here). The
; reference starts every runtime error message at column 0: if the aborted
; statement left the cursor mid-line (e.g. `PRINT"[";B(-1)` printed the `[`),
; it emits a CRLF first; at column 0 it prints no blank line (§9.7
; differential tails). CSRX is the 1-based cursor column.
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
                ; Evidence: scratchpad/readerl_run.out.
                call    print_msg_stopcr
                ld      hl,(ERRLIN)
                ld      a,h
                and     l
                inc     a                   ; Z iff ERRLIN = 65535
                jp      nz,print_in_hl      ; " in <ERRLIN>" + CRLF (program.asm)
                jp      print_crlf          ; no line: the CRLF print_msg would add

; Lowercase house style, like err_resume_noerr's "resume without error"; the
; reference prints "No RESUME". err_msgtab entry 21 (basic/interp.asm) points
; here, which also makes `ERROR 21` print it.
err_no_resume:  db      "No RESUME",0

; --- fperr_test: A = (FPERR), Z set iff no fault is pending -------------------
; Shared by the sites that want the byte in A and the Z flag. It lives in page 0
; because clear.asm is a page-1 caller and the line-editor tenant runs with main
; page 1 switched out, so a page-1 helper would be unreachable from those paths.
; One site is a tail call: the array-release path has just done `ld sp,hl`, so
; SP points at its return address, and pushing a return there would land inside
; the frame it just unwound. `jp fperr_test` reuses this routine's own `ret`.
; Out: A = (FPERR), Z set iff zero.   Changes: AF only.
fperr_test:
                ld      a,(FPERR)
                or      a
                ret


; --- vars_reset: re-anchor ARYTAB = PRGEND+2 (empty scalar region), then ---
; fall through into ary_reset to write the "no arrays" sentinel at the
; re-anchored ARYTAB (docs/spec-basic-arrays-slice4b-scalar-reloc.md §3b/Q2).
; A scalar's chain address is PRGEND-relative, so whenever PRGEND moves (every
; program edit) the scalar region's base moves under it: the two regions must
; reset together, or the old scalars sit at the wrong address (or under
; program text). Like stock MSX-BASIC, a program edit clears all variables.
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
                ; Evidence: scratchpad/kwt3_datareset.py.
                ld      a,3
                ld      (DATASTATE),a
                call    heap_reset
                ld      hl,(PRGEND)
                inc     hl
                inc     hl                  ; HL = PRGEND+2 (empty scalar region)
                ld      (ARYTAB),hl
                ; The published VARTAB is this same PRGEND+2, and this routine's
                ; callers are every path that moves PRGEND (clear_vars is not one).
                ld      (VARTAB),hl
                ; fall through: write the "no arrays" sentinel at (ARYTAB)

; --- ary_reset: write the "no arrays" sentinel at the current ARYTAB -------
; Idempotent. Reached through vars_reset's fall-through (every external call
; site); also callable standalone. Clobbers A, HL.
ary_reset:
                ld      hl,(ARYTAB)         ; HL = ARYBASE
                xor     a
                ld      (hl),a
                inc     hl
                ld      (hl),a
                ret

; --- ary_parse_call: BC=key, D=type, E=op, HL=cursor at '(' ----------------
; -> Z (engine ok) / NZ (FPERR set, already mapped); HL = cursor past ')'.
; Parses the comma-separated int-expr list (int16, strict domain via
; fac_to_int_strict, as for \, MOD, AND/OR/XOR/NOT operands and a variable
; store, §9.3), publishes the ARY_OP..ARY_IDXP param block, and makes the
; engine call. On a malformed list (missing ','/')') it raises the deferred
; FPERR=4 "syntax error" via ev_f_empty (the ev_mc_arg family's malformed-call
; idiom) and skips the call. An operand error inside a subscript expression
; leaves FPERR already set by eval()/fac_to_int_strict; it is not re-checked
; mid-parse (first error wins, deferred to the statement boundary).
;
; Parse and engine call are one routine because the subscripts stay on this
; routine's own stack frame (no fixed-size buffer, so no cap on the number of
; dimensions; docs/spec-basic-arrdim-c.md), and a stack block cannot survive
; its own `ret`. The tenant is
; handed ARY_IDXP = &subscript 0 and walks downward; see basic/sysvars.inc's
; ARY_IDXP note. The block survives the call: subrom_call/CALSLT pushes
; strictly below SP and the block sits above it, and ary_engine_call's pushes
; are balanced, so SP at apc_release equals SP at the close paren, which is
; what makes the `2n+4` release arithmetic correct.
;
; Re-entrant: a subscript expression can itself contain an array rvalue,
; X(X(0)), whose inner ev_f_arr runs this parse again on the same global param
; block. The values are therefore collected on the CPU stack (each nesting
; level gets its own region) and the block is written atomically only at the
; close paren, after the last eval() has returned, so an inner publish+call+read
; completes strictly before the outer's. ARY_CUR rides on the same argument.
; Loop stack shape between evals: [COUNT(B), v_{n-1} .. v_0, KEY, TYPE:OP,
; RET]; the count word is on top so eval's own balanced pushes never disturb it.
; Clobbers A,B,C,D,E,H,L,IX.
ary_parse_call:
                push    de                  ; [TYPE:OP] guarded across eval
                push    bc                  ; [KEY]
                ld      b,0
                push    bc                  ; [COUNT] = 0 (C = don't-care)
apsub_lp:
                call    inc_eval            ; past '(' / ',' (eval skips the blanks):
                                            ; DE=value, HL=cursor advanced
                push    hl                  ; guard the cursor: fac_to_int_strict
                                            ; clobbers HL on the float path (FACTYP
                                            ; 4/8) but returns early with HL intact
                                            ; for FACTYP=2, so variable subscripts
                                            ; (default DOUBLE) would otherwise hit
                                            ; the ','/')' check with a trashed
                                            ; cursor. Same idiom as eval_addr
                                            ; (float-arith.asm).
                call    fac_to_int_strict   ; DE=strict int16 (FPERR=1 on overflow)
                pop     hl                  ; cursor restored
                pop     bc                  ; B = count so far
                push    de                  ; [VALUE] collected on the stack
                inc     b                   ; B cannot wrap: `DIM A(0,...)` is 2n+9
                                            ; characters and LINEMAX is 96, so
                                            ; n <= 43 (a 255-char line reaches 123)
                push    bc                  ; [COUNT] back on top
                call    skip_comma
                jr      z,apsub_lp          ; inc_eval steps past the ','
                cp      ')'
                jp      nz,ev_f_empty       ; malformed list: ev_f_empty raises at once
                                            ; and raise_error re-bases SP, so the
                                            ; frame is never unwound here
apsub_close:
                inc     hl                  ; past ')'
                ld      (ARY_CUR),hl        ; park the cursor: CALSLT clobbers HL and
                                            ; no [CURSOR] push is held for us
                pop     bc                  ; B = n
                ld      a,b
                ld      (ARY_NIDX),a        ; the block is written only here,
                add     a,a                 ; after every subscript eval is done
                dec     a
                dec     a                   ; A = 2n-2
                ld      l,a
                ld      h,0
                add     hl,sp               ; HL = &subscript 0 -- the high end, since
                                            ; subscript 0 was pushed first
                ld      (ARY_IDXP),hl
                inc     hl
                inc     hl                  ; HL = &[KEY], just over the value block
                                            ; (the guards were pushed before eval)
    IF ARY_TYPE != ARY_KEY+2
                db      APSUB_CLOSE_NEEDS_ARY_TYPE_EQ_ARY_KEY_PLUS_2
    ENDIF
                ld      de,ARY_KEY
                ldi
                ldi                         ; [KEY] -> ARY_KEY, low byte first, as
                                            ; `ld (ARY_KEY),bc` stores; DE = ARY_TYPE.
                                            ; LDI's BC decrement is dead: n is
                                            ; already in ARY_NIDX
                ld      a,(hl)
                ld      (ARY_OP),a          ; [TYPE:OP] low  = E = op
                inc     hl
                ldi                         ; [TYPE:OP] high = D = type -> ARY_TYPE
                call    fperr_test
                jr      nz,apc_release      ; a subscript expression already failed:
                                            ; first error wins, no engine call
                call    ary_resolve_fast    ; -> Z ok / NZ: FPERR already mapped+set
                                            ; (basic/files.asm: a 1-subscript read in
                                            ; main, the rest via ary_engine_call)
apc_release:
                ; Release the whole frame. (ARY_NIDX) is the only surviving record
                ; of n; SP is unchanged across ary_engine_call, so it still points
                ; at subscript n-1.
                ld      a,(ARY_NIDX)
                add     a,a
                add     a,4
                ld      l,a
                ld      h,0
                add     hl,sp
                ; the whole frame released: 2n value words + [KEY] + [TYPE:OP]
                ; z80flow: ld-sp 0
                ld      sp,hl               ; SP -> the return address
                ld      hl,(ARY_CUR)        ; HL = cursor past ')'
                jr      fperr_test          ; tail call: non-zero here exactly when
                                            ; something failed, with no shadow
                                            ; registers

; (ary_engine_call lives in basic/input.asm: it refills bytes the stack
; parameter block freed in front of a pinned address.)
; ary_errmap: ARY_ERR 1..5 -> FPERR (§4.1 dispositions)
ary_errmap:
                db      5                   ; 1 Subscript-oor  -> 5 Subscript out of range
                db      8                   ; 2 Illegal-fn/neg -> 8 Illegal function call
                                            ;   (arrays' own capitalised message, not the
                                            ;   shared lowercase FPERR=3)
                db      7                   ; 3 Redimensioned  -> 7 Redimensioned array
                db      6                   ; 4 OOM            -> 6 Out of memory
                                            ;   (err_mem_arr; FPERR=6 has no other
                                            ;   setter). The allocation OOM: an array
                                            ;   (ary_alloc's aal_oom) or a scalar
                                            ;   (scv_oom) that will not fit variable
                                            ;   space.
                db      FPERR_STROOM        ; 5 String-heap OOM -> 14 Out of string
                                            ;   space (docs/aryoos-msx1-
                                            ;   characterization.md). aeng_copy_str's
                                            ;   heap_alloc failed: a string body that
                                            ;   will not fit the `CLEAR n` pool, a
                                            ;   different exhaustion from entry 4.
                                            ;   The split is by site, not by type:
                                            ;   `CLEAR 100:DIM A$(20000)` is a string
                                            ;   array and answers `Out of memory`
                                            ;   (its slots are variable space, so it
                                            ;   fails at aal_oom and keeps entry 4).
                                            ;   The symbol, not a literal: with
                                            ;   CLEARPOOL off FPERR_STROOM is 6 and
                                            ;   this entry collapses onto `Out of
                                            ;   memory`, as the str-engine.asm sites do.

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
; list), which also dispatches to the tenant (op=DIM) for the redim check and
; the allocation. Loops on ','.
; An item with no `(` is accepted and ignored: it creates nothing, so
; `DIM A:DIM A(2)` reports no Redimensioned array (as both references;
; docs/spec-basic-dimbare.md). Only
; the missing bound list is tolerated: `DIM A,`, a bare `DIM`, `DIM 1` and
; `DIM $` still raise a syntax error and `DIM A(` still raises ERR 24.
;
; String-ness is detected with var_str_type before var_name_key (which clobbers
; everything incl. flags) and carried across it on the stack. (VARTYPE) cannot
; be trusted for a `$` name: vnk_dollar hardcodes VARTYPE=8, identical to a
; default-double `A`. So a string name forces type=1, giving `DIM S$(5)` a real
; string descriptor instead of an 8-byte-element double one
; (docs/spec-basic-arrays-slice2-erase.md §4.1).
ex_dim:
                inc     hl                  ; past the DIM token
ed_lp:
                call    rl_vst              ; a DIM target must start with a letter
                                            ; (rejects a bare `$` or a digit name,
                                            ; as ex_erase's req_letter does); then
                                            ; var_str_type: A=1/CF set iff a `$`
                                            ; suffix or a DEFSTR-defaulted bare name.
                                            ; HL NOT advanced.
                push    af                  ; [STR?] -- survives var_name_key
                call    vnk_paren           ; BC=key, HL past name; (VARTYPE)=type;
                                            ; then skip_spaces / cp '('
                jr      z,ed_haveparen
                ; No bound list: the item is accepted and ignored (see the header),
                ; re-entering ed_lp through ed_next so its letter guard still
                ; rejects `DIM A,`, a bare `DIM`, `DIM 1` and `DIM $`. Of those,
                ; `DIM` and `DIM A,` fail at the guard; `DIM 1` and `DIM $` leave
                ; the offending token under HL and fail in exec_stmt.
                pop     af                  ; discard [STR?] -- nothing is created
                jr      ed_next
ed_haveparen:
                pop     af                  ; recover string-ness (CF set iff string)
                ld      a,(VARTYPE)         ; numeric default: type 2/4/8 as parsed
                jr      nc,ed_settype
                ld      a,1                 ; string name -> force type=1 so the
                                            ; element is sized as a string
                                            ; (elsize_from_type, sub/arrays.asm),
                                            ; not as a double
ed_settype:
                ld      d,a                 ; TYPE
                ld      e,1                 ; op = DIM
                call    ary_parse_call      ; parses the bound list, publishes the
                                            ; block and calls the engine -> Z ok /
                                            ; NZ: FPERR set; HL = cursor past ')'
                jp      nz,fp_runtime_error ; the bound-list parse or the engine
                                            ; aborted; ary_parse_call has already
                                            ; released its frame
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
; name+type via var_name_key (the shared identity derivation: any drift in
; (name0,name1,type) desyncs ary_find), then dispatch to the tenant (op=ERASE)
; to free it. A string name (explicit `$` or DEFSTR-defaulted bare) is forced
; to type=1 so ary_find can never match a numeric array; (VARTYPE) alone would
; not do, since vnk_dollar hardcodes VARTYPE=8 for a `$` suffix, identical to a
; default double (`ERASE A$` would free the numeric `A`). Two error tiers:
;   Tier A `stmt_error` (lowercase house-style "syntax error", not the
;     reference's capitalised "Syntax error") -- a malformed token where a NAME
;     is expected (bare ERASE, leading/trailing/double comma, a digit), or a
;     `(` right after a name (ERASE A() / ERASE A(1)).
;   Tier B `fp_runtime_error` (ARY_ERR=2 -> ary_errmap -> FPERR=8, "Illegal
;     function call") -- a well-formed bare name that ary_find can't match
;     (never dimmed, already erased, or a type mismatch: type is part of array
;     identity).
; Left to right, first bad name wins: names already processed stay erased.
;
; Unlike ex_dim there is no bound list, so no ary_parse_call, but the cursor
; still must not ride in HL across ary_engine_call: the sub-ROM call passes
; HL/DE through and returns whatever the tenant (which clobbers everything)
; left there. ex_erase therefore pushes the cursor around the call itself.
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
                ld      (ARY_KEY),bc
                ld      a,(VARTYPE)         ; numeric: type 2/4/8 as-is
                cp      DEFTBL_STR
                jr      nz,ee_settype
                ld      a,1                 ; string name -> type=1: no numeric array
                                            ; can carry it, so ary_find never matches
                                            ; one; explicit `$` and DEFSTR-bare both
                                            ; land here
ee_settype:
                ld      (ARY_TYPE),a
                ld      a,2
                ld      (ARY_OP),a          ; op = ERASE
                push    hl                  ; [CURSOR] -- guard across ary_engine_call
                                            ; (the tenant clobbers HL)
                call    ary_engine_call     ; -> Z ok / NZ: FPERR already mapped+set
                                            ; (ARY_ERR=2 -> FPERR=8, Tier B)
                pop     hl                  ; [CURSOR] restored either way (harmless on
                                            ; the abort path: fp_runtime_error never
                                            ; reads HL)
                jp      nz,fp_runtime_error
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
; ary_op0_vt (the sub-ROM tenant op=RESOLVE, wrapped) BEFORE evaluating the RHS,
; so a self-referencing RHS like A(1)=B(2) or A(1)=A(1)+1 can reuse the shared
; param-block subscript scratch (ARY_NIDX/ARY_IDXP, transient, reused by every
; array reference) without disturbing the already-resolved target. Then
; coerces+stores like the scalar path (var_store_fac's contract, mirrored by
; ary_store_write).
;
; The RHS `eval` can allocate a scalar, and a scalar allocation shifts the
; whole array region up by the entry's stride, so the resolved element address
; would go stale. Everything at or above ARYTAB shifts by exactly the amount
; ARYTAB moves, so the address is corrected by the before/after ARYTAB delta:
; ary_snapshot_offset / ary_apply_offset (basic/vars.asm, page 1) do the work.
; No current expression allocates a scalar (VARPTR only finds, as the VG-8020; LET/FOR
; create their target before the right side); the correction stays as a guard
; (docs/spec-basic-arrays-slice4b-scalar-reloc.md §13a).
ex_let_arr:
                call    ary_op0_vt     ; Z: HL=cursor,DE=elem_addr / NZ:
                                            ; HL=cursor, FPERR already set
ela_rterr:                                  ; (ex_let_arr_str's error exit joins here)
                jp      nz,fp_runtime_error ; [CURSOR] already consumed by
                                            ; ary_op0_resolve -- nothing to pop
                ; the jp nz above is taken on every path that arrives with [TYPE][OFFSET]
                ; pushed (the jr nz,ela_rterr from ex_let_arr_str): only Z falls through, at entry depth
                ; z80flow: depth 0
                call    ary_snapshot_offset ; push [OFFSET]=ARYTAB-ADDR
                                            ; (page 1); HL=cursor preserved
                ld      a,(ARY_TYPE)
                push    af                  ; [TYPE]
                call    skip_eq             ; skip_spaces + cp EQ_TOKEN
                jp      nz,ela_err
                call    inc_eval            ; DE=RHS value, HL=cursor advanced
                call    fperr_test
                jr      nz,ela_rterr        ; a type fault arrives as FPERR_TYPEMM ->
                                            ; ERR 13. [TYPE],[OFFSET] are NOT popped:
                                            ; raise_error re-bases SP (SAVSTK / repl)
                pop     af                  ; TYPE
                ex      (sp),hl             ; [CURSOR] takes [OFFSET]'s slot; HL=OFFSET
                push    hl                  ; [OFFSET] back on top for the apply
                call    ary_apply_offset    ; pops [OFFSET]; HL = the CORRECTED element
                                            ; address (DE holds the live RHS value/FAC,
                                            ; untouched, which ary_store_write reads)
                call    ary_store_write     ; HL=elem addr,A=type; DE/FAC=RHS -> writes
                pop     hl                  ; [CURSOR] restored (it rode the stack)
                call    check_fperr_only    ; coercion-time overflow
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
; Every array evaluation error is deferred (as ev_f_err): FPERR set, DE=0,
; checked at the statement boundary, never an immediate `jp` out of the
; evaluator. ary_op0_vt's NZ return (a parse-time deferred FPERR or a
; resolve-time one) lands on the `jp nz,ret_de0` below with nothing to unwind.
ev_f_arr:
                call    ary_op0_vt     ; Z: HL=cursor,DE=elem_addr / NZ:
                                            ; HL=cursor, FPERR already set (deferred)
                push    hl
                pop     ix                  ; IX = cursor (ev_f_var's return contract,
                                            ; on both exits; push/pop keep F)
                jp      nz,ret_de0          ; deferred error: DE=0, NZ kept (ret_de0 is
                                            ; flag-transparent)
                ex      de,hl               ; HL = elem addr = the value field (DE dead)
                ld      a,(ARY_TYPE)
                jp      vlf_value           ; var_load_fac's value-field read:
                                            ; FACTYP, then DE = int16 or FAC + flt_to_int16

; =============================================================================
; String arrays (docs/spec-basic-arrays-slice3-strings.md).
; The tenant (sub/arrays.asm) sizes and zero-fills a type=1
; element as an inline [len][bytes:STRMAX] value via elsize_from_type; the
; store copy is tenant-side too (op=3 COPY_STR, aeng_copy_str), a pure-RAM
; length-clamped LDIR. What is left here is the glue at the two dispatch sites,
; reached from page-1 call sites through a `$`-name-followed-by-`(` peek
; (interp.asm's ex_let_str, basic/strvar.asm's str_eval_one), both built on
; ary_op0_resolve.
; =============================================================================

; --- ary_op0_resolve: BC=key, A=type, HL=cursor at '(' -> resolves an ------
; array element address (op=0 RESOLVE, auto-dim on first touch). Shared by
; every resolve-then-something site: ex_let_arr (TYPE=VARTYPE) and
; ex_let_arr_str/str_eval_arr (TYPE=1).
; Out: Z (ok) -- HL=cursor, DE=element address (== ARY_ADDR). NZ (error,
; already FPERR-mapped by ary_engine_call) -- HL=cursor, DE undefined. No
; [CURSOR] stack word exists: ary_parse_call owns its frame and releases it
; before returning. Clobbers A,B,C,D,E,H,L,IX.
; It must CALL ary_parse_call, not fall into it: one call frame less under
; every array reference shifts the out-of-memory edge by 2 B (the VG-8020
; refuses there). The `ary_op0_vt` entry (type = (VARTYPE)) falls into it and
; keeps that depth.
ary_op0_vt:                                 ; the same, type = (VARTYPE) (ex_let_arr, ev_f_arr)
                ld      a,(VARTYPE)
ary_op0_resolve:
                ld      d,a                 ; TYPE
                ld      e,0                 ; op = 0 (RESOLVE, auto-dim)
                call    ary_parse_call      ; -> Z ok / NZ: FPERR already mapped+set;
                                            ; HL = cursor past ')'
                ret     nz
                ld      de,(ARY_ADDR)       ; Z still holds from ary_parse_call's success
                                            ; return; LD (nn) touches no flag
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
                ld      a,1                 ; type = 1 (string; only reached for a
                                            ; `$` name)
                call    ary_op0_resolve     ; Z: HL=cursor,DE=elem_addr / NZ:
                                            ; HL=cursor, FPERR already set
                jr      nz,ela_rterr        ; [CURSOR] already consumed by
                                            ; ary_op0_resolve -- nothing to pop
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
                call    fperr_test
                jp      nz,elas_abort_fp    ; a subscript/bound error aborts here, with
                                            ; the same inline check ex_let_arr uses
                                            ; (not cepb_fp, which assumes a different
                                            ; stack shape than the single [OFFSET] frame)
                call    ary_apply_offset_hl_sub ; pops [OFFSET]; HL=cursor
                                            ; PRESERVED (str_eval's own advance),
                                            ; DE = the CORRECTED elem_addr
                ld      (ARY_ADDR),de       ; re-publish as op=3's INPUT (STRPTR
                                            ; already holds the stable RHS)
                call    ary_let_ref         ; a RHS in the program text is stored by
                jr      z,ela_done          ; reference (as the VG-8020)
                ld      a,3
                ld      (ARY_OP),a          ; op = 3 (COPY_STR, pure-RAM leaf)
                push    hl                  ; [CURSOR] -- ary_engine_call/CALSLT
                                            ; clobbers everything, incl. HL
                call    ary_engine_call     ; -> Z ok / NZ: FPERR already mapped
                                            ; and armed via penderr_set.
                                            ; No check is needed: the copy
                                            ; heap-allocates a body and can fail
                                            ; (aeng_copy_str's acs_oom), but
                                            ; exec_stmt reads the pending cell at the
                                            ; statement boundary (interp.asm) and
                                            ; raises there, so the store reports on
                                            ; its own line (`Out of string space in
                                            ; 50`).
                pop     hl                  ; [CURSOR] restored -- POP touches no flag
                jr      ela_done            ; ex_let_arr's exec_stmt tail
; elas_err / elas_abort_fp live in basic/vars.asm (page 1), reached via `jp`
; above (out of `jr` range); each discards exactly one stack word ([OFFSET]).

; --- str_eval_arr: string array-element rvalue  S$(i[,j...]) ---------------
; BC=key, HL=cursor at '(' on entry (reached from str_eval_one, basic/
; strvar.asm, right after var_name_key; a `$` name followed by '(' is a
; subscript: str_eval_one's variable case is reached only for a plain `$` name,
; never a string function token). Resolves via ary_op0_resolve (type=1,
; auto-dim on read), then sets STRPTR = elem_addr directly and joins
; str_eval_ok: the element already is a valid [len][bytes] descriptor, so every
; string consumer reads it in place (zero-copy, as an in-place STRTAB
; descriptor). Errors are deferred (as ev_f_arr): FPERR is left set (mapped by
; ary_engine_call inside ary_op0_resolve) and STRPTR points at the shared
; STR_EMPTY descriptor, so a caller reading STRPTR before its own
; statement-boundary FPERR check (str_eval's callers all do one right after)
; sees a harmless "". CF is still SET / VALTYP=1 either way: a well-formed
; string operand was recognised, only its value errored.
str_eval_arr:
                ld      a,1                 ; type = 1 (string, always)
                call    ary_op0_resolve     ; Z: HL=cursor,DE=elem_addr / NZ:
                                            ; HL=cursor, FPERR already set
                jr      z,sea_have          ; success: DE already = elem_addr, the
                                            ; [len][ptr] descriptor itself
                                            ; (zero-copy); a FIELDed element's own
                                            ; descriptor points into its record
                ld      de,STR_EMPTY        ; deferred error: DE, not HL (HL still
                                            ; holds the cursor, which str_eval_ok
                                            ; needs); there is no element, so no
                                            ; FIELD lookup either
sea_have:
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
