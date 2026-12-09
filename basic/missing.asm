; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; missing.asm -- the statements LOCATE, SWAP, TRON, TROFF and MOTOR (ex_locate,
; ex_swap, ex_tron, ex_troff, ex_motor), plus unrelated routines that share this
; region of main page 1: the string-assignment type-check exits (els_typecheck,
; elas_typecheck), err_msgtab (ERR code -> message text), lh_runr / lh_adopt (the
; VARTAB hand-over around BLOAD ,R) and sub_first (the early sub-ROM scan and a
; few work-area cells set before the cartridge INITs run).
; ===========================================================================
; Clean-room: own design. The behaviour of all five words -- including the MOTOR
; STOP oddity and the LOCATE row/column edges -- is a BLACK-BOX VG-8020
; measurement recorded in the two documents cited below, taken by typing at the
; machine and reading the screen. Nothing here is derived from a disassembly or
; byte-copy of any reference ROM. Basis: basic/PROVENANCE.md.
;
; Normative surface, all VG-8020-measured:
;   docs/spec-basic-missing-class.md          (S-MC-1..6)
;   docs/missing-vg8020-characterization.md   (175 cases + the locrow battery)
;
; This file is included unconditionally (basic/main.asm); the only conditional
; inside it is SWAP_RESIDENT (basic/sysvars.inc), which is 1.
; ===========================================================================


; --- ex_motor: MOTOR | MOTOR ON | MOTOR OFF ---------------------------------
; Exactly three forms; everything else is a Syntax error (measured, spec §3.5):
; MOTOR 1, MOTOR 0, MOTOR "ON", MOTOR A, MOTOR ON,OFF, MOTOR ON, -- and, unlike
; every other ON/OFF statement, MOTOR STOP. So onoff_decode returns which
; sub-keyword it saw, and the 2-way policy is this caller's single `cp ZTS_STOP`.
;
; The body is the BIOS STMOTR ($00F3) with the MSX convention: A=0 stop, A=$FF
; toggle, otherwise start. ZTS_OFF/ZTS_ON are 0/1 (sysvars.inc), so onoff_decode's
; answer is the STMOTR argument as it stands.
ex_motor:
                rst    $10                ; past the MOTOR token
                call    onoff_decode
                jr      c,mot_onoff
                ; Not ON/OFF/STOP. A bare MOTOR is the toggle form, but only at a
                ; statement boundary: `MOTOR 1` and `MOTOR A` must not toggle and
                ; swallow their argument. onoff_decode returns the original token
                ; in A on the CF=0 path, so no re-read of (HL) is needed.
                or      a
                jr      z,mot_toggle        ; end of line
                cp      COLON
                jp      nz,trap_syntax      ; MOTOR <anything else> -> ERR 2
mot_toggle:
                ld      a,$FF               ; STMOTR: toggle
                jr      mot_go
mot_onoff:
                cp      ZTS_STOP
                jp      z,trap_syntax       ; MOTOR STOP -> ERR 2 (measured; SPRITE/KEY/STRIG
                                            ; accept STOP, this does not)
                inc     hl                  ; consume the ON/OFF sub-keyword
mot_go:
                push    hl                  ; guard the cursor across the BIOS call
                call    STMOTR
                jp      pop_exec            ; continue the line (a bare `ret` would swallow
                                            ; the rest of it)

; --- err_missing_operand / err_linebuf_overflow ---------------------------------
; `Missing operand` (ERR 24) and `Line buffer overflow` (ERR 25) are
; em_missing_operand / em_linebuf_overflow in sub/errmsg.asm, keyed on ERRFLG. The
; ERR 25 wording was read verbatim off the reference's screen and the gate
; compares screens row for row, so the measured string is the spec. ERR 24 is
; raised from graphics.asm g8_missing, time.asm tm_err24 and ex_locate below, all
; through raise_error.
; Constraint: bytes inserted next to err_msgtab in basic/interp.asm push page 1's
; dense forward `jr`s out of range and the build fails.

; --- ex_locate: LOCATE [col][,[row][,cursor]] -------------------------------
; Shaped like ex_color's three optional comma-separated arguments, with four
; measured differences (spec §3.2, characterization §3.2/§3.3):
;
;   * an omitted argument keeps the current value, so nothing is written for it;
;     LOCATE does not move that axis. `LOCATE 0` is a value, not an omission.
;   * a bare `LOCATE` is `Missing operand` (ERR 24), not a no-op and not a Syntax
;     error. So are `LOCATE ,`, `LOCATE ,,` and `LOCATE 5,3,`.
;   * each argument goes through eval + eval_byte_checked, the measured two-stage
;     domain rule: `Overflow` beyond int16, `Illegal function call` outside 0..255
;     within it.
;   * all three arguments are parsed and domain-checked, THEN applied, and only
;     then is a fourth rejected. Measured on the reference:
;
;       LOCATE 1,1,1,1   moves the cursor to (1,1), prints `Syntax error` there
;       CLS:LOCATE -1,0  message at row 0  (cursor never moved)
;       CLS:LOCATE 5,-1  message at row 0  (col 5 not applied)
;       CLS:LOCATE 0,-1  message at row 0  (col 0 not applied)
;
;     Applying as each argument is parsed would leave the cursor moved when a
;     later argument is rejected. Batching also makes an omitted axis free (see the
;     seeding below).
;
; The third argument is domain-checked over 0..255 (not restricted to 0/1) and
; stores a normalised value in CSRSW, as the references do (measured against a
; POKEd sentinel):  LOCATE ,,0 -> CSRSW 0   ,,1 -> 1   ,,2 -> 1
; Evidence: scratchpad/csrsw_probe.py.
ex_locate:
                inc     hl                  ; past the LOCATE token
                ; Seed from the current position: an omitted axis then keeps its
                ; value with no per-argument present flag.
                ld      a,(CSRX)
                dec     a                   ; CSRX/CSRY are 1-BASED
                ld      (LOC_COL),a
                ld      a,(CSRY)
                dec     a
                ld      (LOC_ROW),a
                call    loc_next
                jr      c,loc_row           ; `LOCATE ,row` -- column omitted
                ld      (LOC_COL),a
                call    skip_comma          ; another argument? (Z: yes)
                jr      nz,loc_apply
                inc     hl                  ; consume its comma
loc_row:
                call    loc_next
                jr      c,loc_cur           ; `LOCATE col,,cursor` -- row omitted
                ld      (LOC_ROW),a
                call    skip_comma
                jr      nz,loc_apply
                inc     hl
loc_cur:
                call    loc_next            ; the cursor argument
                jr      c,loc_apply         ; omitted (`LOCATE 1,1,`): leave the switch
                                            ; alone
                cp      1                   ; 0 = off; anything else = on, folded to 1:
                sbc     a,a                 ; 0 -> $FF -> 0
                inc     a                   ; n -> 0 -> 1
                ld      (CSRSW),a
; loc_apply: write the parsed position, each axis clamped to the screen, then
; look for a fourth argument. The domain check (0..255, in loc_next) is separate
; from the clamp. The apply touches only RAM (and A/B) and the test only HL, so
; applying first equals testing first; a 1- or 2-argument form re-runs skip_comma
; on a byte it already found not to be a comma.
loc_apply:
                ; column: clamp to the current width (LINLEN), not a fixed 40.
                ; Measured: WIDTH 40 -> 40/41/255 all land at col 39; WIDTH 32 ->
                ; 32/39 both land at col 31.
                ld      a,(LINLEN)
                dec     a                   ; A = the last usable column
                ld      b,a
                ld      a,(LOC_COL)
                cp      b
                jr      c,loc_col_set       ; wanted < last -> keep it
                ld      a,b                 ; else clamp (wanted == last is a no-op
                                            ; through this arm)
loc_col_set:
                ld      (TTYPOS),a          ; the reference's LOCATE moves its 0-based print
                                            ; column too (5,5 -> 5)
                inc     a                   ; CSRX is 1-BASED
                ld      (CSRX),a
                ; row: clamp to the console's bottom row, CRTCNT - 1, which moves
                ; with KEY (KEY ON reserves a row by decrementing CRTCNT), so the
                ; clamp, the scroll and the screen editor read one bound. The
                ; reference keeps CRTCNT at 24 and subtracts inside its BIOS; this
                ; build moves the cell.
                call    crt_rows            ; CRTCNT + CNSDFG, as the VG-8020 clamps
                dec     a                   ; A = the last usable row
                ld      b,a
                ld      a,(LOC_ROW)
                cp      b
                jr      c,loc_row_set       ; wanted < bound -> keep it
                ld      a,b                 ; else clamp (wanted == bound is a no-op
                                            ; through this arm)
loc_row_set:
                inc     a                   ; CSRY is 1-BASED
                ld      (CSRY),a
                call    skip_comma
                jp      nz,exec_stmt
                ; A fourth argument: the first three are already applied, then it is
                ; rejected (measured: `LOCATE 1,1,1,1` moves to (1,1) and prints
                ; `Syntax error` there).
                inc     hl                  ; past its comma
                jp      stmt_error

; loc_next: parse ONE argument position.
;   out: CF=0 -> A = the argument's byte value (0..255)
;        CF=1 -> the argument was omitted and its comma has been consumed
;   Aborts directly on `Missing operand`, `Type mismatch` and either domain error.
;   HL advances.
;
; It is an ordinary call/ret: every abort resets SP from SAVSTK (raise_error_hl's
; trap arm and fre_abort_low both do), so an error raised from inside a helper
; cannot land back in the caller and error a second time (docs/spec-basic-abort-depth.md
; §4, docs/spec-basic-locarg.md §3.1). `make locarg-acceptance`
; runs every abort class untrapped and reads the whole screen tail to catch that.
loc_next:
                call    req_operand         ; A = (HL); ERR 24 if the argument position is
                                            ; empty (`LOCATE :`, `LOCATE 5,3,:`)
                cp      ','
                jr      z,loc_omit
                ; An argument position is a byte argument (docs/spec-basic-locarg.md §4): eval, the deferred-error
                ; test, the int16 stage (ERR 6 past int16), then the byte stage
                ; (ERR 5 outside 0..255) -- eval_byte_checked in basic/interp.asm.
                ; It aborts from inside on both domain rejects and the type reject.
                jp      eval_byte_checked   ; A = E = 0..255 and CF = 0, or aborts:
                                            ;   ERR 13 string, ERR 6 past int16,
                                            ;   ERR 5 outside 0..255, and a deferred
                                            ;   expression error in preference to the
                                            ;   coercion's own overflow
loc_omit:
                inc     hl                  ; consume the comma
                scf                         ; CF = 1: omitted
                ret
; Alias of g8_missing (byte-identical, position-independent per
; tools/dupspan_indep.py). g8_missing is assembled only under IF G8_RESIDENT, while
; this site is always assembled, so a bare `equ` would make G8_RESIDENT 0 fail with
; an undefined symbol; the ELSE arm is the standalone copy and costs the shipping
; build nothing.
; Evidence: scratchpad/alias_gate_sweep.py, scratchpad/deffn_scaffold.py.
    IF G8_RESIDENT
loc_missing     equ     g8_missing
    ELSE
loc_missing:
                ld      a,24                ; Missing operand (measured, spec §3)
                jp      raise_error
    ENDIF


    IF SWAP_RESIDENT
; --- ex_swap: SWAP a,b -----------------------------------------------------
; The only statement that writes two lvalues. The measured surface is the
; asymmetry between them (spec §3.3):
;
;   B=1:SWAP A,B   creates A            -- the first operand may be created
;   A=1:SWAP A,B   Illegal function call -- the second must already exist
;   SWAP A,Q(0)    accepted on an undimensioned Q -- the rule is about scalar
;                  creation order, not creation as such
;
; This comes from using var_alloc_or_find for the first and var_find_typed (never
; allocates) for the second. The reference's cause is probably that allocating the
; second can shift the variable table under the pointer already taken for the
; first; the behaviour is reproduced, not the mechanism.
;
; Type rule: exact equality. `%` != `!` != `#` all raise Type mismatch, as does
; `A%` against a bare (`!`) name. DEFINT changes what a bare name means, and the
; same rule applies.
;
; Strings move descriptors, not bodies (measured: LEN follows the value across the
; swap, and an aliased body (B$=A$) is undisturbed), so the exchange is a
; fixed-width byte swap of the value field and the string heap is never touched.
; The width is the type for 2/4/8 and 3 for a string descriptor.
;
; Both operands must start with a letter; the check is here, not in sw_operand,
; because sw_operand would feed a literal or function token to var_name_key, which
; manufactures a key from anything. Measured rows (ref / this build before the
; check):
;   SWAP A,1         Syntax error   Illegal function call, plus trailing output
;   SWAP 1,A         Syntax error   type mismatch
;   SWAP A,LEN("x")  Syntax error   Illegal function call, plus trailing output
; `SWAP A,1` is Syntax error because 1 is not a variable. skip_spaces leaves A =
; the current character, so the guard is two instructions.
ex_swap:
                inc     hl                  ; past the SWAP token
                call    req_letter          ; operand 1 not a name -> Syntax error
                xor     a
                ld      (SW_MODE),a         ; operand 1: MAY be created
                call    sw_operand
                ld      de,(SW_ADDR)        ; park operand 1: operand 2's parse runs a
                ld      (SW_ADDR1),de       ; nested eval() and keeps nothing in registers
                ld      a,(SW_TYPE)
                ld      (SW_TYPE1),a
                call    req_comma
                call    req_letter          ; operand 2 not a name -> Syntax error
                ld      a,1
                ld      (SW_MODE),a         ; operand 2: must already exist
                call    sw_operand
                ; No third-operand check here, deliberately. SWAP consumes exactly
                ; `A,B`, exchanges them and `jp exec_stmt`s; a trailing token (`,C`,
                ; a bare `,`) is rejected by exec_stmt's statement-boundary guard
                ; (interp.asm es_noentry) as Syntax error, ERR 2. So `SWAP A,B,C` on
                ; defined operands exchanges A<->B and then raises, as measured on
                ; the VG-8020 and the CF-3300 (docs/spec-basic-swap3.md, rows s.ok3
                ; `2 2` / s.ok3b `2 1`). sw_absent below owns the second-operand
                ; rule: `SWAP A,B` on an undefined B is ERR 5, raised while
                ; resolving operand 2, before the parse reaches a third operand.
sw_types:
                ld      a,(SW_TYPE)
                ld      b,a
                ld      a,(SW_TYPE1)
                cp      b
                jp      nz,type_mismatch_error  ; exact type equality
                ; width: for 2/4/8 the width is the type; only a string differs
                cp      1
                jr      nz,sw_width
                ld      a,3                 ; string: [len][ptr] descriptor
sw_width:
                ld      b,a
                push    hl                  ; guard the cursor across the exchange
                ld      hl,(SW_ADDR1)
                ld      de,(SW_ADDR)
sw_xloop:
                ld      a,(de)
                ld      c,(hl)
                ld      (hl),a
                ld      a,c
                ld      (de),a
                inc     hl
                inc     de
                djnz    sw_xloop
                jp      pop_exec            ; pop hl + exec_stmt

; sw_operand: resolve ONE operand at HL -> SW_ADDR (its value address) and
; SW_TYPE. SW_MODE picks the scalar routine: 0 = var_alloc_or_find (may create),
; 1 = var_find_typed (never allocates; Illegal function call when absent).
; An array element goes through ary_op0_resolve either way: it auto-dims, which is
; the measured `SWAP A,Q(0)` acceptance on an undimensioned Q, and it maps
; subscript-out-of-range / illegal-function-call / syntax onto FPERR (measured:
; `SWAP A,Q(9)` on `DIM Q(2)` is Subscript out of range).
sw_operand:
                call    var_name_key        ; BC = key, HL past the name; (VARTYPE) = 2/4/8,
                                            ; or DEFTBL_STR for a `$` name or a DEFSTR'd
                                            ; bare one (req_letter already ran)
                ld      a,(VARTYPE)
                cp      DEFTBL_STR
                jr      nz,sw_typed
                ld      a,1                 ; string: type 1
sw_typed:
                ld      (SW_TYPE),a
                ld      e,a                 ; E = type across the '(' peek
                ld      a,(hl)
                cp      '('
                jr      z,sw_array
                ; --- scalar: the entry's value field is entry+3 --------------
                push    hl
                pop     ix                  ; IX = the cursor; both routines below guard
                                            ; IX across ary_engine_call
                ld      a,(SW_MODE)
                or      a
                ld      a,e                 ; A = type (both routines want it there)
                jr      nz,sw_must_exist
                call    vaof_oom            ; OOM raised inside; FPERR set by the engine
                jr      sw_value
sw_must_exist:
                call    var_find_typed
                jr      nc,sw_absent
sw_value:
                inc     hl
                inc     hl
                inc     hl                  ; HL = the value field (entry+3)
                ld      (SW_ADDR),hl
                push    ix
                pop     hl                  ; HL = the cursor again
                ret
sw_array:
                ld      a,e                 ; ary_op0_resolve wants the type in A;
                call    ary_op0_resolve     ; returns BC = key, HL = cursor at '('
                jp      nz,fp_runtime_error ; NZ: FPERR already mapped and set
                ld      (SW_ADDR),de        ; Z: DE = element addr, HL past ')'
                ret
sw_absent:
                ; The second operand names a scalar that does not exist. Measured:
                ; `A=1:SWAP A,B` is Illegal function call (ERR 5), not an
                ; auto-created B; it fires before the exchange. gb_illegal is
                ; reached only from here.
                ; The type check comes first: `SWAP A,B$` with both undefined says
                ; `Type mismatch` on both references, not `Illegal function call`.
                ; Both types are already known (sw_operand resolves a type from the
                ; name before looking the variable up), and only operand 2 reaches
                ; here, so SW_TYPE1 is always set. A matching pair still raises
                ; ERR 5.
                ; Evidence: scratchpad/kwt3_swapchk.py.
                ld      hl,SW_TYPE1
                ld      a,(SW_TYPE)
                cp      (hl)
                jp      nz,type_mismatch_error
                push    ix
                pop     hl                  ; restore the cursor for the abort
                jp      gb_illegal          ; ERR 5 (Illegal function call)
    ENDIF

; --- els_typecheck: the string-lvalue RHS type check ------------------------
; `A$=A` must say `Type mismatch`, not `syntax error`. The numeric mirror (`A=A$`)
; already works because ex_let evaluates and then checks.
;
; A blanket "str_eval failed -> Type mismatch" is wrong. Measured (VG-8020 /
; this build before the check; ref / build):
;
;   A$=)     Syntax error      / syntax error
;   A$=      Missing operand   / syntax error
;   A$=+     Missing operand   / syntax error
;   A$=1/0   Division by zero  / syntax error      <-- the decisive one
;
; `A$=1/0` reports Division by zero: the reference evaluates the right-hand side
; first and type-checks only a value it actually got, so the RHS's own error wins.
;
; So: evaluate as a numeric expression, let check_expr_errors abort on the RHS's
; own deferred error (FPERR div0/overflow/illegal/syntax, TMISMATCH), and only
; then call it a type mismatch. `A$=` and `A$=+` have no operand at all and stay a
; syntax error rather than acquire an invented Type mismatch.
;
; "Did eval consume any bytes" is the wrong test: `A$=+` would report Type
; mismatch, because ev_f rejects the leading `+` without moving (a bare ERRMARK
; landmark, no FPERR) and the binary-operator loop then eats the `+` and asks for
; another factor. What ev_f_err leaves is the $DD landmark in ERRMARK. That byte is
; normally set-only, so it is cleared here first; every path out of this routine
; raises an error, so nothing can observe the cleared value before the error that
; follows stamps its own landmark.
;
; check_expr_errors_popbc is not used: it pops the caller's saved word from under
; its own return address. The saved word is dropped up front instead (every path
; out errors), leaving the plain check_expr_errors with an ordinary frame.
;
; Two entries, because the two string-lvalue forms carry different stack frames:
; the scalar path holds its saved dest key, the array-element path holds
; ary_snapshot_offset's [OFFSET] (so it has its own elas_err / elas_abort_fp in
; vars.asm). Each entry discards its own word and falls into the common tail.
elas_typecheck:                             ; Q$(0) = <non-string>
                pop     de                  ; discard [OFFSET], as elas_err does
                jr      els_tc_common
els_typecheck:                              ; A$ = <non-string>
                pop     bc                  ; drop the dest key
els_tc_common:
                xor     a
                ld      (ERRMARK),a         ; clear the landmark so it can be read below
                call    eval                ; parse as a NUMERIC expression
                call    check_expr_errors   ; the RHS's own error wins, and aborts
                ld      a,(ERRMARK)         ; ev_f_err's $DD -> no operand was parsed
                or      a
                jp      nz,stmt_error       ; -> syntax error
                jp      type_mismatch_error ; a real numeric RHS -> ERR 13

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
                jp      ex_sep              ; past the TRON/TROFF token, then exec_stmt

; --- trace_line: emit `[<lineno>]` for the line about to run ----------------
; Called from run_program's fresh-line entry (program.asm rp_lp) only, so a
; mid-line resume and a direct line never reach it.
;
; Format (measured, spec §3.4): '[' + the line number in decimal, no padding, + ']',
; and no newline of its own, so it appears inline at the cursor (`PRINT "A";`
; followed by a traced line reads `A[30]`).
;
; CURLINE is the line's link-field address, so the number is the 2-byte field at
; CURLINE+2. ln_div_entry (list.asm) prints HL as a bare unsigned decimal; it
; clobbers A/BC/DE/HL and uses NUMBUF, which is free here because this runs
; between statements. pchar preserves every register, so only HL needs guarding.
; The body is in basic/strvar.asm; the header above is its contract.


; --- ERR 55 / 58 / 61 messages ------------------------------------------------
; Input past end / Sequential I/O only / Bad file mode are sub-ROM-hosted
; (em_input_pastend, em_seq_only, em_bad_filemode, keyed on ERRFLG); raise_error
; jumps straight to rerr_unprintable for them (basic/interp.asm). Measured on the
; CF-3300 (docs/spec-basic-gpfi-notopen-err59.md §2a):
;   55  INPUT$ on any open channel that is not FOR INPUT, except RANDOM
;   58  GET/PUT on a DEVICE channel (LPT:/CRT:)
;   61  GET/PUT/FIELD on a disk channel open but not RANDOM, and INPUT$ on RANDOM
; and FIELD on a device channel is ERR 5, not 58 (a dense code that never comes
; through here).

; err_msgtab: MSX ERR code (1..N) -> message string (docs/spec-basic-
; error-handling-s2a-packet.md §2/(a)). Each message is stored once. Most
; entries point at err_subhosted, whose text lives in the sub-ROM
; (sub/errmsg.asm); a code past the table takes the same path. The
; arrays strings err_mem_arr and err_illegal_fn_arr (docs/concepts/errors.md) are
; reached at entries 7 and 5.
; Placed last in page 1 so code added ahead of the basic/interp.asm pins cannot
; drive their `ds` negative. Reached only by raise_error's absolute
; `ld hl,err_msgtab`; `cp ERR_MSGTAB_N` there is its bound.
err_msgtab:
                dw      err_subhosted       ; 1: next without for
                dw      err_syntax          ; 2: syntax error
                dw      err_subhosted       ; 3: return without gosub
                dw      err_subhosted       ; 4: out of data
                dw      err_illegal_fn_arr  ; 5: illegal function call (arrays' own
                                            ; capitalised string; §9.5)
                dw      err_subhosted       ; 6: Overflow (sub-hosted, em_overflow)
                dw      err_mem             ; 7: out of memory (program.asm; err_stack
                                            ; aliases it)
                dw      err_subhosted       ; 8: undefined line number (own wording,
                                            ; spec-basic-error-handling.md §4)
                dw      err_subhosted       ; 9: Subscript out of range (em_subscript)
                dw      err_subhosted       ; 10: Redimensioned array (em_redim)
                dw      err_subhosted       ; 11: division by zero
                dw      err_subhosted       ; 12: Illegal direct (sub-hosted, keyed on
                                            ; ERRFLG; only `ERROR 12` reaches it)
                dw      err_subhosted       ; 13: type mismatch
                dw      err_subhosted       ; 14: Out of string space (em_out_of_str)
                dw      err_subhosted       ; 15: String too long (sub-hosted; not raised)
                dw      err_subhosted       ; 16: String formula too complex
                                            ; (em_too_complex)
                dw      err_subhosted       ; 17: can't continue
                dw      err_subhosted       ; 18: Undefined user function (sub-hosted;
                                            ; not raised)
                dw      err_subhosted       ; 19: Device I/O error (sub-hosted; text only,
                                            ; nothing raises it yet)
                dw      err_verify          ; 20: Verify error (cload.asm's string, the
                                            ; reference's exact text, measured on a real
                                            ; CLOAD? mismatch)
                dw      err_no_resume       ; 21: no resume (docs/spec-basic-err21-no-
                                            ; resume.md; string and e21_no_resume are in
                                            ; basic/arrays.asm's low region)
                dw      err_subhosted       ; 22: RESUME without error (raise_error_forced)
                dw      err_unprintable     ; 23: unprintable error (ERROR n with an
                                            ; out-of-table code, or any hole above)
                ; 24 (missing operand) and 25 (line buffer overflow) are not in the
                ; table: past the bound a code takes err_subhosted anyway
                ; (interp.asm rerr_unprintable). The bound is derived from the table.
ERR_MSGTAB_N    equ     ($ - err_msgtab) / 2    ; codes 1..N are in the table

; --- the reference's PLAY body at $73E5, called by games --------------------
; basicint_play (basic/field.asm) calls PLAY's body (pl_args, basic/play.asm),
; whose success exit pl_exit returns to the game when the word under the line
; cursor is bp_ret, and otherwise chains the next statement as usual. No flag in
; RAM: an error raised mid-PLAY unwinds the stack and leaves nothing behind.

; --- a ,R program that loads a BASIC program ---------------------------------
; Such a program is machine code that loads its BASIC program itself and sets the
; published VARTAB ($F6C2) to the program's end, as the reference does (VARTAB is
; the reference's program end). This build keeps the end in PRGEND and derives
; VARTAB = PRGEND + 2 (vars_reset), so without a hand-over the next variable reset
; puts VARTAB at an empty program's end and the variables overwrite the program
; text. lh_runr syncs VARTAB := PRGEND + 2 before the code runs; lh_adopt sets
; PRGEND := VARTAB - 2 after it, a no-op unless the code changed VARTAB. The
; $6CF3 pin reaches lh_adopt too (it jumps to lh_back).
lh_runr:                                    ; HL = the exec address; the caller pushed
                push    hl                  ; the cursor and `call`ed us: lh_back is our
                ld      hl,(PRGEND)         ; return address, as for lh_jphl
                inc     hl
                inc     hl
                ld      (VARTAB),hl         ; in sync before the code runs
                pop     hl
                jp      lh_jphl             ; bload.asm's `jp (hl)`: run it; its `ret` lands
                                            ; on lh_back
; When the code moved VARTAB, ARYTAB (and the array chain's $0000 terminator)
; would still sit at the old end, possibly inside the new program's text, and the
; next clear_vars would walk the chain through program bytes. So a moved VARTAB
; starts the variable chain empty there; a ,R that leaves VARTAB alone keeps its
; variables. (On the VG-8020 the variables are unusable after such a move too,
; until the RUN resets them.) DE is free here (exec_stmt takes HL).
lh_adopt:                                   ; HL = the statement cursor
                push    hl
                ld      hl,(PRGEND)
                inc     hl
                inc     hl                  ; HL = the VARTAB lh_runr synced
                ld      de,(VARTAB)
                or      a
                sbc     hl,de
                jr      z,lha_kept          ; the code left VARTAB where it was
                ld      (ARYTAB),de         ; it moved: no variables, no arrays,
                call    ary_reset           ;  the $0000 terminator at the new ARYTAB
lha_kept:
                ld      hl,(VARTAB)
                dec     hl
                dec     hl
                ld      (PRGEND),hl         ; the $0000 end marker the VARTAB implies
                pop     hl
                jp      exec_stmt

; --- sub_first ---------------------------------------------------------------
; The key scan on (SCNCNT := 1), then record the sub-ROM in 3-2 before the boot
; scan runs the cartridges' INITs (interp.asm calls it just before init_ext_roms).
; A cartridge sits in slot 1 or 2, ahead of 3-2, and its INIT -- which a game never
; returns from -- would find SUBSLOT_OK 0, so BEEP and the key line of ERAFNK /
; DSPFNK would do nothing. The sub-ROM is in expanded slot 3 on all target
; machines; the scan still records one found elsewhere. No trampoline is installed:
; the sub ROM's $0038 goes through the BIOS's own CLPRIM.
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
                ld      a,$8B               ; slot 3-2
                ld      (SCAN_SLOT),a
                jp      try_sub_slot

; inpc_redo_p1: ?Redo from start, then the WHOLE statement again, its prompt
; included (the VG-8020 shows `P1? ` after the ?Redo). SAVTXT is this statement's
; untouched start (exec_stmt captures it on entry), so re-executing it prints the
; prompt as the first time. A bad field on a `??` line comes here too, and starts
; over from the first variable. Stack: [varstart] over the return-free jp.
inpc_redo_p1:
                ld      hl,msg_redo
                call    print_msg           ; "?Redo from start" (CRLF emitted)
                pop     bc                  ; drop varstart
                call    stmt_start
                jp      exec_stmt
