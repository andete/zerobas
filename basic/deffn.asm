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
                ; Direct mode is `Illegal direct` (ERR 12), for DEF FN only:
                ; `DEF USR=&HC000` and a bare `A=1` at the prompt are both OK on
                ; both references.
                call    is_direct
                jr      nz,exdf_run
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
                call    req_letter          ; a formal is a NAME, or Syntax error
                call    ptr_get             ; made if new; an element's subscripts are worked out
                call    skip_spaces         ; A = the character after the name
                cp      ','
                jr      z,dfv_next
    IF BASICINT_PINS
                jr      dfv_close
; $54F7: where MS-BASIC turns the program's line addresses into numbers for a tokenised save; a disk ROM's SAVE calls it.
; Ours has done that before H.BINS.
                ds      $54F7 - $, $00
                ret
dfv_close:
    ENDIF
                cp      ')'
                jp      nz,stmt_error       ; `(X+1)` / `(X=1`: Syntax error
dfv_done:
                ; The skip is token-aware: a ':' inside a string literal does not
                ; end the definition (`DEF FNA$(X$)=X$+":Q"` returns `a:Q`), while
                ; `DEF FNA(X)=X+1:B=9` does go on to run `B=9`. tok_skip_to
                ; (basic/interp.asm) takes the terminator in C.
                ld      c,COLON
                call    tok_skip_to
                ret

; ===========================================================================
; The call
; ===========================================================================

; --- ev_fn: FN<name>[(<arguments>)], an operand (basic/expr.asm ev_f) -----------
; in:  IX -> the FN token.
; out: IX past the call; the result as an operand leaves it (FACTYP, DE / FAC / STRPTR).
;
; FN_BASE.. holds the running call: its cells, then its formals laid out as variables, up to
; FN_FEND. A call saves that block on the stack, under a link: (FNSP) -> [the next saved
; block:2][the block], whose size follows from its own FN_FEND. The string collector follows the
; links (overflow/strheap.asm), and an error drops them all (raise_error).
;
; The arguments are worked out in the caller's scope, so each waits on the stack as a 12-byte
; entry [type][name:2][value:8][its number] until the last one is there. A string waits as the
; address of its temporary, which the collector knows.
;
; The stack a call takes is the references' to the byte, as FRE(0) shows it: 14 bytes and the
; caller's formals while the definition runs, 16 and 12 for each waiting argument while one is
; worked out (evidence/frestack_probe.out, probes/basic/basic_probe_fnram.py).
;
; The first fault wins: an undefined name, then per argument its own faults, its type, a tenth
; argument, and the punctuation of the two lists.
ev_fn:
                ld      a,(FN_FEND)
                sub     low FN_BASE
                ld      c,a
                ld      b,0                 ; BC = the block's size
                ld      h,b
                ld      l,b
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
                ld      hl,FN_BASE
                ldir
                ld      hl,(FNSP)
                push    hl                  ; [the next saved block]
                ld      (FNSP),sp
                ld      hl,(TEMPPT)
                push    hl                  ; [TEMPPT at the call]

                push    ix
                pop     hl
                inc     hl                  ; past the FN token
                call    skip_spaces
                call    var_name_key
                push    hl
                pop     ix                  ; IX = the call, past the name
                set     7,b                 ; the name as DEF FN stored it
                ld      a,(VARTYPE)
                ld      (FN_RTYPE),a
                call    var_find_typed
                ld      a,18                ; Undefined user function
                jp      nc,raise_error
                inc     hl
                inc     hl
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ex      de,hl               ; HL = the definition, past its name
                ld      b,0                 ; B = the arguments read so far
                ld      a,(hl)
                cp      '('
                jp      nz,fn_body          ; no formals: the call has no list either
                inc     hl
                ld      (FN_PTR),hl
                call    ev_sp
                cp      '('
                jp      nz,stmt_error
                inc     ix
                jr      fn_formal

; the call's end: the caller's block and temporaries come back
fn_result_as_is:
                pop     hl
                ld      (TEMPPT),hl
fn_leave:                                   ; DE may be the result
                ld      ix,(FN_PTR)
                pop     hl
                ld      (FNSP),hl
                ld      hl,0
                add     hl,sp               ; HL = the saved block
                ld      a,(hl)              ; its FN_FEND
                sub     low FN_BASE
                ld      c,a
                ld      b,0
                push    de
                ld      de,FN_BASE
                ldir
                pop     de
                ld      sp,hl
                ret

    IF BASICINT_PINS
; $5597, MS-BASIC's GETYPR: the type in VALTYP as flags (a disk ROM's FIELD, LSET, RSET and MKI$ family)
                ds      $5597 - $, $00
                rst     $28
                ret
    ENDIF
fn_formal:
                push    bc                  ; [the number read so far]: becomes the entry's last two bytes
                call    set_factyp2
                call    ev_logic            ; a call in the argument puts the cells back
                push    de                  ; an integer
                ld      hl,(FN_PTR)
                call    req_letter
                call    var_name_key
                ld      (FN_PTR),hl
                pop     de
                ld      hl,2-FN_ENTRY
                add     hl,sp
                ld      sp,hl               ; HL = the entry
                ld      a,(VARTYPE)
                ld      (hl),a
                inc     hl
                ld      (hl),b
                inc     hl
                ld      (hl),c
                inc     hl
                call    fn_match
                jr      z,fn_arg_str
                ld      a,(VARTYPE)
                call    var_store_val
                jr      fn_arg_done
fn_arg_str:
                push    hl
                call    str_own             ; HL = its temporary
                ex      de,hl
                pop     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d
fn_arg_done:
                ld      hl,FN_ENTRY-1
                add     hl,sp
                ld      b,(hl)
                inc     b
                ld      a,FN_MAXP
                cp      b
                ld      a,5                 ; Illegal function call
                jp      c,raise_error
                ld      hl,(FN_PTR)
                call    skip_spaces
                inc     hl
                ld      (FN_PTR),hl
                ld      c,a
                call    ev_sp
                inc     ix
                cp      c
                jp      nz,stmt_error
                cp      ','
                jr      z,fn_formal
                cp      ')'
                jp      nz,stmt_error

; The entries become the block's formals, the last one first: of two formals with one name the
; later one is found, as on the VG-8020.
fn_body:
                call    skip_spaces
                cp      EQ_TOKEN
                jr      nz,fn_noeq          ; a definition without `=` works
                inc     hl
fn_noeq:
                ld      (FN_PTR),hl
                ld      de,FN_PAREA
                inc     b
                jr      fn_bind_next
fn_bind:
                push    bc
                ld      hl,2
                add     hl,sp               ; HL = the entry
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
                pop     bc
                ld      hl,FN_ENTRY
                add     hl,sp
                ld      sp,hl
fn_bind_next:
                djnz    fn_bind
                ld      a,e
                ld      (FN_FEND),a
                ld      hl,(FN_PTR)
                ld      (FN_PTR),ix         ; from here on: where the call ends
                push    hl
                pop     ix
                call    set_factyp2
                call    ev_logic
                call    ev_sp
                push    ix
                pop     hl
                call    end_or_syntax       ; text left after the definition's expression is a
                                            ; Syntax error in the call
                ld      a,(FN_RTYPE)
                call    fn_match
                jr      nz,fn_result_num
                call    str_own
                pop     de                  ; DE = TEMPPT at the call
                push    de
                ld      bc,3
                ldir                        ; the result is the only temporary left
                pop     hl
                ld      (STRPTR),hl
                ld      (TEMPPT),de
                jp      fn_leave
fn_result_num:                              ; A = the result's own type
                ld      hl,FN_RTYPE
                cp      (hl)
                jp      z,fn_result_as_is
                ld      a,(hl)
                ld      hl,FN_PAREA+3       ; free from here on
                push    hl
                push    af
                call    var_store_val
                pop     af
                pop     hl
                call    vlf_value
                jp      fn_result_as_is

; --- fn_match: a number for a numeric type A, a string for type 3, or Type mismatch --
; out: Z for a string, NZ for a number and A = (FACTYP). Keeps BC, DE, HL.
fn_match:
                cp      3
                jp      z,str_only
                ld      a,(FACTYP)
                cp      3
                ret     nz
                jp      type_mismatch_set
