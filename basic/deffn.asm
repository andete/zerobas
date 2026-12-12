; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; deffn.asm - DEF FN<name>[(<formals>)]=<body> (statement) and FN<name>[(<args>)]
; (expression function).
;
; The rules were measured on a Philips VG-8020 and a National CF-3300 (black
; box, both agreeing on every scored row): docs/deffn-design-2026-08-22.md
; (82 rows, `make deffn-acceptance`). Three shape this file:
;
;   1. The formal is a shadow cell, not the program's variable. `X=5 :
;      P=VARPTR(X) : DEF FNA(X)=PEEK(P)` reads 5 while the body runs, and
;      `VARPTR(X)-P` inside the body is 30327, not 0. A call never writes the
;      variable table, so the error path needs no unwinding (`X` is still 5
;      after a body that faulted). The DEF does write it: it creates each
;      plain-name formal, zero-valued, if missing.
;   2. The shadow block itself is saved and restored. The reference reads the
;      same address one nesting level deeper, so one fixed block is reused;
;      `DEF FNA(X)=X : DEF FNB(X)=FNA(X+1)+X` -> FNB(3) = 7, not 8, only holds
;      if the outer frame comes back (fn_enter / fn_leave).
;   3. DEF FN does not parse its body. `DEF FNA(X)=X+*2` is OK, so is a missing
;      `=`, and `DEF FNA(B(1))=...` is OK at the DEF and ERR 2 at the CALL. The
;      DEF checks the name (a letter follows `FN`) and the formal list (each
;      formal a name, then `,` or `)`; anything else is Syntax error), and the
;      statement is otherwise a scan -- record a text pointer, skip to the end
;      of the statement -- so the body is parsed per call, with the two lists
;      walked together.
;
; The definition lives in the ordinary variable chain under a key with bit 7 of
; name0 set: `CLEAR` erases a definition (-> Undefined user function), and `A`
; and `FNA` coexist. No ordinary name can produce a bit-7 name0, so no new
; table is needed, and the entry's value field is exactly a text pointer. That
; pointer is safe because DEF FN in direct mode is refused (ERR 12): a
; direct-mode definition would point into the line buffer the next command
; overwrites.
;
; The shadow lookup is in sub/arrays.asm (scv_find, sub-ROM), where all four
; scalar accessors reach it at once (var_find_typed / var_alloc_or_find via
; ARY_OP 4/5, and str_get_key / str_set_key).
;
; Clean-room: original code. DEF FN / FN semantics are this project's own
; black-box measurements of the two reference machines (docs/deffn-scout-
; 2026-08-22.md, docs/deffn-design-2026-08-22.md) plus the public MSX-BASIC
; language reference; the token is oracle-locked from the reference's own crunch.
; No disassembly.

; ===========================================================================
; The statement
; ===========================================================================

; --- ex_deffn: DEF FN<name>[(<formals>)][=]<body> ---------------------------
; HL -> the FN token (basic/usr.asm's ex_def has stepped over DEF and skipped
; spaces). Records a text pointer under the bit-7 key and skips the rest of the
; statement; continues the line.
; Evidence: probes/basic/basic_probe_deffn.py.
ex_deffn:
                ; Direct mode is `Illegal direct` (ERR 12), for DEF FN only:
                ; `DEF USR=&HC000` and a bare `A=1` at the prompt are both OK on
                ; both references.
                ld      a,(DIRECTF)         ; valid here (set at rp_exec)
                or      a
                jr      z,exdf_run
                ld      a,12                ; Illegal direct
                jp      raise_error
exdf_run:
                inc     hl                  ; past the FN token
                call    req_letter          ; the one thing a DEF validates: `DEF FN1(X)` /
                                            ; `DEF FN(X` -> ERR 2
                call    var_name_key        ; BC = key, HL past the name + suffix
                ld      a,(VARTYPE)         ; FNA / FNA% / FNA! / FNA$ are four distinct
                                            ; functions, as for variables
                push    hl                  ; [defptr] -- the body starts HERE
                set     7,b                 ; the FN namespace
                call    var_alloc_or_find   ; HL = the entry (created if new)
                pop     de                  ; DE = the text pointer to record
                ; `jp nc`, not `ret nc`: a statement handler is entered by `jp`,
                ; so a bare `ret` would unwind to the run loop like an end-of-line
                ; and the pending Out of memory would be reported against the
                ; NEXT line. fp_runtime_error reloads FPERR itself.
                jp      nc,fp_runtime_error ; out of memory: FPERR already set
                inc     hl
                inc     hl
                inc     hl                  ; HL -> the value field
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ex      de,hl               ; HL = the definition text again
                ; Each formal that is a plain name is created in the variable
                ; table now, zero-valued, if missing (the VG-8020 holds FNA, then
                ; X, then Y after `DEF FNA(X,Y)=..`; an existing Y stays; `(X,X)`
                ; makes X once; the type follows the suffix or DEFtype). The
                ; lookup is LET's own (var_alloc_or_find, type 1 for a string).
                ; The formal list is checked at the DEF, and only the list. As on
                ; the VG-8020, a non-name formal, an empty list, a missing or
                ; extra comma and anything but `,` / `)` after a name are Syntax
                ; error: `(5)` `()` `(X,5)` `(,X)` `(X,)` `(X+1)` `(X=1`. `(X Y)`
                ; is one name, and nothing after the `)` is read.
                ; An array formal is resolved at the DEF as an ordinary element
                ; reference: `DEF FNA(C(1))=1` DIMs C, `C(11)` is Subscript out of
                ; range, `C(1/0)` Division by zero, a later `DIM C(5)` is
                ; Redimensioned array. The CALL still rejects it (ERR 2).
                ; Evidence: evidence/deffnary_run.out, evidence/deffnparam_run.out,
                ;   evidence/deffnvar_cases.out.
                ld      a,(hl)
                cp      '('
                jr      nz,dfv_done         ; `DEF FNA=..`: no list
dfv_next:
                inc     hl
                call    rl_vst              ; a formal is a NAME, or Syntax error;
                                            ; A = 1 for a string name (HL kept)
                push    af
                call    var_name_key        ; BC = key, HL past name + suffix
                pop     af                  ; A = string? (var_name_key set VARTYPE)
                or      a
                jr      nz,dfv_type         ; A = 1: the string chain / array type 1
                ld      a,(VARTYPE)
dfv_type:
                ld      e,a                 ; E = the type, for either lookup
                ld      a,(hl)
                cp      '('
                ld      a,e
                jr      z,dfv_ary           ; an array formal: resolved now
                push    hl
                call    vaof_oom            ; created zero-valued if new; Out of
                pop     hl                  ; memory raised inside (the raise resets SP)
dfv_after:
                call    skip_spaces         ; A = the character after the name
                cp      ','
                jr      z,dfv_next
                cp      ')'
                jp      nz,stmt_error       ; `(X+1)` / `(X=1`: Syntax error
dfv_done:
                ; The skip is token-aware: a ':' inside a string literal does not
                ; end the definition (`DEF FNA$(X$)=X$+":Q"` returns `a:Q`), while
                ; `DEF FNA(X)=X+1:B=9` does go on to run `B=9`. tok_skip_to
                ; (basic/interp.asm) takes the terminator in C.
                ld      c,COLON
                call    tok_skip_to
                jp      exec_stmt
dfv_ary:
                call    ary_op0_resolve     ; DIMs on first use, subscripts evaluated;
                jp      nz,fp_runtime_error ; NZ: FPERR set (9, 11, ...); HL past `)`
                jr      dfv_after

; ===========================================================================
; The call
; ===========================================================================

; --- ev_fn: the NUMERIC factor entry (basic/expr.asm ev_f, IX = cursor) -----
; A `$` function reaching a numeric factor is Type mismatch; without the
; pre-check the body would be evaluated as a string and the factor would return
; whatever FAC held. var_str_type answers from the NAME alone and advances
; nothing.
ev_fn:
                push    ix
                pop     hl
                rst    $10     
                call    var_str_type        ; is the FN's own name a string name?
                or      a
                jp      nz,ev_f_tmm         ; deferred FPERR=10, as a string variable in
                                            ; a numeric factor
                call    fn_call             ; IX = cursor in, HL = cursor out
                push    hl
                pop     ix
                ret

; --- str_ev_fn: the STRING operand entry (basic/strvar.asm str_eval_one) ----
; HL -> the FN token. A numeric FN here is not an error: str_eval_one offers the
; operand first and the callee declines what it cannot type, so HL is restored
; and CF returned clear for the caller's numeric path.
str_ev_fn:
                push    hl
                rst    $10     
                call    var_str_type
                or      a
                pop     hl
                jp      z,str_eval_no       ; numeric FN -> hand the operand back
                push    hl
                pop     ix
                call    sef_fn              ; fn_call behind stk_room: a refusal does not
                                            ; return here, it declines to OUR caller with
                                            ; HL on the FN token, ERR 7 deferred
                jp      str_eval_ok         ; VALTYP=1 + CF set

; --- fn_call: evaluate FN<name>[(<args>)] ----------------------------------
; in:  IX -> the FN token.
; out: HL past the call; the result in FAC/FACTYP/DE (numeric) or STRPTR
;      (string). Clobbers everything.
;
; Call order: name -> ERR 18 -> walk the two lists together -> ERR 2 on a shape
; mismatch -> ERR 5 past the ceiling -> bind -> evaluate. An undefined name
; beats every other fault: `FNZ(1,2)` is ERR 18, not ERR 2.
fn_call:
                ; --- fn_enter: save the outer frame ------------------------
                ; Only the live part of the frame is saved, and it comes from the
                ; control pool (docs/spec-basic-fnpool.md), not from below SP, so a nested call's saved
                ; formals are addressable and the GC walks them. SP is not
                ; touched, which lets the stack base move (no absolute stack
                ; floor compare). The body is a page-0 tenant op; ERR 7 comes
                ; from the pool's own collision.
                ; Evidence: tests/msxtest.py.
                push    ix                  ; the caller's cursor: the dispatch loads IX
                ld      l,FNF_SAVE          ; and CALSLT clobbers it
                call    deffn_subcall
                pop     ix
                jp      c,subrom_absent_error
                ld      a,(FN_FST)
                or      a
                jp      nz,gosub_stk_over   ; the pool is full -> ERR 7
                ; The parked actuals leave with the call. Each string actual is
                ; parked on the temp-descriptor stack (fn_st); the VG-8020 /
                ; CF-3300 hold them there while the body runs (nine parked + one
                ; pending + the body's own is `String formula too complex`) and
                ; give them back when the call ends. fn_sn / fn_ld pop this; an
                ; error resets SP and the statement resets the temp stack.
                ; Evidence: evidence/fnalias2_scout.out.
                ld      hl,(TEMPPT)
                push    hl                  ; [TEMPPT at the call]

; ===========================================================================
; The parse is a sub page-0 tenant; what is left here is a four-request servicer.
;
; Everything between the frame save and the frame restore is token walking over
; page-3 RAM (name resolve, the two lists walked together, the delimiter
; agreement, the shadow-slot open and its ceiling) and never touches `eval`.
;
; A CALSLT is not resumable: the tenant re-enters at its top every bounce and
; recovers its phase from L, which carries both directions -- the tenant's
; request on the way out (in A, subrom_call's result) and the servicer's answer
; on the way back (in L, passed through CALSLT). One byte, because the two
; alphabets are disjoint.
;
;   tenant -> main   1  evaluate the expression at FN_PTR; say what you got
;                    2  PARK the value as formal (FN_KEY, FN_TYP) on this
;                       routine's own stack; FN_KEY := the entry
;                    3  snapshot the string result off the frame, then LEAVE
;                    4  coerce the result to FN_TYP and load it, then LEAVE
;                    5  drop the parked entries, then evaluate (as 1)
;                    0  raise FN_TYP
;   main -> tenant  $81 a NUMERIC value (FAC/FACTYP/DE)
;                   $82 a STRING value (STRPTR)
;                   $83 stored
;
; There is no bare "leave" request: both terminal requests do their own work and
; leave, because a bounce after either would carry nothing (the string case is
; already snapshotted, the numeric case is sitting in DE).
;
; One evaluate request serves both the actuals and the body: main never decides
; which expression it is looking at, only what came back. `str_eval` is offered
; first and may decline, so the answer is $82 or $81 and every type rule (a
; string actual in a numeric formal, a numeric body in a `$` function, both
; directions of ERR 13) is the tenant's.
;
; The last bounce may not be followed by another: an INT-typed factor returns its
; value in DE (FACTYP=2; FAC is not written) and a CALSLT clobbers DE, so "load
; the result" and "leave" must be the same request (docs/deffn-impl-2026-08-22.md §4.2).
; ===========================================================================
; Evidence: tools/carve_scout.py.
                push    ix
                pop     hl
                inc     hl                  ; past the FN token
                ld      (FN_PTR),hl
                ; The phase travels in L, not in a RAM cell: CALSLT passes the main
                ; register set through to the tenant and subrom_call touches only
                ; A/DE/IY on the way in. Nesting is safe: an inner fn_call runs
                ; entirely inside the outer one's `call eval`, and the outer sets
                ; L again at fn_ev_x after that returns.
                ld      l,0                 ; phase 0: nothing asked yet
fn_lp:
                ; DE may hold an evaluated INT (FACTYP=2, FAC unwritten, see
                ; var_store_fac) and a CALSLT clobbers it, with a whole tenant
                ; bounce between request 1's `call eval` and request 2's store.
                ; The push/pop here, in the resident half, keeps DE regardless of
                ; what the BIOS's calslt does (subrom_call documents that it
                ; clobbers all registers). An integer literal actual is FACTYP=2
                ; as much as a DEFINT one.
                ; Evidence: evidence/deffn_de_knife.py.
                push    de
                call    deffn_subcall       ; A = the tenant's request
                pop     de                  ; (a `pop` does not touch CF)
                jp      c,subrom_absent_error
                dec     a
                jr      z,fn_ev             ; 1 evaluate
                dec     a
                jr      z,fn_st             ; 2 store
                dec     a
                jr      z,fn_sn             ; 3 snapshot, then leave
                dec     a
                jr      z,fn_ld             ; 4 load, then leave
                dec     a
                jr      z,fn_bod            ; 5 drop the parked entries, evaluate
                ld      a,(FN_TYP)          ; 0 raise -- ERR 18 / 13 / 5, the tenant's
                jp      raise_error         ; own disposition
; --- request 5: the tenant has bound every parked value -- drop them -------
; They are 11 B each, one per formal, and FN_SLOTP counts the formals in the
; same unit (sub/deffn.asm dfn_actual), so its offset is their size. The stack
; top is the last entry: fn_lp's push/pop around the bounce is balanced.
fn_bod:
                ld      a,(FN_SLOTP)
                sub     low FN_PAREA        ; A = 11 x the formal count
                ld      l,a
                ld      h,0
                add     hl,sp
                ; the parked entries are released whole; nothing else sits above them
                ; z80flow: ld-sp same
                ld      sp,hl
                ; ...and falls into request 1: evaluate the body
; --- request 1: evaluate the expression at FN_PTR --------------------------
fn_ev:
                ld      hl,(FN_PTR)
                call    str_eval            ; offered first, allowed to decline
                ld      a,$82
                jr      c,fn_ev_x
                call    eval
                ld      a,$81
fn_ev_x:
                ld      (FN_PTR),hl
                ld      l,a                 ; the answer, straight into the phase
                jr      fn_lp
; --- request 2: PARK the value on this routine's own stack ----------------
; No slot of the callee is open yet, so the NEXT actual is still read in the
; caller's scope; the tenant binds every parked value at once when the list
; closes (request 5 then drops them). docs/spec-deffn-alias.md section 7.
; The entry is a shadow slot's own layout, [name0][name1][type][value:8], and
; FN_KEY, whose formal key it has just consumed, takes its address for the
; binding bounce. Entries pushed one per actual are contiguous: everything
; between two parks (the next bounce, the next actual's eval, any nested call)
; is balanced on top of them, and a nested call's pool frame slides the stack
; block whole (fnf_save), so their spacing survives; only the last one's address
; is ever published, on the bounce that reads it.
; Why this stack and not a pool block: a pool entry slides the whole live stack
; down under it once per actual, and that copy grows with the depth (measured
; slower: `DEF FNA(X)=FNA(X)` took 1010 jiffies to reach ERR 7 against 718).
; stk_guard covers this stack as it covers every expression.
; A number is coerced here to the formal's type (FPERR on an int overflow, as
; var_store_fac). A string is parked on the TEMP-DESCRIPTOR STACK, which the GC
; walks (the reference does the same: nine string actuals plus one pending
; temporary are `String formula too complex` on the VG-8020), and the entry keeps
; that descriptor's (fixed) address. str_snapshot_arg keeps an actual that is
; already a temp as it is, so `"1"+""` costs one slot.
; Evidence: evidence/fnalias2_time_pool.out.
fn_st:
                ld      hl,-FN_SLOTSZ
                add     hl,sp
                ; the entry is opened below everything live; fn_bod drops it
                ; z80flow: ld-sp same
                ld      sp,hl               ; HL = the new entry
                ; Not through DE: an INT-typed value IS DE here (fn_lp's header)
                ; and ary_store_write reads it.
                ld      a,(FN_KEY+1)        ; name0 (ld (FN_KEY),bc puts B high)
                ld      (hl),a
                inc     hl
                ld      a,(FN_KEY)          ; name1
                ld      (hl),a
                inc     hl
                ld      (FN_KEY),sp         ; the binding bounce finds them here
                ld      a,(FN_TYP)
                cp      DEFTBL_STR
                jr      z,fn_st_s
                ld      (hl),a              ; the formal's own type
                inc     hl
                call    ary_store_write     ; coerce INTO the entry
                jr      fn_st_x
fn_st_s:
                ld      (hl),1              ; the `$` unifier type
                inc     hl
                push    hl
                call    str_snapshot_arg    ; HL = a temp-stack descriptor
                ex      de,hl
                pop     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d
fn_st_x:
                ld      l,$83
                jr      fn_lp
; --- request 3: a string result must leave the frame before the frame does -
; `DEF FNA$(X$)=X$` would otherwise return STRPTR pointing INTO the shadow slot
; that fn_leave is about to overwrite with the outer frame.
; A result that is already a temp is kept, not copied: a copy costs a second slot
; of the 10-deep temp stack (nine string actuals + the body's concat + the copy
; was 11, ERR 16 where the VG-8020 answers `19`).
; The result moves DOWN to the first temp slot this call found free, and
; everything above it (the parked actuals, the body's intermediates) is released.
; A temp entry is only a descriptor (the GC keeps no back-pointer), so moving one
; is three bytes; the old copy lies above TEMPPT, which the GC no longer walks.
; Evidence: evidence/fnstrtemp_run.out.
fn_sn:
                call    str_snapshot_arg    ; HL = STRPTR = a temp entry / STR_EMPTY
                pop     de                  ; DE = TEMPPT at the call
                bit     7,h
                jr      z,fn_sn_x           ; STR_EMPTY (the stack overflowed): a
                                            ; main-ROM constant, nothing to move
                push    de
                ld      bc,3
                ldir                        ; DE <= HL always: forward is safe
                pop     hl
                ld      (STRPTR),hl
fn_sn_x:
                ld      (TEMPPT),de         ; one past the result / the call's own
                jr      fn_fin
; --- request 4: coerce the result to the FN's own type, THEN leave ---------
; Into slot 0's value field: the body is done, nothing reads a formal again, and
; fn_leave overwrites the frame next, so no allocation (hence no collection)
; comes between. ary_store_write is the int-truncate / single-round /
; double-widen ladder: `DEF FNA%(X)=X/2` answers 2 where its `!` twin answers
; 2.5. The slot's key is only the tenant's phase mark.
fn_ld:
                ld      hl,FN_PAREA+3
                ld      a,(FN_TYP)
                call    ary_store_write
                ld      hl,FN_PAREA+3
                ld      a,(FN_TYP)
                call    vlf_value           ; FAC/FACTYP/DE = the coerced result
                pop     hl                  ; [TEMPPT at the call]
                ld      (TEMPPT),hl         ; the parked actuals go with the call
fn_fin:
                ld      hl,(FN_PTR)         ; the cursor past the whole call

; DE is the result, and the restore is an `ldir`. An int-typed factor returns its
; value in DE (FACTYP=2; FAC is not written), so a `ldir` + `pop de` would hand
; every INT-typed FN a leftover stack address (visible only with `DEFINT A-Z` or
; a `%` function name). A float result lives in FAC, in RAM, and survives.
fn_leave:
                ; The frame is in the pool, so nothing on the Z80 stack belongs
                ; to it: fn_call's own return address is where it was, and this
                ; `ret` uses it. DE (the result) and HL (the cursor) are this
                ; routine's contract and CALSLT clobbers both.
                push    de                  ; [result]
                push    hl                  ; [cursor]
                ld      l,FNF_RESTORE
                call    deffn_subcall       ; absent cannot happen here: the SAVE
                pop     hl                  ; already errored if it were
                pop     de
                ret

; --- the one error tail left --------------------------------------------
; ERR 18, ERR 13 and ERR 5 are not raised from this file any more: each is a
; disposition the tenant decides, so it is a code in FN_TYP that the servicer's
; own `ld a,(FN_TYP) / jp raise_error` raises.
; ERR 7 is the pool's disposition: `ctl_alloc`'s collision with `CTLLIM` refuses
; `DEF FNA(X)=FNA(X)`, which is Out of memory on both references. The caller
; jumps straight to `gosub_stk_over`.
