; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; str-engine.asm -- the string expression engine.
; ===========================================================================
; This file is assembled into the reclaimed page-0 low region. The string-VALUE
; layer it builds on is basic/strvar.asm. It holds the temp-descriptor stack
; (str_temp_alloc, str_snapshot_*), concatenation (str_concat_tail), the string
; functions (LEN, ASC, VAL, CHR$, STR$, LEFT$, RIGHT$, MID$ and the MID$ statement,
; HEX$, OCT$, BIN$, SPACE$, INKEY$, STRING$), heap_reset, the control-frame
; allocator ctl_alloc and ctl_reset, and several error-raising helpers.
; See docs/spec-basic-arrays-slice4a-string-heap.md and basic/PROVENANCE.md.
; Every string descriptor is a uniform 3-byte [len:1][ptr:2] triple; `ptr` points at a
; body in the string heap (a compacting allocator in the sub-ROM tenant,
; sub/strheap.asm) or somewhere stable outside it (a token-stream literal, STRSCR,
; STR_EMPTY, a channel's record for a FIELDed variable). Temporaries live on a
; temp-descriptor stack (§6) whose entries own real heap bodies; the concat spine (§7)
; evaluates every operand into an owned temp before allocating the final result once,
; so concatenation is re-entrant (docs/spec-basic-string-concat-nesting-fix.md).
;
; Clean-room: original code. Concatenation SEMANTICS (left-to-right,
; truncate the combined length) are from the public MSX-BASIC language
; reference; the temp-descriptor stack, the heap descriptor layout, and the
; GC are zerobas's own design (sub/strheap.asm's own header has the full
; provenance/deviation notes). No disassembly.
; ===========================================================================

; ===========================================================================
; String-heap glue (main-ROM side, spec §9/§10): a thin wrapper around the
; SUBROM_IDX_STRHEAP tenant (heap_alloc/GC live in sub/strheap.asm) plus the
; temp-descriptor stack (§6). Every string-producing routine below is built on
; str_temp_alloc / str_snapshot_to_temp.
; ===========================================================================

; ixsp_paren_req -- `(` is required: Z returns as the open-coded pair did; NZ discards
; this helper's own return address and jumps to ev_f_empty, whose deferred error
; returns one frame further out. Shared with basic/expr.asm.
ixsp_paren_req:
                call    ixsp_paren
ixsp_unwind:                                ; expr.asm's evsp_close jumps here after its `cp ')'`
                ret     z                   ; Z: `(` was present
                inc     sp                  ; NZ: discard our return address (a frame
                inc     sp                  ; discard) and defer the error one frame out
                jp      ev_f_empty

; --- sh_go: run string-heap op A on a Z80-stack parameter block ---------------
; The tenant's arguments and results ride in a block pushed here for the length of
; one op; its address goes to the tenant in HL (subrom_call and CALSLT pass HL) and
; the tenant addresses it through IY.
;   in : A = the op; HL / DE / BC = the three argument words (layout per op: the
;        SHB_* equates in sub/strheap.asm); L = the length for the ops that take one.
;        Ops 5 and 9 also take a 4th word (START / COUNT) pushed right before
;        `call sh_go`.
;   out: A = the ERR slot (or CMP's bits), Z iff 0, CF = 0; HL / DE / BC = the three
;        words as the tenant left them -- its results, or the caller's own values
;        where the op writes none (an op that writes no BC keeps it).
; Clobbers IX, IY. Raises (sc_call) only if the sub ROM is absent.
; Expression-time ops enter through `sh_go_g` (basic/main.asm), which tests the stack
; first and on a refusal publishes only STR_EMPTY / DE = 0. This raw entry serves the
; statement-time users: MID$()= and mid_own, INPUT's inp_val, ctl_reset,
; fch_ctx_addr's statement callers.
; Evidence: tools/pin_plan.py.
sh_go:
                push    bc                  ; blk+6
                push    de                  ; blk+4
                push    hl                  ; blk+2
                ld      h,a
                push    hl                  ; blk+0 = L, blk+1 = the op
                ld      hl,0
                add     hl,sp               ; HL = the block
                ld      ix,SUBROM_ENTRY_BASE_P0 + 3*SUBROM_IDX_STRHEAP
                call    sc_call
                pop     af                  ; A = blk+1: ERR (the tenant overwrote the op)
                pop     hl
                pop     de
                pop     bc
                or      a                   ; Z iff ERR = 0, CF = 0
                ret

; --- ctl_alloc / ctl_reset: the control pool's two main-ROM entry points ------
; Thin wrappers over the strheap tenant, which holds the collision floor (ARYEND+2 is
; found by walking the array chain). They sit beside `call_strheap` because the tenant
; dispatch is one shared tail and main page 1 has no room to inline it
; (docs/control-stack.md §1).
;
;   ctl_alloc   in: HL = frame size.  out: CF=0 -> HL = the frame's base (CSP already
;               advanced). CF=1 -> pool full, nothing written; the caller raises
;               ERR 7 through gosub_stk_over. Clobbers DE.
;               It touches no slot: every push goes through here, so the collision
;               floor is read from CTLLIM (the sub ROM keeps it current,
;               strheap_ctllim) rather than derived. "The frame collided with the
;               variable area" is the only way to be full.
;   ctl_reset   empties the pool and re-derives CTLTOP. Called from clear_vars only
;               (cold boot / RUN / NEW / CLEAR).
;
; Clobbers A, IX (call_strheap's) plus DE.
ctl_alloc:
                ex      de,hl               ; DE = the frame size
                ld      hl,(CSP)
                or      a
                sbc     hl,de               ; HL = the frame's base
                ret     c                   ; CSP wrapped -> refuse, CF=1 (an
                                            ; uninitialised pool, CSP=0, cannot push)
                ld      bc,(CTLLIM)         ; the variable region's first free byte
                ; The machine stack lives below the frontier and the evaluator descends
                ; from `CSP` on every expression, so the floor needs a margin or the next
                ; expression runs inside the arrays. It is folded into the floor:
                ; BC = CTLLIM + CTL_FRAME_MARGIN (one page, so `inc b`). No wrap:
                ; CTLLIM < $FF00 whenever CSP is live (sh_ctl_reset writes both; CSP = 0
                ; refuses at the `ret c` above).
    IF CTL_FRAME_MARGIN != 256
                db      CTL_ALLOC_INC_B_ASSUMES_A_ONE_PAGE_MARGIN
    ENDIF
                inc     b
                sbc     hl,bc               ; (CF is clear from the ret above)
                ret     c                   ; base < floor + margin -> pool full, CF=1
                add     hl,bc               ; HL = the base again; `add` back, not push/pop
                ld      (CSP),hl            ; the frontier IS the frame's base
                jp      ctl_reloc           ; -> main page 1 (room there); a tail jump, so its
                                            ; `ret` goes to our caller; no extra word rides the stack
; --- pdf_badname: a structurally malformed 8.3 filename -> ERR 56 ----------
; Raises `Bad file name` and stops (KILL/LOAD/SAVE/OPEN/FILES). The message is
; sub/errmsg.asm em_bad_filename; err_msgtab[56] is the err_subhosted marker.
pdf_badname:
                ld      a,56
                jp      raise_error
; desc_in_text -- Z iff the descriptor at HL has a length and its bytes lie below
; VARTAB, i.e. in the program text (mid_own uses the same rule). Such a string costs
; the string space nothing when assigned, as on the VG-8020: the rule is where the
; bytes are, not what kind of operand it was.
;   in: HL = a descriptor. Clobbers A, DE, HL.
desc_in_text:
                ld      a,(hl)
                or      a
                jr      z,dit_no            ; "" is never stored by reference
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the body
                ld      hl,(VARTAB)
                scf
                sbc     hl,de               ; CF iff body >= VARTAB
                jr      c,dit_no
                xor     a                   ; Z: the program text
                ret
dit_no:
                or      1                   ; NZ
                ret

; --- let_ref: a scalar string LET's whole store ------------------------------
; in:  HL = the target's ENTRY (ex_let_str created-or-found it before the right
;      side), (STRPTR) = the RHS descriptor.
; out: the target holds the RHS; an error is pending in FPERR (no room for the
;      copy, or the snapshot's overflow), raised by the caller's fp_stmt_done.
; A RHS whose bytes lie in the program text is stored by reference (costs no string
; space, as on the VG-8020; same mechanism as tgt_store_ref). Anything else is
; copied by str_set_at below.
; Evidence: probes/basic/basic_probe_litref.py.
let_ref:
                inc     hl
                inc     hl
                inc     hl                  ; HL = the target's descriptor (entry+3)
                push    hl                  ; [dest]
                ld      hl,(STRPTR)
                push    hl                  ; [dest][the RHS]
                call    desc_in_text        ; Z: the bytes are in the program text
                pop     hl                  ; HL = the RHS descriptor
                pop     de                  ; DE = the target's descriptor
                jr      nz,str_set_at       ; anywhere else -> a copy
                ld      bc,3
                ldir                        ; the target := the RHS descriptor itself
                ret
; --- str_set_at: DE = a target descriptor, (STRPTR) = the source -> a copy ---
; str_set_key's store (basic/vars.asm) without its lookup: the snapshot first, as
; there -- it keeps an RVDESC / array-element source a fixed, GC-rooted descriptor
; across sh_var_store's own heap_alloc (and its GC) -- then the shared tail
; ssk_store with DE = dest, HL = the snapshot, [SAVED_TEMPPT]. The target is an
; existing entry's descriptor, which neither a GC nor an array shift moves.
str_set_at:
                ld      hl,(TEMPPT)
                push    hl                  ; [SAVED_TEMPPT] -- str_set_key's exact restore
                push    de                  ; [dest] across the snapshot (CALSLT)
    IF CLEARPOOL
                call    str_snapshot_keep   ; HL = the source, as str_set_key takes it
    ELSE
                call    str_snapshot_to_temp
    ENDIF
                pop     de                  ; DE = dest              [SAVED_TEMPPT]
                jp      ssk_store           ; op 12, release the snapshot, return

; --- ary_let_ref: the array LET's twin ----------------------------
; in:  (STRPTR) = the RHS, (ARY_ADDR) = the element's descriptor. HL preserved.
; out: Z -- the element := the RHS descriptor itself, no heap body; NZ -- copy.
ary_let_ref:
                push    hl
                ld      hl,(STRPTR)
                call    desc_in_text
                jr      nz,alr_no
                ld      hl,(STRPTR)
                ld      de,(ARY_ADDR)
                ld      bc,3
                ldir
                xor     a
alr_no:
                pop     hl
                ret

; nodisk_dev -- on a diskless machine the cassette is the default device, and a
; drive name is `Bad file name` (measured on the VG-8020 with no disk).
;   in : HL = the staged name, past any device prefix the caller matched
;   out: NZ -- a disk is present: the caller's disk arm (HL unchanged);
;        Z  -- no disk, a device-less name: the caller's CASSETTE arm;
;        a name with a `:` anywhere (no disk) RAISES 56 and does not return.
; Evidence: probes/basic/basic_probe_nodiskverbs.py.
nodisk_dev:
                call    diskslot_test
                ret     nz
                jp      ndd_scan            ; scan lives in basic/main.asm
; pdf_baddrive -- a drive past B: -> ERR 62 `Bad drive name`.
pdf_baddrive:
                ld      a,62
                jp      raise_error

ctl_reset:
                ; Must survive being called before the sub ROM exists: `clear_vars`
                ; reaches it at init before `init_ext_roms` discovers the sub-ROM slot,
                ; and `call_strheap` there would take subrom_absent_error. So it
                ; dispatches raw and tolerates CF; interp.asm calls it again once the scan
                ; has run.
                ; CSP := 0 first: a pool that is not live must say so. strheap_varceil's
                ; min(varceil, CSP) stands down on a zero CSP and ctl_alloc's wrap test
                ; refuses every push; power-on RAM reads $FF, which would do neither
                ; (docs/valtyp-coldram-notes.md §1).
                ld      hl,0
                ld      (CSP),hl
                ; `cp 1`, not `or a`: SUBSLOT_OK is zeroed only inside init_ext_roms, so at
                ; cold boot it is power-on RAM ($FF) and subrom_call's own `or a` guard
                ; would let it through into a wild CALSLT. Testing for the value the scan
                ; writes makes garbage read as absent.
                ld      a,(SUBSLOT_OK)
                cp      1
                ret     nz                  ; not recorded yet -- CSP=0 stands
                ld      a,20                ; op 20 (CTL_RESET); SUBSLOT_OK = 1 above, so
                jp      sh_go               ; sh_go's absent-raise cannot fire

; --- penderr_set: first-error-wins, as a property of the write --------------
; (docs/spec-basic-penderr.md §4; docs/spec-basic-tmfp.md §2, measured on both references.)
; FPERR is the interpreter's single pending-error cell: a deferred fault records its
; code here and the statement boundary reports it. The reference raises eagerly, so
; of two faults pending in one statement the first is the one to report; zerobas
; cannot raise eagerly (eval has no mid-expression unwind), so the write itself is
; set-if-empty and no reader has to enforce it (`WIDTH (A$<5)+0*(1/0)` keeps its
; type-mismatch code against fp_div's later fault).
;
; in:  A = the deferred-error code (1..11, interp.asm's fperr_to_err domain).
; out: FPERR := A iff FPERR was still 0; otherwise the pending code is kept.
; Preserves every register AND THE FLAGS (the trailing `pop af` restores the
; caller's F, not the `or a` done here), so it is a drop-in for a bare
; `ld (FPERR),a`: sites that carry flags across the store (arrays.asm's
; ary_engine_call tail, str-engine's sct_ae_set `scf`) are unaffected.
penderr_set:
                push    af                  ; [the code + the CALLER's flags]
                call    fperr_test
                jr      nz,pes_pending      ; already pending: it came first, keep it
                pop     af                  ; A = the code again, F = the caller's
                ld      (FPERR),a
                ret
pes_pending:
                pop     af
                ret

; raise_now: A = an FPERR code -> raise it at once, but a code already pending wins
; (first-error-wins, as penderr_set); the immediate counterpart of `call penderr_set`.
; VALTYP ($F663) is what machine code in H.ERRO reads at the error: the type of
; whatever the reference last evaluated (8 after `/`, SQR / LOG and (-x)^frac; 3 after
; ASC(""); 2 after `\` and 0^-1). The entries above set it first: raise_now8
; (E = 8) and raise_now_t (E = the type).
; Evidence: scratchpad/herro_run2.out.
raise_now8:
                ld      e,8                 ; the double the reference leaves
raise_now_t:
                ld      hl,FACTYP
                ld      (hl),e              ; VALTYP as the reference has it
raise_now:
                call    penderr_set
                jp      fp_runtime_error

; ===========================================================================
; Shared low-region helpers. Page 1 reaches them by ordinary in-slot call (page 1 and
; the low region are the main ROM's co-mapped slot-0 pages). Not reachable from a
; page-0 sub-ROM tenant; every caller is main-ROM code.
; ===========================================================================

; --- heap_reset: reset the string heap + temp-descriptor stack to EMPTY -----
; FRETOP := MEMSIZ (heap_cells, basic/main.asm, also publishes MEMSIZ / FILTAB /
; NULBUF from the STKTOP sh_ctl_reset wrote; CLEARPOOL=0 keeps FRETOP :=
; min(HIMEM,TXTMAX)); TEMPPT := TEMPPOOL. Called by clear_vars (vars.asm) at
; init/NEW/RUN/CLEAR.
; It does not derive the pool boundary: that is computed sub-side as
; min(HIMEM,TXTMAX) - POOLSIZE from two published sysvars plus the size CLEAR
; recorded, which costs the low region nothing.
; Evidence: docs/spec-basic-clrfix.md (`CLEAR ,himem` is a Syntax error on the VG-8020 and the CF-3300).
; Clobbers A,B,C,H,L.
heap_reset:
    IF CLEARPOOL
                call    heap_cells          ; FRETOP := MEMSIZ, and the published layout cells
                                            ; (basic/main.asm)
    ELSE
                ld      hl,(HIMEM)
                ld      a,h
                or      l
                jr      z,hr_txtmax
                push    hl
                ld      bc,(TXTCEIL)        ; boot's ceiling, not the constant
                or      a
                sbc     hl,bc
                pop     hl
                jr      c,hr_have           ; HIMEM<TXTCEIL -> ceiling=HIMEM
hr_txtmax:
                ld      hl,(TXTCEIL)
hr_have:
                ld      (FRETOP),hl         ; HL = C, the ceiling
    ENDIF
                ld      hl,TEMPPOOL         ; empty pool: TEMPPT at its base
                ld      (TEMPPT),hl
                ret

; --- pu_deref_body: HL = a [len:1][ptr:2] descriptor address -> HL = its current
; body address (the ptr tail dereferenced). The shared "[len][ptr] -> bytes" reader
; for every page-1 string consumer (print_strval, PRINT USING string fields, LSET/RSET,
; CVI). Preserves every register except HL. Preserving A is load-bearing:
; ex_print_using's format copy keeps the format length in A across this call as the
; ldir count. See docs/spec-print-hash-using.md.
pu_deref_body:
                push    af                  ; keep the caller's A (the format length)
                inc     hl
                ld      a,(hl)              ; ptr-lo
                inc     hl
                ld      h,(hl)              ; ptr-hi
                ld      l,a                 ; HL = body
                pop     af
                ret

; --- mk_rvdesc: A = len, HL = body address -> RVDESC := [len][ptr(=body)]; out: HL =
; RVDESC. Wraps a fixed RAM buffer (STRSCR producers) as an rvalue descriptor. One
; shared RVDESC cell is safe only because each producer's value is consumed
; immediately (copied into a heap temp / a var's heap body) before the next string
; sub-expression reuses it. Preserves A; clobbers only the RVDESC cell + HL.
mk_rvdesc:
                ld      (RVDESC),a          ; RVDESC.len
                ld      (RVDESC+1),hl       ; RVDESC.ptr = body
                ld      hl,RVDESC
                ret

; --- strscr_desc: wrap the current STRSCR buffer as a [len][ptr] rvalue descriptor in
; RVDESC (len = (STRSCR), ptr = STRSCR+1). Used by every producer that fills STRSCR
; directly (MKI$/INPUT$/read_into_strscr callers). out: HL = RVDESC. Clobbers A.
strscr_desc:
                ld      a,(STRSCR)
                ld      hl,STRSCR+1
                jr      mk_rvdesc

; str_eval_plus (a leading `+` on a string operand) is in basic/main.asm.

; --- str_eval_lit: a '"'-quoted literal -> a [len][ptr] rvalue descriptor -----
; over the literal's bytes in place in the tokenised line (zero-copy: a literal is
; never mutated, and its ptr sits outside [FRETOP,C) so it is never a GC root).
; Entered with HL on the opening quote; advances HL past the closing quote.
; str_eval_one (strvar.asm) reaches it by jp; joins str_eval_ok on success.
; Clobbers A,B,DE,HL.
; Evidence: scratchpad/deepexpr_run.out.
str_eval_lit:
                inc     hl                  ; past the opening quote; HL = literal[0]
                push    hl                  ; save the literal start
                ld      b,0                 ; B = length so far (clamped to STRMAX=255)
sel_lp:
                ld      a,(hl)
                or      a
                jr      z,sel_close         ; unterminated -> stop (treat EOL as end)
                cp      '"'
                jr      z,sel_close_q
                ld      a,b
                cp      STRMAX
                jr      nc,sel_skip         ; full: stop counting (scan on to the quote)
                inc     b
sel_skip:
                inc     hl
                jr      sel_lp
sel_close_q:
                inc     hl                  ; past the closing quote
sel_close:
                ; HL = cursor past the operand
                ld      a,b                 ; A = length
                pop     de                  ; DE = literal start (RVDESC.ptr target)
                push    hl                  ; guard the advanced cursor
                ex      de,hl               ; HL = literal start (mk_rvdesc's body)
                call    mk_rvdesc           ; RVDESC := [len][ptr]; HL = RVDESC
                ; The canonical "publish HL as the result descriptor" tail, shared by
                ; `jp` from other sites. Every site arrives with HL = the descriptor and
                ; exactly one saved cursor on top of the stack, which sfi_done's `pop hl`
                ; takes; a site with a different depth would return to the wrong place.
str_pub_ok:
                ld      (STRPTR),hl
                jp      sfi_done            ; pop hl (cursor past the operand), then str_eval_ok

; --- print_strval: emit the [len][ptr] descriptor at STRPTR via pchar (screen or --
; file per PRDEST). print.asm / printusing reach it by in-slot call.
; Clobbers A, B, HL.
print_strval:
                ld      hl,(STRPTR)
                ld      b,(hl)              ; B = length
                ld      a,b
                or      a
                ret     z                   ; empty string -> nothing to print
                call    pu_deref_body       ; HL = body
psv_lp:
                ld      a,(hl)
                rst     $18                 ; screen or file (PRDEST); preserves all
                inc     hl
                djnz    psv_lp
                ret

; --- lpt_flush: end a partial PRINTER line -----------------------------------
; If the printer head is mid-line, send CR/LF and return it to column 0. Called from
; `repl` on every return to command level: a partial line is flushed there, not at the
; end of the statement (docs/lptverb-msx1-characterization.md §2.9: `LPRINT"A";` then
; a separate `PRINT LPOS(0)` reads 0, the same two on one line read 3).
;
; Calls LPTOUT directly, not pchar: `repl` clears PRDEST right afterwards and the
; flush must work whatever the last statement left behind.
lpt_flush:
                ld      a,(LPTPOS)
                or      a
                ret     z                   ; already at column 0 -> nothing to end
                ld      a,13
                call    LPTOUT
                ld      a,10
                call    LPTOUT
                xor     a
                ld      (LPTPOS),a
                ret

; --- curlin_pub / curlin_direct: publish CURLIN ($F41C), the reference's -----
; current-line cell. `curlin_pub` in: A = DIRECTF (1 direct / 0 program), from
; derive_directf; `curlin_direct` is the prompt's entry. CURLIN = $FFFF in direct
; mode, else the line number at CURLINE+2 (CURLINE points at the line's link field).
; Clobbers A, HL.
curlin_pub:
                or      a
                jr      nz,curlin_direct
                ld      hl,(CURLINE)
                inc     hl
                inc     hl                  ; -> the line number
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                jr      curlin_store
curlin_direct:
                ld      hl,$FFFF
curlin_store:
                ld      (CURLIN),hl
                ret
; skipsp_test -- skip spaces at (HL); A = the first non-space char, Z iff it is the terminator.
skipsp_test:
                call    skip_spaces
                or      a
                ret


; --- str_temp_alloc: A = length (0..255) -> push a temp-descriptor-stack ------
; entry owning a fresh heap body of that length. Thin glue for the tenant's TEMP_ALLOC
; op (the push+alloc is tenant-side, sub/strheap.asm she_temp_alloc /
; sh_temp_push_alloc). out: HL = the new temp-stack descriptor; DE = the heap body
; address to fill (0 if length 0). On any failure (temp-stack overflow -> FPERR=9
; "String formula too complex"; heap OOM -> FPERR=6 "Out of memory") sets FPERR and
; returns a neutralised len-0/ptr-0 entry instead of aborting: every str_eval() caller
; checks FPERR at the statement boundary, so the abort happens before any bad value is
; consumed (deferred-error discipline, as ev_f_empty). Clobbers A, DE, IX.
str_temp_alloc:
                ld      l,a                 ; blk+0 = the length
                ld      a,3
                call    sh_go_g             ; op 3 (TEMP_ALLOC): HL = the slot, DE = its
                                            ; body; A = ERR. Guarded gateway: a skip lands in the
                                            ; OOM arm below with HL = STR_EMPTY and DE = 0
                ret     z                   ; Z: ok
                cp      2
                jr      z,sta_overflow
                ld      a,FPERR_STROOM
                call    penderr_set         ; heap-OOM code (sysvars.inc)
                                            ; ERR 14 with the partition on, ERR 7 without.
                                            ; The tenant still hands back a valid (neutralised) slot in HL.
                jp      ret_de0
sta_overflow:
                ld      a,9
                call    penderr_set         ; "String formula too complex"
                ld      hl,STR_EMPTY        ; no slot reserved: STR_EMPTY is a safe, never-a-GC-root
                                            ; fallback
                jp      ret_de0

; --- str_snapshot_to_temp: STRPTR -> some source descriptor (anywhere) -----
; push a new temp-stack entry owning a fresh heap-copied body, and repoint STRPTR at
; it: the general way to snapshot an rvalue so it survives a later alloc/GC and a
; shared scratch (STRSCR) cannot be clobbered by the next sub-expression. out: HL =
; temp, STRPTR = temp. Thin glue for the tenant's SNAPSHOT op. Clobbers A, DE, IX.
    IF CLEARPOOL
; --- str_snapshot_keep: the same primitive, but a source that is already a -----
; temp-stack entry is returned as-is instead of copied. Used only by basic/vars.asm
; str_set_key, whose snapshot exists to keep an array-element or RVDESC descriptor from
; going stale across the target alloc's region shift + collision GC; a temp entry
; (fixed address, enumerated GC root) is never exposed to either, and copying it would
; charge the user's pool twice.
str_snapshot_keep:
                ; A source that is already a temp entry is answered here, without the
                ; sub-ROM crossing: a range test against [TEMPPOOL, TEMPBASE) (as
                ; sub/strheap.asm sh_hl_is_temp). Out as op 16's as-is arm: HL = the
                ; source (= STRPTR, republished), A = 0, Z set.
                ; Evidence: scratchpad/concatlit_trace.out.
                ld      hl,(STRPTR)
                ld      de,TEMPPOOL
                or      a
                sbc     hl,de
                jr      c,ssk_cross         ; below the pool
                ld      hl,(STRPTR)
                ld      de,TEMPBASE
                or      a
                sbc     hl,de
                jr      nc,ssk_cross        ; at / above its end
                ld      hl,(STRPTR)
                xor     a                   ; ERR 0, Z
                ret
ssk_cross:
                ld      a,16                ; op = 16 (SNAPSHOT-UNLESS-TEMP)
                jr      sst_op
    ENDIF
; --- str_snapshot_arg: what a string function's first argument should use ------
; LEFT$/RIGHT$/MID$ snapshot their source and truncate it in place, so they need an
; owned body; a source that is already an owned temp is one, and copying it would
; charge the pool twice (see str_snapshot_keep). An alias rather than an IF at each
; call site: the non-CLEARPOOL build has no str_snapshot_keep to call.
    IF CLEARPOOL
str_snapshot_arg equ str_snapshot_keep
    ELSE
str_snapshot_arg equ str_snapshot_to_temp
    ENDIF
; --- str_snapshot_slice: LEFT$/RIGHT$/MID$'s source only ----------------------
; op 21 keeps a SCALAR variable as-is (the slice then allocates just its result,
; sub/strheap.asm she_slice_new) and otherwise is op 16. Concat and compare keep
; str_snapshot_arg.
    IF CLEARPOOL
str_snapshot_slice:
                ld      a,21                ; op = 21 (a slice's source)
                jr      sst_op
    ELSE
str_snapshot_slice equ str_snapshot_to_temp
    ENDIF

str_snapshot_to_temp:
                ld      a,4                 ; op = 4 (SNAPSHOT)
sst_op:
                ld      hl,(STRPTR)         ; source descriptor address (stable)
                call    sh_go_g             ; HL = the owned slot, A = ERR. Guarded gateway:
                                            ; below, never the source
sst_tail:                                   ; shx_finish is this decision (alias)
                jr      z,sst_ok
                cp      2
                jr      z,sst_overflow
                ld      a,FPERR_STROOM
                call    penderr_set         ; heap OOM (sysvars.inc)
                ; ...and falls through sst_ok into sh_publish
sst_ok:
                ; The canonical "publish SH_PTR as the result" tail. Reached by
                ; fallthrough (also from the heap-OOM arm above) and by jp from the
                ; string-space-overflow arm, which differs only in the `penderr_set` it
                ; runs first.
sh_publish:                                 ; HL = the result descriptor (sh_go's)
                ld      (STRPTR),hl
                ret
sst_overflow:
                ld      a,9
                call    penderr_set         ; "String formula too complex"
                ld      hl,STR_EMPTY
                ld      (STRPTR),hl
                ret

; ===========================================================================
; Concat spine (§7): a running-accumulator fold. Operand 1 becomes an owned temp R;
; each later operand is appended onto R in place (sub-ROM op 2, sh_append). Each operand
; is fully evaluated and appended before the next, so an operand whose own evaluation
; pushes temps (a function operand such as STR$(7), or the nested case
; "A"+MID$("XY"+"Z",1,2)+"B") breaks nothing. R is a per-expression temp, so there is
; no shared accumulator and the spine is re-entrant
; (docs/spec-basic-string-concat-nesting-fix.md).
; ===========================================================================

; --- str_concat_tail: fold trailing `+ operand` terms into R ---
; Entered by str_eval (basic/strvar.asm) after operand 1: HL = cursor just past
; it, STRPTR -> its descriptor, VALTYP = 1. If the next non-space token is '+',
; operand 1 becomes an owned temp R and each `+ operand` is appended onto R in
; place; the result is R. Otherwise STRPTR stays at operand 1 (a single operand
; is the zero-copy path).
; out: STRPTR -> result, VALTYP = 1, HL past the whole expression, CF set; CF
; clear if a trailing operand is malformed. Clobbers A, BC, DE, HL, IX.
str_concat_tail:
                push    hl                  ; save cursor (operand-1 end)
                call    skip_spaces         ; HL -> next non-space
                cp      PLUS_TOKEN          ; '+' ($F1) ?
                jr      z,sct_go
                pop     hl                  ; no concat -> restore exact cursor
                scf
                ret
sct_go:
                pop     bc                  ; HL already @ '+' (skip_spaces result)
                ld      c,2
                push    bc                  ; [op]: the first `+` is op 2 (APPEND),
                                            ; every later one SH_OP_APPEND2
                push    hl                  ; save cursor (@ '+')
                call    str_alias_or_snap   ; operand 1 -> owned temp R; HL=R, STRPTR=R
                                            ; A program-text literal is an alias slot
                                            ; with no body (basic/program.asm). R must
                                            ; be a temp modified in place, never a var
                                            ; slot; an op1 that is already a temp is
                                            ; owned by this expression alone and is R.
                                            ; Evidence: scratchpad/tempst_probe.py.
                ex      (sp),hl             ; [R]; HL = cursor (@ '+')
sct_loop:
                rst    $10                ; past the '+'
                call    str_eval_one        ; STRPTR -> operand, HL = ADVANCED cursor, CF
                jr      nc,sct_err2         ; malformed operand -> clean [R]
                push    hl                  ; [R][cursor past the operand]
                ; append R += operand(STRPTR), in place
                pop     bc                  ; BC = advanced cursor   [R]
                pop     de                  ; DE = R (the stable temp slot, modified
                push    de                  ; in place)              [R]
                push    bc                  ; [R][cursor]
                ld      hl,4
                add     hl,sp
                ld      a,(hl)              ; A = [op]          [op][R][cursor]
                ld      (hl),SH_OP_APPEND2  ; the next `+` is a later step
                call    sct_op              ; sct_op: basic/catalias.asm (page 1): BC := R,
                                            ; a variable slot resolved, then sh_go_g
                                            ; with HL = the operand: op 2 / 22 (APPEND),
                                            ; A = ERR. A skip's 6 maps to STRLONG below
                                            ; and loses to the 7 already pending; R is
                                            ; untouched
                jr      nz,sct_append_err   ; heap OOM / overflow -> [R][cursor]
sct_cont:
                pop     hl                  ; HL = cursor            [R]
                call    skip_spaces
                cp      PLUS_TOKEN
                jr      z,sct_loop          ; another '+': HL @ '+', [R] on stack
                ; no more terms -> result = R
                pop     de                  ; DE = R                 [op]
                pop     bc                  ; [ ]
                ex      de,hl               ; HL = R, DE = cursor
                ld      (STRPTR),hl         ; STRPTR = R (the result)
                ex      de,hl               ; HL = cursor
                scf
                ret
sct_err2:
                ; A '+' committed this expression to concatenation and the operand
                ; is not a string form. Never decline: the driver's numeric re-drive
                ; would evaluate the operand zero times. Like the single-pass
                ; reference (measured on both references):
                ;   * operand slot ended (EOL/':') -> Missing operand, ERR 24;
                ;   * otherwise evaluate the operand once (its own fault lands in
                ;     FPERR first), then arm type mismatch through penderr_set,
                ;     whose first-error-wins keeps the operand's code. FPERR is
                ;     what ems_print checks before emitting the item, so
                ;     `PRINT "AB"+5` raises without leaking `AB`;
                ;   * return CF=1 with R (the partial result) as the value, so the
                ;     driver never re-drives.
                ; Evidence: scratchpad/cattrail_probe.py.
                ld      a,(hl)              ; decline left HL at the operand start
                or      a
                jr      z,se2_miss          ; `A$+` at end of line
                cp      COLON
                jr      z,se2_miss          ; `A$+:...`
                call    eval                ; the one evaluation; HL advances past the operand
                                            ; ([R] stays under eval's own frame)
                ld      a,10                ; type mismatch, unless the operand's
                jr      se2_arm             ; own fault already holds FPERR
se2_miss:
                ld      a,FPERR_MISSOP      ; ERR 24
se2_arm:
                call    penderr_set         ; first-error-wins
                pop     de                  ; DE = R                 [op]
                pop     bc                  ; [ ]
                jp      se2_fin             ; basic/catalias.asm: STRPTR := R (an unresolved
                                            ; variable slot made "" first), CF set -- the
                                            ; partial result IS the value, no re-drive
sct_append_err:
                ; SH_ERR = 1 (heap OOM), 2 (temp overflow) or 3 (combined length
                ; over STRMAX). Result = R (the partial accumulator, still valid:
                ; sh_append raises the length case before it touches R or the
                ; heap); set FPERR so the statement-boundary check aborts before
                ; the value is consumed.
                ; Rejoins the fold instead of returning: HL is just past the
                ; failed operand, so a `+ term` still to its right must be consumed
                ; or the caller would re-drive it numerically and report Type
                ; mismatch. penderr_set is first-error-wins, so the remaining terms
                ; may fail again without changing the report; sct_cont publishes R
                ; and the final cursor.
                cp      2                   ; A = ERR (sh_go's); `ld` does not touch flags, so both
                                            ; branches below read THIS compare
                ld      a,FPERR_STROOM      ; SH_ERR=1 -> heap OOM (sysvars.inc)
                jr      c,sct_ae_set
                ld      a,9                 ; SH_ERR=2 -> "String formula too complex"
                jr      z,sct_ae_set
                ld      a,FPERR_STRLONG     ; SH_ERR=3 -> ERR 15 "String too long"
sct_ae_set:
                call    penderr_set
                jr      sct_cont            ; consume whatever is still pending

; ===========================================================================
; The core string VERBS (repack build only): LEN/ASC/VAL (string->number) and
; CHR$/STR$/LEFT$/RIGHT$/MID$ (->string). Their keyword tokens are crunched and
; LIST-detokenised via kwtable.inc; these are the handlers.
;
; Clean-room: original code. The verb semantics (1-based MID$, LEFT$/RIGHT$
; head/tail clamps, ASC "" = error, VAL's leading-parse, STR$'s leading blank for
; non-negatives) are from the public MSX-BASIC language reference; CHR$'s 0..255
; domain and VAL's float parse follow the reference as measured. Results transit
; the heap-backed temp-descriptor stack, zerobas's own design. No disassembly.
; ===========================================================================

; --- helpers ---------------------------------------------------------------

; str_temp_slice: in the temp descriptor at BC, keep E bytes starting at offset D
; (0-based) of its current body, moved to the front of the same body (already
; uniquely owned, so no realloc), and set the descriptor's length to E. Used by
; LEFT$ (start 0), RIGHT$ and MID$. The caller has validated start+count <= length
; and count <= STRMAX.
; in: BC = temp descriptor address, D = start, E = count. Clobbers A, BC, DE, HL, IX.
; Glue to the string-heap tenant's SLICE op (sub/strheap.asm she_slice).
str_temp_slice:
                ld      h,b
                ld      l,c                 ; HL = the temp descriptor (blk+2)
                ld      c,d
                ld      b,e
                push    bc                  ; blk+10 = start, blk+11 = count
                ld      a,5
                call    sh_go_g             ; op 5 (SLICE); a skip leaves the temp unsliced
                                            ; and valid; the pushed word is ours to pop either way
                pop     bc
                ret

; --- LEN/ASC/VAL: string-argument functions in the NUMERIC evaluator -------
; Reached from ev_f_ff (basic/expr.asm) via `jp ev_ff_strnum` on an unrecognised
; $FF selector. Entered with IX on the selector byte. Each returns its numeric
; result in DE (the factor convention), IX advanced past the call.
ev_ff_strnum:
                cp      LEN_TOKEN           ; $92 -> LEN(a$)
                jr      z,ev_ff_len
                cp      ASC_TOKEN           ; $95 -> ASC(a$)
                jr      z,ev_ff_asc
                cp      VAL_TOKEN           ; $94 -> VAL(a$)
                jr      z,ev_ff_val
                ; A $FF string-only token (LEFT$/RIGHT$/MID$ ...) where a numeric
                ; factor is required. The fault is deferred, and the argument is
                ; evaluated first: the reference reports what the argument raises,
                ; and only a clean expression is a type mismatch
                ; (`PRINT LEFT$(0*(1/0)+1)` is Division by zero; docs/spec-basic-lefttm.md). ev_f_defer is
                ; first-error-wins, so the argument's own fault keeps the answer;
                ; arming the mismatch before evaluating would block it.
                call    ixsp_paren
                jr      nz,evff_strnum_tm   ; malformed: no argument to evaluate
                inc     ix
                call    ev_e                ; the argument, numerically -- it arms its
                                            ; OWN fault first if it has one
evff_strnum_tm:
                ld      e,FPERR_TYPEMM      ; -> ERR 13, unless the argument beat us
                jp      ev_f_defer

; ev_str_arg: parse "( <string-expr> )" from the IX token stream, leaving STRPTR ->
; the argument's descriptor and IX past ')'. Mirrors ev_ff_cvi's IX<->HL bridge.
; On a syntax/type error it does not return (deferred factor error). Entered with
; IX on the selector byte.
ev_str_arg:
                call    ixsp_open
                ; Empty argument (LEN()/ASC()/VAL(), or a trailing ','): the
                ; missing-operand syntax error, via ev_f_empty so FPERR=4 is set on
                ; THIS eval and the driver's check_expr_errors aborts before a stale
                ; STRPTR is read (docs/spec-basic-empty-expr-syntax-error.md).
                cp      ')'
                jr      z,esa_empty         ; Z still set: the jp below takes it
                cp      ','
esa_empty:
                jp      z,ev_f_empty
                call    str_eval_ix            ; STRPTR -> desc; HL advanced; CF=ok
                ; A non-string argument (LEN(5), or a nested malformed string fn
                ; whose str_eval exited NC) is a type mismatch, deferred after
                ; evaluating the operand (esa_tmm).
                jr      nc,esa_tmm          ; non-string: esa_tmm
                push    hl
                pop     ix                  ; IX = cursor past the string operand
                call    evsp_close
                inc     ix
                jp      esa_release_int     ; pop the consumed arg temp, then
                                            ; flt_int_result: LEN/ASC/VAL return ints
                                            ; even when a float is nested in the string
                                            ; arg (clobbers A only, then ret to the
                                            ; caller)
; --- a non-string argument is a type mismatch, but the operand's own fault outranks it ---
; (docs/spec-basic-strtm.md.)
; Evaluate the operand first, then defer: ev_f_defer is first-error-wins, so a
; fault the operand raises (`LEN(0*(1/0)+1)` is Division by zero) keeps the
; answer. There is no double evaluation: ev_str_arg is already on the numeric
; evaluator's path, so nothing re-drives the operand afterwards.
; HL is the cursor, still on the operand; `eval` takes it there and preserves IX.
esa_tmm:
                call    eval                ; the operand, numerically -- it arms its
                                            ; OWN fault first if it has one
                jp      ev_f_tmm            ; -> ERR 13, unless the operand beat us
ev_ff_len:
                call    ev_str_arg          ; STRPTR -> desc
                ld      hl,(STRPTR)
                ld      e,(hl)              ; DE = descriptor length byte
                ld      d,0
                ret
ev_ff_asc:
                call    ev_str_arg
                ld      hl,(STRPTR)
                ld      a,(hl)              ; length
                or      a
                jr      z,asc_empty         ; ASC("") -> Illegal function call, at once
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = ptr (the body address)
                ld      a,(de)              ; first byte of the body
                jp      ev_ret_e            ; DE = A (0..255)
asc_empty:
                ld      a,3                 ; FPERR 3, and VALTYP 3 (a string was the
                ld      e,a                 ; last thing evaluated)
                jp      raise_now_t
; `&B` binary literal. Both references crunch `&B101` as typed characters (no
; token; basic/PROVENANCE.md "&O / &B") and read them when the line runs: the number stops at the first byte
; that is not 0/1 (`PRINT &B12` prints 1 and 2), a bare `&B` is 0, and a
; seventeenth significant digit is Overflow. `&` + anything else takes the
; existing path.
; Evidence: scratchpad/ampb_run2.out.
evnl_amp:
                ld      a,(ix+1)
                cp      'B'                 ; (the crunch uppercases `&b`)
                jp      nz,evnl_miss        ; not &B: the existing path (expr.asm)
                inc     ix                  ; on the B
                ld      de,0
evnl_blp:
                inc     ix
                ld      a,(ix+0)
                sub     '0'
                cp      2
                ret     nc                  ; DE = the value, IX past the digits
                ex      de,hl
                add     hl,hl               ; a 1 shifted out of bit 15 ->
                ex      de,hl
                jr      c,evnl_bovf         ; Overflow, as on the VG-8020
                or      e
                ld      e,a
                jr      evnl_blp
evnl_bovf:
                ld      a,1                 ; Overflow at once, VALTYP 8 as on the
                jp      raise_now8          ; VG-8020
ev_ff_val:
                call    ev_str_arg          ; STRPTR -> the string-arg descriptor;
                                            ; IX advanced past ')'
                ; VAL's leading-number parse (floats included) runs in the sub-ROM
                ; tenant: sub/strheap.asm sh_val_parse, op 13, a pure-RAM parse of
                ; (STRPTR)'s body.
                ld      a,13                ; op 13 (VAL_PARSE)
                push    ix                  ; the CALSLT in sh_go clobbers IX -- guard
                call    sh_go_g             ; the token cursor ev_f needs back. A = ERR,
                                            ; (a skip's A = 6 -> E = 4 below, which loses
                                            ; to the 7 already pending)
                pop     ix                  ; DE = the int, C = the type
                ; The base-literal scan can refuse, which VAL's usual "never raises,
                ; returns 0" does not cover: `VAL("&")` and `VAL("&17")` are Syntax
                ; error, `VAL("&H1FFFF")` is Overflow, on both references. SH_ERR 4 -> FPERR 4 (syntax,
                ; deferred through ev_f_empty), 5 -> FPERR 1 (overflow -> ERR 6,
                ; raised at once).
                jr      nz,evv_refuse       ; (`pop ix` kept sh_go's flags)
                ; Type 0: the answer is the integer in DE; otherwise the FACTYP (4/8)
                ; of a value the tenant has already placed in FAC. The float arm ends
                ; where a float literal's does (ev_f_float's tail), so every int
                ; consumer keeps working.
                ld      a,c
                or      a
                jp      nz,flt_to_int16     ; DE = the rounded int16; FAC/FACTYP stand
                ret                         ; DE = the parsed integer value
evv_refuse:
                cp      5                   ; SH_ERR 4 -> syntax error, at once
                jp      nz,ev_f_empty       ; SH_ERR 4 -> syntax error, deferred
                ld      a,1                 ; SH_ERR 5 -> overflow, at once as on the
                jp      raise_now           ; VG-8020

; --- str_arg_snap: evaluate a string argument and own it ---
; LEFT$, RIGHT$ and MID$ evaluate the source expression, decline if it is not a
; string, then snapshot it into a temp we own before the count argument is
; evaluated (that evaluation can push temps of its own).
;   in:  HL = cursor at the source expression.
;   out: STRPTR -> an owned temp, HL = the cursor just past the expression.
; The decline is a known divergence, left alone: `LEFT$(5,2)` answers ERR 2 where
; both references answer ERR 13, because str_eval_no declines and the evaluator
; re-drives the whole thing numerically. Neither a direct `jp type_mismatch_error`
; (it overrides a pending fault) nor a deferred type_mismatch_set here works: the
; argument has not been evaluated yet, so the mismatch would arm first and
; first-error-wins would block the real fault the numeric re-drive raises
; (`Q2$=LEFT$(0*(1/0)+1)`). The reference evaluates the expression and reports
; what it raises; only a clean expression is a type mismatch. Fixing that is a
; change to what happens after the decline.
str_arg_snap:
                call    str_eval            ; STRPTR -> source; HL advanced; CF=ok
                jr      nc,sas_decline
                push    hl                  ; save the cursor across the snapshot
                call    str_snapshot_slice  ; STRPTR -> an OWNED temp, or a kept
                                            ; SCALAR; HL = it
                pop     hl
                ret
sas_decline:
                ; The decline must leave the VERB. Behind a `call`, str_eval_no's
                ; `ret` would land back inside the verb and the verb would carry on,
                ; so discard our own return address and str_arg_open's (the decline
                ; is two frames deep) and return CF clear from the verb's frame.
                ; Correct only while str_arg_snap has exactly one caller
                ; (str_arg_open). A decline is observable: the caller retries the
                ; operand numerically (`LEFT$(5,2)` -> ERR 13).
                ; Evidence: scratchpad/argopen_knives.py.
                pop     af                  ; discard str_arg_snap's return address
                pop     af                  ; ...and str_arg_open's
                or      a                   ; = str_eval_no inlined: declines out of
                ret                         ; the VERB, as before (CF clear)

; --- CHR$/STR$/LEFT$/RIGHT$/MID$: string-VALUED $FF functions ---------------
; Reached from str_eval_maybe_mki (basic/strvar.asm) via `jp str_func_ff` on a
; non-MKI$ $FF token (repack build only). Entered with HL on the selector byte,
; A = that byte, in a string context. On success each pushes its result as a new
; temp-descriptor entry, points STRPTR at it, and joins str_eval_ok (VALTYP=1, CF
; set, HL past the call). A malformed call or a non-string $FF token falls to
; str_eval_no (CF clear): "not a string operand" (an error, or in the
; numeric/PRINT path a retry as a numeric factor).
str_func_ff:                                ; A = (HL): the sole caller's cp chain
                                            ; (str_eval_maybe_mki) leaves it there
                cp      CHRD_TOKEN          ; $96 -> CHR$
                jr      z,str_fn_chr
                cp      STRD_TOKEN          ; $93 -> STR$
                jr      z,str_fn_str
                cp      LEFTD_TOKEN         ; $81 -> LEFT$
                jp      z,str_fn_left
                cp      RIGHTD_TOKEN        ; $82 -> RIGHT$
                jp      z,str_fn_right
                cp      MIDD_TOKEN          ; $83 -> MID$
                jp      z,str_fn_mid
                cp      HEXD_TOKEN          ; $9B -> HEX$
                jp      z,str_fn_hex
                cp      OCTD_TOKEN          ; $9A -> OCT$
                jp      z,str_fn_oct
                cp      BIND_TOKEN          ; $9D -> BIN$
                jp      z,str_fn_bin
                cp      SPACED_TOKEN        ; $99 -> SPACE$
                jp      z,str_fn_space
                dec     hl                  ; restore HL to the $FF prefix
                or      a                   ; = str_eval_no inlined: CF clear -> not a
                ret                         ; string operand (A = token, NZ, as before)

; CHR$(n): a 1-byte string of the character code n, 0..255; eval_byte_arg raises
; Illegal function call outside that (Overflow for 32768). The reference
; truncates toward zero before checking, so CHR$(255.9) and CHR$(-0.5) are legal.
str_fn_chr:
                call    inc_skip_paren     ; past the name and any spaces before '(' (both references)
                jr      nz,str_arg_empty
                inc     hl
                call    eval_byte_arg       ; DE = n, 0..255 (or aborts); HL advanced
                ld      a,(hl)
                cp      ')'
                jr      nz,str_arg_empty
                inc     hl                  ; HL past ')'
                push    hl                  ; guard cursor across the temp write
                ld      l,1                 ; length 1 (the FILL op, as SPACE$ /
                                            ; STRING$); E = the char = the fill byte
                ld      a,8                 ; op = 8 (FILL)
                jp      shx_op_tail         ; drives it, publishes

; STR$(n): the decimal text of n, with a leading blank for non-negative n; the '-'
; of a negative is emitted by pu_fmt_int (NUMBUF = "[-]digits",0, B = digit
; count), reusing print.asm's div10.
str_fn_str:
                call    inc_skip_paren     ; past the name and any spaces before '('
                jr      nz,str_arg_empty
                call    inc_eval            ; DE = n
                ld      a,(hl)
                cp      ')'
                jr      nz,str_arg_empty
                inc     hl                  ; HL past ')'
                push    hl                  ; guard cursor                       [CURSOR]
                ; An integer argument is formatted with pu_fmt_int; a float takes
                ; the flt_fmt arm below.
                ; Evidence: scratchpad/strflt_probe.py.
                call    factyp_is2         ; dispatch after eval, as print.asm's exp_num
                jr      nz,sfs_float
                ld      a,d                 ; C = leading-space count: CF = n's sign,
                rlca                        ; sbc a,a = $FF (negative) / 0, and inc
                sbc     a,a                 ; -> 0 (negative: no leading space) or
                inc     a                   ; 1 (non-negative: one)
                ld      c,a
                call    pu_fmt_int          ; NUMBUF="[-]digits",0; B=digit count; C preserved;
                                            ; DE = NUMBUF (its pfi_done): the source text
                push    de                  ; guard the SOURCE               [CURSOR][SRC]
                jr      sfs_build
                ; --- the float arm: flt_fmt's text minus PRINT's trailing space.
                ; That space is the whole difference between PRINT and STR$
                ; (`LEN(STR$(1.5))` = 4, `LEN(STR$(0))` = 2). The leading
                ; space/sign stays, because flt_fmt writes it and both references
                ; keep it; hence C is 0 on this arm.
sfs_float:
                call    flt_fmt             ; HL = FOUTBUF, NUL-terminated
                push    hl                  ; guard the SOURCE               [CURSOR][SRC]
                ld      bc,$FF00            ; B = 255 -> length INCLUDING the trailing
sfs_flen:                                   ;    space (first `inc b` makes it 0); C = 0:
                inc     b                   ;    the text carries its own sign/space
                ld      a,(hl)
                inc     hl
                or      a
                jr      nz,sfs_flen
                dec     b                   ; drop it
sfs_build:                                  ; SOURCE pushed, B = length, C = leading spaces
                ld      a,c
                add     a,b                 ; total length
                push    bc                  ; guard B(len),C(leadspace)  [CURSOR][SRC][BC]
                call    str_temp_alloc      ; A=total -> HL=temp desc, DE=body (or 0)
                pop     bc                  ; B=len, C=leadspace             [CURSOR][SRC]
                ex      (sp),hl             ; HL = source; temp desc guarded [CURSOR][TDESC]
                ld      a,d
                or      e
                jr      z,sfs_finish        ; failure -> DE=0, nothing to fill
                ld      a,c
                or      a
                jr      z,sfs_cp
                ld      a,' '
                ld      (de),a
                inc     de
sfs_cp:
                ld      a,(hl)
                ld      (de),a
                inc     hl
                inc     de
                djnz    sfs_cp              ; B = source length (>=1)
sfs_finish:
                pop     hl                  ; HL = temp desc addr                    [CURSOR]
                                            ; restore cursor                            [ ]
                jp      str_pub_ok

; str_arg_empty: an empty first argument of a string function (LEFT$()/RIGHT$()/
; MID$(), or a leading ','), or any other malformed call. Raises the deferred
; syntax error like ev_f's ')'/',' gate, then takes the ordinary str_eval_no
; "not a string operand" exit; the PRINT/LET driver's FPERR check then aborts the
; statement. The write goes through penderr_set (first-error-wins), so a pending
; Division by zero is not overwritten. Known gap: after a string-compare mismatch
; the cursor does not land on the closing `)`, which is what sends `HEX$(...)`
; down this exit (docs/spec-basic-penderr.md section 8; docs/spec-basic-tmfp.md §8, defect 2).
str_arg_empty:
                ld      a,4
str_arg_err:                                ; A = the code: STRING$'s empty x$ (3) joins
                call    penderr_set
                or      a                   ; = str_eval_no inlined: CF clear,
                ret                         ; not a string operand
; --- str_arg_open: the prologue LEFT$ / RIGHT$ / MID$ share ---
; The `(` test, both empty-argument tests, str_arg_snap, the `,` test and the temp
; address capture. What follows differs: LEFT$/RIGHT$ evaluate a 0-based count
; (eval_byte_arg), MID$ a 1-based position (eval_pos_arg).
;   in:  HL = cursor ON the function's selector byte.
;   out: CF set: BC = the owned temp's descriptor address, STRPTR -> it, HL =
;        cursor just past the ','. CF clear: malformed call.
; A malformed call does not bail from here: str_arg_empty ends in a decline out of
; the verb, which behind a `call` would run one frame deeper and land back inside
; this helper. So this returns CF clear and each caller does its own
; `jp/jr nc,str_arg_empty` at the verb's frame depth. (A `pop af` bail would be
; unobservable: its only outcome is a deferred error, whose report resets SP.)
; Each level first asks stk_room (basic/main.asm; stk_guard's threshold,
; non-dropping): a source nest such as LEFT$(LEFT$(... (Out of memory on the VG-8020) recurses through here
; (str_arg_snap -> str_eval -> str_eval_one -> str_func_ff), 8 B per level, and the
; count argument's guarded `eval` runs only after the inner level returns. A
; refusal is the malformed-call exit: CF clear -> FPERR 4, which loses to the
; deferred 6 from stk_room (first-error-wins).
str_arg_open:
                call    stk_room            ; room for one more level?
                ret     nc                  ; no -> ERR 7 deferred, CF clear: malformed
                call    inc_skip_paren     ; past the name and any spaces before '('
                jr      nz,sao_empty
                rst     $10                 ; past '(' and any spaces (both references); A = the byte.
                                            ; Empty first arg -> deferred syntax error
                                            ; Evidence: scratchpad/argspace_run.out.
                cp      ')'
                ret     z                   ; Z from an equal cp => CF clear: malformed
                cp      ','
                ret     z                   ; (same: CF clear)
                call    str_arg_snap        ; STRPTR -> an OWNED temp; HL = cursor
                call    skip_comma          ; Z iff ','; skips spaces first
                jr      nz,sao_empty
    IF BASICINT_PINS
                jr      sao_comma           ; over $2F08
; $2F08, MS-BASIC's move into DAC, which a disk ROM calls directly (the NMS 1200's CVI / CVS / CVD, after
; FRESTR): VALTYP bytes from (HL) into DAC, at DAC+2 for VALTYP 2 or 3 and at DAC for 4 or 8. Measured on
; the reference: out HL and DE past the bytes, B = 0, C kept, A the last byte
; (scratchpad/mathpack_bb.py, scratchpad/AE_nmscalbas_ref.out).
                ds      $2F08 - $, $00
ms_movfm:                                   ; $2F08
                ex      de,hl               ; DE = the source
                ld      hl,DAC
                ld      a,(VALTYP_PUB)
                cp      4
                jr      nc,mvf_copy         ; a single or a double: the whole DAC
                inc     hl
                inc     hl                  ; an integer or a descriptor: DAC+2
mvf_copy:
                ld      b,a
mvf_lp:
                ld      a,(de)
                ld      (hl),a
                inc     de
                inc     hl
                djnz    mvf_lp
                ret
sao_comma:
    ENDIF
                inc     hl
                ld      bc,(STRPTR)         ; BC = temp addr (ld rr,(nn) leaves flags)
                scf                         ; CF set = a well-formed call
                ret
sao_empty:
                or      a                   ; CF clear -> the caller raises, in ITS frame
                ret

; LEFT$(a$,n): the first min(n,len) bytes. Snapshot the source into an owned
; temp, then truncate in place.
str_fn_left:
                call    str_arg_open        ; BC = temp addr; HL past the ','
                jr      nc,str_arg_empty    ; malformed -> raise HERE, not one frame in
                push    bc                  ; save it across the numeric eval
                call    eval_byte_arg       ; DE = n, 0..255 (or aborts)
                pop     bc                  ; BC = temp addr
                ld      a,(hl)
                cp      ')'
                jr      nz,str_arg_empty
                inc     hl                  ; HL = cursor past ')'
                push    hl                  ; save cursor
                call    str_lr_count        ; BC = temp (kept), E = count; D = 0 still
                                            ; (eval_byte_arg's high byte) = the start
                ; The slice-into-a-temp-and-publish tail shared by LEFT$, RIGHT$
                ; and MID$. Contract: BC = the source temp, D = start, E = count,
                ; one saved cursor on the stack.
str_slice_done:
                call    str_temp_slice
                jp      sfi_done            ; pop hl (restore cursor), then str_eval_ok

; RIGHT$(a$,n): the last min(n,len) bytes. Snapshot, then slice from (len-count).
str_fn_right:
                call    str_arg_open        ; BC = temp addr; HL past the ','
                jr      nc,str_arg_empty    ; malformed -> raise HERE, not one frame in
                push    bc
                call    eval_byte_arg       ; DE = n, 0..255 (or aborts)
                pop     bc
                ld      a,(hl)
                cp      ')'
                jr      nz,str_arg_empty
                inc     hl
                push    hl
                call    str_lr_count        ; BC = temp (kept), E = count, A = templen
                sub     e                   ; A = start = templen - count
                ld      d,a                 ; D = start
                jr      str_slice_done      ; slice and publish

; str_lr_count: the clamp LEFT$ and RIGHT$ share.
;   in : BC = the temp copy [len][bytes], E = n (the requested count; D = 0,
;        eval_byte_arg's, is not read)
;   out: (STRPTR) = temp, E = min(templen, n), A = templen. BC, D, HL kept.
; Only this middle span is shared: the prefix before it is identical, but its
; `jr nc/nz,str_arg_empty` exits reach str_eval_no, a deferred error that returns
; to the evaluator, so a helper's return address (or a selector flag parked on the
; stack) would be left under it. This span starts after both sites' own `push hl`
; and has no exit, so a call is exact.
; Evidence: scratchpad/ngram_sweep.py.
; (str_lr_count itself sits below MID$, past MAKINT at $2F99.)

; MID$(a$,p[,n]): count bytes from 1-based position p (or to end if n omitted).
; p is 1..255 (eval_pos_arg raises on 0); p>len yields "". Snapshot, then slice.
str_fn_mid:
                call    str_arg_open        ; BC = temp addr; HL past the ','
                jr      nc,str_arg_empty    ; malformed -> raise HERE, not one frame in
                push    bc                  ; [temp]
                call    eval_pos_arg        ; DE = p, 1..255 (or aborts). p is the
                                            ; family's one 1-based argument:
                                            ; MID$("abc",0) raises where 255 does not.
                push    de                  ; [temp][p]
                call    skip_comma          ; Z iff ','; skips spaces first
                ld      e,$FF               ; n omitted -> 255 >= any avail (<= 255);
                jr      nz,sfm_close        ; (ld keeps skip_comma's Z) -- only a REAL
                                            ; n goes through eval_byte_arg's check
                inc     hl
                call    eval_byte_arg       ; E = n, 0..255 (or aborts)
sfm_close:
                ld      a,(hl)
                cp      ')'
                jr      nz,sfm_reject2      ; unbalance-safe: pop [temp][p] first
                inc     hl                  ; HL = cursor past ')'
                ld      c,e                 ; C = n (or 255)
                pop     de                  ; E = p, 1..255 (eval_pos_arg)  stack: [temp]
                ex      (sp),hl             ; HL = temp addr; stack top := cursor
                ld      (STRPTR),hl         ; STRPTR = temp (eval may have moved it)
                ld      a,(hl)              ; A = templen
                dec     e                   ; E = p-1, the 0-based start
                sub     e                   ; A = avail = templen - start
                jr      nc,sfm_start        ; start <= templen
                add     a,e                 ; start past the end: A = templen,
                ld      e,a                 ; start := templen,
                xor     a                   ; avail := 0 ("")
sfm_start:
                ld      d,e                 ; D = start
                cp      c
                jr      c,sfm_count         ; avail < n -> count = avail
                ld      a,c                 ; else count = n
sfm_count:
                ld      e,a                 ; E = count
                ld      b,h
                ld      c,l                 ; BC = temp addr      stack: [cursor]
                jr      str_slice_done      ; slice and publish
; --- ems_print: PRINT's string-item tail (basic/print.asm) ----------------------
; exps_print lands here. It prints the string str_eval just read (the operand start
; is still pushed).
ems_print:
                pop     de                  ; drop the saved operand-start (balances the
                                             ;  push above; str_eval already clobbers DE)
                call    check_fperr_only    ; e.g. print hex$(65536.) -- the
                                            ; overflow happens inside str_eval's HEX$
                                            ; argument conversion (fac_to_int_addr)
                push    hl                  ; print_strval clobbers HL (token cursor)
                call    print_strval_rel    ; print, then pop the item's temp
                pop     hl
                jp      exp_loop
; MAKINT ($2F99), a published entry (MSX2 Technical Handbook): DAC := the integer HL. A disk ROM's EOF
; (the NMS 1200's, through CALLF) answers -1 through it. Measured on the reference: DAC+2 = HL,
; VALTYP = 2, A = 2, flags and BC / DE / HL kept (scratchpad/AE_nmscalbas_ref.out); ours sets DAC only.
; It must be here in page 0: a CALLF to it maps only page 0, page 1 stays the caller's.
    IF BASICINT_PINS
                ds      $2F99 - $, $00
    ENDIF
makint:                                     ; $2F99
                ld      (DAC+2),hl
                ret
sfm_reject2:
                pop     bc                  ; discard p
                pop     bc                  ; discard temp
                jp      str_arg_empty       ; Syntax error, deferred: `MID$("AB",1,1,1)` is 2
                                            ; on the VG-8020; a bare str_eval_no decline would
                                            ; read as Type mismatch
; str_lr_count -- LEFT$ / RIGHT$ (above): the count. Shares their header comment.
str_lr_count:
                ld      (STRPTR),bc         ; STRPTR = temp (eval may have moved it)
                ld      a,(bc)              ; A = templen (returned on both paths)
                cp      e                   ; templen - n
                ret     nc                  ; templen >= n: E = n is the count
                ld      e,a                 ; else E = templen
                ret
                include "basic/pubent-frcsng.inc"
; ===========================================================================
; MID$ statement (repack build only): MID$(A$,n[,m])=B$ overwrites a substring
; of A$ in place (docs/spec-basic-mid-statement.md). The function MID$(a$,p,n) is
; str_fn_mid above. Dispatched from exec_stmt (basic/interp.asm) when a statement
; begins with the MID$ function token $FF $83.
;
; Contract (spec §2, black-box on the VG-8020): LEN(A$) never changes; the replaced count is
; k = min(m|Lb, Lb, La-n+1); bytes outside [n, n+k) are untouched.
; n<1 / n>255 / n>La / m<0 / m>255 raise Illegal function call, and anything past
; int16 raises Overflow (docs/spec-basic-str-domain.md §3).
;
; The target is any string variable reference: a plain $-suffixed name or an array
; element with a full subscript list (docs/spec-basic-lvsites.md;
; both references, docs/lvsites-msx1-characterization.md m.ary). FIELDed lvalues
; are not supported (spec §7). Uses var_str_type/tgt_parse (LHS), tgt_desc (the
; in-place descriptor, or the element's ARYTAB-relative offset), eval (n/m) and
; str_eval (RHS). Clean-room: original code; semantics from the public MSX-BASIC
; reference. No disassembly.
;
; The dest descriptor address is stashed in MIDS_DEST so the token cursor stays in
; HL through the whole arg parse. MIDS_DEST does not alias NUMBUF (HEX$/OCT$ build
; their digits in NUMBUF).
; Entered with HL on the selector byte, past the $FF prefix: ex_ff_stmt
; (basic/program.asm) has already consumed it. Clobbers A, BC, DE, HL.
;
; A$ and B$ are [len:1][ptr:2] descriptors. The write target is A$'s current body
; (dereferenced from MIDS_DEST, +n-1 for the 1-based position); the overwrite is in
; place inside A$'s own heap body, so no realloc is needed.
; Evidence: scratchpad/midextra_run.out.
ex_mid_stmt:                                ; HL on the selector byte, from ex_ff_stmt
                ld      a,(hl)
                cp      MIDD_TOKEN          ; must be MID$ ($83); any other $FF here is
                jp      nz,stmt_error       ; not a statement
                call    inc_skip_paren     ; past the name and any spaces before '('
                jp      nz,stmt_error
                inc     hl                  ; HL -> target var name
                call    req_letter          ; a target that is not a name is Syntax error
                                            ; (`MID$(5,1)="X"` is 2 on the VG-8020)
                call    str_target_parse    ; string-var target: type-check, parse, raise
                push    hl                  ; [cursor] guard across the lookup
                call    tgt_desc            ; HL -> dest descriptor (STRTAB / STR_EMPTY),
                                            ; or the ARYTAB-relative offset of the
                                            ; element (an array target must survive the
                                            ; arg parse's VARPTR)
                ld      (MIDS_DEST),hl      ; stash dest; cursor kept on the stack
                pop     hl                  ; HL = cursor
                call    req_comma           ; ',' required and consumed; none -> ERR 2
                call    eval_pos_arg        ; DE = n, 1..255 (or aborts)
                push    de                  ; [n]
                call    skip_comma          ; Z iff ',' (skips spaces first)
                ld      e,$FF               ; m omitted -> cap $00FF (D = n's high
                                            ; byte = 0; any D>0 also caps at avail)
                jr      nz,ems_close        ; (ld keeps skip_comma's Z)
                inc     hl
                call    eval_byte_arg       ; DE = m, 0..255 (or aborts)
ems_close:
                push    de                  ; [n][m]
                ld      a,(hl)
                cp      ')'
                jr      nz,ems_err_pop2
                ; skip_spaces is needed here: nothing ahead of this separator
                ; skips spaces, and `MID$(A$,2) ="X"` must be accepted. The other
                ; separators need no skip: str_target_parse and eval leave HL past
                ; trailing spaces.
                rst    $10                 ; past ')' and any spaces
                cp      EQ_TOKEN            ; '=' crunches to $EF
                jr      nz,ems_err_pop2
                call    str_eval_next       ; past '=', STRPTR -> RHS
                                            ; B$; HL = post-B$ cursor, CF=ok
                ; (docs/spec-basic-midop.md.) The declined RHS is not always a Syntax error: str_eval declines
                ; both "nothing here" and "something that is not a string", and the
                ; references answer 24 / 13 / 24:
                ;   MID$(A$,2)=        -> 24   MID$(A$,2)=:  -> 24
                ;   MID$(A$,2)=5       -> 13   MID$(A$,2)=+  -> 24
                ; `+` is neither end-of-line nor ':', so an EOL test would answer 13
                ; for it. The question is "can a factor start here", which
                ; els_tc_common (basic/missing.asm) already answers: it evaluates the
                ; operand numerically and lets check_expr_errors decide (deferred
                ; FPERR -> its own code, clean parse -> ERR 13, nothing parsed ->
                ; ERR 2). Each caller pops its own saved words and enters it.
                jr      nc,ems_typecheck
                ; --- compute + copy. HL = the continue cursor (keep it). ---
                ; The range checks, the avail/cap derivation, k=min(cap,Lb) and the
                ; byte overwrite are done by the sub-ROM tenant (sub/strheap.asm
                ; sh_mid_store, op 9; SH_ERR=3 signals the range error).
                pop     de                  ; DE = m           stack: [n]
                ex      (sp),hl             ; HL = n, stack: [cursor] (guarded
                                            ; across the call)
                push    hl                  ; [cursor][n]: n (full 16-bit; sub-side range-
                                            ; checks 1..255 itself)
                push    de                  ; [cursor][n][m]
                ld      hl,(STRPTR)
                push    hl                  ; [cursor][n][m][B$]
                call    tgt_desc_fix        ; HL = the stashed dest, corrected for any
                                            ; ARYTAB move the arg parse caused;
                                            ; a scalar target comes back verbatim
                push    hl                  ; [cursor][n][m][B$][A$]
                call    mid_own             ; a body in the program text is copied into
                                            ; the heap first
                pop     de                  ; DE = A$ (blk+4)
                pop     hl                  ; HL = B$ (blk+2)
                pop     bc                  ; BC = m (blk+6)         [cursor][n]
                ld      a,9
                call    sh_go               ; op = 9 (MID_STORE); n is blk+10
                pop     bc                  ; drop n                 [cursor]
                jp      z,pop_exec          ; ERR 0: HL = continue cursor; op 9 writes
                                            ; only 0 / 3 (sh_go: Z iff 0), so the range
                                            ; error falls into
ems_range:
                ; The only range error the tenant still reports is n > LEN(A$)
                ; (eval_pos_arg already rejected n<1 / n>255). The reference raises
                ; Illegal function call for it (MID$(A$,4)="X" on a 3-char A$).
                pop     hl                  ; discard the guarded cursor -> stack balanced
                jp      gb_illegal          ; Illegal function call
; --- req_comma: the argument separator this statement requires ---------------
; Replaces `call skip_spaces / cp ',' / jp nz,stmt_error / inc hl` at the sites
; whose decline target is stmt_error: FIELD (exf_havech), INPUT# (inp_readvar),
; SWAP (ex_swap) and SOUND (ex_sound). Only a shared destination can share a body;
; a caller's own decline target keeps the check at the call site.
;
; The extra return address costs nothing on the failing path: stmt_error never
; returns and both its arms reset SP. On success the `inc hl` is inside the
; helper, so the comma is consumed exactly once.
; Evidence: scratchpad/reqcomma_probe.py.
req_comma:
                call    skip_comma
                jp      nz,stmt_error       ; no comma: the statement aborts
                inc     hl                  ; consume it
                ret

; filtab_fill: fills MS-BASIC's FILE TABLE as the CF-3300's BASIC fills it (observed after
; MAXFILES=2): the word at (FILTAB) + 2*i is FCB #i's block, i = 0..MAXF, FCH_BLKSZ apart
; from FCB #0 = (FILTAB) + 2*(MAXF+1), sh_chan_addr's own layout. The disk ROM finds a
; channel's block here (disk/kernel-chanout.asm dout_blk).
; Tail of heap_cells (main.asm), so every clear_vars (boot, CLEAR, MAXFILES) runs it. It
; must be in page 0: heap_cells is in the page-1 tenant's resident closure, and page 1 is
; switched out while a tenant runs. Split across the low region's two holes: ftf_a, the
; loop and the exit are here, the entry is at the low region's end (main.asm).
; Keeps heap_cells' contract: clobbers A, B, C, H, L.
; Evidence: scratchpad/AE_bfiles_tab.out.
ftf_a:                                      ; (filtab_fill's entry is at the low region's tail, main.asm)
                ld      b,a                 ; B = MAXF + 1 entries (#0 included)
                add     a,a
                ld      e,a
                ld      d,0
                push    hl
                add     hl,de
                ex      de,hl               ; DE = FCB #0
                pop     hl
ftf_lp:
                ld      (hl),e
                inc     hl
                ld      (hl),d
                inc     hl
                push    hl
                ld      hl,FCH_BLKSZ
                add     hl,de
                ex      de,hl               ; DE = the next block
                pop     hl
                djnz    ftf_lp
                pop     de
                ret
    IF BASICINT_PINS
; $3042, a math-pack entry a disk ROM calls directly (the NMS 1200's LOF / LOC): DAC to a double.
; The body is basic/pubent-math.inc's; req_comma and ftf_a above fill the pad.
                ds      $3042 - $, $00
ms_todbl_ent:                               ; $3042
                jp      ms_todbl
    ENDIF
; mid_own -- A$'s body must be the heap's before MID$ writes into it. A READ
; string points at the DATA text (basic/vars.asm tgt_store_ref), and on the VG-8020
; a MID$ into one does not reach the program: a re-READ gives the old bytes and LIST
; shows them. Nothing else with a length points below VARTAB, so a body there is
; copied into a fresh heap body (op 0) and A$ repointed; a heap body or a FIELD
; buffer is written in place. No room is error 14 (Out of string space).
;   in: HL = A$'s descriptor. Clobbers A, BC, DE, HL, IX, IY.
mid_own:
                ld      c,(hl)              ; C = La
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = A$'s body, HL = A$+2 (it rides the
                                            ; stack across the nested op 0)
                ld      a,c
                or      a
                ret     z
                push    hl                  ; [A$+2]
                ld      hl,(VARTAB)
                scf
                sbc     hl,de               ; CF iff body >= VARTAB
                pop     hl                  ; HL = A$+2 (pop keeps the flags)
                ret     c                   ; at/above VARTAB: owned
                push    hl                  ; [A$+2]
                ld      l,c                 ; blk+0 = La
                xor     a                   ; op 0 (ALLOC): HL = the fresh body
                call    sh_go               ; DE (the text body) and C (La) come back
                                            ; as passed: op 0 writes only PTR / ERR
                ex      de,hl               ; HL = the text body, DE = the fresh one
                ex      (sp),hl             ; HL = A$+2, [text body] (flags kept)
                jr      nz,mo_oom
                ld      (hl),d
                dec     hl
                ld      (hl),e              ; A$ -> its own heap copy
                pop     hl                  ; HL = the text body
                ld      b,0                 ; BC = La
                ldir
                ret
mo_oom:
                pop     hl                  ; discard the text body -> stack balanced
                ld      a,14                ; Out of string space
                jp      raise_error         ; resets SP
; ems_typecheck: the MID$ entry to els_tc_common's shared numeric-RHS typecheck.
; It pops [n][m] and enters els_tc_common at statement-handler depth, as
; els_typecheck pops its dest key and elas_typecheck pops [OFFSET].
; The pops are deliberate: raise_error's `ld sp,(SAVSTK)` discards whatever is left
; (files.asm dev_crt), but an older note claims the abort chain returns into the
; caller (docs/spec-basic-abort-depth.md). Popping is correct under both readings.
ems_typecheck:
                pop     de                  ; discard m
                pop     de                  ; discard n
                jp      els_tc_common       ; -> 24 / 13 / 2, decided by eval
ems_err_pop2:
                pop     de                  ; discard m
ems_err_pop1:
                pop     de                  ; discard n
                jp      stmt_error

; ===========================================================================
; String functions (repack build only): HEX$/OCT$/SPACE$ (Group A, $FF-
; prefixed), STRING$ ($E3, Group B) and INSTR ($E5, Group C), per
; docs/spec-basic-string-functions.md. Group A mirrors CHR$/STR$ above (reached
; via str_func_ff); Group B/C are single-byte reserved-word tokens dispatched
; from str_eval (basic/strvar.asm) and ev_f (basic/expr.asm) respectively.
;
; Clean-room: original code. Verb semantics (unsigned-16 HEX$/OCT$ text, STRING$
; numeric-code-vs-string-first-byte dual form, INSTR 1-based search) are from the
; public MSX-BASIC language reference, checked black-box on the Philips VG-8020.
; The STRMAX clamp / negative-length error are zerobas's own design. No
; disassembly.
; ===========================================================================

; --- str_fn_hex / str_fn_oct / str_fn_bin: the radix-text family -------------
; HEX$(n) / OCT$(n) / BIN$(n) -> text of n viewed as an unsigned 16-bit value,
; base 16 / 8 / 2, no leading zeros, always >=1 digit (HEX$(0)="0",
; HEX$(-1)="FFFF"). The digit builds live in the sub-ROM tenant
; (sub/strheap.asm sh_hex_build/sh_oct_build/sh_bin_build, ops 6/7/14); only the
; argument parse (which needs `eval`) stays here. Thin glue mirrors str_temp_alloc.
;
; One body, three entry stubs (docs/spec-basic-binfre.md §3), so the two argument
; checks are written once for all three.
;
; The op byte is the only parameter, carried in C across `eval` on the stack, not
; in SH_OP, which a nested string operation inside the argument would clobber
; (`HEX$(LEN(A$))`).
str_fn_hex:
                ld      c,6                 ; op = 6 (HEX_BUILD)
                jr      str_fn_radix
str_fn_oct:
                ld      c,7                 ; op = 7 (OCT_BUILD)
                jr      str_fn_radix
str_fn_bin:
                ld      c,14                ; op = 14 (BIN_BUILD; 8 is sh_fill)
str_fn_radix:                               ; C = the build op (rst $10 keeps it)
                call    inc_skip_paren     ; past the name and any spaces before '('
                jp      nz,str_arg_empty
                inc     hl
                push    bc                  ; [op] across eval
                call    eval_addr           ; DE = n: the address domain, checked
                                            ; (FPERR on overflow), overriding eval's
                                            ; silent DE when n was a float
                ; A deferred TMISMATCH is the same cell as FPERR 10 and the guard is
                ; penderr_set's contract, so nothing is promoted by hand here.
                ld      a,(hl)
                cp      ')'
                jr      nz,sfg_reject1      ; pops [op], then str_arg_empty
                inc     hl                  ; HL past ')'
                ex      (sp),hl             ; [cursor]; L = the op
                ld      a,l                 ; op = 6 HEX / 7 OCT / 14 BIN
                ld      b,d
                ld      c,e                 ; BC = the number (blk+6)
                ; falls through into shx_op_tail

; --- shx_op_tail / shx_tail: the sub-ROM string-op result tail ---------------
; Shared by CHR$ (str_fn_chr), HEX$/OCT$/BIN$ (str_fn_radix), SPACE$
; (str_fn_space) and STRING$ (sfg_close):
;     call call_strheap / call shx_finish / pop hl / jp str_eval_ok
; Three of them set SH_OP immediately before it, so shx_op_tail is a second entry
; rather than a second body.
;   in:  shx_op_tail -- A = the op code.  shx_tail -- SH_OP already set.
;        Each caller has pushed its own cursor guard; the `pop hl` here restores
;        it (the fourth site guards with `push ix` and pops it into HL, which is
;        byte-identical).
;   out: never returns -- str_eval_ok owns the exit.
shx_op_tail:
shx_tail:
                call    sh_go_g             ; HL = the slot, A = ERR (a skip publishes
                                            ; STR_EMPTY through shx_finish)
                call    shx_finish
                jr      sfi_done            ; pop hl (the caller's cursor guard), then
                                            ; str_eval_ok

; shx_finish: shared HEX_BUILD/OCT_BUILD result tail, an alias of sst_op's own
; tail. Reads SH_ERR/SH_PTR (set by either op), maps SH_ERR=2 (temp-descriptor
; stack full) to FPERR=9 and STR_EMPTY, else publishes SH_PTR as the new STRPTR
; (SH_ERR=1, heap OOM, is honoured too: FPERR=6). Clobbers A, HL.
shx_finish      equ     sst_tail

; str_fn_space: SPACE$(n) -> n space ($20) bytes. n is a byte 0..255 (the STRMAX
; ceiling); out of range is a function error. Length is known upfront, so it
; allocates once and fills directly.
str_fn_space:
                call    inc_skip_paren     ; past the name and any spaces before '('
                jp      nz,str_arg_empty
                call    inc_eval            ; DE = n; HL advanced
                ld      a,(hl)
                cp      ')'
                jp      nz,str_arg_empty
                inc     hl                  ; HL past ')'
                push    hl                  ; guard cursor (across call_strheap below)
                call    get_byte_arg        ; SPACE$ count is a byte 0..255
                                            ; (>int16 ERR 6, 256.. ERR 5, negative ERR 5)
                                            ; A = fill count.
                ld      l,a                 ; blk+0 = the count
                ld      e,' '               ; blk+4 = the fill byte
                ld      a,8                 ; op = 8 (FILL), done by the sub-ROM tenant
                                            ; (sub/strheap.asm sh_fill)
                jr      shx_op_tail

; str_fn_inkey: INKEY$ -> a 0- or 1-character string. Samples the keyboard once,
; non-blocking: CHSNS ($009C) reports Z = buffer empty / NZ = a key waits; on a
; key, CHGET ($009F) consumes it (non-blocking because CHSNS just saw it). No
; arguments/parens: HL just steps past the INKEY_TOKEN. Control keys pass through
; as their raw code. Entered from str_eval_one (basic/strvar.asm) with HL on the
; INKEY_TOKEN ($EC).
str_fn_inkey:
                inc     hl                  ; past the INKEY_TOKEN; no args to parse
                push    hl                  ; guard cursor                            [CURSOR]
                call    zb_chsns            ; Z = keyboard buffer empty
                jr      z,sfi_empty
                call    CHGET               ; A = the waiting key
                push    af                  ; guard key byte                            [CURSOR][KEY]
                ld      a,1
                call    str_temp_alloc      ; -> HL=temp desc, DE=body(1B, or 0 on fail)
                ld      (STRPTR),hl
                ld      a,d
                or      e
                jr      z,sfi_nowrite       ; failure -> DE=0
                pop     af                  ; A = key byte                              [CURSOR]
                ld      (de),a
                jr      sfi_done
sfi_nowrite:
                pop     af                  ; discard the guarded key byte (balance)     [CURSOR]
sfi_done:                                   ; shared tail: str_pub_ok, str_slice_done,
                pop     hl                  ; shx_tail and graphics.asm's spr_rd_done
                jp      str_eval_ok         ; end here too
sfi_empty:
                xor     a
                call    str_temp_alloc      ; A=0 -> HL=temp desc(len0,ptr0), DE=0
                jp      str_pub_ok

; str_fn_string: STRING$(n,c) / STRING$(n,x$) -> n copies of a single fill byte.
; n is a byte 0..255. The fill byte is resolved by probing the 2nd argument's type
; with str_eval's CF: a string x$ contributes its first byte (empty x$ is Illegal
; function call, after the `)` test); otherwise it is re-parsed numerically via
; `eval` and the low byte is the character code. Entered from str_eval_one
; (basic/strvar.asm) with HL on the STRING_TOKEN byte ($E3), a single-byte
; reserved-word token (Group B), unlike the $FF-prefixed Group A verbs above.
; Length is known upfront, so it allocates once and fills directly.
str_fn_string:
                call    inc_skip_paren     ; past the name and any spaces before '('
                jp      nz,str_arg_empty    ; STRING$ is a single-byte token, so a malformed
                                            ; re-drive never reaches ev_ff_strnum's deferred
                                            ; error and a bare str_eval_no would loop
                                            ; forever; defer FPERR=4 here.
                inc     hl
                call    eval_byte_arg       ; STRING$ count is a byte 0..255
                                            ; (>int16 ERR 6, 256.. ERR 5, negative ERR 5)
                                            ; A = fill count.
                push    af                  ; guard the count                  [count]
                call    skip_comma          ; Z iff ',' (skips spaces first)
                jr      nz,sfg_reject1      ; unbalance-safe: pop [count] first
                ; --- resolve the fill byte: probe for a string 2nd arg ---
                call    str_eval_next       ; past ',' and any spaces; CF set
                                            ; -> string 2nd arg; STRPTR->desc
                jr      c,sfg_str2
                ; numeric 2nd arg: re-parse via eval, checking the byte domain
                call    eval_byte_arg       ; A = E = char code 0..255 (256.. ERR 5, >int16
                                            ; ERR 6); HL advanced past it
sfg_close:                                  ; E = fill byte, HL = cursor       [count]
                call    skip_spaces         ; `STRING$(2,a$ )` (a numeric fill skipped them already)
                cp      ')'
                jr      nz,sfg_reject1      ; unbalance-safe: pop [count] first
                inc     hl                  ; HL = cursor, past ')'
                ex      (sp),hl             ; [cursor]; H = the count (pushed as A)
                ld      l,h                 ; blk+0 = the count (sh_go puts the op in H)
                ld      a,8                 ; op = 8 (FILL), as SPACE$ above
                jr      shx_tail
sfg_reject1:
                pop     af                  ; discard [count] (or str_fn_radix's [op])
                jp      str_arg_empty       ; defer FPERR=4 (missing ',' / ')'); a bare
                                            ; str_eval_no would hang on this single-byte token
sfg_str2:
                push    hl                  ; guard the str_eval-advanced cursor across
                                            ; the descriptor dereference (which uses HL)
                ld      hl,(STRPTR)
                ld      a,(hl)              ; length of the string operand
                or      a
                jr      z,sfg_str2_empty    ; empty x$ -> error (mirrors ASC "")
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = ptr (body address)
                ld      a,(de)              ; fill byte (first byte of x$)
                ld      e,a                 ; blk+4 = the fill byte
                pop     hl                  ; HL = cursor (restored)
                jr      sfg_close
sfg_str2_empty:
                ; An empty x$ is Illegal function call on the VG-8020, not Syntax
                ; error, but a missing `)` still wins: `STRING$(2,""` is 2 there,
                ; `STRING$(2,"")` and `STRING$(2,"")X` are 5. So the `)` is tested
                ; first, as sfg_close does, and FPERR 3 deferred.
                ; Evidence: scratchpad/stringempty_run.out.
                pop     hl                  ; HL = cursor (restored)
                call    skip_spaces         ; as sfg_close
                cp      ')'
                jr      nz,sfg_reject1      ; no `)`: Syntax error wins
                pop     af                  ; discard [count]
                ld      a,3                 ; Illegal function call (deferred)
                jp      str_arg_err         ; penderr_set, then str_eval_no

; ev_f_instr: INSTR([p,]a$,b$) -> 1-based position of b$ within a$, searching
; from position p (default 1); 0 if not found. Entered from ev_f (basic/expr.asm)
; with IX on the INSTR_TOKEN byte ($E5, single-byte reserved word -- Group C).
; Bridges IX<->HL like ev_str_arg/ev_ff_cvi.
;
; The optional leading numeric p is told from the two-argument form by probing the
; first argument's type via str_eval: CF set -> it is a$ (p defaults to 1); CF
; clear -> it is the numeric p (reparse via `eval`, then ',' then str_eval for a$).
;
; a$ and b$ are snapshotted right after parsing (str_snapshot_ro: a scalar variable
; or an owned temp is used as it is, anything else is copied), so evaluating the
; second string cannot clobber the first via STRSCR or the token stream. p<1 is a
; function error; the search itself (empty b$ / p past LEN(a$)) is instr_search's
; contract.
;
; IX/IY are repurposed as the two temp-descriptor pointers (aT/bT) for
; instr_search once parsing is complete. The real token cursor is safe in HL by
; then and is bridged back into IX only right before the return, so ev_f's "IX =
; cursor advanced past the call" convention still holds.
ev_f_instr:
                call    ixsp_open
                                           ; INSTR without '(' -> deferred syntax error
                call    str_eval_ix            ; CF set -> a$ (2-arg form); STRPTR->desc
                jr      c,efi_have_a
                ; --- not a string: the leading numeric p (3-arg form) ---
                call    eval_pos_arg        ; DE = p, 1..255 (or aborts)
                push    de                  ; guard p                             [p]
                call    skip_comma
                jp      nz,ev_f_empty       ; 3-arg form missing ',': ev_f_empty raises
                                            ; and raise_error re-bases SP, so [p] needs
                                            ; no discard. If ev_f_empty ever defers
                                            ; again, the three INSTR sites that jump to
                                            ; it with words pushed break.
                call    str_eval_next       ; past ',', STRPTR -> a$;
                                            ; HL advanced; CF=ok
                jr      nc,efi_tm_p         ; a$ present but not a string
                jr      efi_dup_a
; --- an operand that is not a string is a Type mismatch (13) ----------------
; (docs/spec-basic-instrtm.md.) A missing ',' is Syntax error (2) and a present
; non-string operand is 13 on both references, so these tails are separate from the
; missing-',' path. The raise comes after the operand is evaluated: ev_f_defer is
; first-error-wins, so a fault the operand itself raises keeps the answer
; (`INSTR("ABCDE",0*(1/0)+1)` is Division by zero on both references, not 13).
; The discards use DE, not HL: HL is the cursor, still on the operand, and `eval`
; needs it.
efi_tm_pa:
                pop     de                  ; discard [p]                         [aT]
efi_tm_p:
                pop     de                  ; discard [aT] (or [p], from efi_tm_p) [ ]
                call    eval                ; the operand, numerically -- it arms its
                                            ; own fault first if it has one
                ld      e,FPERR_TYPEMM      ; -> ERR 13, unless the operand beat us
                jp      ev_f_defer
efi_have_a:
                ld      de,1                ; default p = 1 (two-arg form)
                push    de                  ; guard p                             [p]
efi_dup_a:
                push    hl                  ; guard cursor (past a$)              [p][cursor]
                call    str_snapshot_ro     ; HL = aT (a$ snapshot); STRPTR=aT.
                                            ; A scalar or an owned temp is used as it
                                            ; is: INSTR only reads it.
                pop     de                  ; DE = cursor                         [p]
                ex      (sp),hl             ; HL = p; top := aT                   [aT]
                push    hl                  ;                                     [aT][p]
                ex      de,hl               ; HL = cursor (restored)
                call    skip_comma          ; Z iff ',' (skips spaces first)
                jp      nz,ev_f_empty       ; malformed (raises; SP re-based, see above)
                call    str_eval_next       ; past ',', STRPTR -> b$;
                                            ; HL advanced; CF=ok
                jr      nc,efi_tm_pa        ; b$ present but not a string
                push    hl                  ; guard cursor (past b$)              [p][aT][cursor]
                call    str_snapshot_ro     ; HL = bT (b$ snapshot); STRPTR=bT
                                            ; (as a$ above)
                ex      (sp),hl             ; HL=cursor(restored); top:=bT        [aT][p][bT]
                call    skip_spaces         ; `INSTR(a$,b$ )` -- a space before ')'
                cp      ')'
                jp      nz,ev_f_empty       ; missing ')' (raises; SP re-based, see above)
                inc     hl                  ; HL = cursor, past ')'
                ; --- everything parsed: search ---
                pop     de                  ; DE = bT                             [aT][p]
                pop     bc                  ; BC = p                              [aT]
efi_p_ok:
                ; Thin glue for the string-heap tenant's INSTR_SEARCH op (mirrors
                ; str_temp_alloc). The search (sub/strheap.asm sh_instr_search)
                ; dereferences aT/bT's [len:1][ptr:2] to find their current bodies.
                ex      (sp),hl             ; HL = aT; top := the real cursor     [cursor]
                                            ; (DE = bT, BC = p)
                ld      a,11
                call    sh_go_g             ; op = 11 (INSTR_SEARCH): HL = the result
                ; A skipped search must read 0, not STR_EMPTY's address (`ex de,hl`
                ; would hand back a plausible position with ERR 7 pending). The
                ; skip leaves DE = 0 already, so it only steps over the exchange.
                jr      nz,efi_skipped      ; (the op itself never reports an ERR)
                ex      de,hl               ; DE = result (1-based match / 0)
efi_skipped:
                pop     ix                  ; IX = cursor (bridge back to ev_f's convention)
                jp      flt_int_result      ; INSTR returns an int even when a float rode
                                            ; in via p or a nested STR$ arg (float.asm;
                                            ; clobbers A only, then ret to the caller)

; --- ems_fallback: PRINT's string-item tail for a declined item (basic/print.asm) --
; exps_fallback lands here: it hands the item to exp_num with the cursor str_eval restored.
ems_fallback:
                pop     hl                  ; balance the operand-start push (str_func_ff
                                             ;  restores HL to the $FF on failure, so this
                                             ;  is the same cursor exp_num sees un-gated)
                jp      exp_num

; ===========================================================================
; String compare (repack build only): the six relational operators on two string
; operands (spec-basic-string-compare.md). ev_rel (expr.asm) factors a comparison
; into "requested bits" (relop_bit + the compound-form merge) AND'd against an
; "actual bit" (1=less/2=equal/4=greater) from the two operands, as cmp16_bits
; does. This substitutes one thing: an unsigned-byte string comparator
; (str_cmp_bits) producing that same 1/2/4 encoding, plus a type-mismatch signal
; when a string meets a non-string.
;
; Clean-room: original code. Comparison semantics (unsigned byte-by-byte,
; shorter-is-less, case-sensitive, §2) are the standard MSX-BASIC string-ordering
; contract (public language reference), checked black-box on the Philips VG-8020
; (probes/basic/basic_probe_str_cmp.py). The relation-bit encoding is zerobas's own
; (matches cmp16_bits, expr.asm). No disassembly.
; ===========================================================================

; --- relop_peek: is A a relational-operator token? --------------------------
; in: A = the current token byte (caller peeks via `ld a,(hl)`; not consumed).
; out: ZF=1 iff A is one of the three contiguous relop tokens GT_TOKEN ($EE) /
;      EQ_TOKEN ($EF) / LT_TOKEN ($F0). ZF=0 otherwise. Does not touch
;      HL/DE/BC/IX -- only A and flags.
relop_peek:
                sub     GT_TOKEN            ; A -= $EE (0/1/2 for the three relops)
                cp      3                   ; CF=1 iff A(orig)-$EE < 3, i.e. in range
                jr      c,rp_yes
                or      1                   ; not in range -> force A nonzero -> ZF=0
                ret
rp_yes:
                cp      a                   ; in range -> force ZF=1
                ret


; --- type_mismatch_set: the comparator-level type-fault signal ---------------
; A string on one side of a relational and a non-string on the other (or a bare
; string LHS with no relop at all) sets ERRMARK (the generic expression-error
; landmark, ev_f_err's convention) plus the type fault (FPERR=10), and yields 0
; (false). This does not abort the line itself: ev_rel has no mid-expression
; unwind, so the real abort happens at the statement boundary, once eval()
; returns, via the repack-gated post-eval check in ex_if / the numeric-assignment /
; PRINT-item drivers jumping to type_mismatch_error (interp.asm).
;
; Of two pending faults, the one that happened first is reported
; (docs/spec-basic-tmfp.md). The reference raises eagerly, so the first fault
; aborts and the second never occurs (measured on both references):
;
;   WIDTH (A$<5)+0*(1/0)     type first     -> ERR 13
;   WIDTH 0*(1/0)+(A$<5)     numeric first  -> ERR 11
;   WIDTH 0*SQR(-1)+(A$<5)   numeric first  -> ERR  5
;
; zerobas cannot raise eagerly, so it emulates with sticky flags read at the
; statement boundary, and no static test order in the readers satisfies all three
; rows. The order is recorded here instead: this is the type fault's only writer,
; and exec_stmt (interp.asm) clears the pending-error cell at every statement
; boundary, so a non-zero FPERR at this instant means the numeric fault came
; first. It wins, and the type fault does not arm.
;
; The type fault is written straight into FPERR (code 10, which fperr_to_err maps
; to the ERR 13 type_mismatch_error raises) rather than into a separate flag
; (docs/spec-basic-penderr.md). That is sound only because every other FPERR
; writer is set-if-empty (penderr_set, top of this file). This routine's own rows
; do not need that (after a deferred type fault no second fault is raised from the
; rest of the expression); the guard below is still required.
;
; The hard 0 is part of the contract on both paths, so it is hoisted above the
; guard: FIELD (field.asm) and eval_chan (float-arith.asm) both rely on a
; type-mismatched expression yielding 0, whether or not it armed the flag.
;
; A = 1 is also part of the contract on both paths: str_cat's sct_err2 does
; `call type_mismatch_set` / `or a` / `ret` and relies on "A=1 -> CF clear
; (malformed operand)". A string function argument that faults twice inside its
; parentheses re-drives through the concatenation path, and a stray A there makes
; the cursor probe read a malformed operand (docs/spec-basic-tmfp.md §4.3).
; out: DE = 0; A = 1; ret.
type_mismatch_set:
                ld      de,0                ; the hard 0, yielded on both paths below
                call    fperr_test
                ld      a,1                 ; A=1 on both paths; `ld a,n` does not touch
                                            ; the flags, so the `ret nz` still tests FPERR
                ret     nz                  ; a numeric fault is already pending, so it
                                            ; happened first and is the one reported:
                                            ; leave the cell alone
                ld      a,FPERR_TYPEMM      ; the type fault is a pending-error code
                ld      (FPERR),a           ; (fperr_to_err 10 -> ERR 13). Written direct,
                                            ; not via penderr_set: FPERR is 0 on this
                                            ; path (the `ret nz` above tested it).
                jp      errmark_expr        ; expression-error marker (ev_f_err convention)

; --- ev_rel_str: the string-compare path of ev_rel --------------------------
; Reached from expr.asm's cl_str (the relational climber) when the LHS of a
; relational probes as a string operand (str_eval succeeded). Entered with
; HL = cursor past the LHS operand, STRPTR -> the LHS descriptor. Both exits come
; back to the caller's call: the type-fault arm's `ret` directly, the success tail
; through flt_int_result's own `ret`.
;
; Snapshots the LHS into an owned temp (str_snapshot_arg) so evaluating the RHS
; cannot clobber it via STRSCR or a later alloc/GC (two literal operands would
; otherwise both land on the shared RVDESC/STRSCR scratch and the second overwrites
; the first before the compare). Reads the relop token(s) with relop_bit + the
; compound-form merge (<=/>=/<> fall out unchanged), evaluates the RHS via
; str_eval, then compares with str_cmp_bits and joins the numeric path's convention
; (`and c` -> -1/0).
;
; A bare string LHS with no following relop, or a non-string RHS (`A$ < 5`), is a
; type mismatch -> type_mismatch_set (yields 0, ERRMARK + the type fault set).
; out: DE = -1/0; ret. Clobbers A, BC, DE, HL (like the numeric ev_rel body).
; str_snapshot_arg / str_eval / str_cmp_bits are sub-ROM op stubs that CALSLT, so
; they clobber IX (and every register). The cursor is therefore carried on the
; stack and reloaded into IX only for the relop reads and the final "IX = advanced
; cursor" return contract.
ev_rel_str:
                ; HL = cursor past the LHS operand, STRPTR = LHS descriptor.
                push    hl                  ; [cursor] (snapshot's CALSLT clobbers HL/IX)
                call    str_snapshot_arg    ; STRPTR -> LHS snapshot temp; HL = LHS temp
                                            ; An LHS that is already a temp is kept, not
                                            ; copied: a temp is a fixed-address GC root,
                                            ; safe across the RHS.
                pop     ix                  ; IX = cursor (for the relop reads)
                push    hl                  ; [LHStemp] (HL is dead until str_eval_ix)
                call    ev_sp
                call    relop_bit
                jr      nc,ers_mismatch     ; bare string LHS, no relop -> type fault ([LHStemp])
                ld      c,b                 ; C = requested relation bits
                call    ixsp
                call    relop_bit           ; a second relop? (<=, >=, <>)
                jr      nc,ers_rhs
                ld      a,c
                or      b
                ld      c,a                 ; merge the two relation bits
                call    ixsp                ; past the second relop and the spaces after
                                            ; it (str_eval_ix does not skip, so a bare
                                            ; `inc ix` made `"A"<= "B"` a Type mismatch
                                            ; where the VG-8020 answers -1). The
                                            ; one-character path skips via the ixsp above.
ers_rhs:
                push    ix                  ; [LHStemp][cursor]
                push    bc                  ; [LHStemp][cursor][bits]
                call    str_eval_ix            ; STRPTR -> RHS desc; HL advanced; clobbers IX
                pop     bc                  ; C = bits            [LHStemp][cursor]
                jr      nc,ers_rhs_mismatch ; RHS not a string -> type fault (`A$ < 5`)
                ; HL = new cursor (past RHS). STRPTR = RHS descriptor.
                pop     de                  ; drop the old cursor  [LHStemp]
                ex      (sp),hl             ; HL = LHS temp addr   [newcursor] (str_cmp_bits
                                            ; CALSLT clobbers IX)
                ld      de,(STRPTR)         ; DE = RHS descriptor addr
                call    str_cmp_bits        ; A = actual bit (1/2/4); preserves BC (C=reqbits)
                pop     ix                  ; IX = newcursor (ev_rel's "advanced cursor")
                and     c                   ; intersect requested with actual
                add     a,$FF               ; CF iff any requested bit matched
                sbc     a,a                 ; $FF true / 0 false
                ld      e,a
                ld      d,a                 ; DE = -1 / 0
                ; A string comparison's result is a number, so a chain that starts
                ; with strings continues in the numeric loop: `"A" = "A" = -1` is
                ; `("A" = "A") = -1` = -1. The tail call returns to expr.asm's
                ; cl_str, which goes on at the relational level and looser;
                ; cl_after_rel's ev_sp rewrites A and F first.
                jp      flt_int_result      ; the -1/0 result is an int even when a float
                                            ; rode in via a nested STR$ operand (float.asm;
                                            ; clobbers A only, preserves IX)
ers_rhs_mismatch:
                pop     ix                  ; restore the cursor (the RHS str_eval CALSLT
                                            ; trashed IX) so type_mismatch_set returns
                                            ; with a coherent cursor. [LHStemp]
ers_mismatch:
                pop     hl                  ; discard [LHStemp] (bare-LHS entry: IX already
                                            ; = cursor from the relop reads above)
                jr      type_mismatch_set

; --- DSKO$ d,s: write the sector buffer to sector s --------------------------
; (docs/spec-basic-dskio.md.)
; H.DSKO is called as MS-BASIC calls it (HL past DSKO$, A = its byte): the disk ROM
; parses, writes and leaves through NEWSTT, as KILL (ex_kill). Unclaimed (no disk
; ROM): Illegal function call, before any argument is read.
ex_dsko:
                ; Evidence: scratchpad/AE_sliceB_hooks.out.
                call    zb_chrgtr
                call    H_DSKO
                jp      gb_illegal

