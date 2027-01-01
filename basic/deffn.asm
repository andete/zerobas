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
;      if the outer frame comes back (ev_fn / fn_leave).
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
; Every search for a variable looks at the running call's formals first
; (basic/varfind.asm var_find_typed).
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
                inc     hl                  ; past the FN token
                call    req_name            ; the one thing a DEF validates: `DEF FN1(X)` /
                                            ; `DEF FN(X` -> ERR 2
                                            ; BC = key, HL past the name + suffix
                                            ; FNA / FNA% / FNA! / FNA$ are four distinct
                                            ; functions, as for variables
                push    hl                  ; [defptr] -- the body starts HERE
                call    is_direct           ; a name that is none is a Syntax error first, as on the references. Not for DEF USR
                ld      a,12                ; Illegal direct
                jp      z,raise_error
                set     7,b                 ; the FN namespace
                push    hl                  ; a word as the references hold: it counts for Out of memory
                call    var_alloc_or_find   ; HL = the entry (created if new)
                pop     de
                pop     de                  ; DE = the text pointer to record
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
                call    ptr_named
                ld      a,(hl)
                cp      ','
                jr      z,dfv_next
                jr      dfv_close
; $54F7: where MS-BASIC turns the program's line addresses into numbers for a tokenised save; a disk ROM's SAVE calls it.
; Ours has done that before H.BINS.
; Evidence: evidence/uplus_probe.py@75c35e018.
ev_f_neg:
                inc     hl
                call    ev_pw               ; DE = operand (`^` binds tighter
                                            ; than unary minus: -2^2=-4 and
                                            ; 2^-3^2=2^-(3^2) fall out)
                push    hl
                ld      bc,fn_back
                push    bc                  ; HL comes back there
                call    neg_de_hl           ; HL = 0 - operand. P/V is set only for
                                            ; the int16 operand $8000, which is its
                                            ; own negation: 0-(-32768) = +32768 is
                                            ; out of range
                push    af                  ; carry P/V across the FACTYP read --
                                            ; `cp 2` overwrites it with parity
                ex      de,hl
                rst     $28
                jp      z,err_type
                jp      p,evfn_flt
                pop     af
                ret     po                  ; int, no overflow -> DE is the answer
                jp      sng_32768           ; int $8000: the true value is +32768,
                                            ; which fits no int16: a single
                                            ; (measured: docs/fixpoint8000-msx1-sweep.md §4.6)

; --- nr_char: HL to the next character that is not a blank; A = it, a capital. nr_blank: Z = A is a blank.
nr_skip:
                inc     hl
nr_char:
                ld      a,(hl)
                call    nr_blank
                jr      z,nr_skip
                jp      upcase

                ds      $54F7 - $, $00
                ret
dfv_close:
                rst     $08
                db      ')'
dfv_done:
                ; The skip is token-aware: a ':' inside a string literal does not
                ; end the definition (`DEF FNA$(X$)=X$+":Q"` returns `a:Q`), while
                ; `DEF FNA(X)=X+1:B=9` does go on to run `B=9`. tok_skip_to
                ; (basic/interp.asm) takes the terminator in C.
                ld      c,COLON
                jp      tok_skip_to

; ===========================================================================
; The call
; ===========================================================================

; --- ev_fn: FN<name>[(<arguments>)], an operand (basic/expr.asm ev_f) -----------
; in:  HL -> the FN token.
; out: HL past the call; the result as an operand leaves it (FACTYP, DE / FAC / STRPTR).
;
; Its cells are MS-BASIC's own, used as there (evidence/fncall_probe.out). PARM1 holds the running call's formals, laid
; out as variables, PRMLEN bytes of them. The arguments are worked out in the caller's scope, so each waits on the stack as a
; 12-byte entry [type][name:2][value:8][its number] until the last one is there; a string waits as the address of its
; temporary, which the collector knows. They become the formals in PARM2, the last one first: of two formals with one name the
; later one is found, as on the VG-8020. Then the caller's block, PRMSTK, PRMLEN and PARM1, goes on the stack, PRMSTK := its
; place there, and PARM2 is copied over PARM1. The string collector follows PRMSTK (basic/strspace.asm), and an error drops
; all blocks (raise_error).
;
; The stack a call takes is the references' to the byte, as FRE(0) shows it (evidence/frestack_probe.out,
; probes/basic/basic_probe_fnram.py).
;
; The first fault wins: an undefined name, then per argument its own faults, its type, a tenth
; argument, and the punctuation of the two lists.
ev_fn:
                inc     hl                  ; past the FN token
                call    req_name
                push    hl                  ; [the call, past the name]
                ld      hl,(TEMPPT)
                ld      h,a
                ex      (sp),hl             ; [the function's type, TEMPPT's low byte]
                push    hl
                set     7,b                 ; the name as DEF FN stored it
                call    var_alloc_or_find   ; a call makes the name too, as on the references
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the definition, past its name
                ld      a,d
                or      a
                ld      a,18                ; Undefined user function
                jp      z,raise_error
                pop     hl                  ; HL = the call
                ld      b,0                 ; B = the arguments read so far
                ld      a,(de)
                cp      '('
                jp      nz,fn_body          ; no formals: the call has no list either
                dec     hl
                rst     $10
                rst     $08
                db      '('
fn_formal:
                inc     de                  ; an argument has 16 bytes on the stack on the references, and FRE(0) shows it:
                push    bc                  ; [the number read so far], the entry's last two bytes
                push    de                  ; [the formal], three times
                push    de
                push    de
                call    ev_arg
                ex      (sp),hl             ; [the call], HL = the formal
                push    de                  ; [an integer]
                call    req_letter
                ld      a,(FACTYP)
                push    af                  ; [its type]
                call    var_name_key
                ex      af,af'              ; A' = the formal's type
                pop     af
                ld      (FACTYP),a          ; the argument's again
                pop     de
                pop     af                  ; the call
                push    af                  ; the entry's other bytes
                push    af
                push    af
                push    af                  ; [the call]
                push    hl                  ; [the definition]
                ld      hl,4
                add     hl,sp               ; HL = the entry
                ex      af,af'
                ld      (hl),a
                inc     hl
                ld      (hl),b
                inc     hl
                ld      (hl),c
                inc     hl
                ld      c,a
                call    fn_match
                jr      z,fn_arg_str
                ld      a,c
                call    var_store_val
                jr      fn_arg_done

; $5597, MS-BASIC's GETYPR: the type in VALTYP as flags (a disk ROM's FIELD, LSET, RSET and MKI$ family)
; --- ev_f_arr: array-element rvalue  A(i[,j...])  --------------------------
; BC=key, (FACTYP)=type, HL=cursor at '(' on entry (reached from ev_f_name,
; expr.asm, right after var_name_key; ev_f reaches that only for a plain
; letter, never a function token, so a '(' after a plain name is a subscript).
; Resolves via ary_op0_vt (op=RESOLVE, auto-dim on read), then loads
; FACTYP and FAC or DE like var_load_fac's value-field read.
; An error in a subscript or in the resolve raises and does not return here.
ev_f_arr:
                call    ary_op0_vt     ; HL=cursor, DE=elem_addr
                push    hl
                ex      de,hl               ; HL = elem addr = the value field (DE dead)
                ld      a,(FACTYP)
                call    vlf_value           ; var_load_fac's value-field read:
                pop     hl                  ; FACTYP, then DE = int16 or FAC
                ret

; =============================================================================
; String arrays (docs/spec-basic-arrays-slice3-strings.md).
; A string element is a 3-byte descriptor, stored like a string variable's. What is
; here is the glue at the two dispatch sites, reached from page-1 call sites through a
; `$`-name-followed-by-`(` peek (interp.asm's ex_let_str, basic/strvar.asm's
; ev_f_svar), both built on ary_op0_vt.
; =============================================================================

; stop_trap -- is there a STOP trap to take CTRL-STOP or CTRL-C? NZ: yes, HL = its entry in the table. Z: no, a break: a typed line, STOP
; not ON (bit 0; it is set in the handler and after STOP STOP too), or ON without a handler. In this KEY(n) ON is different: it takes the key
; without a handler too (docs/concepts/interrupts-and-traps.md). Clobbers A.
; Evidence: evidence/AE_trapref3.out, evidence/trapref_probe.py@75c35e018.
stop_trap:
                call    is_direct
                ret     z
                ld      hl,ZTRAP+ZTI_STOP*ZTRAP_ENTSZ
                bit     0,(hl)
                ret     z
                inc     hl
                ld      a,(hl)              ; the handler's line
                inc     hl
                or      (hl)
                dec     hl
                dec     hl
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    31
                include "basic/mcl.asm"
    ELSE
CIRCLE_PART     defl    5
                include "basic/circle.asm"
    ENDIF
                ds      $5597 - $, $00
                rst     $28
                ret
fn_arg_str:
                push    hl
                call    str_own_ref         ; HL = its temporary; a text in the program is not copied
                ex      de,hl
                pop     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d
fn_arg_done:
                ld      hl,FN_ENTRY+3
                add     hl,sp
                ld      b,(hl)
                pop     de                  ; DE = the definition
                pop     hl                  ; HL = the call
                inc     b
                ld      a,FN_MAXP
                cp      b
                jp      c,err_illegal
                ex      de,hl
                dec     hl
                rst     $10
                ex      de,hl
                cp      (hl)
                inc     hl
                jr      nz,fn_syntax
                cp      ','
                jp      z,fn_formal
                cp      ')'
fn_syntax:
                jp      nz,err_syntax
                inc     de
fn_body:
                ex      de,hl
                dec     hl
                rst     $10
                rst     $08                 ; the DEF does not miss the `=`, the call does: Syntax error
                db      EQ_TOKEN
                push    de                  ; [the call]
                push    hl                  ; [the body]
                ld      hl,4
                add     hl,sp               ; HL = the last entry
                ld      de,PARM2
                inc     b
                jr      fn_bind_next
fn_bind:
                push    bc
                push    hl
                ld      b,0
                ld      c,(hl)
                push    bc                  ; [the value's size]
                ldi
                ldi
                ldi
                pop     bc
                ld      a,c
                cp      3
                jr      nz,fn_bind_num
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a                 ; the temporary
                push    hl
                ldir
                pop     hl
                ld      (hl),b              ; it owns nothing any more
                jr      fn_bind_drop
fn_bind_num:
                ldir
fn_bind_drop:
                pop     hl
                ld      c,FN_ENTRY
                add     hl,bc
                pop     bc
fn_bind_next:
                djnz    fn_bind
                exx                         ; IX belongs to the caller, a machine program perhaps
                pop     hl                  ; the body
                exx
                pop     bc
                ld      sp,hl
                push    bc                  ; [where the call ends]
                ld      hl,-PARM2
                add     hl,de
                ld      (PRMLN2),hl
                ; the caller's block to the stack
                ld      hl,(PRMLEN)
                ld      bc,4
                add     hl,bc
                ld      b,h
                ld      c,l
                ld      hl,0
                or      a
                sbc     hl,bc
                add     hl,sp
                ex      de,hl               ; DE = where it goes
                ld      hl,(STREND)
                push    bc
                ld      bc,STK_EVAL_RESERVE
                add     hl,bc
                pop     bc
                sbc     hl,de
                jp      nc,out_of_memory
                ex      de,hl
                ld      sp,hl
                ex      de,hl
                ld      hl,PRMSTK
                ldir
                ld      (PRMSTK),sp
                ld      hl,PRMLN2           ; and the formals into place, their length first
                ld      de,PRMLEN
                ld      c,(hl)
                inc     c
                inc     c
                ldir
                ld      (PRMLN2),bc         ; 0: PARM2 is free again
                exx
                push    hl
                exx
                pop     hl
                call    ev_arg
                call    stmt_must_end       ; Syntax error in the call
                rst     $28
                jr      nz,fn_leave
                ld      hl,(STRPTR)
                ld      de,PARM1
                rst     $20
                call    nc,str_own          ; a formal is gone in a moment: a temporary with a copy of its string
                ex      de,hl               ; DE = the result, that temporary or a variable
fn_leave:
                push    de
                ld      hl,2
                add     hl,sp               ; HL = the caller's block
                ld      de,PRMSTK
                ldi
                ldi
                ld      c,(hl)
                ld      b,0
                inc     c
                inc     c
                ldir
                pop     de
                ld      sp,hl
                pop     hl                  ; where the call ends
                ex      (sp),hl
                ld      bc,fn_back          ; HL comes back there
                push    bc
                ld      c,h                 ; C = the function's type
                ld      h,high TEMPPOOL
                ld      (TEMPPT),hl
                ld      a,c
                call    fn_match
                jr      nz,fn_result_num
                ex      de,hl
                ld      (STRPTR),hl
                push    de
                call    str_is_temp
                pop     de
                ret     nc                  ; a variable: whoever takes it copies it if need be
                ld      (STRPTR),de
                ld      bc,3
                ldir                        ; the result is the only temporary left
                ld      (TEMPPT),de
                ret
fn_result_num:                              ; A = the result's own type
                ld      a,(FACTYP)
                cp      c
                ret     z
                ld      a,c
                cp      2
                jp      z,fac_to_int_strict
                jp      vsf_float_coerce

; --- fn_match: a number for a numeric type A, a string for type 3, or Type mismatch --
; out: Z for a string, NZ for a number. Keeps BC, DE, HL.
fn_match:
                cp      3
                jp      z,str_only
                jp      num_only
