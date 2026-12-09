; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; vars.asm -- variable names, typed variable access, and variable reset.
;
; What is here: the variable-name scan (var_name_key reads a name and its type
; suffix into a two-character key plus a type; var_str_type; is_ident_cont); the
; assignment-target parse and stores (tgt_parse, tgt_store_num, tgt_store_fac,
; tgt_store_str, tgt_desc); typed numeric variable access (var_store_fac,
; deftbl_lookup, for_get / for_set_typed); string scalar access (str_get_key,
; str_set_key); the array-element offset helpers (ary_snapshot_offset,
; ary_apply_offset); the numeric-item reader of INPUT # (ni_numitem);
; parse_lineno; and the resets (rnd_reset, clear_vars).
;
; The variable store itself, scalars and arrays alike, is in the sub-ROM arrays tenant
; (sub/arrays.asm); the routines here reach it through the vft_engine and vaof_engine
; calls.
;
; Names are significant to two characters (public MSX-BASIC language reference):
; `name0` is the first letter, `name1` the second name char (letter or digit) or 0 for
; a single-char name. Any 3rd+ name characters and a trailing type suffix
; (`% ! # $`) are consumed but do not enter the key, so e.g. `SCORE`, `SC` and `SCX`
; all map to key (`S`,`C`); the type comes from the suffix, else from the per-letter
; DEFtbl.
;
; Clean-room: original code. Variable *semantics* (2
; significant characters, default 0) follow the public MSX-BASIC language
; reference; the table layout is our own choice (see PROVENANCE.md). No
; disassembly.
;
; Numeric variables are typed: a variable's identity is (name0, name1, resolved
; type), the type coming from the suffix (`%` 2 int, `!` 4 single, `#` 8 double)
; or else the per-letter DEFtbl default. `A`, `A%`, `A!`, `A#` are up to 4 distinct
; entries, stored as variable-width entries [name0:1][name1:1][type:1][value: 2/4/8].
; The chain is program text -> scalars -> arrays -> free -> string heap;
; var_find_typed and var_alloc_or_find are thin glue over the arrays tenant's
; SCALAR_FIND / SCALAR_ALLOC ops (sub/arrays.asm).

; --- is_ident_cont: skip spaces at (HL), then CF set iff an ident-cont char --
; A cursor scan, not a predicate on A.
;   in:  HL = cursor.
;   out: HL on the first non-space byte, A = that byte, CF set iff it is a
;        letter 'A'..'Z'/'a'..'z' or a digit '0'..'9'.
; A space inside a variable name is insignificant (as on the VG-8020 and CF-3300):
; `AB=7 : PRINT A B` reads the variable AB, `NEXT A B` closes a `FOR AB` loop, and
; `A B$` keys as `AB$`. The skip lives in this one routine so every variable
; reference shares it. The space stays in the stored line; only the parser ignores it
; (docs/spec-basic-namspc.md).
; The character set is unchanged: `.` is not accepted here (the tokeniser and
; executor charsets differ, see PROVENANCE.md), so `B .5` stays a Syntax error.
; Plain range compares rather than skip_spaces + is_letter + a digit test;
; skip_spaces is called only on a space.
is_ident_cont:
                ld      a,(hl)
                cp      ' '
                call    z,skip_spaces       ; A = first non-space, HL on it
                cp      '0'
                jr      c,iic_no
                cp      '9'+1
                ret     c                   ; digit -> CF set
                cp      'A'
                jr      c,iic_no
                cp      'Z'+1
                ret     c                   ; upper-case letter -> CF set
                cp      'a'
                jr      c,iic_no
                cp      'z'+1               ; lower-case letter -> CF set
                ret
iic_no:
                or      a                    ; CF clear
                ret

; --- newstt ($4601): the next statement, for code outside BASIC -------------------
; A Disk BASIC handler leaves a statement by SP := (SAVSTK), HL := past the statement
; (its ':' or the line's end), `jp $4601`
; (measured on the VG-8020). SAVSTK is the SP at which rp_run made its
; `call exec` (direct and run mode) and exec_stmt ends a line by `ret z`, so call it
; and go on at rp_ran as rp_run does. The address and contract are the MSX2 Technical
; Handbook's (ch.2); the code is our own.
; Code outside BASIC may have changed the program first: newstt_adopt takes it over.
; Evidence: scratchpad/AE_fbsavstk_vg.out.
                ds      $4601 - $, $00
newstt:
                jp      newstt_go           ; basic/cload.asm

; --- var_name_key: parse a variable name at (HL) -> key in BC ---------------
; in:  HL = cursor at the first name char (guaranteed a letter).
; out: B = name0 (upcased), C = name1 (upcased letter / digit, or 0). HL is
;      advanced past the whole name + any type-suffix char. Clobbers A.
; The name may contain spaces at any position; on the no-suffix path HL comes back
; past the name's trailing spaces too (the skip in is_ident_cont runs before
; vnk_more decides the name has ended). The suffix path (vnk_eat) does not skip, so
; tgt_parse's own skip_spaces is still needed for `A$ (1)`.
; In the crunched stream a name's letters are already upcased and its digits are
; kept verbatim (see the tokeniser's identifier path), so this walks plain ASCII.
var_name_key:
                ld      a,(hl)
                call    upcase
                ld      b,a                 ; name0
                inc     hl
                ld      c,0                 ; name1 default (single-char name)
                call    is_ident_cont       ; skips spaces first
                jr      nc,vnk_suffix       ; so `A B` gives name1 = 'B'
                call    is_letter
                ; is_letter preserves A and is_ident_cont only compares, so a digit
                ; second char is still in A: no reload.
                jr      nc,vnk_set2         ; digit second char -> verbatim, no upcase
                call    upcase
vnk_set2:
                ld      c,a                 ; name1
                inc     hl
vnk_more:
                call    is_ident_cont       ; skip any 3rd+ name chars
                jr      nc,vnk_suffix       ; and spaces between them
                inc     hl
                jr      vnk_more
; vnk_suffix: resolve the type into (VARTYPE) (sysvars.inc). `%` `!` `#` `$` are eaten;
; with no suffix HL stays on the following char.
vnk_suffix:
                ld      a,(hl)              ; optional type suffix
                cp      '%'
                jr      z,vnk_pct
                cp      '!'
                jr      z,vnk_bang
                cp      '#'
                jr      z,vnk_hash
                cp      '$'
                jr      z,vnk_dollar
                ; No suffix: the type is the DEFtbl default for name0 (B, kept through
                ; the name walk). deftbl_lookup preserves BC/DE/HL.
                call    deftbl_lookup       ; A = DEFtbl default for name0 (B)
                ld      (VARTYPE),a         ; a DEFSTR letter yields 3 here, harmless:
                                            ; the numeric path is never entered for a
                                            ; name var_str_type routed to STRTAB
                ret                         ; HL not advanced
vnk_pct:
                ld      a,2
                jr      vnk_type_eat
vnk_bang:
                ld      a,4
                jr      vnk_type_eat
vnk_hash:
                ld      a,8
                jr      vnk_type_eat
vnk_dollar:
                ; `$` stores DEFTBL_STR, the code a DEFSTR'd unsuffixed name already
                ; carries, so every reader handles it the same way: `NEXT A$` matches no
                ; FOR frame, `FOR A$=` shares the DEFSTR guard, and a `$` name in a
                ; numeric factor gives Type mismatch (both references;
                ; docs/spec-basic-forvar.md §4.2).
                ld      a,DEFTBL_STR
vnk_type_eat:                               ; shared tail: A = the type
                ld      (VARTYPE),a
vnk_eat:
                inc     hl
                ret

; --- var_str_type: does the name at (HL) carry a `$` suffix? -----------------
; in:  HL = cursor at the first name char (a letter). HL is NOT advanced.
; out: A = 1 if the name is a string variable, else 0. CF = the A==1 condition
; out: A = 1 if the name is a string variable, else 0; CF set iff string.
;      Clobbers A, B, DE (callers follow with eval() or var_name_key, which reset
;      BC/DE).
; Walks the identifier (letters, digits, and any spaces inside it: `A B$` is a string)
; to the first non-identifier char. A name is a string if it has a `$` suffix, or it is
; unsuffixed and its first letter's DEFtbl default is DEFTBL_STR (DEFSTR). An explicit
; `% ! #` suffix is always numeric. Used by LET / PRINT / the factor layer to choose
; the string path before var_name_key does the advance.
; rl_vst = req_letter, then falls into var_str_type (DIM, DEF FN formals, INPUT#,
; READ). req_letter's Syntax error goes through stmt_error -> raise_error, which
; resets SP, so raising one frame deeper is the same raise.
rl_vst:
                call    req_letter
var_str_type:
                ld      a,(hl)              ; name0 for the DEFtbl lookup below
                call    upcase              ; (the walk preserves B)
                ld      b,a
                push    hl
vst_walk:
                call    is_ident_cont       ; spaces inside the name are skipped
                jr      nc,vst_suffix       ; here too, so `A B$` is a STRING
                inc     hl
                jr      vst_walk
vst_suffix:
                cp      '$'
                jr      vst_pct             ; jr leaves the flags; over CHRGTR's pinned entry
                ; CHRGTR ($4666), MS-BASIC's published text walker (MSX2 Technical Handbook, ch.2),
                ; for code outside BASIC. Body: basic/files.asm.
                ds      $4666 - $, $00
chrgtr_ent:     jp      zb_chrgtr           ; $4666
vst_pct:
                jr      z,vst_yes
                cp      '%'                 ; an explicit numeric suffix is never a string,
                jr      z,vst_no            ; whatever DEFSTR says for this letter
                cp      '!'
                jr      z,vst_no
                cp      '#'
                jr      z,vst_no
                ld      a,b                 ; no suffix -> consult the DEFtbl default
                call    is_letter           ; only for a real letter: MID$ literal
                jr      nc,vst_no           ; targets (MID$("AB",1)=..) reach here
                                            ; unguarded, and the guard keeps the
                                            ; DEFtbl index in range
                call    deftbl_lookup       ; A = DEFtbl default for name0 (B)
                cp      DEFTBL_STR          ; DEFSTR makes an unsuffixed name a string
                jr      z,vst_yes
vst_no:
                pop     hl
                xor     a                   ; not a string (A=0, CF clear)
                ret
vst_yes:
                pop     hl
                ld      a,1
                scf                          ; string (A=1, CF set)
                ret

; =============================================================================
; The lvalue target layer for READ / INPUT / LINE INPUT (docs/spec-basic-arylv.md; measured
; surface docs/arylv-msx1-scout.md, both references).
;
; A target is any variable reference, including an array element with a full
; subscript list (any rank, any expression per subscript). var_name_key walks a
; name and a type suffix, never a subscript, so tgt_parse adds the optional
; subscripts.
;
; The sites share one head (tgt_parse) and two stores: the store forks by type
; (numeric/string) and independently by target form (scalar key / element address),
; so it is not folded into the parse.

; --- tgt_parse: a variable reference -- name, type suffix, optional (subs) ---
; in:  HL = cursor at the name's first letter (the caller has already checked
;           is_letter);
;      A  = the mode, as var_str_type returns it: 0 numeric / 1 string.
; out: Z  = ok / NZ = the array resolve failed, FPERR already mapped+set by
;           ary_engine_call (the caller aborts with `jp nz,fp_runtime_error`);
;      BC = the key (a scalar target's store argument);
;      HL = cursor past the whole reference (past `)` for an array; on the scalar
;           path, past any trailing spaces too);
;      (TGT_ADDR) = the element address, or 0 for a scalar.
; Clobbers A,BC,DE,HL (DE is not preserved; no caller has DE live across this call).
; Callers: NEXT, READ, console INPUT (numeric and string), LINE INPUT, MID$()=,
; INPUT #n, and FIELD..AS and LSET/RSET through tgt_parse_req. A rule changed here
; changes what a target means at all of them.
tgt_parse:
                push    af                  ; the mode must survive var_name_key
                call    vnk_paren           ; BC=key, HL past name+suffix, (VARTYPE);
                                            ; and skip_spaces + cp '('
                ; The `(` may be separated from the name by spaces, as on both references
                ; (docs/spec-basic-tgtspc.md; `NEXT A (1)`,
                ; `READ A (1)`, `LSET A$ (1)=` all target the element). The skip and its
                ; `cp '('` run inside vnk_paren (basic/arrays.asm, shared with DIM and
                ; ERASE), right after var_name_key: one copy serves every caller. It also
                ; consumes a trailing space on the scalar path, which ex_mid_stmt needs
                ; (`MID$(A$ ,1,2)="XY"`, spec §4.3); the other callers skip spaces themselves.
                ; It cannot move earlier: a space inside the name is is_ident_cont's job.
                jr      z,tp_ary            ; Z = `(` follows the name: unambiguously
                                            ; a subscript (ev_f_var and str_eval_one
                                            ; rely on the same disambiguation)
                pop     af
                ld      de,0                ; 0 = "scalar; store through the key"
                xor     a                   ; Z = ok
                jr      tp_set
tp_ary:
                pop     af                  ; A = mode
                or      a
                jr      nz,tp_res           ; string -> ary type 1, already in A
                ld      a,(VARTYPE)         ; numeric -> the resolved type (F3)
tp_res:
                call    ary_op0_resolve     ; op=0 RESOLVE, auto-dims on first
                                            ; reference
                ret     nz                  ; FPERR set; HL = cursor, nothing to unwind
tp_set:
                ld      (TGT_ADDR),de       ; (LD (nn),rr touches no flag, so the Z
                ret                         ; from either path survives to the caller)

; --- tgt_store_num: an int16 -> the resolved target -------------------------
; in:  BC = key (scalar targets only), DE = the value, (TGT_ADDR) per tgt_parse.
; Clobbers everything. Both arms coerce into the target's own resolved type.
tgt_store_num:
                call    set_factyp2
tgt_store_fac:                              ; FAC + FACTYP already set (INPUT's float)
                                            ; else DE is an int16, widened per target type
                ld      hl,(TGT_ADDR)
                ld      a,h
                or      l
                jr      nz,tsn_ary
                ld      a,(VARTYPE)
                jp      var_store_fac       ; scalar: var[key] := DE, coerced
tsn_ary:
                ld      a,(ARY_TYPE)        ; not (VARTYPE): resolving A%(I)
                                            ; evaluates the subscript, which re-runs
                                            ; var_name_key for I and overwrites (VARTYPE)
                                            ; with I's type. ary_parse_call latches the
                                            ; target's own type in ARY_TYPE. For an untyped
                                            ; A(I) both hold the DEFtbl double, so the
                                            ; substitution is invisible there.
                jp      ary_store_write     ; array: element := DE, coerced

; --- ni_numitem: one numeric INPUT # item into STRSCR = [len][bytes], any device ---
; Same rules as disk/fat.asm din_num (measured on the CF-3300); the VG-8020
; contradicts the tape's old field rule.
; Rules: leading blanks, CRs and LFs are skipped, but an LF turns blank-skipping off (a
; blank after it ends an empty item and stays, a comma ends one and is taken); the item
; ends at a blank, a comma or a CR; an LF inside it is skipped; then the blanks after it
; are eaten and one comma, or one CR with its LF; any other byte stays for the next
; read (put back).
; out: CF set only when the end came before any byte (STRSCR empty).
;      Byte source: ni_take / ni_peek (basic/files.asm).
; Evidence: scratchpad/AE_casnum.out.
ni_numitem:
                xor     a
                ld      (STRSCR),a
                call    ni_peek
                ret     c                   ; already at the end: no item (Input past end)
nnm_lead:
                call    ni_peek
                jr      c,nnm_empty         ; the end after skipping: an empty item
                cp      ' '
                jr      z,nnm_skip
                cp      $0D
                jr      z,nnm_skip
                cp      $0A
                jr      nz,nnm_body
                call    ni_take             ; an LF: from here on no blank is skipped
nnm_lf:
                call    ni_peek
                jr      c,nnm_empty
                cp      ' '
                jr      z,nnm_empty         ; a blank: an empty item, the blank left unread
                cp      ','
                jr      z,nnm_lftake        ; a comma: an empty item, the comma taken
                cp      $0D
                jr      z,nnm_lfskip
                cp      $0A
                jr      nz,nnm_body
nnm_lfskip:
                call    ni_take    
                jr      nnm_lf
nnm_lftake:
                call    ni_take    
nnm_empty:
                xor     a                   ; CF clear, STRSCR empty: 0
                ret
nnm_skip:
                call    ni_take    
                jr      nnm_lead
; MS-BASIC's "unsigned HL to single precision" location ($46FF): DAC := HL (0..65535) as a single,
; VALTYP 4. A disk ROM's LOF / LOC (the NMS 1200's) builds a file's size through it (CALBAS).
; Measured on the reference: scratchpad/AE_nmscalbas_ref.out. Body: ms_uhl_sng (basic/print.asm).
    IF BASICINT_PINS
                ds      $46FF - $, $00
ms_uhl_ent:                                 ; $46FF
                jp      ms_uhl_sng
    ENDIF
nnm_body:
                call    ni_peek
                jr      c,nnm_ok            ; the end closes the item
                cp      ' '
                jr      z,nnm_tail
                cp      ','
                jr      z,nnm_tail
                cp      $0D
                jr      z,nnm_tail
                call    ni_take             ; A = the byte
                cp      $0A                 ; an LF inside a number is skipped
                call    nz,ni_put
                jr      nnm_body
nnm_tail_take:
                call    ni_take             ; a blank after the number
nnm_tail:
                call    ni_peek
                jr      c,nnm_ok
                cp      ' '
                jr      z,nnm_tail_take
nnm_delim:
                cp      ','
                jr      z,nnm_eat
                cp      $0D
                jr      nz,nnm_ok           ; the NEXT item's byte: leave it
                call    ni_take             ; the CR ...
nnm_crlf:                                   ; (ni_stritem enters here, CR taken)
                call    ni_peek
                jr      c,nnm_ok
                cp      $0A
                jr      nz,nnm_ok
nnm_eat:
                call    ni_take             ; ... and its LF, or the comma
nnm_ok:
                or      a
                ret

; trap_init: reset the whole ZTRAP table + all bookkeeping to zero -- every trap
; OFF, no handler, no pending, counters/gates clear. Called at cold boot (before
; any statement runs) and at RUN, so garbage RAM can never look like a phantom
; armed trap. Zeroes ZTRAP..TRAPSVC ($FC4C..$FC87) in one fill. The edge shadow
; is bit 6 of each entry, so the same fill clears it. A second fill clears
; FNKFLG..ONGSBF (TRAPPEND is ONGSBF, $FBD8, just past FNKFLG, 10 B): every KEY(n)
; is OFF after RUN, so FNKFLG must not divert a key. Clobbers A, BC, DE, HL.
trap_init:
                ld      hl,FNKFLG
                ld      bc,TRAPPEND-FNKFLG  ; FNKFLG..ONGSBF (= TRAPPEND), 11 B
                call    ti_fill
                ld      hl,ZTRAP
                ld      bc,TRAPSVC-ZTRAP    ; ZTRAP..TRAPSVC ($FC88 is SUBSLOT_OK)
ti_fill:
                ld      (hl),0
                ld      d,h
                ld      e,l
                inc     de
                ldir
                ret
    IF TRAPPEND != FNKFLG+10
                db      TRAP_INIT_ASSUMES_ONGSBF_RIGHT_AFTER_FNKFLG
    ENDIF

; --- usr_fcerr: $475A, the published "Illegal function call" entry ----------------
; Every USRTAB vector holds this address at power-on
; (read with PEEK on the VG-8020), so an un-DEF'd USR raises error 5;
; machine code may also call it. Pinned at $475A.
                ds      $475A - $, $00
usr_fcerr:
                ld      a,5                 ; Illegal function call
                jp      raise_error


; --- tgt_store_str: the STRSCR field -> the resolved target -----------------
; in:  BC = key (scalar targets only), STRSCR = [len][bytes], (TGT_ADDR).
; Clobbers everything -- every caller already guards its text cursor on the
; stack across the store it replaces.
tgt_store_str:
                call    strscr_desc         ; HL = RVDESC -> [len][ptr] over STRSCR
                ld      de,(TGT_ADDR)
                ld      a,d
                or      e
                jr      nz,tss_ary
                ex      de,hl               ; DE = RVDESC (str_set_key's source arg)
                jp      str_set_key         ; scalar: var$[key] = the bytes
tss_ary:
                ; The array element copy, as ex_let_arr_str does it: re-publish the element
                ; address as op=3's input and copy. No ary_snapshot_offset /
                ; ary_apply_offset here: ex_let_arr_str needs the ARYTAB-delta correction
                ; because str_eval runs between its resolve and its store and can allocate a
                ; scalar (VARPTR); nothing on these store paths can, and the source
                ; descriptor points into STRSCR, a fixed buffer, so a GC inside heap_alloc
                ; cannot move it. ex_mid_stmt is where that does not hold: see tgt_desc.
                ld      (STRPTR),hl         ; source descriptor (aeng_copy_str's input)
                ld      (ARY_ADDR),de       ; dest element slot
                ld      a,3
                ld      (ARY_OP),a          ; op = 3 (COPY_STR)
                jp      ary_engine_call     ; NZ + FPERR on OOM; every caller runs a
                                            ; check_expr_errors* right after.
                                            ; The OOM is aeng_copy_str's heap_alloc, which
                                            ; arrives as ARY_ERR=5 -> ERR 14 `Out of string
                                            ; space` (as `INPUT A$(2)` on a full pool does on
                                            ; the VG-8020 and CF-3300). READ A$(2) cannot
                                            ; test this: a stored DATA literal's descriptor
                                            ; points at the program text and charges the
                                            ; pool nothing. INPUT's bytes come from a
                                            ; transient line buffer, so they must be copied.
; --- tgt_desc / tgt_desc_fix: a target held across an evaluation -------------
; (docs/spec-basic-lvsites.md §4.1/§5.1.)
; ex_mid_stmt stashes its target's descriptor address in MIDS_DEST, then parses n, m and
; the whole RHS, and only then hands the address to the arrays tenant. Any of those
; evaluations can run VARPTR(<new var>), the only eval-time scalar allocator, which
; shifts the whole array region up by one scalar entry. An array-element target
; therefore needs the ARYTAB delta correction; without it the write silently lands in
; a neighbouring element.
;
; The offset is the snapshot: the stash cell holds an ARYTAB-relative offset instead
; of an address, costing no stack word and no second RAM cell (ex_let_arr needs a
; separate [OFFSET] word because it keeps the raw address too).
;
; The scalar arm is deliberately left uncorrected: a scalar-chain insert shifts only
; the entries above the insertion point, so the ARYTAB delta is the wrong correction
; for it.
;
; (TGT_ADDR) is the arm discriminator and must survive the whole argument parse, so
; nothing between tgt_desc and tgt_desc_fix may call tgt_parse. That holds because every
; tgt_parse caller is a statement head and none runs inside an eval; a future
; expression-level caller would break it silently.

; tgt_desc — in:  BC = key, (TGT_ADDR) = element address, or 0 for a scalar.
;            out: HL = scalar: the STRTAB descriptor address, verbatim;
;                      array : elem_addr - ARYTAB, an ARYTAB-relative offset.
tgt_desc:
                ld      hl,(TGT_ADDR)
                ld      a,h
                or      l
                jp      z,str_get_key       ; scalar: the STRTAB descriptor as is
                ld      de,(ARYTAB)
                or      a
                sbc     hl,de               ; offset = element - ARYTAB
                ret

; tgt_desc_fix — in:  (MIDS_DEST) as tgt_desc left it, (TGT_ADDR).
;                out: HL = the descriptor address, corrected for any ARYTAB move
;                     since. Keyed on the DELTA regardless of cause, so an
;                     auto-DIM or a string GC inside the RHS is covered by the
;                     same arithmetic.
tgt_desc_fix:
                ld      hl,(MIDS_DEST)
                ld      de,(TGT_ADDR)
                ld      a,d
                or      e
                ret     z                   ; scalar: unchanged
                ld      de,(ARYTAB)
                add     hl,de               ; offset + current ARYTAB
                ret
; =============================================================================

; --- typed scalar store: var_find_typed / var_alloc_or_find glue -------------
; Scalars live in the contiguous chain shared with arrays, [PRGEND+2, FRETOP)
; (docs/spec-basic-arrays-slice4b-scalar-reloc.md §3/§4/§5). The find/allocate work is the
; sub-ROM arrays tenant's (sub/arrays.asm scv_find / scv_alloc, ARY_OP 4/5). The
; code here fills the ARY_KEY/ARY_TYPE parameter block, dispatches, and reads
; back ARY_ADDR/ARY_ERR. Entries are [name0][name1][type][value: 2/4/8 bytes],
; keyed on (name0, name1, type). See docs/concepts/variables.md.
; =============================================================================

; --- var_find_typed: locate the entry for (key BC, type A) ------------------
; in:  BC = key (name0,name1), A = type (2/4/8).
; out: CF set  -> found,     HL = entry address (name0 field).
;      CF clear -> not found, HL undefined. Never allocates: reading an unset
;                  scalar must not create it (that is var_alloc_or_find).
; Clobbers A, B, C, D, E, H, L.
; IX is saved across ary_engine_call: callers hold the text cursor in IX, and
; ary_engine_call loads IX itself.
; The label and its no-FN-call walk are in basic/varfind.asm; this is its
; FN-call-live arm.
vft_engine:
                ld      (ARY_KEY),bc
                ld      (ARY_TYPE),a
                ld      a,4                 ; op = SCALAR_FIND
                ld      (ARY_OP),a
                push    ix                  ; guard the caller's IX (the text
                                            ; cursor, in every real caller)
                call    ary_engine_call     ; find never errors (ARY_ERR is
                                            ; always 0 for op=4)
                pop     ix
                ld      hl,(ARY_ADDR)
                ld      a,h
                or      l
                jr      z,vft_notfound      ; ARY_ADDR=0 -> not found (0 is
                                            ; never a valid entry address)
                scf
                ret
vft_notfound:
                or      a
                ret

; --- var_alloc_or_find: BC=key, A=type -> HL = entry base, CF set ------------
; A freshly allocated entry has name0/name1/type written and its value bytes
; zero-filled, so an unset variable reads back as 0. CF clear = Out of memory:
; the whole chain is exhausted, FPERR is already set (op=5's ARY_ERR=4 maps
; through ary_errmap), and nothing is written. Shared by var_store_fac (which
; overwrites the value afterward) and VARPTR (ev_f_varptr, expr.asm), which
; only needs the entry to exist. Clobbers A, B, C, D, E, H, L; a caller that
; needs the key afterward saves it. IX is saved across ary_engine_call for the
; same reason as var_find_typed.
; --- vaof_oom: var_alloc_or_find, Out of memory raised on a failure ----------
; Out: as var_alloc_or_find on success (CF set, HL = the entry). On failure
; FPERR is already set, so it raises through fp_runtime_error (raise_error
; resets SP, so raising one call deeper is the same raise).
; Evidence: scratchpad/edges_rank.py.
vaof_oom:
                call    var_alloc_or_find
                ret     c
                jp      fp_runtime_error

vaof_engine:                                ; var_alloc_or_find's tenant arm
                ld      (ARY_KEY),bc
                ld      (ARY_TYPE),a
                ld      a,5                 ; op = SCALAR_ALLOC (find or
                                            ; insert-and-shift)
                ld      (ARY_OP),a
                push    ix                  ; guard the caller's IX
                call    ary_engine_call     ; Z ok (ARY_ADDR=addr) / NZ:
                                            ; FPERR already mapped+set (OOM)
                pop     ix
                jr      nz,vaof_fail
                ld      hl,(ARY_ADDR)
                scf
                ret
vaof_fail:
                or      a                   ; CF clear
                ret

; --- var_store_fac: BC=key, A=target type (2/4/8) -> coerce the live RHS -----
; The RHS is DE if the current (FACTYP)==2, else FAC/FACTYP hold its float
; value. It is coerced to type A (docs/concepts/variables.md), then
; stored (allocate if new). On a coercion overflow (int outside -32768..32767;
; a single/double whose dec_exp escapes -63..63 after rounding) it sets FPERR
; and returns without storing; the caller (ex_let) checks FPERR right after.
; Clobbers A, B, C, D, E, H, L.
;   -> int:    truncate toward zero, strict int16 domain (fac_to_int_strict,
;              the rule for \, MOD, AND, OR, XOR, NOT operands).
;   -> single: round to 6 significant digits, half-up, carry renormalise
;              (round_single_and_pack, float-arith.asm).
;   -> double: exact (round_and_finalize on an exact widen; its guard digit is
;              always 0 here, so it only bound-checks and BCD-packs).
var_store_fac:
                ld      (VS_TARGET_TYPE),a  ; stash the target type across coercion
                push    bc                  ; guard the key (coercion clobbers BC)
                cp      2
                jr      z,vsf_int
                cp      4
                jr      z,vsf_single
                ; A double already in FAC is packed and rounded (every producer
                ; ends in round_and_finalize or copies stored bytes), so
                ; re-widening and re-packing would be a no-op.
                ld      a,(FACTYP)
                cp      8
                jr      z,vsf_coerced
                call    widen_and_finalize  ; widen into a 14-digit ARGA, then
                                            ; round_and_finalize: no-op round
                                            ; (guard digit 0) + pack as double
                                            ; + FACTYP=8 + DE
                jr      vsf_coerced
vsf_single:
                call    arga_widen
                call    round_single_and_pack ; 6-digit half-up round + pack as single +
                                              ; FACTYP=4 + DE
                jr      vsf_coerced
vsf_int:
                call    fac_to_int_strict   ; -> DE (truncate, strict int16 domain);
                                            ; sets FPERR=1 on overflow (spec §10.3)
                ld      (VS_INT_VAL),de     ; stash it: var_alloc_or_find (below) clobbers
                                            ; DE, so the int write-back reloads from RAM
vsf_coerced:
                pop     bc                  ; BC = key restored
                ld      a,(FPERR)
                or      a
                ret     nz                  ; coercion overflow -> drop the store
                ld      a,(VS_TARGET_TYPE)
                call    var_alloc_or_find   ; BC,A -> CF/HL (name/type written + value
                                            ; zeroed if freshly allocated); clobbers DE
                ret     nc                  ; out of memory -> FPERR set, store dropped
                inc     hl
                inc     hl
                inc     hl                  ; HL -> value field (entry+3)
                ld      a,(VS_TARGET_TYPE)
                cp      2
                jp     z,vsf_wb_int
; vsf_wb_copy is entered only by fall-through (single/double write-back).
vsf_wb_copy:
                ld      c,a                 ; C = byte count (4 single / 8 double)
                ld      b,0
                push    hl
                pop     de
                ld      hl,FAC
                ldir                        ; FAC -> value field, verbatim (same [lead+
                                            ; mantissa] bytes flt_out/var_load_fac read)
                ret
; The int write-back is an alias of asw_wb_int (byte-identical,
; position-independent), checked by check_tenant_closure.py.
; Evidence: scratchpad/crossreg_probe.py, tools/dupspan_indep.py.
vsf_wb_int      equ     asw_wb_int

; --- deftbl_lookup: resolve a name's DEFtbl default type ---------------------
; in:  B = upcased name0 letter ('A'..'Z'). out: A = DEFTBL[B-'A'] (2 int / 4
; single / 8 double / DEFTBL_STR string). Preserves BC, DE, HL. The one home of
; the unsuffixed-name -> default-type rule, shared by var_name_key's no-suffix
; path and var_str_type. B must be a letter.
; DEFTBL's 26 bytes sit in one page (guard below), so only L is computed.
deftbl_lookup:
                push    hl
                ld      h,high DEFTBL
                ld      a,b
                add     a,low DEFTBL - 'A'
                ld      l,a
                ld      a,(hl)
                pop     hl
                ret
    IF (high DEFTBL) != (high (DEFTBL+25))
                db      DEFTBL_LOOKUP_ASSUMES_DEFTBL_IN_ONE_PAGE
    ENDIF

; =============================================================================
; Array-element address correction (docs/spec-basic-arrays-slice4b-scalar-
; reloc.md §13a). basic/arrays.asm's ex_let_arr / ex_let_arr_str call these;
; the low region and page 1 are the main ROM's co-mapped slot-0 pages, so it is
; an ordinary same-bank `call`.
;
; A scalar insertion shifts everything at/above ARYTAB up by the amount ARYTAB
; itself moves. ary_snapshot_offset (called after ary_op0_resolve, before the
; RHS is evaluated) captures OFFSET = ARYTAB_before - elem_addr and pushes it as
; one word. ary_apply_offset / ary_apply_offset_hl_sub (called after the RHS)
; re-read ARYTAB and return ARYTAB_now - OFFSET, the corrected element address.
; Two apply variants because the call sites differ in live registers:
; ex_let_arr has the cursor in IX and the RHS int value in DE (DE survives), so
; the plain variant clobbers HL and returns the address in HL; ex_let_arr_str
; has the cursor in HL, so the _hl_sub variant preserves HL and returns the
; address in DE.
; =============================================================================

; --- ary_snapshot_offset: push [OFFSET]=ARYTAB-elem_addr; guard the cursor -
; in:  HL = cursor (live, e.g. just past the array reference's ')'),
;      DE = elem_addr (ary_op0_resolve's return).
; out: HL = cursor, unchanged. Stack gains one word, [OFFSET] (signed 16-bit,
;      ARYTAB_before - elem_addr), on top of what the caller already had.
;      Clobbers BC only; A and DE are untouched (ex_let_arr reads (ARY_TYPE)
;      right after this call).
ary_snapshot_offset:
                pop     bc              ; BC = our own return address
                push    hl              ; stash the cursor (local temp)
                ld      hl,(ARYTAB)     ; HL = ARYTAB_before
                or      a
                sbc     hl,de           ; HL = ARYTAB_before - elem_addr = OFFSET
                ex      (sp),hl         ; TOS(cursor)<->HL(OFFSET): HL=cursor
                                        ; restored, TOS=OFFSET (left for the
                                        ; caller)
                push    bc              ; restore the return address on top
                ret

; --- ary_apply_offset: pop [OFFSET] -> HL = the CORRECTED element address --
; in:  stack top (below this call's return address) = [OFFSET], as pushed by
;      ary_snapshot_offset.
; out: HL = ARYTAB_now - OFFSET = the corrected element address. [OFFSET]
;      popped (net stack effect -1 word). Clobbers BC only; A (TYPE) and DE
;      (the RHS value) are untouched, so they reach ary_store_write intact.
ary_apply_offset:
                pop     hl              ; HL = our own return address
                pop     bc              ; BC = OFFSET
                push    hl              ; restore the return address on top
                ld      hl,(ARYTAB)     ; HL = ARYTAB_now
                or      a
                sbc     hl,bc           ; HL = ARYTAB_now - OFFSET = corrected
                ret

; --- ary_apply_offset_hl_sub: pop [OFFSET] -> DE = corrected address; -------
; as ary_apply_offset, but the text cursor in HL is preserved (ex_let_arr_str
; has it live in HL, so this variant guards it like ary_snapshot_offset does).
; in:  HL = cursor (live), stack top (below this call's return address)
;      = [OFFSET].
; out: HL = cursor, unchanged. DE = ARYTAB_now - OFFSET = the corrected
;      element address. [OFFSET] popped. Clobbers BC only.
ary_apply_offset_hl_sub:
                pop     bc              ; BC = our own return address
                ex      (sp),hl         ; TOS(OFFSET)<->HL(cursor): HL=OFFSET,
                                        ; TOS=cursor (stashed)
                push    bc              ; return address on top of the stash
                push    hl              ; stash OFFSET too (need HL free below)
                ld      hl,(ARYTAB)     ; HL = ARYTAB_now
                pop     bc              ; BC = OFFSET restored
                or      a
                sbc     hl,bc           ; HL = ARYTAB_now - OFFSET = corrected
                ex      de,hl           ; DE = corrected (output); HL = don't-care
                pop     bc              ; BC = our own return address
                pop     hl              ; HL = cursor restored
                push    bc              ; return address back on top
                ret

; --- ela_err / elas_err / elas_abort_fp: ex_let_arr / ex_let_arr_str error tails
; ela_err discards the two-word [TYPE],[OFFSET] frame (ary_snapshot_offset plus
; the TYPE push) and raises; it is an alias of ems_err_pop2 (basic/str-engine.asm),
; which does the same job in other registers. The words are discarded and
; stmt_error opens with `xor a`, so the register difference does not matter.
; ex_let_arr's RHS fault jumps to ela_rterr, since raise_error re-bases SP.
; Cross-region (page 1 -> low), gated by check_tenant_closure.py.
; Evidence: scratchpad/elaerr_knife.py.
ela_err         equ     ems_err_pop2
; elas_err discards the one-word [OFFSET] frame; it is an alias of ems_err_pop1
; (byte-identical, position-independent), checked by check_tenant_closure.py.
elas_err        equ     ems_err_pop1
; elas_abort_fp is the one-word arm of the same fault tail, an alias of
; cee_abort_fp (basic/interp.asm).
elas_abort_fp   equ     cee_abort_fp

; --- for_get / for_set_typed: the FOR frame's loop variable ------------------
; in: FOR_CUR[0..2] = the frame's key (name0, name1, resolved type), as for_name
; (basic/program.asm) parsed it or as nx_have's ldir copied it back down.
; (docs/spec-basic-forvar.md §4.5; the loop math is the evaluator's, docs/spec-basic-forfloat.md.)
;   for_get       -- loads the variable through var_load_fac (FAC/FACTYP =
;       type, DE = int16 tail).
;   for_set_typed -- NEXT's store: the live FACTYP/FAC/DE as combine_add left
;       it, coerced by var_store_fac, whose FPERR on an int16 overflow is the
;       reference's ERR 6 for a `%` loop (both references).
; FOR's initial value is stored through the entry pointer by for_set_at
; (basic/program.asm), which also applies the `%` loop's int16-tail rule.
for_get:
                ld      bc,(FOR_CUR)        ; name0, name1
                ld      a,(FOR_CUR+2)       ; the resolved type -- var_find_typed keys on
                jp      var_load_fac        ; all three (FAC/FACTYP=type, DE=int16 tail)
for_set_typed:
                ld      bc,(FOR_CUR)
                ld      a,(FOR_CUR+2)
                jp      var_store_fac       ; tail call: FAC/FACTYP (or DE for an
                                            ; int) are left as STORED, which is what
                                            ; NEXT compares with the limit

; --- string-variable store (own-design; see PROVENANCE.md) -----------------
; String scalars are entries in the same chain as numeric scalars and arrays
; (docs/spec-basic-arrays-slice4c-string-scalar-unification.md §3c).
; str_get_key / str_set_key are thin glue over the arrays tenant's scalar ops
; (ARY_OP 4/5, type=1), as var_find_typed / var_alloc_or_find are. The `$`
; suffix (handled by the caller) selects type 1, so `A` and `A$` are
; independent.

; --- str_get_key: BC = key -> HL = descriptor [len][ptr] ---------------------
; Read-only: op=4 (SCALAR_FIND) never inserts, so a read never creates an unset
; variable. Returns HL -> STR_EMPTY (a len-0 descriptor) on a miss, so the
; caller always has a printable/copyable value. Clobbers A, B, C, D, E, H, L.
str_get_key:
                ; find goes through var_find_typed (basic/varfind.asm), so a live
                ; FN-call formal still shadows.
                ld      a,1                 ; type=1 -- the `$` unifier
                                            ; (var_str_type; A/A%/A!/A#/A$
                                            ; are five distinct entries)
                call    var_find_typed      ; CF + HL = the entry / CF clear: unset
                jr      nc,sgk_empty        ; unset -> STR_EMPTY
                ld      de,3
                add     hl,de               ; HL -> descriptor (entry+3, past
                                            ; [name0][name1][type])
                ret
sgk_empty:
                ld      hl,STR_EMPTY        ; len-0 descriptor (uninitialised = "")
                ret
STR_EMPTY:      db      0                   ; a shared empty-string descriptor

; --- str_set_key: BC = key, DE -> source descriptor [len][ptr] ---------------
; op=5 (SCALAR_ALLOC, find-or-insert) resolves/creates the dest entry (scv_alloc,
; sub/arrays.asm, writes the name and zero-fills a fresh value field), then
; sub-side sh_var_store (op=12) heap-allocs a fresh body copy and writes
; [len][ptr].
;
; (docs/spec-basic-arrays-slice4c-string-scalar-unification.md §6, Q1.)
; The target alloc can shift the array region (any insert) and, on a FRETOP
; collision, run strheap_gc (which compacts heap bodies). A source that is a
; string-array element (its descriptor address moves with the shift) or RVDESC
; (fixed address, but not a GC root) would go stale mid-store. So the source
; descriptor is first snapshotted onto the temp-descriptor stack
; (str_snapshot_to_temp): a temp entry has a fixed address (the shift touches
; only [ARYTAB,ARYEND)) and is a GC root (sg_walk_temps). The snapshot is
; released after the store on every exit path by restoring the saved TEMPPT
; exactly (not a blind +3), so it stays correct even if the snapshot overflowed
; the temp stack (TEMPTOP then untouched; FPERR is already set either way).
; Clobbers A, B, C, D, E, H, L; leaves (STRPTR) dangling at the released temp
; slot (no caller reads STRPTR after a store).
str_set_key:
                ld      hl,(TEMPPT)
                push    hl                  ; [SAVED_TEMPPT] -- exact restore
                                            ; point, correct whether or not
                                            ; the snapshot below pushes a slot
                push    bc                  ; [KEY] guard the destination key
                                            ; across the snapshot (CALSLT
                                            ; clobbers everything)
                ld      (STRPTR),de         ; STRPTR := source descriptor addr
    IF CLEARPOOL
                call    str_snapshot_keep   ; as below, except that a source that
                                            ; is already a temp is returned as-is
                                            ; (fixed address, GC root), avoiding
                                            ; a second full charge on a
                                            ; CLEAR-sized pool
    ELSE
                call    str_snapshot_to_temp ; HL = temp desc (fixed addr, GC
                                            ; root) / STR_EMPTY on overflow --
                                            ; FPERR already set either way
    ENDIF
                pop     bc                  ; BC = [KEY]              [SAVED_TEMPPT]
                push    hl                  ; [SAVED_TEMPPT][the source]: it rides the
                                            ; stack across the target alloc
                ld      a,1                 ; type=1 -- the `$` unifier
                call    var_alloc_or_find   ; CF + HL = the entry (found or newly
                                            ; inserted) / NC: FPERR already
                                            ; mapped+set (OOM). Callers read
                                            ; FPERR, never the flags.
                jr      nc,ssk_target_oom
                inc     hl
                inc     hl
                inc     hl                  ; HL -> dest descriptor (entry+3)
                ex      de,hl               ; DE = the dest descriptor (blk+4)
                pop     hl                  ; HL = the source (blk+2)  [SAVED_TEMPPT]
ssk_store:                                  ; str_set_at (str-engine.asm, LET's
                                            ; lookup-free copy) joins here
                ld      a,12                ; op = 12 (VAR_STORE) -- the sub-side
                call    ssk_go              ; body copy; A = ERR. Nothing is stored
                                            ; while a fault is pending (NZ), and
                                            ; the tail below raises it
                pop     hl                  ; [SAVED_TEMPPT] (pop and ld keep the flags)
                ld      (TEMPPT),hl        ; release the snapshot
                ret     z
                jp      str_heap_oom_error
ssk_target_oom:
                pop     hl                  ; drop [the source]
                pop     hl                  ; [SAVED_TEMPPT]
                ld      (TEMPPT),hl        ; release the snapshot (pushed before the
                                            ; failed alloc)
                ret                         ; FPERR already mapped+set (OOM)

; --- parse_lineno: the resident stub for the sub-ROM line-number scanner ------
; The scanner body is page-1 tenant SUBROM_IDX_PARSELN (sub/lineno.asm).
; in:  HL -> the first digit. out: BC = the number, HL = LINEBUF pointer at the
; body; A clobbered. HL rides in through subrom_call/CALSLT; the two results
; ride back in PLN_NUM/PLN_PTR, because CALSLT owns the registers on the way out.
; Evidence: tools/pin_plan.py.
parse_lineno:
                call    sc_inl1             ; reduced build w/o sub-ROM (never on
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_PARSELN)
                                            ; the merged machine, which always ships it)
                ld      bc,(PLN_NUM)        ; the parsed number ($FFFF if it saturated)
                ld      hl,(PLN_PTR)        ; LINEBUF pointer at the body
                ret


; --- rnd_reset: RND's 14-digit state := S0 -----------------------------------
; The VG-8020 resets it on power-on, NEW, CLEAR, RUN and a typed program line
; (docs/keywords/RND.md). clear_vars covers the first four; store_line calls
; this for the fifth, mid-routine with live registers, so it keeps BC, DE, HL.
rnd_reset:
                push    hl
                push    de
                push    bc
                ld      hl,RND_S0_PACKED
                ld      de,RND_SEED
                ld      bc,7
                ldir
                pop     bc
                pop     de
                pop     hl
                ret

; --- clear_vars: empty the numeric AND string tables (called at INIT / RUN) --
; Resets the control-flow frames, event traps, DEFtbl, RND state and string heap.
; Variables themselves are cleared by vars_reset (see the end of clear_vars).
; Clobbers A, BC, HL.
clear_vars:
                ; Evidence: docs/spec-basic-direct-ctrl.md §4.
                ; Empty the FOR and GOSUB frame stacks. There are exactly four
                ; call sites (cold boot in interp.asm init, RUN, NEW, CLEAR) and
                ; the VG-8020 resets on all four: a live direct-mode FOR frame
                ; does not survive NEW or CLEAR but does survive the end of the
                ; typed line. One call empties the whole pool and re-derives its
                ; top from strheap_varceil(); ex_clear stores POOLSIZE and HIMEM
                ; before falling into clr_done, so CLEAR n / CLEAR n,addr move the
                ; reachable depth (docs/control-stack.md §1).
                call    ctl_reset
                ; Disarm the event traps too: an armed ON INTERVAL trap does not
                ; fire after CLEAR on the VG-8020. Resetting GSP without TRAPSTK
                ; would let a later GOSUB/RETURN land on a stale record's saved
                ; gsp and re-enable a killed trap (docs/control-stack.md §4).
                ; trap_init already runs on cold boot and RUN, so this adds NEW
                ; and CLEAR and is idempotent on the others.
                ; Evidence: scratchpad/clrarm_probe.py.
                call    trap_init
                ; CLEAR in direct mode, then CONT, is `Can't CONTINUE` on the
                ; VG-8020 and the CF-3300. Every caller ends the CONT resume
                ; point, so it is dropped here once (NEW keeps its own store
                ; because LOAD reaches new_prog without passing through here).
                xor     a
                ld      (CONTVALID),a
                ld      hl,DEFTBL           ; reset every letter's default type
                ld      b,26                ; to DOUBLE (8) -- DEFINT/SNG/DBL/STR are
                ld      a,8                 ; re-established by re-running their statements
cv_deftbl:                                  ; (RUN clears here first, then the program's
                ld      (hl),a              ;  DEF lines run); consulted by var_name_key /
                inc     hl                  ;  var_str_type at every variable reference
                djnz    cv_deftbl
                call    rnd_reset           ; RND state to S0 on NEW/CLEAR/RUN and cold boot
                ; Reset the string heap and temp-descriptor stack (heap_reset, in
                ; the low region, basic/str-engine.asm; reached by an in-slot
                ; call). vars_reset in basic/arrays.asm also calls heap_reset, so a
                ; bare relink (store_line edit / CLOAD, which does not run
                ; clear_vars) gets its own heap reset: string scalars are
                ; chain-resident and relink's vars_reset wipes their descriptors.
                call    heap_reset
                ; ERRFLG/ERRLIN are not reset here: the reference preserves
                ; ERR/ERL across NEW/CLEAR/RUN until the next error, zeroing them
                ; only at cold boot, so the zero lives in `init` (interp.asm)
                ; (docs/spec-basic-error-handling-s2a-packet.md §4 correction).
                ; vars_reset is not called here: it reads (PRGEND) and writes the
                ; $0000 array sentinel through (ARYTAB)=(PRGEND)+2, and at cold INIT
                ; clear_vars runs before new_prog sets PRGEND, so PRGEND is still
                ; power-on RAM garbage (a wild write). INVARIANT: every clear_vars
                ; caller resets the scalar and array regions itself after
                ; establishing PRGEND -- init -> new_prog (jp vars_reset),
                ; NEW -> jp new_prog, run_prog / ex_clear -> explicit vars_reset.
                ret

; --- RND_S0_PACKED: the RND power-on/reset seed -------------------------------
; (recovered black-box from the VG-8020, §15.1.)
; S0=40649651372358 as 7 bytes of packed BCD (2 digits/byte, MSD-first, the
; nibble convention of arga_pack_fac's FAC-mantissa packing). Pure data, used
; only by rnd_reset; clear_vars ends in `ret`, so nothing falls through to it.
RND_S0_PACKED:  db      $40,$64,$96,$51,$37,$23,$58
