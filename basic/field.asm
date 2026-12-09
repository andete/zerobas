; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; field.asm -- the main-ROM heads of the random-access record statements (FIELD,
; LSET, RSET, GET, PUT), and some code that shares this stretch of main page 1:
;   * ex_field, field_item, ex_lset / ex_rset (lrset_common), and the GET / PUT heads
;     ex_get / ex_put (gp_common); the record I/O itself runs in disk.rom;
;   * stmt_table, the statement dispatch table: one handler word per statement token,
;     in token order, indexed by exec_stmt;
;   * for_alloc, and the code at the pinned addresses $72D4, $72E9 and $73AC
;     (basicint_taprd, basicint_tapst, basicint_run), with `ds` pads in front of each.
;
; MSX random-access files partition a channel's fixed record buffer into named
; string "fields"; GET reads a record into that buffer and PUT writes it back.
; FIELD declares the partitioning; LSET/RSET store a value into a field
; left/right-justified and space-padded; reading a fielded variable yields its
; current slice of the buffer.
;
; A string variable is a [len:1][ptr:2] descriptor in the unified variable chain
; (an array element slot has the identical 3-byte shape). FIELD writes each
; variable's own descriptor, [w][block+9+offset]: the channel's record lives at its
; block's +9 (FCH_HDRSZ), where disk.rom's record engine addresses it. The string GC
; leaves a descriptor whose pointer is outside the heap alone (sub/strheap.asm
; sg_inrange). The CF-3300 does the same (measured): after
; `FIELD #1,2 AS A$,3 AS B$`, A$ is [2][VARPTR(#1)+9] and B$ [3][VARPTR(#1)+11],
; 0 B of FRE spent. So:
;   * a READ of a fielded variable is an ordinary variable read;
;   * LSET / RSET are the non-FIELDed in-place store (docs/spec-basic-lrvar.md):
;     the target's own body at its own length, which is the record slice;
;   * MID$ writes the record, SWAP exchanges descriptors, `C$=A$` copies into the
;     heap and a plain `A$="Z"` moves A$ there.
;
; Clean-room: original code. Verb semantics (FIELD partitions a buffer; LSET left-
; justifies + space-pads, RSET right-justifies; a too-long value truncates from the
; right) follow the public MSX-BASIC language reference. Tokens are oracle-locked
; to the VG-8020 crunch (FIELD $B1, LSET $B8, RSET $B9). No disassembly. See
; basic/PROVENANCE.md §random-access records.
;
; The record I/O runs in disk.rom (disk/kernel.asm, hk_dget and fat_rand_get /
; fat_rand_put); what is here is GET / PUT's head. The record length is `reclen`,
; per channel -- 256 by default (oracle: a CF-3300 PUT of one record makes a
; 256-byte file), or the OPEN..AS #n LEN=r value (parsed in files.asm, held in
; FCH_RECLENS[ch]). r is any length in 1..256; a record split across two sectors is
; read / written in two passes. Record N (1-based) occupies file bytes
; [(N-1)*reclen, N*reclen).
;
; Scope / documented divergences (PROVENANCE.md):
;   * LSET/RSET do not require a FIELDed target: a non-fielded one is overwritten
;     IN PLACE at its current length, space-padded and left/right-justified, a
;     longer source keeping its first len(target) bytes -- measured on the CF-3300,
;     docs/spec-basic-lrvar.md §1.
;   * assigning a fielded name with plain LET repoints its descriptor into the heap,
;     as the CF-3300 does (`A$="Z"` moves it to string space).
;   * field widths are 0..255: the CF-3300 accepts `FIELD#1,0 AS A$` and reports
;     LEN(A$) = 0 (docs/spec-basic-fldwidth.md §1). The domain is enforced by
;     eval_byte_checked at field_item (ERR 6 past int16, ERR 5 outside 0..255).
;   * FIELD overflow past the RECORD LENGTH raises ERR 50. The bound is
;     FCH_RECLENS[ch] and not a constant 256: the CF-3300 refuses a width of 200
;     FIELDed into a LEN=64 record (docs/spec-basic-fldwidth.md §6.5).
;   * record numbers: truncated, 1..65535, -32767..-1 wrapping to n + 65536
;     (disk/kernel.asm rnd_parse); the CF-3300 also takes 65536 and up, which a
;     16-bit record cell cannot -- Overflow here; a bare GET/PUT (no record number)
;     takes the NEXT record -- the channel's last one (LOC, the FCB row's +33) + 1.
;   * sparse / out-of-order PUT (writing record M before some earlier record exists)
;     leaves the skipped records' bytes undefined; in-order writes are well-defined.

; ===========================================================================
; An ARRAY ELEMENT as a FIELD / LSET / RSET target
; (docs/spec-basic-fldary.md §4.1/§4.2)
; ===========================================================================
; Both parse sites call tgt_parse_req directly: BC = the name key and (TGT_ADDR) =
; the element or 0, which is what tgt_store_desc (FIELD) and tgt_desc (LSET / RSET)
; take. FIELD writes the element's own descriptor, so an element needs no identity
; beyond its slot: an ARYTAB move carries the slot (and the pointer in it) along, an
; ERASE of a sibling slides it down with the rest (sub/arrays.asm aeng_erase), and
; a string GC leaves its out-of-heap pointer alone. A failed array resolve does not
; return: tgt_parse_req raises it (spec §5.3).

; ===========================================================================
; FIELD #f, w1 AS v1$, w2 AS v2$, ...
; ===========================================================================
; HL = cursor at the FIELD token. The body is disk.rom's `hk_field`, which walks
; the comma list assigning each variable a slice [running offset, width]; what is
; here is the hand-off, the gate and the resume, plus the bundles the handler calls
; back into.
; The disk-presence gate comes before the parse, as for every other disk verb: the
; diskless VG-8020 answers ERR 5 to `FIELD` and to `FIELD#1,2 AS A$` (measured), so
; a malformed FIELD must not reach its own syntax error first on a machine with no
; disk ROM. A gate-only hook would be a presence test and main redoing the work
; after it would discard the answer a claiming ROM just gave, so the decision to
; run crosses, not the parse.
; The cursor crosses in FN_RESUME, not in HL, and every call-back reads it and
; writes it back, so any `push hl`/`pop hl` guarding it stays LOCAL to a call-back:
; a push that straddles a calbak would straddle a CALSLT.
; Evidence: scratchpad/fieldram_run.out, scratchpad/flddesc_run.out.
ex_field:
                inc     hl                  ; past the FIELD token
                ld      (FN_RESUME),hl      ; the handler's cursor
                ld      hl,H_FIELD
fld_gate_resume:                            ; shared with LSET/RSET
                call    chan_gate_bare      ; unclaimed -> ERR 5, trappable.
                                            ; BARE: this verb WRITES the channel's
                                            ; record, which the full gate's restore
                                            ; would undo
                ld      hl,(FN_RESUME)      ; where the handler left it
                jp      exec_stmt

    IF BASICINT_PINS
; The code from here to the $73AC pin is laid out by tools/pin_plan.py with no pad.
; (Without BASICINT_PINS the same order runs without the two pinned bodies.)
    ENDIF

; Code in front of a pin is placed to fill the gap to the pinned address exactly.
; --- lrset_finish: call-back 3 -- the destination, then store ----------------
; The descriptor is re-fixed for any ARYTAB move the RHS caused, then lrset_store
; dispatches the sub-ROM tenant. That dispatch stays main-side: a disk->sub CALSLT
; is a nesting this tree never makes. A FIELDed variable's body is its record
; slice, so one path serves FIELDed and plain targets.
lrset_finish:
                call    tgt_desc_fix        ; HL = the descriptor, corrected for any
                                            ; ARYTAB move since (auto-DIM, string GC)
                ld      a,(hl)              ; the target's CURRENT length IS the width
                ld      (LRSET_W),a         ; -- it never changes
                call    pu_deref_body       ; HL = the body (main LOW region)
                ld      (LRSET_DEST),hl
                ; falls through into lrset_store

lrset_store:
                call    sc_inl0             ; no args, no result, cannot fail
                db      low (SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_LRSETST)
                ret

; ===========================================================================
; GET [#]f [, recno]   /   PUT [#]f [, recno]
; ===========================================================================
; The record I/O, `, recno` parse included, runs in disk.rom (disk/kernel.asm
; hk_dget), the reference's split as measured on the CF-3300: its main ROM raises
; "File not OPEN" with no hook entered, then enters $FE80 (H.DGET) with the record
; number not yet evaluated -- record 0 (5), 300 and -1 (55) all enter the hook
; first, so the disk side raises them. So main keeps what comes before that cell
; (the PUT SPRITE split, `#n`, the channel number's 5 / 59 / 52 and the mode class's
; 59 / 58 / 61) and crosses. `GET #1,0` on a CLOSED channel is therefore 59, the
; reference's order (its check is main's and comes first).
; chan_gate_bare, not the full gate (the FIELD / LSET rule, files.asm): hk_dget does
; its own channel bookkeeping, and the full gate would save the record before the
; crossing and restore the stale copy after it, undoing every GET.
; The diskless answer is structural: no hook is reached without an OPEN disk channel
; of mode 4, which a machine without disk.rom cannot create, so the VG-8020-shaped
; 59 comes from fch_mode_class, before the cell.
;   crossing: A = 0 GET / 1 PUT, C = the channel, FN_RESUME = the cursor past `#n`
;   crossing: A = 0 GET / 1 PUT, C = the channel, FN_RESUME = the cursor past `#n`
ex_put:
    IF G7_RESIDENT
                ; `PUT SPRITE ...` is a graphics statement, not a record write: PUT
                ; and SPRITE are told apart at run time on the token that follows
                ; (basic/graphics.asm ex_put_sprite).
                push    hl
                rst    $10
                cp      SPRITE_TOKEN
                jr      z,pus_is_sprite
                pop     hl
    ENDIF
                ld      a,1                 ; mode = PUT (write)
                jr      gp_common
    IF G7_RESIDENT
pus_is_sprite:
                pop     af                  ; drop the guarded PUT-token cursor
                jp      ex_put_sprite       ; HL is ON the SPRITE token
    ENDIF
ex_get:
                xor     a                   ; mode = GET (read)
gp_common:
                push    af                  ; the mode, for the crossing
                rst    $10                ; past the GET/PUT token
                cp      '#'
                jr      nz,gp_nochan
                inc     hl
gp_nochan:
                call    eval                ; DE = channel
                call    fch_check           ; ERR 5 / 59 / 52
                ; the channel must be open RANDOM (FCH_MODES[ch] == 4): not open is 59,
                ; open but not RANDOM 61, a device channel 58.
                push    hl                  ; fch_mode_class's index uses HL
                call    fch_mode_class      ; ERR 59 if NOT OPEN; CF set = disk
                pop     hl                  ; channel; E (the channel) survives
                jr      nc,gp_dev           ; LPT:/CRT: -> ERR 58 sequential i/o only
                cp      4
                jr      nz,gp_bfm           ; a disk channel must be RANDOM -> ERR 61
                ld      (FN_RESUME),hl      ; the cursor past `#n`, for the handler
                ld      c,e                 ; C = the channel
                pop     af                  ; A = 0 GET / 1 PUT
                ld      hl,H_DGET
                call    chan_gate_bare      ; disk.rom's hk_dget: `,r`, the record
                                            ; (a mode-4 channel exists only
                                            ; where disk.rom opened it)
                ei                          ; a CALLF returns with interrupts OFF
                ld      hl,(FN_RESUME)      ; where the handler left the cursor
                jp      exec_stmt
gp_dev:
                ld      a,58                ; sequential i/o only (LPT:/CRT:)
                jr      gp_raise
; gp_past_eof -- `Input past end` (55), RAISED. Used by INPUT$ (strvar.asm
; sid_read) and the sequential reader's end (files.asm).
gp_past_eof:
                ld      a,55
                jr      gp_raise
gp_bfm:
                ld      a,61                ; bad file mode (disk, not RANDOM)
gp_raise:
                jp      raise_error         ; no `pop` -- raise_error resets SP
; --- stmt_table: statement token -> handler, indexed ---
; One `dw <handler>` per keyword statement token, IN TOKEN ORDER, $81 (END) to
; $D8 (LOCATE). The range is dense (88 tokens, no holes), so exec_stmt computes the
; row from the token: es_idx forms the row's address as H = the table's page,
; L = low byte + 2 x row. The three non-keyword statement bytes -- ':' (COLON),
; '_' (the CALL abbreviation, a literal character) and PEEK_PREFIX ($FF, the prefix
; of a two-byte function token that can START a statement: MID$/STRIG) -- sit far
; outside the range and are tested in code.
; Row order is the dispatch: a row at the wrong index silently runs the wrong
; handler. tests/test_stmt_dispatch.py resolves every row by name and executes it,
; and the count assert below refuses a table that is not exactly STMT_TABLE_ROWS
; words (on `$`, not an end label: a 0 B label that no code names reads as an orphan
; span to tools/check_dead_code.py). A switched-off feature KEEPS its slot
; (`dw stmt_error`), so no later row moves with a switch.
; The rows must not cross a page (es_idx's L = low + 2 x row): this pad skips to
; the page when the table would start past low byte 80 (= 256 - 2 x STMT_TABLE_ROWS);
; the assert after the table re-proves it.
    IF (low $) > 80
                ds      256 - (low $), $00
    ENDIF
stmt_table:
                dw      ex_end            ; $81 END_TOKEN
                dw      ex_for            ; $82 FOR_TOKEN
                dw      ex_next           ; $83 NEXT_TOKEN
                dw      ex_data           ; $84 DATA_TOKEN
                dw      ex_input          ; $85 INPUT_TOKEN
                dw      ex_dim            ; $86 DIM_TOKEN
                dw      ex_read           ; $87 READ_TOKEN
                dw      ex_letkw          ; $88 LET_TOKEN
                dw      ex_goto           ; $89 GOTO_TOKEN
                dw      ex_run            ; $8A RUN_TOKEN
                dw      ex_if             ; $8B IF_TOKEN
                dw      ex_restore        ; $8C RESTORE_TOKEN
                dw      ex_gosub          ; $8D GOSUB_TOKEN
                dw      ex_return         ; $8E RETURN_TOKEN
                dw      ex_rem            ; $8F REM_TOKEN
                dw      ex_stop           ; $90 STOP_TOKEN
                dw      ex_print          ; $91 PRINT_TOKEN
                dw      ex_clear          ; $92 CLEAR_TOKEN
                dw      ex_list           ; $93 LIST_TOKEN
                dw      ex_new            ; $94 NEW_TOKEN
                dw      ex_on             ; $95 ON_TOKEN
                dw      ex_wait           ; $96 WAIT_TOKEN
                dw      ex_def            ; $97 DEF_TOKEN
                dw      ex_poke           ; $98 POKE_TOKEN
                dw      ex_cont           ; $99 CONT_TOKEN
                dw      ex_csave          ; $9A CSAVE_TOKEN
                dw      ex_cload          ; $9B CLOAD_TOKEN
                dw      ex_out            ; $9C OUT_TOKEN
                dw      ex_lprint         ; $9D LPRINT_TOKEN
                dw      ex_llist          ; $9E LLIST_TOKEN
                dw      ex_cls            ; $9F CLS_TOKEN
                dw      ex_width          ; $A0 WIDTH_TOKEN
                dw      ex_rem            ; $A1 ELSE_TOKEN
                dw      ex_tron           ; $A2 TRON_TOKEN
                dw      ex_troff          ; $A3 TROFF_TOKEN
    IF SWAP_RESIDENT
                dw      ex_swap           ; $A4 SWAP_TOKEN
    ELSE
                dw      stmt_error        ; $A4 SWAP_TOKEN -- not resident: Syntax error
    ENDIF
                dw      ex_erase          ; $A5 ERASE_TOKEN
                dw      ex_error          ; $A6 ERROR_TOKEN
                dw      ex_resume         ; $A7 RESUME_TOKEN
                dw      ex_delete         ; $A8 DELETE_TOKEN
                dw      ex_auto           ; $A9 AUTO_TOKEN
                dw      ex_renum          ; $AA RENUM_TOKEN
                dw      ex_deftype        ; $AB DEFSTR_TOKEN
                dw      ex_deftype        ; $AC DEFINT_TOKEN
                dw      ex_deftype        ; $AD DEFSNG_TOKEN
                dw      ex_deftype        ; $AE DEFDBL_TOKEN
                dw      ex_line           ; $AF LINE_TOKEN
                dw      ex_open           ; $B0 OPEN_TOKEN
                dw      ex_field          ; $B1 FIELD_TOKEN
                dw      ex_get            ; $B2 GET_TOKEN
                dw      ex_put            ; $B3 PUT_TOKEN
                dw      ex_close          ; $B4 CLOSE_TOKEN
                dw      ex_load           ; $B5 LOAD_TOKEN
                dw      ex_merge          ; $B6 MERGE_TOKEN
                dw      ex_files          ; $B7 FILES_TOKEN
                dw      ex_lset           ; $B8 LSET_TOKEN
                dw      ex_rset           ; $B9 RSET_TOKEN
                dw      ex_save           ; $BA SAVE_TOKEN
                dw      ex_lfiles         ; $BB LFILES_TOKEN
                dw      ex_circle         ; $BC CIRCLE_TOKEN
                dw      ex_color          ; $BD COLOR_TOKEN
    IF G6_RESIDENT
                dw      ex_draw           ; $BE DRAW_TOKEN
    ELSE
                dw      stmt_error        ; $BE DRAW_TOKEN -- not resident: Syntax error
    ENDIF
                dw      ex_paint          ; $BF PAINT_TOKEN
                dw      ex_beep           ; $C0 BEEP_TOKEN
                dw      ex_play           ; $C1 PLAY_TOKEN
                dw      ex_pset           ; $C2 PSET_TOKEN
                dw      ex_preset         ; $C3 PRESET_TOKEN
                dw      ex_sound          ; $C4 SOUND_TOKEN
                dw      ex_screen         ; $C5 SCREEN_TOKEN
                dw      ex_vpoke          ; $C6 VPOKE_TOKEN
    IF G7_RESIDENT
                dw      ex_sprite         ; $C7 SPRITE_TOKEN
    ELSE
                dw      stmt_error        ; $C7 SPRITE_TOKEN -- not resident: Syntax error
    ENDIF
    IF G8_RESIDENT
                dw      ex_vdp_assign     ; $C8 VDP_TOKEN
    ELSE
                dw      stmt_error        ; $C8 VDP_TOKEN -- not resident: Syntax error
    ENDIF
    IF G8_RESIDENT
                dw      ex_base_assign    ; $C9 BASE_TOKEN
    ELSE
                dw      stmt_error        ; $C9 BASE_TOKEN -- not resident: Syntax error
    ENDIF
                dw      ex_call           ; $CA CALL_TOKEN
                dw      ex_time_assign    ; $CB TIME_TOKEN
                dw      ex_key            ; $CC KEY_TOKEN
                dw      ex_maxfiles       ; $CD MAX_TOKEN
                dw      ex_motor          ; $CE MOTOR_TOKEN
                dw      ex_bload          ; $CF BLOAD_TOKEN
                dw      ex_bsave          ; $D0 BSAVE_TOKEN
                dw      ex_dsko           ; $D1 DSKO_TOKEN
                dw      ex_donothing      ; $D2 SET_TOKEN
                dw      ex_name           ; $D3 NAME_TOKEN
                dw      ex_kill           ; $D4 KILL_TOKEN
                dw      ex_donothing      ; $D5 IPL_TOKEN
                dw      ex_copy           ; $D6 COPY_TOKEN
                dw      ex_donothing      ; $D7 CMD_TOKEN
                dw      ex_locate         ; $D8 LOCATE_TOKEN
    IF ($ - stmt_table) != 2 * STMT_TABLE_ROWS
                db      STMT_TABLE_IS_NOT_ONE_ROW_PER_TOKEN_81_TO_D8__A_ROW_IS_MISSING_OR_DOUBLED
    ENDIF
    IF (low stmt_table) + 2 * STMT_TABLE_ROWS - 2 > 255
                db      STMT_TABLE_ROWS_CROSS_A_PAGE__ES_IDX_WOULD_CARRY
    ENDIF
; for_alloc -- ex_for's frame allocation (`call check_expr_errors_popbc / call
; for_alloc`). A tail jump: ctl_alloc's carry and DE reach ex_for's `jp c,ef_over`.
for_alloc:
                ld      hl,FOR_FRAME
                jp      ctl_alloc
    IF BASICINT_PINS
; Pin $72D4: the reference's tape-byte read, CALLED by Demonia (HL is its own
; pointer). Black-box on the VG-8020: A = the next byte off the tape, across block
; boundaries; HL and B come back intact; a read failure raises ERR 19 (Device I/O
; error). BC/DE/HL are kept here because TAPIN clobbers C.
; Evidence: scratchpad/basicint_tape_probe.py.
                ds      $72D4 - $, $00
basicint_taprd:
                push    bc
                push    de
                push    hl
                call    TAPIN
                pop     hl
                pop     de
                pop     bc
                jp      c,dpl_dio           ; motor off, ERR 19 (basic/cload.asm)
                ret
    ENDIF
; --- se_pending: the DSKIO failure code, disk machines only ---
; DISKOP_ERR is a disk-machine cell: on a diskless machine it may hold a program's
; own bytes, so the reader asks diskslot_test first.
; se_pending: A = the DSKIO failure code pending, 0 without a disk ROM. Z/NZ unset.
se_pending:
                call    diskslot_test
                ret     z                   ; A = 0: nothing pending
                ld      a,(DISKOP_ERR)
                ret
    IF BASICINT_PINS
; Pin $72E9: the reference's tape start -- motor on, lock onto the next block's
; leader, as TAPION. Demonia calls it with HL=$A000 and DE=$A600 and then steps HL
; itself, so they are kept. Ctrl-STOP while it waits raises ERR 19 on the VG-8020.
; Evidence: scratchpad/basicint_tape_probe.out.
                ds      $72E9 - $, $00
basicint_tapst:
                push    bc
                push    de
                push    hl
                call    TAPION
                pop     hl
                pop     de
                pop     bc
                jp      c,dpl_dio           ; motor off, ERR 19
                ret
    ENDIF
; --- field_item: call-back 2 -- ONE `w AS v$`, parsed, bounds-checked, stored --
; in:  FN_RESUME = the cursor at a field item.
; out: DE = width, BC = the name key, (TGT_ADDR) = the element or 0, HL = the cursor
;      past the variable. The rest of the item (the [w][ptr] descriptor, the ERR 50
;      bound against the record length, the comma loop) is disk.rom's hk_field.
; One bundle per item rather than one per helper: eval_byte_checked, the `AS`,
; is_letter, var_str_type and tgt_parse_req are one logical act, and bundling keeps a
; four-field FIELD at five crossings rather than thirty.
; May RAISE (ERR 2 / 5 / 6 / 11 / 13).
field_item:
                ld      hl,(FN_RESUME)
                ; The width is a byte argument with the ordinary two-stage rule
                ; (eval_byte_checked, docs/spec-basic-evalchk.md; docs/spec-basic-fldwidth.md):
                ; string -> ERR 13;
                ; a deferred `1/0` -> ERR 11 via fp_runtime_error's fperr_to_err;
                ; ERR 6 past int16 (70000), ERR 5 outside 0..255 -- and 0 is INSIDE
                ; (measured on the CF-3300). The type check precedes the coercion
                ; because on a TMISMATCH state type_mismatch_set has hard-zeroed DE
                ; and left FAC untouched. Returns D=0, E=width and PRESERVES HL.
                call    eval_byte_checked   ; DE = field width; HL past any trailing
                                            ; spaces (ev_logic returns after an ev_sp)
                push    de                  ; save width across the "AS" + name parse
                ld      a,(hl)
                and     $DF                 ; x & $DF = 'A' iff x is 'A' or 'a': exact
                cp      'A'                 ; for an equality test, no upcase needed
                jp      nz,exf_syn
                inc     hl
                ld      a,(hl)
                and     $DF                 ; 'S' or 's'
                cp      'S'
                jp      nz,exf_syn
                rst    $10     
                call    is_letter           ; a string variable name?
                jp      nc,exf_syn
                call    var_str_type        ; A=1 + CF if a string, A=0 + NC if not
                jp      nc,type_mismatch_error
                                            ; a NUMERIC TARGET is ERR 13, not ERR 2
                                            ; (measured: `FIELD#1,10 AS A` is `Type
                                            ; mismatch` on the CF-3300; spec §4.3).
                                            ; Only this one of ex_field's exf_syn arms
                                            ; moves: `FIELD#1,10 A$` and `FIELD#1,10
                                            ; AS 5` stay Syntax error (spec §3.2).
                call    tgt_parse_req       ; BC = the name key, (TGT_ADDR) = the
                                            ; element (D-FLDARY) or 0; HL past the
                                            ; name + `$` + any `(subs)`. A failed
                                            ; array resolve raises from in there
                pop     de                  ; DE = width (E = width, D = 0 for w<=255)
                ret                         ; DE = width, BC = key, HL = the cursor

; An ALIAS, not a second copy: byte-identical to elas_err and position-independent
; (tools/dupspan_indep.py). The name and every call site survive.
exf_syn         equ     elas_err
; FIELD's channel handling (`#`, the channel, its mode class) is disk.rom's
; hk_field: a device channel is ERR 5 there (GET / PUT say 58 on the same LPT:), a
; disk channel not RANDOM is 61.
; derive_directf: its contract is the header in basic/program.asm.
derive_directf:
                ld      a,(CURLINE+1)
                cp      dir_line >> 8
                ld      a,0                 ; (xor a would clobber the flags)
                jr      nz,dd_mode
                inc     a
dd_mode:
                ld      (DIRECTF),a
                ; publish CURLIN ($F41C) as the reference does. Every line entry
                ; and mid-line resume passes rp_exec, which calls this; both
                ; callers save HL or have spent it. The body is out of line in the
                ; LOW region (str-engine.asm).
                jp      curlin_pub          ; A = DIRECTF
; ===========================================================================
; LSET / RSET v$ = s$
; ===========================================================================
; The same disk-presence gate as FIELD, one site for both verbs; each consults its
; OWN hook cell (H_LSET / H_RSET), so un-claiming one breaks only that verb.
; Measured diskless: the VG-8020 answers ERR 5 to `LSET A$="X"` and `RSET A$="X"`.
ex_lset:
                ld      de,H_LSET           ; (left / right is the TOKEN's bit 0,
                jr      lrset_common        ; read by disk.rom's hk_lrset)
    IF (LSET_TOKEN & 1) != 0 || RSET_TOKEN != LSET_TOKEN + 1
                db      LRSET_JUST_BIT0_RULE_NEEDS_LSET_EVEN_AND_RSET_LSET_PLUS_1
    ENDIF
ex_rset:
                ld      de,H_RSET
lrset_common:
                ; The body is disk.rom's `hk_lrset`, which parses the target and the
                ; RHS itself and calls back into lrset_finish; what is here is the
                ; hand-off, the gate and the resume.
                ; The cursor crosses in FN_RESUME, not in HL: the handler reads it
                ; there and leaves the resume cursor there. No `push hl` guards it
                ; across a call-back, since a push that straddles a calbak straddles
                ; a CALSLT.
                inc     hl                  ; past the LSET/RSET token
                ld      (FN_RESUME),hl      ; the handler's cursor
                ex      de,hl               ; HL = this verb's own hook cell
    IF BASICINT_PINS
                jr      lrc_go              ; over the pin below
; Pin $73AC: the reference's RUN-without-argument, which tape games (Loopy
; Laundry, Punch & Judy) jump to after loading a BASIC program and setting VARTAB
; ($F6C2) to its end themselves. Black-box on the VG-8020: variables cleared, DATA
; restored, the variables start AT VARTAB AS GIVEN, HL ignored, the rest of the
; calling statement dropped -- a bare RUN in every way but where the program ends.
; zerobas keeps that end in PRGEND (vars_reset derives VARTAB = PRGEND + 2), so it
; is taken FROM the game's VARTAB, then RUN starts at the top level (run_prog_top
; resets SP, dropping BLOAD,R's frames). The program is RELINKED first, like every
; load (cload.asm load_commit_prog): the VG-8020 runs a program whose first line
; link was garbled. The `jr` above bridges the pin.
; Evidence: scratchpad/basicint_pins.out, scratchpad/basicint_probe.out.

; zb_ptrget -- PTRGET ($5EA4) for code outside BASIC: HL = a variable's name (an array element with its
; subscripts); out: DE = the address of its value (a string's [len][address] descriptor), VALTYP ($F663) its
; type (2, 3, 4, 8), HL past the reference. A variable not yet set is made, as BASIC's own assignment makes it.
; Not a name: Syntax error. A disk ROM's FIELD and LSET / RSET write a descriptor through DE.
; Placed in the pad in front of the $73AC pin, behind lrset_common's `jr` over it.
zb_ptrget:
                call    rl_vst              ; A = 1 a string, 0 a number; Syntax error unless a letter
                push    af
                call    tgt_parse_req       ; BC = the key, (TGT_ADDR) = an element's address or 0
                pop     af
                push    hl                  ; [past the reference]
                ld      de,(TGT_ADDR)
                ld      l,a                 ; L = 1 a string
                ld      a,d
                or      e
                jr      nz,zpg_ary          ; an element: DE is its address
                ld      a,l
                or      a
                jr      nz,zpg_sca          ; a string scalar: entry type 1
                ld      a,(VARTYPE)         ; a numeric scalar: its type
zpg_sca:
                push    af
                call    var_alloc_or_find   ; HL = the entry
                inc     hl
                inc     hl
                inc     hl
                ex      de,hl               ; DE = its value
                pop     af
                cp      1
                jr      nz,zpg_set
zpg_str:
                ld      a,3                 ; VALTYP of a string
                jr      zpg_set
zpg_ary:
                dec     l
                jr      z,zpg_str
                ld      a,(ARY_TYPE)        ; a numeric element: its type
zpg_set:
                ld      (FACTYP),a
                pop     hl
                ret
                include "basic/mschan-in.inc"
                ds      $73AC - $, $00
basicint_run:
                ld      hl,(VARTAB)
                dec     hl
                dec     hl
                ld      (PRGEND),hl         ; the $0000 end marker the game's VARTAB implies
                call    relink              ; the game's own loader set the links
                jp      run_prog_top
lrc_go:
    ENDIF
                jp      fld_gate_resume     ; chan_gate_bare, then resume at
                                            ; FN_RESUME -- FIELD's tail
; dir_line / run_kw: data, never executed (the `jp` above). dir_line's link is
; self-relative, so it holds anywhere, and derive_directf's `cp dir_line >> 8` asks
; only that it is in ROM (header: basic/program.asm).
dir_line:       dw      dir_line + 2        ; [link] -> the word below
                dw      0                   ; [lineno] = 0 == the $0000 end marker
run_kw:         db      "RUN",0

    IF BASICINT_PINS
                include "basic/mschan-len.inc"
; Pin $73E5: the reference's PLAY body, which A View to a Kill CALLs with HL at
; its own "..." arguments.
; Evidence: scratchpad/basicint_73e5_probe.py.
                ds      $73E5 - $, $00
basicint_73e5:
                jp      basicint_play       ; basic/missing.asm: call PLAY's body, return
    ENDIF


; cl_leaf -- the evaluator's leaf for each binary operator, by id (token -
; GT_TOKEN, 3..14), read only by basic/expr.asm's climber (`ld hl,cl_leaf-6`).
; Pure data: nothing falls into it, no `jr` reaches it.
cl_leaf:
                dw      combine_add         ; + (combine_*: the typed frame)
                dw      combine_sub         ; -
                dw      combine_mul         ; *
                dw      combine_div_float   ; /  ALWAYS float (spec §10.1)
                dw      combine_pow         ; ^
                dw      lg_and              ; AND (lg_apply's byte cores)
                dw      lg_or
                dw      lg_xor
                dw      lg_eqv
                dw      lg_imp
                dw      signed_mod_de_bc    ; MOD (DE = dividend, BC = divisor)
                dw      signed_div_de_bc    ; \ (integer division)
    IF (PLUS_TOKEN-GT_TOKEN != 3) || (AND_TOKEN-GT_TOKEN != 8) || (MOD_TOKEN-GT_TOKEN != 13) || (IDIV_TOKEN-GT_TOKEN != 14) || (EQ_TOKEN != GT_TOKEN+1) || (LT_TOKEN != GT_TOKEN+2) || (POW_TOKEN != PLUS_TOKEN+4) || (IMP_TOKEN != AND_TOKEN+4)
                db      CL_TOKEN_ORDER_CHANGED  ; cl_lvtab / cl_leaf / the id tests assume it
    ENDIF



