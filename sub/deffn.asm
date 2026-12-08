; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; deffn.asm -- DEF FN's parse, as a page-0 sub-ROM tenant (SUBROM_IDX_DEFFN).
; docs/spec-basic-deffnev.md, docs/deffn-design-2026-08-22.md.
;
; The resident half (basic/deffn.asm) owns what needs main page 0 or the Z80
; stack: the two factor entries, the frame save/restore (which moves SP, and a
; routine under CALSLT may not) and a four-request servicer. Everything between
; those is here: the name resolve, the two lists walked together, the delimiter
; agreement that is the arity rule, the shadow slots and their ceiling, and both
; directions of ERR 13. It is all token walking over page-3 RAM and never
; touches `eval`.
;
; A CALSLT is not resumable. This tenant is re-entered at its top once per
; bounce and recovers its phase from L plus RAM. There are no locals: the Z80
; stack is the resident servicer's, and anything pushed here is gone by the next
; entry.
;
;   tenant -> main   1  evaluate the expression at FN_PTR; say what you got
;                    2  park the value as formal (FN_KEY, FN_TYP) on main's
;                       stack; FN_KEY then holds the entry's address
;                    3  snapshot the string result off the frame, then leave
;                    4  coerce the result to FN_TYP and load it, then leave
;                    5  drop the parked entries, then evaluate the body (as 1)
;                    0  raise FN_TYP
;   main -> tenant  $81 a numeric value (FAC/FACTYP/DE)
;                   $82 a string value (STRPTR)
;                   $83 stored
;
; The phase lives in two cells that already exist: FN_AREA is 99 and FN_MAXP is
; exactly 9, so a further cell would drop the nine-formal ceiling to eight
; (sysvars.inc's `IF FN_MAXP < 9` assert guards this).
;   * L on entry (the servicer's answer, passed through CALSLT) separates
;     "nothing asked yet" (0), "a value came back" ($81/$82) and "stored" ($83).
;     The alphabets are disjoint, so one byte carries both directions;
;   * FN_KEY's name0 byte separates the formal phases from the body/result
;     ones: $FF is the result slot's key and no formal carries it, because a
;     formal's name0 is always an upcased letter.
; Together they name all five re-entry points.
;
; FN_PTR carries two different cursors and FN_DPTR parks the other. While the
; formal list is walked, FN_PTR is the call cursor and FN_DPTR the definition
; cursor. Once the list closes the definition cursor is the body, so they swap:
; FN_PTR becomes the body (the expression the servicer evaluates) and FN_DPTR
; holds the call cursor the whole call must return. dfn_bodydone puts it back
; before either terminal request, because fn_fin reads FN_PTR.
;
; Sub-side clones. A page-0 tenant cannot call main page 1 and there is no
; import mechanism (`sub/basic-resident-abi.inc` is generated for page-1
; tenants calling main's low region). So `var_name_key`, `is_ident_cont` and
; `deftbl_lookup` are cloned below, as sub/deftype.asm clones `skip_spaces`. The
; rest is co-resident in sub page 0: `skip_spaces` (readdata.asm), `is_letter`
; + `upcase` (sub.asm / tkfloat.asm) and `scv_find` (arrays.asm), one page-local
; `call` away, which makes the definition lookup free.
;
; Clean-room: original code. The DEF FN / FN semantics implemented here are this
; project's own black-box measurements of a Philips VG-8020 and a National
; CF-3300 (docs/deffn-scout-2026-08-22.md, docs/deffn-design-2026-08-22.md, 82
; rows) plus the public MSX-BASIC language reference. No disassembly.

; --- the phase dispatch ----------------------------------------------------
deffn_tenant:
                ld      a,l                 ; the servicer's answer, in a register
                cp      FNF_SAVE            ; the three frame ops are not part of the
                jp      z,fnf_save          ; call phase machine; they ride here because
                cp      FNF_RESTORE         ; they touch only page-3 RAM
                jp      z,fnf_restore
                cp      FNF_UNWIND
                jp      z,fnf_unwind
                or      a
                jr      z,dfn_start         ; nothing asked yet: a fresh call
                cp      $83
                jp      z,dfn_delim         ; parked: the delimiters must agree
                                            ; (only a formal is parked)
                ld      b,a                 ; B = $81 numeric / $82 string
                call    dfn_is_result
                jp      z,dfn_bodydone
                jr      dfn_actual

; --- dfn_is_result: Z iff FN_KEY is the $FFFF body/result phase mark -------
; A formal's name0 is an upcased letter, so $FF is a key no formal can carry.
; FN_KEY may also hold main's stack address of the last parked entry (fn_st);
; its high byte is never $FF either: the stack lives below the pool frontier.
dfn_is_result:
                ld      a,(FN_KEY+1)        ; name0 (ld (FN_KEY),bc puts B high)
                inc     a
                ret

; --- dfn_start: resolve the name, then open the parameter list -------------
; Call order: name -> ERR 18 -> walk the two lists together -> ERR 2 on a shape
; mismatch -> ERR 5 past the ceiling -> bind -> evaluate. An undefined name beats
; every other fault (`FNZ(1,2)` is ERR 18, not ERR 2), so the resolve is first
; and unconditional.
dfn_start:
                ld      hl,(FN_PTR)         ; the servicer left this past the FN token
                call    skip_spaces
                call    dfn_name_key        ; B,C = key, A = type, HL past name+suffix
                ld      (FN_PTR),hl
                ld      (FN_RTYPE),a        ; the FN's own type IS its result type
                                            ; (`%` gives 2, `!` gives 2.5)
                set     7,b                 ; the FN namespace: a key no ordinary
                                            ; name can produce, so no new table
                call    scv_find            ; the definition lives in the ordinary
                jp      nc,dfn_err18        ; variable chain
                inc     hl
                inc     hl
                inc     hl                  ; HL -> the recorded text pointer
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                ld      (FN_DPTR),de        ; the definition cursor
                ld      a,low FN_PAREA
                ld      (FN_SLOTP),a        ; the first formal takes slot 0
                ; FN_FEND is not reset here: the actuals are evaluated in the
                ; CALLER's scope (`X=5 : DEF FNA(X)=X*10` called as `FNA(X+1)` is
                ; 60), so the outer frame stays visible until the last one has
                ; been evaluated. The slot walk grows FN_FEND without shrinking it;
                ; the exact frame is set once the list closes.
                ex      de,hl               ; HL = the definition cursor
                ld      a,(hl)
                cp      '('
                jp      nz,dfn_body         ; `DEF FNA=7` consumes no parentheses
                                            ; at the call either: `FNA(1)` is `7 1`
                inc     hl
                ld      (FN_DPTR),hl
                ld      hl,(FN_PTR)
                call    skip_spaces
                cp      '('
                jr      nz,dfn_err2         ; a list in the DEF and none at the call
                                            ; is ERR 2
                inc     hl
                ld      (FN_PTR),hl

; --- dfn_formal: read the next formal, then ask for its actual -------------
; The formal's key and type go into FN_KEY/FN_TYP before the bounce, so
; dfn_actual binds without re-reading the name and FN_KEY discriminates the
; phase on the way back.
dfn_formal:
                ld      hl,(FN_DPTR)
                call    skip_spaces
                call    is_letter
                jr      nc,dfn_err2
                call    dfn_name_key
                ld      (FN_DPTR),hl
                ld      (FN_TYP),a
                ld      (FN_KEY),bc
                ld      a,1                 ; evaluate the actual at FN_PTR
                ret                         ; (A is the request -- see dfn_actual)

; --- dfn_actual: the actual came back -- type-check it, park it -------------
; One `evaluate` request serves both the actuals and the body, and both
; directions of ERR 13 fall out of the answer alone. The servicer offers
; `str_eval` first and lets it decline, so $82 means "the actual is a string"
; and $81 "it is not"; a string actual in a numeric formal or a numeric one in
; a string formal is where that answer disagrees with FN_TYP.
; Two passes (docs/spec-deffn-alias.md §7): no slot of the callee is opened
; while an actual is still to be read. Each value is parked -- main pushes
; [name0][name1][type][value:8] on its own stack (fn_st) -- and dfn_body binds
; them all once the list closes, so `FNA(5,P)` reads the caller's P.
dfn_actual:                                 ; B = $81/$82
                ld      a,(FN_TYP)
                cp      DEFTBL_STR
                ld      a,b
                jr      z,dfn_a_str
                cp      $81                 ; string actual, numeric formal?
                jr      dfn_a_chk
dfn_a_str:
                cp      $82                 ; numeric actual, string formal?
dfn_a_chk:
                jr      nz,dfn_err13
                ; --- count the formal against the ceiling ------------------
                ; FN_SLOTP is not a slot here: in this pass it is the byte offset
                ; the next formal's slot would have, so after the list it is 11 x
                ; the formal count, which is also the parked entries' size on
                ; main's stack (fn_bod drops exactly that).
                ; The ceiling is a division: FN_PAREA_END is FN_PAREA + 9*11 (a
                ; scalar entry is 11 bytes and the window holds nine), matching the
                ; reference's measured nine formals (ERR 5 from ten, at the call;
                ; `DEF` with ten is fine). Nothing here spells 9.
                ; The bound is an offset, not an address: FN_PAREA_END can be $EB00,
                ; where `low FN_PAREA_END` is 0 and `cp` would always be NC; and the
                ; ninth formal wraps FN_SLOTP to $00, which that compare would read
                ; as legal. Subtracting the base first makes both one test: the
                ; borrow catches the wrap, and the bound is FN_AREA = FN_MAXP *
                ; FN_SLOTSZ.
                ld      a,(FN_SLOTP)
                sub     low FN_PAREA        ; A = the next slot's byte offset
                jr      c,dfn_err5          ; wrapped off the top of the page
                cp      FN_AREA
                jr      nc,dfn_err5         ; past the ninth formal
                add     a,low FN_PAREA + FN_SLOTSZ
                ld      (FN_SLOTP),a        ; one more formal counted
                ld      a,2                 ; park the value
                ret                         ; A is the request: subrom_call's result
                                            ; register, and the servicer's `ld l,a`
                                            ; next time round

; --- dfn_bodydone: the body's value came back ------------------------------
dfn_bodydone:                               ; B = $81/$82
                ld      hl,(FN_DPTR)
                ld      (FN_PTR),hl         ; the cursor past the whole call, back
                                            ; where fn_fin reads it
                ld      a,(FN_RTYPE)
                cp      DEFTBL_STR
                ld      a,b
                jr      z,dfn_bd_str
                cp      $81
                jr      nz,dfn_err13        ; a string body in a numeric function
                ; The result coercion rides the store codec. Request 4 coerces the
                ; value into slot 0's value field (the formals have been read and
                ; the frame is dead) with ary_store_write -- the int-truncate /
                ; single-round / double-widen ladder of the array store -- and loads
                ; it straight back, so `DEF FNA%(X)=X/2` answers 2 where its `!` twin
                ; answers 2.5. The key is only the phase mark, set in dfn_body.
                ld      a,(FN_RTYPE)
                ld      (FN_TYP),a
                ld      a,4                 ; coerce, load, leave
                ret
dfn_bd_str:
                cp      $82
                jr      nz,dfn_err13        ; a `$` function whose body is not a string
                                            ; is ERR 13
                ld      a,3                 ; snapshot it off the frame, then leave
                ret

; --- the dispositions ------------------------------------------------------
; Each is raised by the servicer's one `ld a,(FN_TYP) / jp raise_error`. ERR 7
; is the only disposition still resident: the Z80-stack floor is tested before
; any tenant call, and SP is not something a routine under CALSLT may move.
dfn_err2:
                ld      a,2                 ; Syntax error
                jr      dfn_raise
dfn_err5:
                ld      a,5                 ; Illegal function call
                jr      dfn_raise
dfn_err13:
                ld      a,13                ; Type mismatch
                jr      dfn_raise
dfn_err18:
                ld      a,18                ; Undefined user function
dfn_raise:
                ld      (FN_TYP),a
                xor     a                   ; request 0 = raise FN_TYP
                ret

; --- dfn_delim: the two delimiters must agree ------------------------------
; This gives ERR 2 for `FNA(1)` on a two-formal FN and for `DEF FNA(B(1))=...`
; (the definition's next character is `(`, the call's is `)`). It is not the
; whole arity rule: too many actuals is ERR 2 too, decided elsewhere.
dfn_delim:
                ld      hl,(FN_DPTR)
                call    skip_spaces
                ld      (FN_DPTR),hl
                ld      c,a                 ; C = the definition's delimiter
                ld      hl,(FN_PTR)
                call    skip_spaces
                cp      c
                jr      nz,dfn_err2
                inc     hl
                ld      (FN_PTR),hl
                ld      hl,(FN_DPTR)
                inc     hl
                ld      (FN_DPTR),hl
                cp      ','
                jp      z,dfn_formal
                cp      ')'
                jr      nz,dfn_err2

; --- dfn_body: the list closed -- bind every parked value, ask for the body -
; Nothing is evaluated here, so no bounce, no GC and no nested call comes
; between the first slot and the last; main's stack address in FN_KEY is still
; good (fn_st wrote it on the bounce that brought us here). Entry k sits at
; FN_KEY + 11(n-1-k), n = FN_SLOTP's count.
; The live frame starts empty and holds exactly this call's own formals, so
; `DEF FNB(Y)=X` called from inside FNA(X) reads the global X.
; A formal named twice binds its first slot, the last actual winning, as a
; store by key does: `DEF FNA(X,X)=X : FNA(1,2)` is 2 and `DEF FNA(X,Y,X)=X*10+Y
; : FNA(1,2,3)` is 32 on both references. Each value goes where fn_shadow_find
; finds its key in the frame built so far; only a miss opens a slot. The
; ceiling was counted in pass 1, per formal.
; A string value is handed over, not copied. The parked temp-stack entry's
; descriptor moves into the slot and the temp's length goes to 0, so the body
; has exactly one owner (strheap_gc requires distinct roots). The emptied temp
; entry is released with the call (fn_sn / fn_ld).
; Evidence: scratchpad/fnalias2_scout.out.
dfn_body:
                ld      a,low FN_PAREA
                ld      (FN_FEND),a         ; the callee's frame starts empty
                ld      a,(FN_SLOTP)
                sub     low FN_PAREA + FN_SLOTSZ
                jr      c,dfn_bd_done       ; no formal: nothing parked
                ld      e,a
                ld      d,0                 ; DE = 11(n-1)
                ld      hl,(FN_KEY)         ; the LAST entry parked
                add     hl,de               ; HL = entry 0
dfn_bd_lp:
                push    hl                  ; [entry]
                ld      b,(hl)              ; name0
                inc     hl
                ld      c,(hl)              ; name1
                inc     hl
                ld      a,(hl)              ; the header type (1 = a string)
                call    fn_shadow_find      ; CF: HL = the slot / NC: HL = the frame's
                jr      c,dfn_bd_hit        ; end; A = the type either way
                ld      (hl),b
                inc     hl
                ld      (hl),c
                inc     hl
                ld      (hl),a              ; a new slot, a scalar entry verbatim
                ld      a,l
                add     a,FN_SLOTSZ-2       ; HL is at slot+2
                ld      (FN_FEND),a         ; the frame grows by this slot
                jr      dfn_bd_val
dfn_bd_hit:
                inc     hl
                inc     hl                  ; HL = slot+2
dfn_bd_val:
                ld      a,(hl)              ; A = the type (the entry's own, too)
                inc     hl                  ; HL = the slot's value field
                ex      de,hl               ; DE = where the value goes
                pop     hl
                push    hl                  ; [entry]
                inc     hl
                inc     hl
                inc     hl                  ; HL = the entry's value
                ld      bc,8
                dec     a
                jr      nz,dfn_bd_copy      ; numeric: the coerced bytes, verbatim
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a                 ; HL = the parked temp descriptor
                bit     7,h
                jr      z,dfn_bd_rom        ; STR_EMPTY: the snapshot overflowed
                ld      c,3
                ldir                        ; its [len][ptr] is the slot's now
                dec     hl
                dec     hl
                dec     hl
                ld      (hl),b              ; B = 0: the temp owns nothing any more
                jr      dfn_bd_next
dfn_bd_rom:
                ; STR_EMPTY is a main-ROM byte and this page holds the sub ROM, so
                ; it cannot be read from here. Its value is "", and an error is
                ; already pending in FPERR (the temp stack overflowed).
                xor     a
                ld      (de),a              ; len 0: "" (the pointer is never read)
                jr      dfn_bd_next
dfn_bd_copy:
                ldir
dfn_bd_next:
                pop     hl                  ; HL = the entry just bound
                ld      de,(FN_KEY)
                or      a
                sbc     hl,de
                jr      z,dfn_bd_done       ; it was the last one parked
                add     hl,de
                ld      de,-FN_SLOTSZ
                add     hl,de               ; the next formal's entry
                jr      dfn_bd_lp
dfn_bd_done:
                ld      hl,(FN_DPTR)
                call    skip_spaces
                cp      EQ_TOKEN            ; `=` crunches to $EF; a definition
                jr      nz,dfn_b_noeq       ; without one is legal and simply
                inc     hl                  ; evaluates from here
dfn_b_noeq:
                ld      de,(FN_PTR)
                ld      (FN_DPTR),de        ; park the CALL cursor
                ld      (FN_PTR),hl         ; the body is what gets evaluated
                ld      hl,$FFFF
                ld      (FN_KEY),hl         ; ...and this is the phase mark
                ld      a,5                 ; drop the parked entries, evaluate
                ret

; ===========================================================================
; Sub-local clones
; ===========================================================================

; --- dfn_name_key: basic/vars.asm's var_name_key, sub-side -----------------
; in:  HL = cursor at the first name char (guaranteed a letter).
; out: B = name0 (upcased), C = name1 (upcased letter / digit, or 0), A = the
;      RESOLVED type (2/4/8/DEFTBL_STR), HL past the whole name + any suffix.
; The type comes back in A, not in (VARTYPE): between this call and its use the
; servicer runs `eval`, which re-runs the resident var_name_key for every
; variable factor in the actual and overwrites the global. Here the type has to
; survive a bounce, so it goes to FN_TYP / FN_RTYPE via A.
; A name may contain spaces at any position, and on the no-suffix path HL comes
; back past the name's trailing spaces too, because the skip in dfn_ident_cont
; runs before the name is decided. `DEF FNA (X)=X` depends on it: the recorded
; definition pointer lands on the `(`.
dfn_name_key:
                ld      a,(hl)
                call    upcase
                ld      b,a                 ; name0
                inc     hl
                ld      c,0                 ; name1 default (single-char name)
                call    dfn_ident_cont
                jr      nc,dfn_nk_suffix
                call    is_letter
                jr      nc,dfn_nk_set2      ; a DIGIT second char is verbatim, and
                call    upcase              ; is_letter/dfn_ident_cont leave it in A
dfn_nk_set2:
                ld      c,a                 ; name1
                inc     hl
dfn_nk_more:
                call    dfn_ident_cont      ; consume (ignore) any 3rd+ chars --
                jr      nc,dfn_nk_suffix    ; and any spaces between them
                inc     hl
                jr      dfn_nk_more
dfn_nk_suffix:
                ld      a,(hl)              ; optional type suffix; each arm loads its
                ld      e,2                 ; type into E first (DE is clobbered on
                cp      '%'                 ; the no-suffix path anyway, by dfn_deftbl)
                jr      z,dfn_nk_eat
                ld      e,4
                cp      '!'
                jr      z,dfn_nk_eat
                ld      e,8
                cp      '#'
                jr      z,dfn_nk_eat
                ld      e,DEFTBL_STR
                cp      '$'
                jr      nz,dfn_deftbl       ; no suffix -> the DEFtbl default for
                                            ; name0, and HL is NOT advanced
dfn_nk_eat:
                ld      a,e
                inc     hl
                ret

; --- dfn_ident_cont: basic/vars.asm's is_ident_cont, sub-side --------------
; in:  HL = cursor. out: HL on the first NON-SPACE byte, A = that byte, CF set
; iff it is a letter or a digit. The charset is the executor's, not the
; tokeniser's: `B .5` stays a Syntax error.
dfn_ident_cont:
                call    skip_spaces         ; A = first non-space, HL on it
                call    is_letter           ; letter -> CF set, A preserved
                ret     c
                ; falls through: digit -> CF set
; --- is_digit_cf: CF set iff A is '0'..'9'; A kept (Z/S/H/N undefined) --------
; The one page-0 digit test; also called by sub/tkfloat.asm (tkf_scan_digits,
; tke_dloop) and basic/tokenise.inc (tk_loop, bl_ac_char, bl_ac_lp).
is_digit_cf:
                cp      '0'
                ccf                         ; below '0' -> CF clear
                ret     nc
                cp      '9'+1               ; CF iff <= '9'
                ret

; --- dfn_deftbl: basic/vars.asm's deftbl_lookup, sub-side ------------------
; in: B = upcased name0 letter. out: A = DEFTBL[B-'A'] (2/4/8/DEFTBL_STR).
; Preserves BC and HL (the no-suffix path needs the cursor not advanced and the
; key intact). Clobbers DE. The 26 entries sit inside one page (asserted), so
; the index is a low-byte add with no carry for every letter.
dfn_deftbl:
                ld      a,b
                add     a,low (DEFTBL - 'A')
                ld      e,a
                ld      d,high DEFTBL
                ld      a,(de)
                ret
    IF (high DEFTBL) != (high (DEFTBL + 25))
                db      DFN_DEFTBL_CROSSES_A_PAGE
    ENDIF

; ===========================================================================
; The `DEF FN` frame lives in the control pool (docs/spec-basic-fnpool.md)
;
; A call saves the live FN_BASE prefix as a frame in the pool, which descends
; from `CTLTOP` = `strheap_varceil()` (the reference's published `STKTOP`), is
; sized by `CLEAR`, and refuses on collision with the variable region at
; `CTLLIM`. ERR 7 comes from the pool's own collision (`DEF FNA(X)=FNA(X)` is
; Out of memory on both references). A frame must be in the pool because
; `strheap_gc`'s `sg_walk_fnframe` walks only the live frame [FN_PAREA, FN_FEND):
; a block under `SP` is invisible to it, so during a nested call an outer string
; formal would be reachable from nothing the collector walks.
;
; The machinery is pure page-3 RAM arithmetic -- no BIOS, no main page 1 -- so it
; is page-0-tenant legal.
;
; Frame, at the address the allocation returns:
;     [prevFNSP:2][size:1][the saved FN_BASE prefix: size bytes]
; One past the frame IS the `CSP` the call started with, so the restore needs no
; second cell and the abort unwind walks the chain to the outermost frame.
;
; Clean-room: original code; `CSP`/`CTLLIM`/`CTLTOP` are this project's own pool
; (docs/spec-basic-trapsvc.md §11-§17), the FN frame is its own design. No
; reference-ROM disassembly.

; --- fnf_save: allocate a frame and copy the live prefix into it ------------
; The allocation is `ctl_alloc`'s arithmetic done here, because main's low region
; is unreachable from a page-0 tenant: refuse if `CSP` would wrap, the base
; would fall below `CTLLIM`, or fewer than `CTL_STACK_MARGIN` bytes would be left
; above the floor. Out: FN_FST = 0 saved / 1 pool full (main raises 7).
;
; It is `ctl_reloc`'s contract too. The machine stack is based at the frontier
; (basic/repl.asm), so the block [SP, CSP) is live: it holds every return address
; since the run loop's `call exec`, and at its top the word `SAVSTK` anchors --
; run_prog's own return. A frame taken at `CSP - (size+3)` and `ldir`ed into
; place would land on exactly those bytes. So the block slides down by the
; frame, SP and SAVSTK with it, as ctl_reloc does for GOSUB/FOR/trap frames. No
; `di`/`ei`: a page-0 tenant runs under DI.
fnf_save:
                ld      a,(FN_FEND)
                sub     low FN_PAREA
                add     a,FN_CELLS          ; A = the live prefix's size
                ld      c,a
                ld      b,0                 ; BC = size
                push    bc                  ; [size] -- rides the block below
                inc     bc
                inc     bc
                inc     bc
                inc     bc                  ; BC = size + 4 = the whole frame: the
                                            ; last byte is a pad nothing reads
                                            ; (14 B at top level, as on both
                                            ; references)
                                            ; Evidence: scratchpad/fnram_run.out.
                ld      hl,(CSP)
                or      a
                sbc     hl,bc               ; HL = base = CSP - (size + 4)
                jr      c,fnf_full          ; CSP wrapped: the pool is not live
                ld      de,(CTLLIM)
                or      a
                sbc     hl,de               ; HL = base - CTLLIM
                jr      c,fnf_full          ; base below the floor: collided
                add     hl,de               ; HL = base again
                ; The reserve is tested where `SP` would land, not at the
                ; frontier. ctl_alloc's `CTL_STACK_MARGIN` sits on the frame's base
                ; because a GOSUB/FOR/trap frame is pushed at a statement boundary,
                ; where the stack is shallow. An FN call is mid-expression and
                ; recurses (`DEF FNA(X)=FNA(X)` costs 14 B of pool and ~50 B of
                ; machine stack per level), so the stack reaches the arrays long
                ; before the frontier does. In the merged world SP < base, so this
                ; test implies the base one; the floor test above stays for the
                ; disjoint case (autoexec before the REPL has based the stack).
                push    hl                  ; [base]
                ld      hl,0
                add     hl,sp
                or      a
                sbc     hl,bc               ; HL = where SP would land
                sbc     hl,de               ; ... minus the floor (CF was clear)
                jr      c,fnf_full1         ; below it
                ld      a,h
                cp      high CTL_FRAME_MARGIN ; ctl_alloc's frame margin
fnf_full1:      pop     hl                  ; HL = base (pop keeps the flags)
                jr      c,fnf_full          ; less than the stack's reserve left
                ld      (CSP),hl            ; the frontier IS the frame's base
                ; --- slide the live stack block down by the frame (ctl_reloc) ---
                ld      hl,0
                add     hl,sp
                ex      de,hl               ; DE = SP = the block's bottom
                ld      hl,(CSP)
                add     hl,bc               ; HL = the OLD frontier = the block's top
                or      a
                sbc     hl,de
                jr      c,fnf_nomove        ; SP above the pool (autoexec before the
                                            ; REPL has based it): disjoint, no move
                ld      hl,(SAVSTK)
                or      a
                sbc     hl,bc
                ld      (SAVSTK),hl         ; the anchor points into the block
                ex      de,hl               ; HL = SP
                ld      d,h
                ld      e,l                 ; DE = source
                or      a
                sbc     hl,bc               ; HL = destination = SP - frame
                ; as main's ctl_reloc: the block moves whole, frames and return addresses with it
                ; z80flow: ld-sp same
                ld      sp,hl               ; SP moves BEFORE the copy
                ex      de,hl               ; HL = source, DE = destination
                push    hl                  ; below the destination: safe
                ld      hl,(CSP)
                or      a
                sbc     hl,de               ; length = base - destination
                ld      b,h                 ;        = old frontier - source
                ld      c,l
                pop     hl
                ldir                        ; destination < source: forward is safe
fnf_nomove:
                ld      hl,(CSP)            ; HL = base
                ld      de,(FNSP)
                ld      (FNSP),hl           ; this frame is the newest
                ld      (hl),e
                inc     hl
                ld      (hl),d              ; [prevFNSP]
                inc     hl
                pop     bc
                ld      (hl),c              ; [size]
                inc     hl
                ex      de,hl               ; DE = the prefix's destination
                ld      hl,FN_BASE
                ldir
                xor     a
                ld      (FN_FST),a          ; 0 = saved
                ret
fnf_full:
                pop     bc
                ld      a,1
                ld      (FN_FST),a          ; 1 = pool full -> main raises ERR 7
                ret

; --- fnf_restore: the newest frame back into FN_BASE, and the pool with it ---
; HL ends one past the frame (past its pad byte), which IS the `CSP` this call
; started with.
fnf_restore:
                ld      hl,(FNSP)
                ld      a,h
                or      l
                ret     z                   ; nothing live: a no-op, never an error
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = prevFNSP
                inc     hl
                ld      c,(hl)              ; C = size
                ld      b,0
                inc     hl                  ; HL -> the saved prefix
                ld      (FNSP),de
                ld      de,FN_BASE
                ldir
                inc     hl                  ; past the pad
                ld      (CSP),hl            ; one past the frame = the old CSP
                ret

; --- fnf_unwind: an abort left frames standing; reclaim every one -----------
; `raise_error` resets `FN_FEND` but never runs `fn_leave`, so without this the
; pool would keep the frames until the next `RUN`/`CLEAR` (`FRE(0)` would shrink
; after a trapped error, which the reference does not do). An FN body is an
; expression, so no `GOSUB`/`FOR` frame can sit above an FN frame: the
; outermost frame's end is the frontier to restore, and the walk finds it.
fnf_unwind:
                ld      hl,(FNSP)
fnf_uw_lp:
                ld      a,h
                or      l
                jr      z,fnf_uw_done
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = prevFNSP
                inc     hl
                ld      c,(hl)
                ld      b,0
                inc     hl
                add     hl,bc
                inc     hl                  ; HL = one past THIS frame (its pad)
                ld      (CSP),hl            ; the outermost writes last, and wins
                ex      de,hl
                jr      fnf_uw_lp
fnf_uw_done:
                ld      (FNSP),hl           ; HL = 0 here
                ret
