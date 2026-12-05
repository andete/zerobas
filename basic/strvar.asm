; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; strvar.asm -- the string-VALUE layer and string-operand dispatcher (own-design; see
; PROVENANCE.md). Besides str_eval / str_eval_one / str_eval_ix, the file holds the
; MKI$ / MKS$ / MKD$ builders (str_mkf), INPUT$ (str_inputd), DSKI$ (str_dski), and
; two small routines placed here to fit fixed addresses, relink and trace_line.
;
; The STRING-OPERAND DISPATCHER: given a cursor, decide whether what it points at
; is a string operand at all, and if so leave STRPTR on its [len][bytes]
; descriptor. `str_eval_one` is the one-term half; `str_eval` chains
; `str_concat_tail` so `+` terms append. Both DECLINE (CF clear) on a numeric
; operand, and every caller keeps its own `jr c` / `jr nc` at the site.
;
; ⚠️ THIS HEADER USED TO SAY "Enough for PRINT ... There is NO heap, NO concat
; (`+`), and NO string functions (LEFT$/MID$/CHR$/…) — those are the Phase-2
; string engine", and that the reference's real heap/descriptor "is not
; reproduced — Phase 2". EVERY CLAUSE OF THAT IS FALSE (corrected 2026-09-03,
; D-DEFERSWEEP): the string engine shipped and its arc is CONCLUDED
; (basic/str-engine.asm, sub/strheap.asm), `str_eval` itself calls
; `str_concat_tail`, and the dispatch below routes INKEY$ / STRING$ / INPUT$ /
; MKI$ / SPRITE$ / FN…$ / a parenthesised subexpression / a `$` array element.
; A deferral is a promise with a trigger, and nothing in this tree watched this
; one fire. [[a-fix-falsifies-the-justification-beside-it]]
;
; A string VALUE is represented by a [len:1][bytes...] descriptor; STRPTR points
; at it and VALTYP=1 flags "the current operand is a string". The variable store
; (basic/vars.asm: str_find/str_get_key/str_set_key over STRTAB) holds the live
; values; STRSCR is scratch for a literal lifted out of the token stream.
;
; Clean-room: original code. String *semantics* are from the public MSX-BASIC
; language reference; the descriptor + store layout are zerobas' own design (the
; reference's heap layout is not reproduced — ours is in sub/strheap.asm and is
; not a copy of it). No disassembly.

; --- str_eval / str_eval_one: evaluate a string operand at (HL) -> descriptor -
; str_eval_one evaluates ONE string operand: a '"'-quoted literal or a `$`-suffixed
; variable name (the caller has already established it IS a string operand, e.g. via a
; leading '"' or var_str_type).
; out: STRPTR -> a [len][bytes] descriptor, VALTYP = 1, HL advanced past the operand.
;      CF set on success; CF clear (and VALTYP untouched) if the operand is not a
;      recognised string form (caller treats as error). Clobbers A, BC, DE, HL.
;
; str_eval is the PUBLIC entry every caller uses.
; (string-engine arc S3) it folds any trailing `+ operand` terms via str_concat_tail
; (basic/str-engine.asm, in the reclaimed low region), giving `A$+B$+C$` concatenation
; to every string context at once (PRINT, LET, function args, LSET/RSET, PRINT USING).
; --- str_eval_ix: evaluate the string expression at the IX cursor -------------
; D-NGRAM15. Seven sites said `push ix / pop hl / call str_eval` verbatim: four
; in basic/expr.asm and three in basic/str-engine.asm.
;
; 🔴 IT IS A TAIL JUMP, AND THAT MAKES IT FRAME-NEUTRAL. `call str_eval_ix`
; pushes the return to the SITE; the `jp` pushes nothing; `str_eval`'s own `ret`
; returns to the site. The depth at `str_eval` is therefore IDENTICAL to the
; open-coded form -- which matters because `str_eval` DECLINES (CF clear) as well
; as succeeding, and every caller keeps its OWN `jr c` / `jr nc` at the site.
; D-NGRAM8 lost exactly that when it put `str_eval` behind a `call` whose `ret`
; landed one frame too shallow and the decline stopped declining.
;
; ⚠️ SITED HERE, IN PAGE 1, BESIDE `str_eval` ITSELF -- not in the low region
; with three of its seven callers. `str_eval` is already a page-1 routine that
; `basic/str-engine.asm` (page-0 low) calls, so the low-region sites lose 3 B
; each and gain nothing to jump to: low +9 B, page 1 +6 B. The scarce region
; takes the larger share, which is the opposite of where the sites are.
;   out: HL = advanced cursor, CF/STRPTR exactly as `str_eval` leaves them.
str_eval_ix:
                push    ix
                pop     hl                  ; HL = cursor
                jr      str_eval            ; TAIL -- CF, HL and STRPTR go to OUR caller.
                                            ; `jr`, not `jp` (D-UPSTR carve): str_eval
                                            ; is 4 B below, and this 1 B is what paid
                                            ; for the unary-plus arm's page-1 half.
                                            ; jr and jp are flag- and control-flow-
                                            ; identical, so the tail stays a tail.

str_eval:
                call    str_eval_one
                ret     nc                  ; not a string operand -> propagate
                jp      str_concat_tail     ; low region: append `+ operand` terms
str_eval_one:
                ld      a,(hl)
                ; 🐌 D-TRAPCOST round 4 (2026-11-05): a NAME goes straight to the `$`
                ; test -- it is the commonest operand (every numeric variable comes
                ; through here first) and walked the 11 compares below to reach it.
                cp      'Z'+1
                jr      nc,seo_chain
                cp      'A'
                jr      nc,seo_name
seo_chain:
                cp      '"'
                jp      z,str_eval_lit      ; repack: str_eval_lit is in the low
                                            ; region (str-engine.asm) — out of jr
                                            ; range from here (page 1)
                cp      '('                 ; ✅ D-STRPAREN: a parenthesised STRING
                jr      z,str_eval_paren    ; subexpression -- `(A$)`, `("Z")`,
                                            ; `(A$+"Z")`, `((A$))`
                cp      INPUT_TOKEN         ; INPUT$(...) ? -> $85 ('INPUT') then '$'
                jp      z,str_eval_maybe_inputd
                cp      PEEK_PREFIX         ; $FF + selector -> a function token; MKI$ ?
                jr      z,str_eval_maybe_mki
                cp      STRING_TOKEN        ; $E3 -> STRING$(n,c) (string-functions Group B;
                jp      z,str_fn_string     ; single-byte reserved word, not $FF-prefixed)
                cp      INKEY_TOKEN         ; $EC -> INKEY$ (no args; single-byte reserved word)
                jp      z,str_fn_inkey
                cp      DSKI_TOKEN          ; $EA -> DSKI$(d,s) (D-DSKIO; single-byte, value "")
                jp      z,str_dski
                cp      FN_TOKEN            ; $DE -> FN<name>$[(args)] (D-DEFFN).
                jp      z,str_ev_fn         ; DECLINES a numeric FN, exactly as
                                            ; str_eval_paren declines `(A+1)`
    IF G7_RESIDENT
                cp      SPRITE_TOKEN        ; $C7 -> SPRITE$(n) (graphics G7; the `$` is
                jp      z,ev_f_sprite       ; separate ASCII after the token)
    ENDIF
                cp      USR_TOKEN           ; D-USRSTRRES: a USR is a string iff its
                jp      z,str_usr           ; routine leaves VALTYP 3 -- run it here
                cp      PLUS_TOKEN          ; D-UPSTR: unary plus on a STRING is the
                jp      z,str_eval_plus     ; identity on both references (`B$=+A$`
                                            ; reads `X`, not Type mismatch). Sited
                                            ; LAST in the chain: `+` is rare and a
                                            ; `cp`/`jp` pair costs the same wherever
                                            ; it sits, so the common literal and
                                            ; variable forms pay nothing for it.
                                            ; The body is in the low region -- page 1
                                            ; had 4 B and this pair is 5.
                call    is_letter           ; a `$`-suffixed variable?
                jr      nc,str_eval_no
seo_name:
                call    var_str_type        ; A=1 / CF set iff a string name
                jr      nc,str_eval_no      ; numeric name -> not a string operand
                ; string variable: key it and point STRPTR at its stored value.
                call    var_name_key        ; BC = key, HL past name + `$`
seo_keyed:                                  ; D-TRAPCOST round 5b: cl_opnd_lo's keyed entry
                ld      a,(hl)
                cp      '('
                jp      z,str_eval_arr      ; string array-element rvalue (arrays
                                            ; slice-3, docs/spec-basic-arrays-
                                            ; slice3-strings.md §5.2,
                                            ; basic/arrays.asm) — str_eval_one
                                            ; reaches this variable case only for
                                            ; a plain `$` name, never a string
                                            ; FUNCTION token (those dispatch
                                            ; earlier on their own distinct
                                            ; bytes), so a `(` here is
                                            ; unambiguously a subscript — the
                                            ; same disambiguation ev_f_var's
                                            ; numeric array check already relies
                                            ; on
                push    hl                  ; guard cursor across the lookup
                ; 🏗️ D-FLDDESC (2026-10-17): no `call fld_lookup` first any more.
                ; A FIELDed variable's own descriptor points into its channel's
                ; record (block+9+offset, written by FIELD as on the CF-3300), so
                ; this one read serves both -- and every string-variable read on a
                ; disk machine stops paying the FLD_TAB walk.
                call    str_get_key         ; HL -> [len][ptr] descriptor
                ld      (STRPTR),hl
                pop     hl
; str_eval_ok -- every string arm's success exit (A = 1, CF set). It sits here so
; the variable arm above falls into it.
str_eval_ok:
                ld      a,1                 ; (VALTYP's store went in D-WSZERO S9:
                                            ; nothing read it, in any image)
                scf
                ret
; Arrays slice-4a: the repack str_eval_lit (zero-copy literal-lift into
; RVDESC) lives in the low region (basic/str-engine.asm) — page 1 is byte-
; full; str_eval_one reaches it by the jp above.
; --- str_eval_paren: `( <string expression> )` -------------------------------
; D-STRPAREN (docs/spec-basic-strparen.md, measured in
; docs/strparen-msx1-characterization.md). `(A$)` was refused in every string
; context here and is ordinary on BOTH references -- eleven contexts, three
; controls, two references, all eleven divergent.
;
; 🎯 THE `ret nc` IS THE WHOLE DESIGN, not an error path. zerobas has a NUMERIC
; `eval` and a STRING `str_eval` and picks between them by PEEKING at the first
; byte; the reference has one type-polymorphic evaluator. A leading `(` is the
; one operand shape a peek cannot classify -- `(A$)` is a string and `(A+1)` is
; not, and nothing short of evaluating the inside can say which. So this routine
; is written to be TRIED and to leave no trace when it declines: on anything that
; is not a string it RESTORES HL and returns CF clear, exactly as `str_eval_no`
; does, and the caller falls through to the numeric path it would have taken
; anyway. That is what lets `basic/print.asm`'s item loop and `ev_rel` offer the
; string path first without committing to it.
;
; ⚠️ THE RECURSION IS `str_eval`, NOT `str_eval_one`, and that is what makes
; `(A$+"Z")` work: the `+` tail is `str_concat_tail`'s and it belongs INSIDE the
; parentheses. `((A$))` then falls out for free -- the inner call re-enters here.
; ~~The Z80 stack cost is 2 bytes of return address per nesting level; BASIC's own
; line length bounds the depth long before that matters.~~
; 🔴 D-DEEPEXPR R1 (2026-10-20): IT MATTERED, AND IT WAS 6 B, NOT 2. A level is
; `push hl` + the call into str_eval + str_eval's call of str_eval_one, and ev_rel
; offers EVERY operand to this probe before the statement's first stk_guard has
; run -- so `B=` + 40 `(` + `1` + 40 `)` with ~200 B left wrote return addresses
; into the arrays (the canary read 8.04E+40 where the VG-8020 keeps it and answers
; ERR 7; scratchpad/deepexpr_run.out, row lb1). Each level now asks stk_room first,
; through sep_eval (basic/main.asm, past the pins: 0 B here, so no pin moved), and a
; refusal is the ordinary DECLINE below with ERR 7 deferred. The numeric re-drive
; then refuses on its own: below every `(` this probe tests, the numeric descent
; reaches a guard deeper than the probe's (12 B a level against 6, spec §4.2 -- by
; reading, sep_eval's own return address included), so a numeric expression the
; numeric path would finish is never refused here.
;
; ⚠️ A `(` HERE IS UNAMBIGUOUSLY A SUBEXPRESSION, never a subscript. `A$(1)`
; reaches the variable arm below via `is_letter`, which consumes the name first
; and only then looks for `(` -- the same disambiguation `ev_f_var`'s numeric
; array check already relies on. str_eval_one is entered at an OPERAND boundary.
;
;   in:  HL -> the '('
;   out: CF set  -> STRPTR = the value, HL past the ')'
;        CF clear-> HL RESTORED to the '(', nothing else touched
str_eval_paren:
                push    hl                  ; the '(' -- restored if we decline
                inc     hl
                call    sep_eval            ; full string expression, `+` tail and all
                                            ; (D-DEEPEXPR R1: str_eval behind stk_room;
                                            ; CF clear on a refusal, ERR 7 deferred)
                jr      nc,sep_decline      ; not a string inside -> hand it back
                call    skip_spaces
                cp      ')'
                jr      nz,sep_decline      ; `(A$` unterminated -> decline, and the
                                            ; caller's numeric path raises its own
                                            ; Syntax error at the same cursor
                inc     hl                  ; past the ')'
                pop     af                  ; discard the saved cursor (keep HL)
                scf
                ret
sep_decline:
                ; ⚠️ THIS RESTORE IS UNPINNED BY ANY ROW, AND THAT IS SAID OUT
                ; LOUD RATHER THAN LEFT TO BE FOUND. K-SP2 (`pop hl` -> `pop de`)
                ; REDDENS NOTHING, across two deliberate attempts to make it
                ; live:
                ;   * `p.numlet` (`B$=(A+1)`) agrees for the WRONG REASON --
                ;     `els_tc_common` raises `type_mismatch_error` once `eval`
                ;     returns, from ANY cursor, so a row scoring the FACE cannot
                ;     see a cursor at all;
                ;   * `p.numif` (`IF (A+1)=6`) scores a VALUE instead, and still
                ;     does not move: that caller guards its own cursor too.
                ; Every caller of `str_eval` that falls back turns out to save
                ; and restore its own operand start (`exp_strvar` explicitly, and
                ; `exps_fallback`'s comment says so), or to raise regardless.
                ; 🎯 KEPT ANYWAY, and not out of superstition: it costs ZERO
                ; bytes (`pop hl` and `pop af` are both one), and it is what
                ; makes the CONTRACT stated above ("HL RESTORED to the '('")
                ; TRUE. A future caller that re-parses from HL will depend on it
                ; and will have no way to discover it is missing.
                ; ⚠️ A guard with no row is exactly what D-FNEXPR2 shipped at
                ; `do_files` and filed against itself. This one is filed too
                ; [[a-shadowed-guard-has-no-knife]].
                pop     hl                  ; put the cursor back on the '('
                ; fall through into str_eval_no
str_eval_no:
                or      a                   ; CF clear -> not a string operand
                ret

; --- (sea_fld, D-FLDARY's FIELDed-READ hook for an ARRAY ELEMENT, lived here
; until D-FLDDESC, 2026-10-17. It was the THIRD site a FIELDed element needed --
; str_eval_arr pointed STRPTR at the element and never consulted FLD_TAB -- and
; it published the element and let fld_lookup overwrite it. With no table there
; is nothing to overwrite: a FIELDed element's own descriptor points into the
; record, so str_eval_arr (basic/arrays.asm) publishes it and joins str_eval_ok
; (below str_eval_one) on both of its arms again, as before D-FLDARY.)

; --- INPUT$(n,#f): read EXACTLY n raw bytes from file channel f as a string ------
; Reached from str_eval when the operand is the INPUT token ($85). "INPUT$" crunches
; to INPUT ($85) + '$' ($24) — NOT a dedicated token (oracle: VG-8020 + zerobas both
; emit $85 $24). Only the FILE form INPUT$(n,#f) is supported; the keyboard form
; INPUT$(n) (no '#') is Phase 3 -> treated as "not a string operand" (caller errors).
; Unlike INPUT#/LINE INPUT#, INPUT$ does NO delimiter handling — it takes n bytes
; verbatim and the file cursor advances by n. The bytes go into a string-space
; TEMP allocated before the first is read (D-WSZERO S14d; n <= 255, so the old
; STRMAX clamp on the STRSCR staging was dead). HL is the (HL-based) string-eval cursor; the numeric args
; use `eval` (which saves/restores IX); fat_io_getbyte's CALSLT clobbers everything,
; so the count rides the Z80 stack from its eval to the read, then the temp's own
; length byte and B (pushed around each byte), and the cursor is guarded on the
; stack too. D-WSZERO S14g-c: the count was a RAM cell (INDLR_N), shared by every
; INPUT$ -- one inside the channel expression, `INPUT$(3,#VAL(INPUT$(1)))`, left it
; 0 and the outer read raised 5 where the VG-8020 reads 3 bytes. CF-3300-validated
; (disk_probe_inputdollar.py).
; --- MKI$(n): pack a 16-bit integer into a 2-byte little-endian string -----------
; Reached from str_eval on a $FF function token. "MKI$" crunches to $FF $AE (oracle-
; locked). MKI$(n) returns the 2-byte string [lo][hi] of n; the inverse is CVI
; (basic/expr.asm). The numeric arg uses `eval` (saves/restores IX); the 2-byte
; result fills the STRSCR [len][bytes] descriptor (binary-safe: len-prefixed, so a
; $00 byte is fine). HL is guarded across the STRSCR write (the OPEN/INPUT$ lesson).
; CF-3300-validated (disk_probe_mkicvi.py). The float siblings MKS$/MKD$ are Phase 3.
str_eval_maybe_mki:
                inc     hl                  ; tentatively past $FF
                ld      a,(hl)
                cp      MKI_TOKEN           ; $AE -> MKI$  (2 bytes, integer)
                jr      z,str_mki
                cp      MKS_TOKEN           ; $AF -> MKS$  (4 bytes, single)
                jr      z,str_mks
                cp      MKD_TOKEN           ; $B0 -> MKD$  (8 bytes, double)
                jr      z,str_mkd
                jp      str_func_ff         ; repack: CHR$/STR$/LEFT$/RIGHT$/MID$ (HL on selector)

; --- MKI$ / MKS$ / MKD$: the value's STORED BYTES, as a string ---------------
; docs/spec-basic-mksd.md. One body, parameterised by C = the byte count, because
; the three verbs differ in exactly two things: how many bytes, and what the
; argument is coerced to first.
;
; 🎯 THE BYTE COUNT *IS* THE FACTYP CODE. MSX numbers the types 2/4/8 and the
; widths are 2/4/8, so `C` serves as both and no second table is needed. That is
; the reference's own numbering, not a coincidence this code invented.
;
; 🔬 MKS$/MKD$ EMIT EXACTLY WHAT THE VARIABLE STORE HOLDS, measured: the CF-3300's
; `MKS$(1.5)` reads back `65 21 0 0` byte for byte, which is what `PEEK(VARPTR(A!))`
; gives for `A!=1.5` on all three machines (docs/spec-basic-faczero.md §0). So the
; coercion here is the SAME pair `var_store_fac` uses -- widen, then round/pack to
; the target precision -- and not a private encoder that could drift from it.
; ⚠️ `MKS$(0)` is `0 0 0 0` on the reference, and would have been `0 255 255 255`
; here until D-FACZERO canonicalised zero's mantissa the day before this shipped.
str_mki:        ld      c,2
                jr      str_mkf
str_mks:        ld      c,4
                jr      str_mkf
str_mkd:        ld      c,8
str_mkf:
                call    inc_skip_paren     ; D-FNSPACE: past the name AND any
                                            ; spaces before '(' — both references
                                            ; accept `LEFT$ ("AB",1)`
                jr      nz,str_eval_no
                inc     hl
                push    bc                  ; C (the width) across the argument eval
                call    eval                ; DE = n if int; FAC/FACTYP otherwise
                pop     bc
                ld      a,(hl)
                cp      ')'
                ; 🔴 D-MKEXTRA (2026-09-29): anything but `)` here is `Syntax error`
                ; on the CF-3300 -- `MKI$(1,1)` / `MKS$(1,1)` / `MKD$(1,1)` read (2, 20)
                ; there (scratchpad/t6enum_b3.out) and 13 here, because str_eval_no
                ; re-drives the whole thing numerically and fails on the type.
                ; stmt_error keeps first-error-wins, so a fault the argument
                ; already raised still outranks it (D-STMTPEND).
                jp      nz,stmt_error
                inc     hl                  ; HL past ')'
                push    hl                  ; guard the cursor across the STRSCR write
                ld      a,c
                ld      (STRSCR),a          ; length = the width; reloaded below because
                                            ; the coercion helpers clobber BC
                ; 🏗️ JOOST RULED 2026-09-17: EVERY DISK COMMAND'S IMPLEMENTATION
                ; BELONGS IN disk.rom BEHIND ITS HOOK, and of MKI$'s filed
                ; exemption -- "needs DE, which does not survive CALSLT" --
                ; *"perhaps we need to work around this"*. THE WORKAROUND IS THE
                ; ABI THIS TREE ALREADY WROTE: hk_mkfloat's header says
                ; "EVERYTHING CROSSES IN RAM, NOT IN REGISTERS", so DE crosses in
                ; RAM like the width above it and the value in FAC beside it.
                ; 🎯 AND IT IS ONE INSTRUCTION, because `ld (nn),de` writes E THEN
                ; D -- exactly the low-then-high order the eight bytes of
                ; `str_mkf_int` used to spell out by hand.
                ; ⚠️ UNCONDITIONAL, AND THAT IS CHEAPER THAN A SECOND BRANCH. For
                ; a FLOAT argument DE is not the value (FAC is), so this writes
                ; junk -- which hk_mkfloat then overwrites IN FULL: its `ldir`
                ; copies all 4 or 8 bytes from FAC over STRSCR+1.. before it
                ; returns. A branch to skip it would cost a `jr` and buy nothing.
                ; ⚠️ AND IT MUST SIT HERE, BEFORE `cp 2`: `ld (nn),de` sets no
                ; flags, but it must not come between the compare and its `jr`.
                ld      (STRSCR+1),de       ; MKI$'s packed form IS the raw integer
                ; --- D-MKHOOK: these three verbs belong to the DISK ROM ---------
                ; docs/spec-basic-nodisk.md §9. Their keyword-table entries are
                ; faithfully ours (a diskless VG-8020 crunches MKI$ to `FF AE`),
                ; but the IMPLEMENTATION is the disk ROM's, reached through a hook
                ; each. Claimed -> CF=1; unclaimed -> C-BIOS's `ret` leaves CF as we
                ; set it, so we defer ERR 5 and a diskless zerobas is correct BY
                ; ABSENCE, the way the reference is.
                ; ⚠️ THE HOOK ADDRESS CANNOT BE CARRIED IN A REGISTER FROM THE ENTRY
                ; STUB: `eval` above owns IX as its token cursor and clobbers it. It
                ; is therefore SELECTED HERE from the width, which STRSCR already
                ; holds -- no new RAM cell, and the three widths 2/4/8 are exactly
                ; the three verbs.
                ; 🔁 THE WIDEN IS disk.rom's NOW (D-DISKREST slice 2, 2026-10-20).
                ; It once could not be: `widen_rhs_operand` reads the LIVE RHS,
                ; which for an INTEGER argument is DE -- a register CALSLT does not
                ; preserve -- and moving it broke MKS$(0), MKS$(1), MKD$(7) and
                ; MKS$(3%) while every FLOAT argument stayed green (mksd_probe,
                ; 5 DIFF). D-MKINT's unconditional `ld (STRSCR+1),de` above is
                ; what changed that: the int value now crosses in RAM, so
                ; hk_mkfloat reloads DE from STRSCR+1 and widens there with the
                ; low-region widen_int_to / widen_fac_to. A is still the width.
mkf_sel:
                ; The hook address cannot be carried in a register from the entry
                ; stub -- `eval` above owns IX as its token cursor -- so it is
                ; SELECTED HERE from the width STRSCR already holds. No new RAM
                ; cell, and the widths 2/4/8 are exactly the three verbs.
                ld      hl,H_MKI
                cp      2
                jr      z,mkf_hook
                ld      hl,H_MKS
                cp      4
                jr      z,mkf_hook
                ld      hl,H_MKD
mkf_hook:
                ; Call THROUGH HL by pushing our own return address: the cell is
                ; `F7 <slot> <lo> <hi> C9`, so `jp (hl)` runs the inter-slot call
                ; and its `ret` lands on mkf_back. Unclaimed it is a bare `ret` and
                ; lands there at once with CF untouched.
                ; 🟢 NO `push de` HERE ANY MORE. It existed only to carry MKI$'s
                ; value across CALSLT, and the value is in RAM before we arrive.
                ld      de,mkf_back
                push    de
                or      a                   ; CF clear = "nobody claimed it"
                ; HL = the MKI$ / MKS$ / MKD$ hook cell, by width (mkf_sel)
                ; z80flow: targets H_MKI H_MKS H_MKD
                jp      (hl)
mkf_back:
                jr      c,mkf_have
                ld      a,3                 ; Illegal function call, DEFERRED --
                call    penderr_set         ; first-error-wins outranks the syntax
                                            ; error the decline would otherwise raise
                jr      sep_decline         ; pop the guarded cursor, CF clear (D-REREAD b8)
mkf_have:
                ; 🎯 D-DISKABI + D-MKINT: NO COERCION AND NO DISCRIMINATION HERE
                ; ANY MORE, FOR ANY OF THE THREE. For MKS$/MKD$ the hook WAS the
                ; conversion -- hk_mkfloat (disk/kernel.asm) widened, packed and
                ; filled STRSCR before returning. For MKI$ the packed form IS the
                ; raw integer, staged into STRSCR+1 above, so the hook has nothing
                ; to compute (H_MKI's hk_mki only claims it; `hk_present`, the
                ; presence-only spike, is gone since D-DSKLOCAL).
                ; 🔑 SO ALL THREE ARRIVE THE SAME WAY -- bytes in STRSCR+1.., the
                ; length in STRSCR -- and `strscr_desc` re-reads that length
                ; itself (basic/str-engine.asm `strscr_desc`), which is why nothing needs
                ; the width back in A. That removed `ld a,(STRSCR)` + `cp 2` + the
                ; `jr`, 7 B, on top of the 8 B store and the 2 B push/pop.
                ; ⚠️ A CLAIMING ROM STILL WINS: a foreign disk ROM's MKI$ writes
                ; its own answer over STRSCR+1.. before returning, exactly as
                ; hk_mkfloat does -- which is the whole point of offering the hook.
str_mkf_desc:
                call    strscr_desc         ; RVDESC -> [len][ptr] wrapping STRSCR
                                            ; (arrays slice-4a §10: every STRPTR
                                            ; target is a [len:1][ptr:2] descriptor)
                                            ; restore the eval cursor
                jp      str_pub_ok          ; D-PUBTAIL (-4 B, main page 1)
str_eval_maybe_inputd:
                inc     hl                  ; tentatively past the INPUT token
                ld      a,(hl)
                cp      '$'
                jr      z,str_inputd
                dec     hl                  ; not INPUT$ -> restore, not a string operand
                jr      str_eval_no
str_inputd:
                call    inc_skip_paren     ; D-FNSPACE: past the name AND any
                                            ; spaces before '(' — both references
                                            ; accept `LEFT$ ("AB",1)`
                jr      nz,str_eval_no
                inc     hl
                ; D-INPUTDN: the count is a BYTE argument, typed at the eval -- a
                ; string is 13, 70000 is 6, 256 / -1 are 5, ALL before the channel
                ; is looked at (`INPUT$(256,#1)` with #1 closed: 5 on the CF-3300,
                ; not 59). Only 0 waits for the read, below.
                call    eval_byte_checked   ; A = E = n (0..255); HL past it
                push    af                  ; [n]: each INPUT$ keeps its own count,
                                            ; across the channel eval below
                call    skip_comma          ; D-FNSPACE: Z iff ',' — and it
                                            ; SKIPS SPACES first, which a bare
                                            ; `ld a,(hl)` did not. BYTE-NEUTRAL:
                                            ; 3 B for 3 B.
                jr      z,sid_filef
                ; 🔴 D-INPDCON: `)` HERE IS THE CONSOLE FORM, and until 2026-09-16
                ; it fell to str_eval_no -- `A$=INPUT$(1)` answered `Syntax error`
                ; where both references read a key. It was the ONE remaining
                ; MISSING keyword in the whole kwsweep.
                ; 🎯 IT REUSES THE FILE FORM'S LOOP. sid_read's loop (`sidr_lp`) already
                ; consumes n bytes into the result through the ARL_GETBYTE
                ; vector, so the console form only has to point that vector at the
                ; keyboard and join at sid_read. No channel, so no fch_check and
                ; no fch_select -- there is nothing to select.
                cp      ')'
                jr      nz,sid_no
                inc     hl                  ; HL past ')'
                push    hl                  ; guard the eval cursor; str_pub_ok pops
                ld      hl,chget_getbyte
                ld      (ARL_GETBYTE),hl
                jr      sid_read
sid_filef:
                ; 🔴 D-INPUTDNOHASH (2026-10-05): THE `#` IS OPTIONAL, and spaces may
                ; follow the comma. This required `#` IMMEDIATELY after the comma, so
                ; `INPUT$(5,1)` was Type mismatch and `INPUT$(5, #1)` Syntax error,
                ; while the CF-3300 reads the file for both (the documented form is
                ; INPUT$(n[,[#]f]); scratchpad/nohash_probe.py). 1 B smaller, too.
                rst     $10                 ; CHRGTR: past ',' and spaces; A = (HL)
                cp      '#'
                jr      nz,sid_fnum         ; no '#': the file number starts here
                inc     hl
sid_fnum:
                call    eval                ; DE = channel f; HL advanced
                ld      a,(hl)
                cp      ')'
                jr      nz,sid_no
                inc     hl                  ; HL past ')'
                call    fch_check           ; D-BADFNUM: 5 / 59 / 52. Was
                                            ; `jp nc,str_eval_no` -- a PARSE-level
                                            ; "not a string operand", which surfaced
                                            ; as Syntax error for every rejected
                                            ; channel. We are already past the ')'
                push    hl                  ; guard the eval cursor (fch_select + CALSLT)
                ; D-NOTOPEN2 §3.3: classify BEFORE fch_select, not after. The old
                ; order selected the channel and only then looked at its mode, so a
                ; not-open (or device) slot got fch_select'd -- the very thing
                ; fch_mode_class's header forbids. Measured reference rule: mode 1
                ; reads; RANDOM is ERR 61; EVERY other open mode is ERR 55.
                ; 🔴 FALSIFIED FOR MODE 8, 2026-09-05 (D-CASFCH). That rule was
                ; measured over modes 0-6 and then written over ALL of them. On a
                ; CAS: channel opened FOR INPUT (CAS_IN_MODE = 8) the CF-3300
                ; READS: `OPEN"CAS:D"FOR INPUT AS#3 : A$=INPUT$(1,#3)` returns no
                ; error and A$ is the tape's first byte (ASC 72, the "H" of a
                ; HELLO fixture) -- witnessed positively, not by an absent error.
                ; We answer ERR 55 here. The `cp 1` below is a WHITELIST OF ONE,
                ; so mode 8 falls to the 55 tail with everything else.
                ; ⚠️ Not a one-line widening: sid_ok's tail is fch_select +
                ; sid_read's loop, both disk-oriented, while the cassette source
                ; is cas_in_getbyte (input_common has its own `cp CAS_IN_MODE`
                ; arm for exactly this). Filed in TODO with the measurement;
                ; scratchpad/casfch_probe.py --input-only is the reading.
                ; ✅ AND SINCE CLOSED (D-CASINP): the `cp CAS_IN_MODE` below reads
                ; it through arl_set_src -- this paragraph is the history, not the
                ; code (noted 2026-10-15 by S10.C's brief).
                call    fch_mode_class      ; A = FCH_MODES[E]; ERR 59 if NOT OPEN
                cp      1                   ; open FOR INPUT -> read it
                jr      z,sid_ok
                cp      CAS_IN_MODE         ; D-CASINP: OPEN"CAS:" FOR INPUT reads on
                jr      z,sid_cas           ; the reference too -- MEASURED (ASC(A$)=72,
                                            ; the 'H' of the HELLO fixture), not inferred
                cp      4
                ld      a,55                ; input past end (modes 2/3/5/6 alike)
                jr      nz,sid_raise
sid_badmode:                                ; D-EOFMODE: EOF() raises here too
                ld      a,61                ; bad file mode (RANDOM)
sid_raise:
                jp      raise_error         ; no `pop hl` -- raise_error resets SP
sid_cas:
                ; 🔴 NO fch_select ON A CASSETTE CHANNEL. It owns no fat.asm ctx and
                ; selecting it would LDIR garbage over the globals; input_common's
                ; own arm skips it for exactly this reason (basic/files.asm).
                call    arl_set_src         ; A = CAS_IN_MODE -> cas_in_getbyte
                jr      sid_read
sid_ok:
                call    fch_select_e        ; (2026-10-19: no push / pop af round it --
                                            ; it hands back the mode, the 1 we had)
                call    arl_set_src         ; A = 1 -> fat_io_seqbyte (S10.C: disk.rom's
                                            ; H_CHIN, raw by the FCH_RDMODE 2 below)
                ld      a,2                 ; D-SEQEOF: INPUT$ reads RAW -- the CR-LF
                ld      (FCH_RDMODE),a      ; pair is two bytes of data to it
sid_read:
                ; ✅ D-INPUTDN (2026-10-07): a count of 0 is 5 on the CF-3300 and
                ; VG-8020 -- INPUT$(0), and INPUT$(0,#1) on an OPEN channel; ours
                ; returned "". Raised HERE, at the read, because the reference
                ; checks the channel FIRST for this one value: INPUT$(0,#1) with #1
                ; not open is 59 on both (probes/disk/disk_probe_inputdn.py).
                pop     de                  ; the cursor
                pop     af                  ; A = n
                push    de                  ; the cursor back on top, for sfi_done
                or      a
                jp      z,gb_illegal        ; 5 (raise_error resets SP)
                ; 🏗️ D-WSZERO S14d (2026-10-16): the result is a TEMP in string
                ; space, allocated BEFORE a byte is taken -- INKEY$'s shape, and the
                ; reference's: with no room it raises 14 and leaves the typed keys
                ; queued (`CLEAR 10:A$=INPUT$(30)`: VG-8020 [E 14 31], this tree
                ; read the 30 keys first -- scratchpad/inpoom_probe.out). It used to
                ; stage the bytes in STRSCR, the one evaluation that wrote BUF past
                ; STRSCR+8; with that gone, BUFTX ($F567-$F59F) can hold FOR's,
                ; PRINT USING's and DRAW's statement-long cells.
                call    str_temp_alloc      ; A = n -> HL = the temp, DE = its body
                                            ; (0: the out-of-space code is pending)
                ld      (STRPTR),hl
                call    check_expr_errors   ; ...and raised NOW, before a key is taken
                ld      b,(hl)              ; B = n, the temp's [len] (allocated, so
                                            ; check_expr_errors kept HL)
                ex      de,hl               ; HL = the body
sidr_lp:
                push    bc
                push    hl
                call    arl_getbyte         ; D-CASINP: through the vector (console,
                pop     hl                  ; a CAS: or a disk channel; CALSLT
                pop     bc                  ; clobbers every register)
                jp      c,gp_past_eof       ; D-SEQEOF R3: the end before n bytes is
                                            ; 55, and the target keeps its old value
                                            ; (a raise: raise_error resets SP)
                ld      (hl),a
                inc     hl
                djnz    sidr_lp
                jp      sfi_done            ; pop the cursor, then str_eval_ok
; sid_no: a decline after the count -- drop [n], then str_eval_no's exact exit
; (A = the character, HL = the cursor; DE is dead on a decline).
sid_no:
                pop     de
                jp      str_eval_no
; sidr_done: the old STRSCR loop's tail, kept for its one remaining user --
; read_into_strscr's `ris_done` alias (basic/files.asm, INPUT # / LINE INPUT #).
sidr_done:
                ld      a,(IN_RDLEN)
                ld      (STRSCR),a          ; descriptor length
                ret
; REFILLED (D-WSZERO S14d, 2026-10-16): the 19 B the INPUT$ rewrite gave up are
; filled HERE, where they were freed, by pl_exit -- PLAY's success exit (D-AVTAK,
; its story is at basicint_play in basic/missing.asm), moved whole: entered only by
; play.asm's `jp pl_exit`, it compares a label, so it works at any address
; (tools/pin_plan.py's exact fill). Refilled in place, not in front of the $6CF3
; pin: everything after this point in the segment keeps its address, so no `jr`
; spanning the pin grows (a first cut refilled AT the pin and a `jr` from past it
; back to oo_fail_syn went out of range). The pin's pad stays 0 (Joost: no growing
; holes). (pin_plan --check's "pad in front 2 B" at $6CF3 is its `jr` bridge.)
pl_exit:
                ex      (sp),hl             ; HL = the word under the cursor, which
                                            ; is parked in its place (D-REREAD batch 8)
                ld      a,l
                cp      low bp_ret
                jr      nz,ple_stmt
                ld      a,h
                cp      high bp_ret
ple_stmt:
                ex      (sp),hl             ; the word back, HL = the cursor
                ret     z                   ; called from basicint_play -> bp_ret
                jp      exec_stmt           ; the PLAY statement: chain the next one

; --- print_strval: emit the descriptor at STRPTR via CHPUT ------------------
; Reads STRPTR (set by str_eval). CHPUT makes no register guarantees, so the
; descriptor cursor (HL) and the remaining count (B) are guarded across it.
; Clobbers A, B, HL.
; Arrays slice-4a: the repack print_strval lives in the low region (basic/
; str-engine.asm) — page 1 is byte-full; print.asm reaches it by in-slot
; call. strscr_desc / pu_deref_body live there too.

; --- DSKI$(d,s): read sector s into the buffer; the VALUE is "" (D-DSKIO) -------
; Reached from str_eval_one on the single-byte DSKI_TOKEN; dsk_core is in the
; low region (basic/str-engine.asm). The reference returns
; the empty string (its descriptor points at a ROM constant) and leaves the data
; in the buffer named by DSKBUF_PTR; this does the same with STRSCR at length 0.
; 🔁 D-FOREIGNBASIC slice B (2026-12-04): H.DSKI CALLED AS MS-BASIC CALLS IT -- AT the token, HL on it, A = it
; (scratchpad/AE_sliceB_hooks2.out); the disk ROM reads `(d,s)`, the sector, and returns past this routine's
; `call` with HL past `)` (hk_dski). IX / IY guarded: the evaluator needs both, the CALLF clobbers them.
str_dski:
                push    ix
                push    iy
                call    dski_hook           ; HL = the text past `)`
                ei                          ; a CALLF returns with interrupts OFF
                pop     iy
                pop     ix
                push    hl                  ; the cursor past the operand, for str_pub_ok
                xor     a
                ld      (STRSCR),a          ; length 0: the empty string
                jp      str_mkf_desc
dski_hook:
                ld      a,DSKI_TOKEN        ; A = the token, as MS-BASIC's
                call    H_DSKI              ; a disk ROM leaves past our `call`; unclaimed (RETs) it returns:
                jp      gb_illegal          ; no disk ROM -> Illegal function call

; 📌 PIN REFILL (D-FLDDESC, 2026-10-17): 22 B moved here from past the $73E5 pin
; to take back what D-FLDDESC freed in this file (fld_lookup's call, sea_fld),
; vars.asm (clear_vars's `jp fld_init_g`) and interp.asm (`call fld_init_g`),
; all ahead of $6CF3. Sited HERE, at a file edge after every byte freed and
; before files.asm, because the OPEN arms' `jr`s reach ACROSS the $6CF3 pad in
; both directions (oo_storemode -> oo_hdr_tail forward, the CAS: arm -> oo_fail_syn
; back), so everything in files.asm must keep its address. Both are whole and
; entered only by label (tools/pin_plan.py chunks()); headers at their old homes.
; relink: basic/program.asm (D-WSZERO S16's note there). trace_line:
; basic/missing.asm.
relink:
                ld      c,LE_OP_RELINK      ; in C, as le_call_op passes it
                call    sc_inl1             ; D-STUBINL: D-SCCALL: tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_LINEEDIT)
                ret
trace_line:
                push    hl                  ; guard the token cursor
                ld      a,'['
                rst     $18
                call    cur_lineno          ; HL = the line number
                call    ln_div_entry
                ld      a,']'
                rst     $18
                pop     hl
                ret
