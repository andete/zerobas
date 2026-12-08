; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; strvar.asm -- the string-VALUE layer and string-operand dispatcher (own-design; see
; PROVENANCE.md). Besides str_eval / str_eval_one / str_eval_ix, the file holds the
; MKI$ / MKS$ / MKD$ builders (str_mkf), INPUT$ (str_inputd), DSKI$ (str_dski), and
; two small routines, relink and trace_line.
;
; The string-operand dispatcher: given a cursor, decide whether what it points at
; is a string operand at all, and if so leave STRPTR on its [len][bytes]
; descriptor. `str_eval_one` is the one-term half; `str_eval` chains
; `str_concat_tail` so `+` terms append. Both DECLINE (CF clear) on a numeric
; operand, and every caller keeps its own `jr c` / `jr nc` at the site.
; The dispatch routes INKEY$ / STRING$ / INPUT$ / MKI$ / SPRITE$ / FN...$ / a
; parenthesised subexpression / a `$` array element.
;
; A string VALUE is represented by a [len:1][bytes...] descriptor; STRPTR points
; at it and VALTYP=1 flags "the current operand is a string". The variable store
; (basic/vars.asm: str_find/str_get_key/str_set_key over STRTAB) holds the live
; values; STRSCR is scratch for a literal lifted out of the token stream.
;
; Clean-room: original code. String *semantics* are from the public MSX-BASIC
; language reference; the descriptor + store layout are zerobas' own design (the
; reference's heap layout is not reproduced -- ours is in sub/strheap.asm and is
; not a copy of it). No disassembly.

; --- str_eval / str_eval_one: evaluate a string operand at (HL) -> descriptor -
; str_eval_one evaluates ONE string operand: a '"'-quoted literal or a `$`-suffixed
; variable name (the caller has already established it IS a string operand, e.g. via a
; leading '"' or var_str_type).
; out: STRPTR -> a [len][bytes] descriptor, VALTYP = 1, HL advanced past the operand.
;      CF set on success; CF clear (and VALTYP untouched) if the operand is not a
;      recognised string form (caller treats as error). Clobbers A, BC, DE, HL.
;
; str_eval is the public entry every caller uses: it folds any trailing `+ operand`
; terms via str_concat_tail (basic/str-engine.asm, low region), so `A$+B$+C$` works
; in every string context.
; --- str_eval_ix: evaluate the string expression at the IX cursor -------------
; Replaces the `push ix / pop hl / call str_eval` sequence at its callers.
;
; It is a tail jump, which makes it frame-neutral: `call str_eval_ix` pushes the
; return to the site; the `jr` pushes nothing; `str_eval`'s own `ret` returns to the
; site. The stack depth at `str_eval` is identical to the open-coded form, which
; matters because `str_eval` declines (CF clear) as well as succeeding, and every
; caller keeps its own `jr c` / `jr nc` at the site. An extra `call` here would
; return one frame too shallow and the decline would stop declining.
;   out: HL = advanced cursor, CF/STRPTR exactly as `str_eval` leaves them.
str_eval_ix:
                push    ix
                pop     hl                  ; HL = cursor
                jr      str_eval            ; tail: CF, HL and STRPTR go to our caller

str_eval:
                call    str_eval_one
                ret     nc                  ; not a string operand -> propagate
                jp      str_concat_tail     ; low region: append `+ operand` terms
str_eval_one:
                ld      a,(hl)
                ; A name goes straight to the `$` test: it is the commonest operand
                ; (every numeric variable comes through here first).
                cp      'Z'+1
                jr      nc,seo_chain
                cp      'A'
                jr      nc,seo_name
seo_chain:
                cp      '"'
                jp      z,str_eval_lit      ; in the low region (str-engine.asm), out of jr range
                cp      '('                 ; a parenthesised STRING subexpression
                jr      z,str_eval_paren    ; `(A$)`, `("Z")`, `(A$+"Z")`, `((A$))`
                cp      INPUT_TOKEN         ; INPUT$(...) ? -> $85 ('INPUT') then '$'
                jp      z,str_eval_maybe_inputd
                cp      PEEK_PREFIX         ; $FF + selector -> a function token; MKI$ ?
                jr      z,str_eval_maybe_mki
                cp      STRING_TOKEN        ; $E3 -> STRING$(n,c) (single-byte reserved word)
                jp      z,str_fn_string
                cp      INKEY_TOKEN         ; $EC -> INKEY$ (no args; single-byte reserved word)
                jp      z,str_fn_inkey
                cp      DSKI_TOKEN          ; $EA -> DSKI$(d,s) (single-byte, value "")
                jp      z,str_dski
                cp      FN_TOKEN            ; $DE -> FN<name>$[(args)]
                jp      z,str_ev_fn         ; declines a numeric FN, as
                                            ; str_eval_paren declines `(A+1)`
    IF G7_RESIDENT
                cp      SPRITE_TOKEN        ; $C7 -> SPRITE$(n) (the `$` is
                jp      z,ev_f_sprite       ; separate ASCII after the token)
    ENDIF
                cp      USR_TOKEN           ; a USR is a string iff its
                jp      z,str_usr           ; routine leaves VALTYP 3 -- run it here
                cp      PLUS_TOKEN          ; unary plus on a STRING is the
                jp      z,str_eval_plus     ; identity on both references (`B$=+A$`
                                            ; reads `X`, not Type mismatch). Last in
                                            ; the chain: `+` is rare. Body is in the
                                            ; low region.
                call    is_letter           ; a `$`-suffixed variable?
                jr      nc,str_eval_no
seo_name:
                call    var_str_type        ; A=1 / CF set iff a string name
                jr      nc,str_eval_no      ; numeric name -> not a string operand
                ; string variable: key it and point STRPTR at its stored value.
                call    var_name_key        ; BC = key, HL past name + `$`
seo_keyed:                                  ; keyed entry (also used by cl_opnd_lo)
                ld      a,(hl)
                cp      '('
                jp      z,str_eval_arr      ; string array-element rvalue (basic/arrays.asm;
                                            ; docs/spec-basic-arrays-slice3-strings.md
                                            ; §5.2). Only a plain `$` name reaches
                                            ; here (function tokens dispatch earlier),
                                            ; so a `(` is unambiguously a subscript
                push    hl                  ; guard cursor across the lookup
                ; A FIELDed variable's own descriptor points into its channel's
                ; record (block+9+offset, written by FIELD as on the CF-3300), so
                ; this one read serves FIELDed and ordinary variables alike.
                call    str_get_key         ; HL -> [len][ptr] descriptor
                ld      (STRPTR),hl
                pop     hl
; str_eval_ok -- every string arm's success exit (A = 1, CF set). The variable arm
; above falls into it.
str_eval_ok:
                ld      a,1
                scf
                ret
; str_eval_lit (zero-copy literal-lift into RVDESC) is in the low region
; (basic/str-engine.asm); str_eval_one reaches it by the jp above.
; --- str_eval_paren: `( <string expression> )` -------------------------------
; Spec docs/spec-basic-strparen.md, measured in
; docs/strparen-msx1-characterization.md: `(A$)` is ordinary on both references.
;
; The `ret nc` is the whole design, not an error path. zerobas has a numeric `eval`
; and a string `str_eval` and picks between them by peeking at the first byte; the
; reference has one type-polymorphic evaluator. A leading `(` is the one operand
; shape a peek cannot classify -- `(A$)` is a string and `(A+1)` is not, and only
; evaluating the inside can say which. So this routine is TRIED and leaves no trace
; when it declines: on anything that is not a string it restores HL and returns CF
; clear, exactly as `str_eval_no` does, and the caller falls through to the numeric
; path. That is what lets `basic/print.asm`'s item loop and `ev_rel` offer the
; string path first without committing to it.
;
; The recursion is `str_eval`, not `str_eval_one`, so the `+` tail
; (`str_concat_tail`) belongs inside the parentheses: `(A$+"Z")` works, and
; `((A$))` falls out because the inner call re-enters here.
; Stack cost per nesting level is 6 B: `push hl`, the call into str_eval and
; str_eval's call of str_eval_one. ev_rel offers every operand to this probe before
; the statement's first stk_guard has run, so each level asks stk_room first, through
; sep_eval (basic/main.asm); a refusal is the ordinary decline below with ERR 7
; deferred. The numeric re-drive then refuses on its own: its descent reaches a
; deeper guard (12 B a level against 6), so a numeric expression the numeric path
; would finish is never refused here. (Measured on the VG-8020: it answers ERR 7
; for 40 nested parentheses with little stack left.)
;
; A `(` here is unambiguously a subexpression, never a subscript: `A$(1)` reaches
; the variable arm via `is_letter`, which consumes the name first and only then
; looks for `(`.
;
;   in:  HL -> the '('
;   out: CF set  -> STRPTR = the value, HL past the ')'
;        CF clear-> HL RESTORED to the '(', nothing else touched
; Evidence: scratchpad/deepexpr_run.out.
str_eval_paren:
                push    hl                  ; the '(' -- restored if we decline
                inc     hl
                call    sep_eval            ; full string expression, `+` tail and all
                                            ; (str_eval behind stk_room; CF clear on
                                            ; a refusal, ERR 7 deferred)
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
                ; No test row pins this restore: every current caller of `str_eval`
                ; that falls back saves and restores its own operand start, or raises
                ; regardless. It is kept because it costs nothing and makes the
                ; contract above ("HL RESTORED to the '('") true for a future caller
                ; that re-parses from HL.
                pop     hl                  ; put the cursor back on the '('
                ; fall through into str_eval_no
str_eval_no:
                or      a                   ; CF clear -> not a string operand
                ret

; --- INPUT$(n[,[#]f]): read EXACTLY n raw bytes as a string ---------------------
; Reached from str_eval when the operand is the INPUT token ($85). "INPUT$" crunches
; to INPUT ($85) + '$' ($24), not a dedicated token (oracle: VG-8020 + zerobas both
; emit $85 $24). The form without a channel reads the keyboard.
; Unlike INPUT#/LINE INPUT#, INPUT$ does no delimiter handling -- it takes n bytes
; verbatim and the file cursor advances by n. The bytes go into a string-space
; TEMP allocated before the first is read. HL is the string-eval cursor; the numeric
; args use `eval` (which saves/restores IX); fat_io_getbyte's CALSLT clobbers
; everything, so the count rides the Z80 stack from its eval to the read, then the
; temp's own length byte and B (pushed around each byte), and the cursor is guarded
; on the stack too. The count is not a RAM cell, because INPUT$ can nest inside its
; own channel expression (`INPUT$(3,#VAL(INPUT$(1)))`). CF-3300-validated.
; --- MKI$(n): pack a 16-bit integer into a 2-byte little-endian string -----------
; Reached from str_eval on a $FF function token. "MKI$" crunches to $FF $AE (oracle-
; locked). MKI$(n) returns the 2-byte string [lo][hi] of n; the inverse is CVI
; (basic/expr.asm). The numeric arg uses `eval` (saves/restores IX); the 2-byte
; result fills the STRSCR [len][bytes] descriptor (binary-safe: len-prefixed, so a
; $00 byte is fine). HL is guarded across the STRSCR write. CF-3300-validated.
str_eval_maybe_mki:
                inc     hl                  ; tentatively past $FF
                ld      a,(hl)
                cp      MKI_TOKEN           ; $AE -> MKI$  (2 bytes, integer)
                jr      z,str_mki
                cp      MKS_TOKEN           ; $AF -> MKS$  (4 bytes, single)
                jr      z,str_mks
                cp      MKD_TOKEN           ; $B0 -> MKD$  (8 bytes, double)
                jr      z,str_mkd
                jp      str_func_ff         ; CHR$/STR$/LEFT$/RIGHT$/MID$ (HL on selector)

; --- MKI$ / MKS$ / MKD$: the value's STORED BYTES, as a string ---------------
; docs/spec-basic-mksd.md. One body, parameterised by C = the byte count, because
; the three verbs differ only in how many bytes and what the argument is coerced to.
;
; The byte count is the FACTYP code: MSX numbers the types 2/4/8 and the widths are
; 2/4/8, so `C` serves as both and no second table is needed.
;
; MKS$/MKD$ emit exactly what the variable store holds, measured on the CF-3300:
; `MKS$(1.5)` reads back `65 21 0 0`, which is what `PEEK(VARPTR(A!))` gives for
; `A!=1.5` on all three machines (docs/spec-basic-faczero.md §0). The coercion is the
; same pair `var_store_fac` uses (widen, then round/pack to the target precision).
; `MKS$(0)` is `0 0 0 0` on the reference.
str_mki:        ld      c,2
                jr      str_mkf
str_mks:        ld      c,4
                jr      str_mkf
str_mkd:        ld      c,8
str_mkf:
                call    inc_skip_paren     ; past the name AND any spaces before '('
                                            ; (both references accept `LEFT$ ("AB",1)`)
                jr      nz,str_eval_no
                inc     hl
                push    bc                  ; C (the width) across the argument eval
                call    eval                ; DE = n if int; FAC/FACTYP otherwise
                pop     bc
                ld      a,(hl)
                cp      ')'
                ; Anything but `)` here is `Syntax error` on the CF-3300 (`MKI$(1,1)`
                ; reads (2, 20) there); str_eval_no would re-drive the whole thing
                ; numerically and fail on the type instead. stmt_error keeps
                ; first-error-wins, so a fault the argument already raised outranks it.
                ; Evidence: scratchpad/t6enum_b3.out.
                jp      nz,stmt_error
                inc     hl                  ; HL past ')'
                push    hl                  ; guard the cursor across the STRSCR write
                ld      a,c
                ld      (STRSCR),a          ; length = the width; reloaded below because
                                            ; the coercion helpers clobber BC
                ; The disk ROM implements these verbs behind a hook each, and values
                ; cross in RAM, not registers (DE does not survive CALSLT): hk_mkfloat
                ; (disk/kernel.asm) takes the value in FAC, the width in STRSCR and an
                ; integer in STRSCR+1.
                ; The store is unconditional, cheaper than a second branch. `ld (nn),de`
                ; writes E then D, the little-endian order MKI$ wants. For a FLOAT
                ; argument DE is not the value (FAC is), so this writes junk, which
                ; hk_mkfloat overwrites in full (its `ldir` copies all 4 or 8 bytes
                ; from FAC over STRSCR+1..) before it returns. It must sit before the
                ; width compare below, since the compare's flags feed the `jr`s.
                ld      (STRSCR+1),de       ; MKI$'s packed form IS the raw integer
                ; The three verbs belong to the disk ROM (disk/docs/disk-code-home.md §3).
                ; Their keyword-table entries are faithfully ours (a diskless VG-8020
                ; crunches MKI$ to `FF AE`), but the implementation is reached through
                ; a hook each. Claimed -> CF=1; unclaimed -> C-BIOS's `ret` leaves CF as
                ; we set it, so we defer ERR 5 and a diskless zerobas is correct by
                ; absence, as the reference is.
                ; The hook address cannot be carried in a register from the entry stub
                ; (`eval` owns IX as its token cursor), so it is selected here from the
                ; width STRSCR already holds; A is still the width.
mkf_sel:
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
                jr      sep_decline         ; pop the guarded cursor, CF clear
mkf_have:
                ; No coercion here for any of the three. For MKS$/MKD$ the hook did
                ; the conversion (hk_mkfloat widened, packed and filled STRSCR); for
                ; MKI$ the packed form is the raw integer staged into STRSCR+1 above,
                ; so the hook only claims it. All three arrive the same way: bytes in
                ; STRSCR+1.., length in STRSCR, and `strscr_desc`
                ; (basic/str-engine.asm) re-reads that length itself.
                ; A claiming ROM still wins: a foreign disk ROM's MKI$ writes its own
                ; answer over STRSCR+1.. before returning.
str_mkf_desc:
                call    strscr_desc         ; RVDESC -> [len][ptr] wrapping STRSCR
                                            ; (every STRPTR target is a [len:1][ptr:2]
                                            ; descriptor)
                                            ; restore the eval cursor
                jp      str_pub_ok
str_eval_maybe_inputd:
                inc     hl                  ; tentatively past the INPUT token
                ld      a,(hl)
                cp      '$'
                jr      z,str_inputd
                dec     hl                  ; not INPUT$ -> restore, not a string operand
                jr      str_eval_no
str_inputd:
                call    inc_skip_paren     ; past the name AND any spaces before '('
                                            ; (both references accept `LEFT$ ("AB",1)`)
                jr      nz,str_eval_no
                inc     hl
                ; The count is a BYTE argument, typed at the eval -- a string is 13,
                ; 70000 is 6, 256 / -1 are 5, all before the channel is looked at
                ; (`INPUT$(256,#1)` with #1 closed: 5 on the CF-3300, not 59). Only 0
                ; waits for the read, below.
                call    eval_byte_checked   ; A = E = n (0..255); HL past it
                push    af                  ; [n]: each INPUT$ keeps its own count,
                                            ; across the channel eval below
                call    skip_comma          ; Z iff ','; skips spaces first
                jr      z,sid_filef
                ; `)` here is the console form (`A$=INPUT$(1)` reads a key on both
                ; references). It reuses the file form's loop: sid_read's loop
                ; (`sidr_lp`) already consumes n bytes through the ARL_GETBYTE
                ; vector, so the console form points that vector at the keyboard and
                ; joins at sid_read. No channel, so no fch_check or fch_select.
                cp      ')'
                jr      nz,sid_no
                inc     hl                  ; HL past ')'
                push    hl                  ; guard the eval cursor; str_pub_ok pops
                ld      hl,chget_getbyte
                ld      (ARL_GETBYTE),hl
                jr      sid_read
sid_filef:
                ; The `#` is optional and spaces may follow the comma (the documented
                ; form is INPUT$(n[,[#]f])); the CF-3300 reads the file for
                ; `INPUT$(5,1)` and `INPUT$(5, #1)`.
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
                call    fch_check           ; 5 / 59 / 52 for a bad channel. We are
                                            ; already past the ')', so this is a
                                            ; raise, not a parse-level decline
                push    hl                  ; guard the eval cursor (fch_select + CALSLT)
                ; Classify the channel BEFORE fch_select: a not-open (or device) slot
                ; must not be selected (see fch_mode_class's header). Measured
                ; reference rule: mode 1 reads; RANDOM is ERR 61; every other open
                ; mode is ERR 55, except a CAS: channel opened FOR INPUT
                ; (CAS_IN_MODE = 8), which the CF-3300 reads (`OPEN"CAS:D"FOR INPUT
                ; AS#3 : A$=INPUT$(1,#3)` returns the tape's first byte). The `cp 1`
                ; below is a whitelist of one; the CAS_IN_MODE arm follows it.
                ; Evidence: scratchpad/casfch_probe.py.
                call    fch_mode_class      ; A = FCH_MODES[E]; ERR 59 if NOT OPEN
                cp      1                   ; open FOR INPUT -> read it
                jr      z,sid_ok
                cp      CAS_IN_MODE         ; OPEN"CAS:" FOR INPUT reads on the
                jr      z,sid_cas           ; reference too (measured on the CF-3300)
                cp      4
                ld      a,55                ; input past end (modes 2/3/5/6 alike)
                jr      nz,sid_raise
sid_badmode:                                ; EOF() raises here too
                ld      a,61                ; bad file mode (RANDOM)
sid_raise:
                jp      raise_error         ; no `pop hl` -- raise_error resets SP
sid_cas:
                ; No fch_select on a cassette channel: it owns no fat.asm ctx and
                ; selecting it would LDIR garbage over the globals (input_common's
                ; own arm skips it for the same reason, basic/files.asm).
                call    arl_set_src         ; A = CAS_IN_MODE -> cas_in_getbyte
                jr      sid_read
sid_ok:
                call    fch_select_e        ; hands back the mode, the 1 we had
                call    arl_set_src         ; A = 1 -> fat_io_seqbyte
                ld      a,2                 ; INPUT$ reads RAW -- the CR-LF
                ld      (FCH_RDMODE),a      ; pair is two bytes of data to it
sid_read:
                ; A count of 0 is ERR 5 on the CF-3300 and VG-8020 (`INPUT$(0)`, and
                ; `INPUT$(0,#1)` on an open channel). Raised here, at the read,
                ; because the reference checks the channel first for this one value:
                ; `INPUT$(0,#1)` with #1 not open is 59 on both.
                ; Evidence: probes/disk/disk_probe_inputdn.py.
                pop     de                  ; the cursor
                pop     af                  ; A = n
                push    de                  ; the cursor back on top, for sfi_done
                or      a
                jp      z,gb_illegal        ; 5 (raise_error resets SP)
                ; The result is a TEMP in string space, allocated before a byte is
                ; taken (as INKEY$ does, and the reference): with no room it raises 14
                ; and leaves the typed keys queued (`CLEAR 10:A$=INPUT$(30)` on the
                ; VG-8020 answers 14 without consuming them).
                ; Evidence: scratchpad/inpoom_probe.out.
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
                call    arl_getbyte         ; through the vector (console, a CAS: or a
                pop     hl                  ; disk channel; CALSLT clobbers every
                pop     bc                  ; register)
                jp      c,gp_past_eof       ; the end before n bytes is 55, and the
                                            ; target keeps its old value (a raise:
                                            ; raise_error resets SP)
                ld      (hl),a
                inc     hl
                djnz    sidr_lp
                jp      sfi_done            ; pop the cursor, then str_eval_ok
; sid_no: a decline after the count -- drop [n], then str_eval_no's exact exit
; (A = the character, HL = the cursor; DE is dead on a decline).
sid_no:
                pop     de
                jp      str_eval_no
; sidr_done: the STRSCR loop's tail, used by read_into_strscr's `ris_done` alias
; (basic/files.asm, INPUT # / LINE INPUT #).
sidr_done:
                ld      a,(IN_RDLEN)
                ld      (STRSCR),a          ; descriptor length
                ret
; pl_exit: PLAY's success exit, entered only by play.asm's `jp pl_exit`. It compares
; a label, so it works at any address.
; pin: everything after this point in the segment keeps its address, so no `jr`
; spanning the pin grows.
; Evidence: tools/pin_plan.py.
pl_exit:
                ex      (sp),hl             ; HL = the word under the cursor, which
                                            ; is parked in its place
                ld      a,l
                cp      low bp_ret
                jr      nz,ple_stmt
                ld      a,h
                cp      high bp_ret
ple_stmt:
                ex      (sp),hl             ; the word back, HL = the cursor
                ret     z                   ; called from basicint_play -> bp_ret
                jp      exec_stmt           ; the PLAY statement: chain the next one

; print_strval (emit the descriptor at STRPTR via CHPUT) is in the low region
; (basic/str-engine.asm), as are strscr_desc and pu_deref_body; print.asm reaches
; it by in-slot call.

; --- DSKI$(d,s): read sector s into the buffer; the VALUE is "" ------------------
; Reached from str_eval_one on the single-byte DSKI_TOKEN; dsk_core is in the
; low region (basic/str-engine.asm). The reference returns the empty string (its
; descriptor points at a ROM constant) and leaves the data in the buffer named by
; DSKBUF_PTR; this does the same with STRSCR at length 0.
; H.DSKI is called as MS-BASIC calls it: at the token, HL on it, A = it. The disk
; ROM reads `(d,s)`, the sector, and returns past this routine's `call` with HL
; past `)` (hk_dski). IX / IY are guarded: the evaluator needs both, the CALLF
; clobbers them.
; Evidence: scratchpad/AE_sliceB_hooks2.out.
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

; relink and trace_line are described where they are used: basic/program.asm and
; basic/missing.asm.
relink:
                ld      c,LE_OP_RELINK      ; in C, as le_call_op passes it
                call    sc_inl1             ; tenant call + absent raise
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
