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
                call    req_letter          ; the one thing a DEF validates: `DEF FN1(X)` /
                                            ; `DEF FN(X` -> ERR 2
                call    var_name_key        ; BC = key, HL past the name + suffix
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
; --- brom_run: RUN a cartridge's program, whose H.RUNC has been called (boot_lay) -------------
; Returns at once without one; its end is the prompt.
brom_run:
                call    brom_find
                ret     z
                call    run_reset
                ld      hl,(DATPTR)         ; the end byte before the program
                jp      go_stmt

for_type:                                   ; A = the loop variable's type, from its entry
                ld      hl,(TEMP)
                dec     hl
                dec     hl
                dec     hl
                ld      a,(hl)
                ret

; rnd_ext -- the file whose block is at HL is open for neither INPUT nor OUTPUT: Bad file mode for a disk's. A cartridge reads and
; writes it, and so do the screens and the printer, as far as they can. Out: A = 0, Z.
; Evidence: evidence/fileflow_probe.out, probes/basic/basic_probe_opengrp.py.
rnd_ext:
                call    blk_ext
                jp      nc,gp_bfm
                xor     a
                ret
; inp_chan's file (basic/files.asm) that is not open for INPUT: A = its mode - 1, HL = the text, DE = the block.
inp_notin:
                cp      4-1
                jp      nz,err_badfnum_raise
                ex      de,hl
                call    rnd_ext
                ex      de,hl
                ret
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
                call    req_letter
                call    var_name_key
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
                call    req_letter          ; a name, or Syntax error
                call    vnk_paren           ; BC = the name, (FACTYP) = its type
                jr      nz,ed_next          ; no bound list: nothing is made
                ld      a,(FACTYP)
                ld      d,a
                ld      e,$EF               ; op = DIM, the value DIMFLG has on the references
                push    de                  ; a word as the references hold: FRE(0) in a bound counts the stack
                call    ary_parse_call
                pop     de
ed_next:                                    ; also behind a name with no bound list
                call    skip_comma
                jr      z,ex_dim
                ret

; NLONLY is a published cell: bit 7 leaves all files open (LOAD and RUN with ,R), bit 0 file 0 (a load is going on).
; Evidence: evidence/nlonly_probe.out.
; fch_close_all -- close every open channel (flushing OUTPUT ones), unless NLONLY says not to; bare CLOSE enters at fch_close_any. Used by bare
; CLOSE and by MAXFILES (which reinitialises the channel table). Guard HL caller-
; side (CALSLT). Clobbers everything.
fch_close_all:
                ld      a,(NLONLY)
                rla
                ret     c
fch_close_any:
                ld      a,(MAXF)            ; from the last down to 1, as on the references: that is the order in which their last sectors
fcla_lp:                                    ; get a place on the disk. Evidence: evidence/closeorder_probe.out.
                or      a
                jr      nz,fcla_one
                ld      a,(NLONLY)
                rra
                ret     c                   ; file 0 is being loaded, and PTRFIL stays: a LOAD in ASCII stores a line and reads on
                xor     a
                jp      fch_do_close_ch
fcla_one:
                push    af
                call    fch_do_close_ch
                pop     af
                dec     a
                jp      p,fcla_lp
                ret

; --- KILL "name" -- delete a file -------------------------------------------
; The body is `hk_kill` in disk.rom, reached through H_KILL. The hook is called the
; way MS-BASIC does: HL = the text past the token, A = its first byte (CHRGTR's).
; The disk ROM does the rest: the names (FRMEVL / FRESTR), the errors (ERROR), the
; exit (NEWSTT). A claimed cell never returns here; an unclaimed one is a bare `ret`,
; so with no disk ROM the verb answers ERR 5 before any filename is evaluated.
; See basic/PROVENANCE.md §KILL.
; --- NAME "old" AS "new" -- rename a file -----------------------------------
; The body is `hk_name` in disk/kernel.asm, reached through H_NAME, with the same
; hook protocol as KILL. The disk ROM looks the OLD file up first, then evaluates
; the NEW name (`NAME"X.DAT"AS 5` is ERR 53 with the old file absent, ERR 13 with it
; present; docs/spec-basic-dkname.md). See basic/PROVENANCE.md §NAME.
; Evidence: evidence/nameexist_probe.py@75c35e018, evidence/sweep_tranche65.py@75c35e018.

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
                cp      EQ_TOKEN
                jr      nz,fn_noeq          ; a definition without `=` works
                inc     hl
fn_noeq:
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
