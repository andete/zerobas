; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; str-engine.asm -- the string expression engine.
; ===========================================================================
; This file is assembled into the reclaimed page-0 low region. The string-VALUE
; layer it builds on is basic/strvar.asm, and strings are made by basic/strmake.asm. It
; holds the string
; functions (LEN, ASC, VAL, CHR$, STR$, LEFT$, RIGHT$, MID$ and the MID$ statement,
; HEX$, OCT$, BIN$, SPACE$, INKEY$, STRING$), heap_reset, the control-frame
; allocator ctl_alloc and ctl_reset, and several error-raising helpers.
; See docs/spec-basic-arrays-slice4a-string-heap.md and basic/PROVENANCE.md.
; Every string descriptor is a uniform 3-byte [len:1][ptr:2] triple; `ptr` points at a
; body in the string heap (a compacting allocator in the sub-ROM tenant,
; sub/strheap.asm) or somewhere stable outside it (a token-stream literal, STRSCR,
; STR_EMPTY, a channel's record for a FIELDed variable). Temporaries live on a
; temp-descriptor stack (§6). An operand that has to survive another evaluation is held
; by one word (str_hold) and never copied for it; each operation makes one new string
; from its operands where they are, as on the VG-8020.
;
; Clean-room: original code. Concatenation SEMANTICS are from the public MSX-BASIC language
; reference; the temp-descriptor stack, the heap descriptor layout, and the
; GC are zerobas's own design (sub/strheap.asm's own header has the full
; provenance/deviation notes). No disassembly.
; ===========================================================================

; ===========================================================================
; String-heap glue (main-ROM side, spec §9/§10): a thin wrapper around the
; SUBROM_IDX_STRHEAP tenant (the collector lives in sub/strheap.asm) plus the
; temp-descriptor stack (§6). Every string-producing routine below ends in
; basic/strmake.asm.
; ===========================================================================

; ixsp_paren_req -- `(` is required: anything else is a Syntax error, raised. Shared
; with basic/expr.asm.
ixsp_paren_req:
                call    ixsp_paren
ixsp_unwind:                                ; expr.asm's evsp_close jumps here after its `cp ')'`
                ret     z                   ; Z: `(` was present
                jp      ev_f_empty          ; Syntax error

; --- sh_go: run string-heap op A on a Z80-stack parameter block ---------------
; The tenant's arguments and results ride in a block pushed here for the length of
; one op; its address goes to the tenant in HL (subrom_call and CALSLT pass HL) and
; the tenant addresses it through IY.
;   in : A = the op; HL / DE / BC = the three argument words (layout per op: the
;        SHB_* equates in sub/strheap.asm); L = the length for the ops that take one.
;        Op 9 also takes a 4th word (START / COUNT) pushed right before
;        `call sh_go`.
;   out: A = the ERR slot (or CMP's bits), Z iff 0, CF = 0; HL / DE / BC = the three
;        words as the tenant left them -- its results, or the caller's own values
;        where the op writes none (an op that writes no BC keeps it).
; Clobbers IX, IY. Raises (sc_call) only if the sub ROM is absent.
; Expression-time ops enter through `sh_go_g` (basic/main.asm), which tests the stack
; first. This raw entry serves the statement-time users: MID$()= and mid_own, INPUT's
; inp_val, ctl_reset, fch_ctx_addr's statement callers.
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
; Thin wrappers over the strheap tenant. They sit beside `call_strheap` because the tenant
; dispatch is one shared tail and main page 1 has no room to inline it
; (docs/control-stack.md §1).
;
;   ctl_alloc   in: HL = frame size.  out: CF=0 -> HL = the frame's base (CSP already
;               advanced). CF=1 -> pool full, nothing written; the caller raises
;               ERR 7 through gosub_stk_over. Clobbers DE.
;               It touches no slot: every push goes through here, so the collision
;               floor is read from STREND (the sub ROM keeps it current,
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
                ld      bc,(STREND)         ; the variable region's first free byte
                ; The machine stack lives below the frontier and the evaluator descends
                ; from `CSP` on every expression, so the floor needs a margin or the next
                ; expression runs inside the arrays. It is folded into the floor:
                ; BC = STREND + CTL_FRAME_MARGIN (one page, so `inc b`). No wrap:
                ; STREND < $FF00 whenever CSP is live (sh_ctl_reset writes both; CSP = 0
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
; out: the target holds the RHS. No room for the copy raises Out of string space.
; A RHS whose bytes lie in the program text is stored by reference (costs no string
; space, as on the VG-8020; same mechanism as tgt_store_ref). Anything else is
; copied by str_set_at below.
; Evidence: probes/basic/basic_probe_litref.py.
let_ref:
                inc     hl
                inc     hl
                inc     hl                  ; HL = the target's descriptor (entry+3)
let_ref_at:                                 ; HL = the target's descriptor (an array element's too)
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
; str_set_key's store (basic/vars.asm) without its lookup. The target exists, so nothing
; moves before the copy and the source's descriptor is used where it is.
str_set_at:
                ld      hl,(TEMPPT)
                push    hl                  ; [SAVED_TEMPPT]
                ld      hl,(STRPTR)
                jp      ssk_store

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
                ld      a,SHOP_CTL            ; SUBSLOT_OK = 1 above, so
                jp      sh_go               ; sh_go's absent-raise cannot fire

; --- raise_now: A = an ERR number -> raise it, from main or from a math routine of the
; sub ROM. Errors are raised where they are found, so of two faults in a statement the
; first is the one reported (docs/spec-basic-penderr.md).
; VALTYP ($F663) is what machine code in H.ERRO reads at the error: the type of
; whatever the reference last evaluated (8 after `/`, SQR / LOG and (-x)^frac; 3 after
; ASC(""); 2 after `\` and 0^-1). The entries above set it first: raise_now8
; (E = 8) and raise_now_t (E = the type).
; Evidence: evidence/herro_run2.out.
raise_now8:
                ld      e,8                 ; the double the reference leaves
raise_now_t:
                ld      hl,FACTYP
                ld      (hl),e              ; VALTYP as the reference has it
raise_now:
                ld      e,a
                in      a,($A8)             ; a math tenant may be in page 1: main (slot 0) back. The
                and     $F3                 ; stack is reset by the raise, so the tenant's frame is let go
                out     ($A8),a
                ld      a,e
                jp      raise_error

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
; ev_f_lit (strvar.asm) reaches it by jp; leaves through str_eval_ok.
; Clobbers A,B,DE,HL.
; Evidence: evidence/deepexpr_run.out.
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

; derive_directf: HL = the statement about to run. It sets SAVTXT, then DIRECTF and CURLIN from CURLINE
; (the header in basic/program.asm). Clobbers A, HL.
; SAVTXT is kept as MS-BASIC keeps it, for a disk ROM that finds the statement from it: the `:` before
; the statement, or the end byte of the line before (the line's link and number follow it); the byte
; before the direct-mode buffer is a `:` (KBFMIN). A nonzero byte is a `:` step, a zero one the line's.
derive_directf:
                dec     hl
                ld      a,(hl)
                or      a
                jr      nz,dd_savtxt
                dec     hl
                dec     hl
                dec     hl
                dec     hl
dd_savtxt:
                ld      (SAVTXT),hl
                ld      hl,(CURLINE)
                ld      a,h
                sub     dir_line >> 8
                jr      z,dd_typed
                xor     a
                ld      (DIRECTF),a
                inc     hl                  ; CURLIN ($F41C) = the line's number, as the reference has it
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ld      (CURLIN),hl
                ret
dd_typed:
                inc     a
                ld      (DIRECTF),a
                ; and CURLIN = $FFFF, as at the prompt
curlin_direct:
                ld      hl,$FFFF
                ld      (CURLIN),hl
                ret
; skipsp_test -- skip spaces at (HL); A = the first non-space char, Z iff it is the terminator.
skipsp_test:
                call    skip_spaces
                or      a
                ret


; --- str_hold / str_resolve: a string operand kept while more is evaluated ----
; str_hold: (STRPTR) = the operand -> HL = the one word to keep. A scalar or a temp
; stays put, so the word is its descriptor's address. An array element moves when a
; new scalar shifts the arrays, but never within them: the word is its distance from
; ARYTAB, below $8000. A literal's descriptor (RVDESC) is every literal's, so it goes
; on the temp stack, pointing at the program text: no copy. Anything else is copied.
; Clobbers A, BC, DE; a copy clobbers everything.
; str_resolve: that word -> HL = the descriptor now. Clobbers flags.
str_hold:
                ld      hl,(STRPTR)
                ld      de,(VARTAB)
                rst     $20
                jr      c,shl_other         ; below the variables
                ld      de,(ARYTAB)
                rst     $20
                ret     c                   ; a scalar
                push    hl
                or      a
                sbc     hl,de               ; HL = the distance, if it is an element
                pop     de
                push    hl
                ld      hl,(STREND)
                ex      de,hl
                rst     $20
                pop     hl
                ret     c                   ; an element
shl_other:                                  ; a temp or a work cell
                ld      hl,(STRPTR)
                call    desc_in_text
                jp      nz,str_own
                ld      de,(TEMPPT)
                ld      hl,TEMPBASE-3
                rst     $20
                ld      a,16                ; String formula too complex
                jp      c,raise_now
                ld      hl,(STRPTR)
                ld      bc,3
                push    de                  ; the slot
                ldir
                ld      (TEMPPT),de
                pop     hl
                ret
str_resolve:
                bit     7,h
                ret     nz
                push    de
                ld      de,(ARYTAB)
                add     hl,de
                pop     de
                ret

; ===========================================================================
; The core string VERBS: LEN/ASC/VAL (string->number) and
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

; ev_str_arg: parse "( <string-expr> )" from the IX token stream, leaving STRPTR ->
; the argument's descriptor and IX past ')'. Mirrors ev_ff_cvi's IX<->HL bridge.
; On a syntax/type error it does not return (deferred factor error). Entered with
; IX on the selector byte.
ev_str_arg:
                call    ixsp_open
                call    ev_logic
                call    evsp_close
                inc     ix
                call    str_only            ; a number is Type mismatch
                jp      esa_release_int     ; pop the consumed arg temp, then
                                            ; flt_int_result: LEN/ASC/VAL return ints
                                            ; even when a float is nested in the string
                                            ; arg (clobbers A only, then ret to the
                                            ; caller)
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
                ld      a,5                 ; Illegal function call, VALTYP 3 (a string was the
                ld      e,3                 ; last thing evaluated)
                jp      raise_now_t
; `&B` binary literal. Both references crunch `&B101` as typed characters (no
; token; basic/PROVENANCE.md "&O / &B") and read them when the line runs: the number stops at the first byte
; that is not 0/1 (`PRINT &B12` prints 1 and 2), a bare `&B` is 0, and a
; seventeenth significant digit is Overflow. `&` + anything else takes the
; existing path.
; Evidence: evidence/ampb_run2.out.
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
                ld      a,6                 ; Overflow at once, VALTYP 8 as on the
                jp      raise_now8          ; VG-8020
ev_ff_val:
                call    ev_str_arg          ; STRPTR -> the string-arg descriptor;
                                            ; IX advanced past ')'
                ; VAL's leading-number parse (floats included) runs in the sub-ROM
                ; tenant: sub/strheap.asm sh_val_parse, a pure-RAM parse of
                ; (STRPTR)'s body.
                ld      a,SHOP_VAL
                push    ix                  ; the CALSLT in sh_go clobbers IX -- guard
                call    sh_go_g             ; the token cursor ev_f needs back
                pop     ix                  ; DE = the int, C = the type
                ; VAL never refuses, except a base literal: `VAL("&")` and `VAL("&17")` are
                ; Syntax error, `VAL("&H1FFFF")` is Overflow, on both references.
                jp      nz,raise_now        ; A = the error number (`pop ix` keeps flags)
                ; Type 0: the answer is the integer in DE; otherwise the FACTYP (4/8)
                ; of a value the tenant has already placed in FAC.
                ret

; --- str_arg_hold: LEFT$ / RIGHT$ / MID$'s source ---
; HL = the cursor at the source -> BC = the word that keeps it (str_hold) while the
; numbers are evaluated, HL past it. An argument that is not a string is a type mismatch,
; or the fault it raises itself.
str_arg_hold:
                call    str_eval            ; STRPTR -> source; HL advanced
                push    hl                  ; the cursor
                call    str_hold            ; HL = the word that keeps it
                ld      b,h
                ld      c,l
                pop     hl
                ret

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
                ld      a,1
                jp      shx_fill            ; E = the character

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
                ; Evidence: evidence/strflt_probe.py.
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

; str_arg_empty: an empty first argument of a string function (LEFT$(), or a leading
; ','), or any other malformed call: Syntax error.
str_arg_empty:
                ld      a,2
                jp      raise_now
; --- ev_optab: the evaluator's operand tokens ---------------------------------
; Read by ev_disp (basic/expr.asm): first the $FF functions by their second byte, then the
; tokens USR .. POINT. Pure data.
ev_optab:
                dw      str_fn_left         ; $81 LEFT$
                dw      str_fn_right        ; $82 RIGHT$
                dw      str_fn_mid          ; $83 MID$
                dw      evmc_sgn            ; $84 SGN
                dw      evmc_int            ; $85 INT
                dw      evmc_abs            ; $86 ABS
                dw      evmc_sqr            ; $87 SQR
                dw      evmc_total          ; $88 RND
                dw      evmc_total          ; $89 SIN
                dw      evmc_log            ; $8A LOG
                dw      evmc_exp            ; $8B EXP
                dw      evmc_total          ; $8C COS
                dw      evmc_total          ; $8D TAN
                dw      evmc_total          ; $8E ATN
                dw      ev_ff_fre           ; $8F FRE
                dw      ev_ff_arg           ; $90 INP
                dw      ev_ff_posany        ; $91 POS
                dw      ev_ff_len           ; $92 LEN
                dw      str_fn_str          ; $93 STR$
                dw      ev_ff_val           ; $94 VAL
                dw      ev_ff_asc           ; $95 ASC
                dw      str_fn_chr          ; $96 CHR$
                dw      ev_ff_arg           ; $97 PEEK
                dw      ev_ff_arg           ; $98 VPEEK
                dw      str_fn_space        ; $99 SPACE$
                dw      str_fn_oct          ; $9A OCT$
                dw      str_fn_hex          ; $9B HEX$
                dw      ev_ff_posany        ; $9C LPOS
                dw      str_fn_bin          ; $9D BIN$
                dw      evmc_cint           ; $9E CINT
                dw      evmc_csng           ; $9F CSNG
                dw      evmc_cdbl           ; $A0 CDBL
                dw      evmc_fix            ; $A1 FIX
                dw      ev_ff_arg           ; $A2 STICK
                dw      ev_ff_arg           ; $A3 STRIG
                dw      ev_ff_arg           ; $A4 PDL
                dw      ev_ff_arg           ; $A5 PAD
                dw      ev_ff_arg           ; $A6 DSKF
                dw      ev_f_empty          ; $A7 no operand
                dw      ev_ff_cvi           ; $A8 CVI
                dw      ev_ff_cvs           ; $A9 CVS
                dw      ev_ff_cvd           ; $AA CVD
                dw      ev_ff_arg           ; $AB EOF
                dw      ev_ff_arg           ; $AC LOC
                dw      ev_ff_arg           ; $AD LOF
                dw      str_mki             ; $AE MKI$
                dw      str_mks             ; $AF MKS$
                dw      str_mkd             ; $B0 MKD$
EV_FF_N         equ     48                  ; the $FF functions
                dw      ev_usr              ; $DD USR
                dw      ev_fn               ; $DE FN
                dw      ev_f_empty          ; $DF no operand
                dw      evnf_not            ; $E0 NOT
                dw      ev_f_erlfn          ; $E1 ERL
                dw      ev_f_errfn          ; $E2 ERR
                dw      str_fn_string       ; $E3 STRING$
                dw      ev_f_empty          ; $E4 no operand
                dw      ev_f_instr          ; $E5 INSTR
                dw      ev_f_empty          ; $E6 no operand
                dw      ev_f_varptr         ; $E7 VARPTR
                dw      ev_f_csrlin         ; $E8 CSRLIN
                dw      ev_f_attr           ; $E9 ATTR$: tokenised, then Illegal function call
                dw      str_dski            ; $EA DSKI$
                dw      ev_f_empty          ; $EB no operand
                dw      str_fn_inkey        ; $EC INKEY$
                dw      ev_f_point          ; $ED POINT
; --- str_cmp_bits: compare two strings ----------------------------------------
; in: HL = the left descriptor, DE = the right one. out: A = 1 (left < right), 2 (equal),
; 4 (left > right), the encoding of cmp16_bits (basic/expr.asm). Unsigned bytes; when one
; string is the other's beginning the shorter is less. BC is kept; clobbers DE, HL, F.
str_cmp_bits:
                push    bc
                ld      b,(hl)              ; B = the left length
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a                 ; HL = the left bytes
                ex      de,hl
                ld      c,(hl)              ; C = the right length
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a                 ; HL = the right bytes, DE = the left ones
                inc     b
                inc     c
scb_lp:
                dec     b
                jr      z,scb_left
                dec     c
                jr      z,scb_gt            ; only the right one ended
                ld      a,(de)
                cp      (hl)
                inc     de
                inc     hl
                jr      z,scb_lp
                jr      c,scb_lt
scb_gt:
                ld      a,4
                pop     bc
                ret
scb_left:                                   ; the left one ended: the right one too?
                dec     c
                ld      a,2
                jr      z,scb_done
scb_lt:
                ld      a,1
scb_done:
                pop     bc
                ret
; --- instr_search: the place of one string in another ------------------------------
; in:  HL = the descriptor of the string searched, DE = of the one looked for,
;      C = the first place to try, 1..255.
; out: HL = the place, 1 = the first character, or 0. An empty string is found at C if the
;      other one has a character there. Clobbers A, B, C, D, E, IX.
instr_search:
                ld      a,(hl)
                sub     c
                jr      c,is_zero           ; it ends before place C
                inc     a
                ld      b,a                 ; B = the characters from place C on
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ld      a,(de)
                or      a
                jr      z,is_empty
                push    hl                  ; [the first character's address]
                push    de
                pop     ix                  ; (ix+0) = the length looked for
                ld      a,b
                ld      b,0
                add     hl,bc
                dec     hl                  ; HL = place C
                sub     (ix+0)
                jr      c,is_none
                inc     a
                ld      c,a                 ; BC = the places left to try
                ld      e,(ix+1)
                ld      d,(ix+2)
is_scan:
                ld      a,(de)
                cpir                        ; the next place with its first character
                jr      nz,is_none
                push    hl
                push    de
                push    bc
                ld      b,(ix+0)
                jr      is_next
is_cmp:
                ld      a,(de)
                cp      (hl)
                jr      nz,is_differ
                inc     hl
is_next:
                inc     de
                djnz    is_cmp
                pop     bc
                pop     de
                pop     hl                  ; HL = one past the place
                pop     de
                or      a
                sbc     hl,de
                ret
is_differ:
                pop     bc
                pop     de
                pop     hl
                ld      a,b
                or      c
                jr      nz,is_scan
is_none:
                pop     hl
is_zero:
                ld      hl,0
                ret
is_empty:
                ld      l,c
                ld      h,a
                ret

    IF BASICINT_PINS
; MS-BASIC's three moves by VALTYP, which a disk ROM calls directly in page 0 (the NMS 1200's CVI / CVS /
; CVD use $2F08, its MKI$ / MKS$ / MKD$ $2F10 and $2EF3). Each copies VALTYP bytes; "DAC" is DAC+2 for
; VALTYP 2 or 3 and DAC for 4 or 8. Measured on the reference: out HL and DE past the bytes, B = 0,
; C kept, A the last byte (evidence/mathpack_bb.py, evidence/AE_nmscalbas_ref.out).
                ds      $2EF3 - $, $00
ms_vmove:                                   ; $2EF3: (DE) to (HL)
                ld      a,(VALTYP_PUB)
                jr      mvm_count
; HL := "DAC" for VALTYP; A = VALTYP
mvm_dac:
                ld      hl,DAC
                ld      a,(VALTYP_PUB)
                cp      4
                ret     nc                  ; a single or a double: the whole DAC
                inc     hl
                inc     hl                  ; an integer or a descriptor: DAC+2
                ret
                ds      $2F08 - $, $00
ms_movfm:                                   ; $2F08: (HL) to "DAC"
                ex      de,hl
                call    mvm_dac
                jr      mvm_count
                ds      $2F10 - $, $00
ms_movmf:                                   ; $2F10: "DAC" to (HL)
                ex      de,hl
                call    mvm_dac
                ex      de,hl
mvm_count:
                ld      b,a
mvm_lp:
                ld      a,(de)
                ld      (hl),a
                inc     de
                inc     hl
                djnz    mvm_lp
                ret
    ENDIF
; --- ex_wait: WAIT port,mask[,xor] -------------------------------------------
; Spin until `(INP(port) XOR xor) AND mask` is non-zero.
; `mask = 0` never terminates, on the reference too: that is the documented
; behaviour (WAIT blocks on a hardware line), not a bug to guard.
; Registers in the loop: D = mask, E = xor, C = port.
;   in:  HL -> the WAIT token (the stmt_table contract, as for ex_out)
ex_wait:
                inc     hl                  ; past the token
                call    eval_addr           ; DE = port (checked, as OUT's is)
                call    vdp_comma_byte      ; BC = the port, DE = the mask
                push    bc                  ; wt_go pops it after the optional xor
                                            ; (the mask is NOT optional)
                                            ; DE = mask, 0..255: the byte check
                                            ; matches the VG-8020, which raises 5 for
                                            ; `WAIT 1,256` and 6 for `WAIT 256*256,1`
                                            ; Evidence: evidence/t6enum_b9.out.
                ld      d,e                 ; D = mask
                ld      e,0                 ; E = xor, defaulted
                call    skip_comma
                jr      nz,wt_go            ; two-argument form
                inc     hl
                push    de                  ; guard mask+default across the eval
                call    eval_byte_checked   ; DE = xor, 0..255 (`WAIT 1,1,256` is 5)
                ld      a,e
                pop     de
                ld      e,a                 ; E = the given xor
wt_go:
                pop     bc                  ; BC = port (C = the port number)
                                            ; Overflow, exactly as do_out treats it
wt_lp:
                in      a,(c)
                xor     e
                and     d
                jr      z,wt_lp             ; still masked off -> keep waiting
                jp      exec_stmt           ; `in` preserves HL, so no guard is
                                            ; needed (as in do_out below)

; --- ex_copy: COPY "src" TO "dst" ---------------------------------------------
; Calls the hook the way MS-BASIC does: HL = the text past the token, A = its first
; byte (CHRGTR's). The disk ROM does the rest (names, errors, exit through NEWSTT),
; so the same handler serves a foreign BASIC. A claimed cell never returns here; an
; unclaimed one is a bare `ret`.
; Evidence: evidence/AE_fbhook1.out.
ex_copy:
                call    zb_chrgtr
                call    H_COPY
                jp      gb_illegal

    IF BASICINT_PINS
; STRINI ($6627), MS-BASIC's string-result start (a disk ROM's MKI$ / MKS$ / MKD$ call it through CALBAS):
; A bytes of string space, with a descriptor for them at DSCTMP (our RVDESC). Measured on the reference:
; in A = the length; out DE = the body, HL = DSCTMP = [length, body], A = the length, FRETOP fallen by
; the length (evidence/AE_nmscalbas_ref.out). Our FRETOP is the body itself, where the reference's
; sits one byte below it, as for every zerobas string. No room after a collection: Out of string space.
ms_strini:
                call    str_room
                ld      hl,RVDESC
                push    hl
                call    sst_put
                pop     hl
                ret
    ENDIF
    IF BASICINT_PINS
; ms_uhl_sng -- $46FF's body (basic/vars.asm): ev_f_uword makes DAC the double of the unsigned HL, FRCSNG
; rounds it to the single. IX is kept, as on the reference: ev_f_uword steps it, and the NMS 1200 calls
; $46FF twice with one IX (CALBAS's address). ARG is kept too, as on the reference: the NMS 1200's LOF
; puts a product in ARG before the second call and adds it after; nothing here writes it.
ms_uhl_sng:
                call    ev_f_uword
                dec     ix
                jp      zb_frcsng
    ENDIF
; MAKINT ($2F99), a published entry (MSX2 Technical Handbook): DAC := the integer HL. A disk ROM's EOF
; (the NMS 1200's, through CALLF) answers -1 through it. Measured on the reference: DAC+2 = HL,
; VALTYP = 2, A = 2, flags and BC / DE / HL kept (evidence/AE_nmscalbas_ref.out); ours the same.
; It must be here in page 0: a CALLF to it maps only page 0, page 1 stays the caller's.
ms_makint:
                ld      (DAC+2),hl
                ld      a,2
                ld      (VALTYP_PUB),a
                ret
; ni_isdisk -- Z = the live INPUT channel is a DISK one (its byte source fat_io_seqbyte). Clobbers DE, HL.
; (basic/nisrc.inc's; it sits here for room.)
ni_isdisk:
                ld      hl,(ARL_GETBYTE)
                ld      de,fat_io_seqbyte
                or      a
                sbc     hl,de
                ret
    IF BASICINT_PINS
                ds      $2F99 - $, $00
    ENDIF
makint:                                     ; $2F99
                jp      ms_makint
                include "basic/pubent-frcsng.inc"
; ===========================================================================
; MID$ statement: MID$(A$,n[,m])=B$ overwrites a substring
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
; Evidence: evidence/midextra_run.out.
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
                ; --- compute + copy. HL = the continue cursor (keep it). ---
                ; The range checks, the avail/cap derivation, k=min(cap,Lb) and the
                ; byte overwrite are done by the sub-ROM tenant (sub/strheap.asm
                ; sh_mid_store, op 9; an ERR is its range error).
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
                ld      a,SHOP_MID
                call    sh_go               ; n is blk+10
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
; that raise it as a Syntax error: FIELD (exf_havech), INPUT# (inp_readvar),
; SWAP (ex_swap) and SOUND (ex_sound). Only a shared destination can share a body;
; a caller with another error keeps the check at the call site.
;
; The extra return address costs nothing on the failing path: stmt_error never
; returns and both its arms reset SP. On success the `inc hl` is inside the
; helper, so the comma is consumed exactly once.
; Evidence: evidence/reqcomma_probe.py.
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
; Evidence: evidence/AE_bfiles_tab.out.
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
; copied into a fresh heap body and A$ repointed; a heap body or a FIELD
; buffer is written in place. No room is error 14 (Out of string space).
;   in: HL = A$'s descriptor. Clobbers A, BC, DE, HL, IX, IY.
mid_own:
                ld      c,(hl)              ; C = La
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = A$'s body, HL = A$+2 (it rides the
                                            ; stack across str_room)
                ld      a,c
                or      a
                ret     z
                push    hl                  ; [A$+2]
                ld      hl,(VARTAB)
                scf
                sbc     hl,de               ; CF iff body >= VARTAB
                pop     hl                  ; HL = A$+2 (pop keeps the flags)
                ret     c                   ; at/above VARTAB: owned
                push    de                  ; [the text]
                push    hl                  ; [the text][A$+2]
                ld      a,c
                call    str_room            ; DE = the fresh body
                pop     hl
                ld      (hl),d
                dec     hl
                ld      (hl),e              ; A$ -> its own copy
                pop     hl                  ; HL = the text
                ld      c,a
                ld      b,0
                ldir
                ret
ems_err_pop2:
                pop     de                  ; discard m
ems_err_pop1:
                pop     de                  ; discard n
                jp      stmt_error

; ===========================================================================
; String functions: HEX$/OCT$/SPACE$ (Group A, $FF-
; prefixed), STRING$ ($E3, Group B) and INSTR ($E5, Group C), per
; docs/spec-basic-string-functions.md. Group A mirrors CHR$/STR$ above; Group B/C
; are single-byte reserved-word tokens. All are reached through ev_optab.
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
; HEX$(-1)="FFFF"). One body, three entries: the only parameter is the mask of a
; digit's bits, kept across `eval` on the stack.
str_fn_hex:
                ld      c,$0F
                jr      str_fn_radix
str_fn_oct:
                ld      c,$07
                jr      str_fn_radix
str_fn_bin:
                ld      c,$01
str_fn_radix:                               ; C = the mask (rst $10 keeps it)
                call    inc_skip_paren     ; past the name and any spaces before '('
                jp      nz,str_arg_empty
                inc     hl
                push    bc                  ; [mask] across eval
                call    eval_addr           ; DE = n: the address domain, checked
                                            ; (a float n too)
                ld      a,(hl)
                cp      ')'
                jp      nz,sfg_reject1      ; pops [mask], then str_arg_empty
                inc     hl                  ; HL past ')'
                ex      (sp),hl             ; [cursor]; L = the mask
                ld      c,l
                ex      de,hl               ; HL = n
                ld      de,FOUTBUF+16       ; the digits go in backwards from here (16 at most)
sfr_digit:
                ld      a,l
                and     c
                add     a,'0'
                cp      '9'+1
                jr      c,sfr_put
                add     a,'A'-'9'-1
sfr_put:
                dec     de
                ld      (de),a
                ld      b,c                 ; the next digit down: as many shifts as mask bits
sfr_shift:
                srl     h
                rr      l
                srl     b
                jr      nz,sfr_shift
                ld      a,h
                or      l
                jr      nz,sfr_digit
                push    de                  ; [cursor][the digits]
                ld      a,low (FOUTBUF+16)
                sub     e                   ; A = how many
                call    str_temp_alloc
                ld      (STRPTR),hl
                pop     hl
                ld      c,a
                ld      b,0
                ldir
                jr      sfi_done            ; pop hl (the cursor), then str_eval_ok

; --- shx_piece: LEFT$, RIGHT$ and MID$'s last step: HL = the source, D = the start, E = the
; count, [cursor] on the stack. --- shx_fill: the last step of CHR$, SPACE$ and STRING$: A
; times the character E, [cursor]. Both leave through str_eval_ok.
shx_piece:
                call    str_piece
                jr      sfi_done
shx_fill:
                push    de
                call    str_temp_alloc
                ld      (STRPTR),hl
                pop     bc                  ; C = the character
                or      a
                jr      z,sfi_done
                ld      b,a
shf_lp:
                ld      a,c
                ld      (de),a
                inc     de
                djnz    shf_lp
                jr      sfi_done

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
                push    hl                  ; [cursor]
                call    get_byte_arg        ; SPACE$ count is a byte 0..255
                                            ; (>int16 ERR 6, 256.. ERR 5, negative ERR 5)
                                            ; A = fill count.
                ld      e,' '
                jr      shx_fill

; str_fn_inkey: INKEY$ -> a 0- or 1-character string. Samples the keyboard once,
; non-blocking: CHSNS ($009C) reports Z = buffer empty / NZ = a key waits; on a
; key, CHGET ($009F) consumes it (non-blocking because CHSNS just saw it). No
; arguments/parens: HL just steps past the INKEY_TOKEN. Control keys pass through
; as their raw code. Entered with HL on the INKEY_TOKEN ($EC).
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
                pop     af                  ; A = key byte                              [CURSOR]
                ld      (de),a
sfi_done:                                   ; shared tail: drop to the pushed cursor
                pop     hl
                jp      str_eval_ok
sfi_empty:
                ld      hl,STR_EMPTY        ; no key: the shared "", no temporary
                ld      (STRPTR),hl
                jr      sfi_done

; str_fn_string: STRING$(n,c) / STRING$(n,x$) -> n copies of a single fill byte.
; n is a byte 0..255. The 2nd argument is either type: a string x$
; contributes its first byte (empty x$ is Illegal function call, after the `)` test), a
; number its low byte. Entered with HL on the STRING_TOKEN byte ($E3).
; Length is known upfront, so it allocates once and fills directly.
str_fn_string:
                call    inc_skip_paren     ; past the name and any spaces before '('
                jp      nz,str_arg_empty
                inc     hl
                call    eval_byte_arg       ; STRING$ count is a byte 0..255
                                            ; (>int16 ERR 6, 256.. ERR 5, negative ERR 5)
                                            ; A = fill count.
                push    af                  ; guard the count                  [count]
                call    skip_comma          ; Z iff ',' (skips spaces first)
                jr      nz,sfg_reject1      ; unbalance-safe: pop [count] first
                inc     hl
                call    eval_any            ; past ',': either type
                ld      a,(FACTYP)
                cp      3
                jr      z,sfg_str2
                call    get_byte_arg        ; A = E = char code 0..255 (256.. ERR 5, >int16
                                            ; ERR 6); HL advanced past it
sfg_close:                                  ; E = fill byte, HL = cursor       [count]
                call    skip_spaces         ; `STRING$(2,a$ )` (a numeric fill skipped them already)
                cp      ')'
                jr      nz,sfg_reject1      ; unbalance-safe: pop [count] first
                inc     hl                  ; HL = cursor, past ')'
                ex      (sp),hl             ; [cursor]; H = the count (pushed as A)
                ld      a,h
                jr      shx_fill
sfg_reject1:
                pop     af                  ; discard [count] (or str_fn_radix's [mask])
                jp      str_arg_empty       ; missing ',' or ')'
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
                ld      e,a
                pop     hl                  ; HL = cursor (restored)
                jr      sfg_close
sfg_str2_empty:
                ; An empty x$ is Illegal function call on the VG-8020, not Syntax
                ; error, but a missing `)` still wins: `STRING$(2,""` is 2 there,
                ; `STRING$(2,"")` and `STRING$(2,"")X` are 5. So the `)` is tested
                ; first, as sfg_close does.
                ; Evidence: evidence/stringempty_run.out.
                pop     hl                  ; HL = cursor (restored)
                call    skip_spaces         ; as sfg_close
                cp      ')'
                jr      nz,sfg_reject1      ; no `)`: Syntax error wins
                pop     af                  ; discard [count]
                jp      gb_illegal          ; Illegal function call

; ev_f_instr: INSTR([p,]a$,b$) -> 1-based position of b$ within a$, searching
; from position p (default 1); 0 if not found. Entered from ev_f (basic/expr.asm)
; with IX on the INSTR_TOKEN byte ($E5, single-byte reserved word -- Group C).
; Bridges IX<->HL like ev_str_arg/ev_ff_cvi.
;
; The first argument's type tells the forms apart: a string is a$ (p = 1), a number is p.
;
; a$ is held (str_hold) while b$ is evaluated. p<1 is a function
; error; the search itself (empty b$ / p past LEN(a$)) is instr_search's contract.
;
; The token cursor is in HL while this parses and goes back into IX right before the
; return, so ev_f's "IX = cursor past the call" holds.
ev_f_instr:
                call    ixsp_open
                                           ; INSTR without '(' -> deferred syntax error
                push    ix
                pop     hl
                call    eval_any
                ld      a,(FACTYP)
                cp      3
                jr      z,efi_have_a        ; a$: the 2-argument form
                call    get_byte_arg        ; DE = p, 1..255 (or aborts)
                or      a
                jp      z,gb_illegal
                push    de                  ; guard p                             [p]
                call    skip_comma
                jp      nz,ev_f_empty       ; no ',': raises, SP is reset with it
                call    str_eval_next       ; past ',', STRPTR -> a$
                jr      efi_dup_a
efi_have_a:
                ld      de,1                ; default p = 1 (two-arg form)
                push    de                  ; guard p                             [p]
efi_dup_a:
                push    hl                  ; guard cursor (past a$)              [p][cursor]
                call    str_hold            ; HL = the word that keeps a$
                pop     de                  ; DE = cursor                         [p]
                ex      (sp),hl             ; HL = p; top := the word             [a]
                push    hl                  ;                                     [a][p]
                ex      de,hl               ; HL = cursor (restored)
                call    skip_comma          ; Z iff ',' (skips spaces first)
                jp      nz,ev_f_empty       ; malformed (raises; SP re-based, see above)
                call    str_eval_next       ; past ',', STRPTR -> b$
                ; Nothing is evaluated after b$, so its descriptor is used where it is.
                call    skip_spaces         ; `INSTR(a$,b$ )` -- a space before ')'
                cp      ')'
                jp      nz,ev_f_empty       ; missing ')' (raises; SP re-based, see above)
                inc     hl                  ; HL = cursor, past ')'
                pop     bc                  ; BC = p                              [a]
                ex      (sp),hl             ; HL = a$'s word                      [cursor]
                call    str_resolve         ; HL = its descriptor, where it is now
                ld      de,(STRPTR)         ; DE = b$'s
                call    instr_search        ; HL = the 1-based match, or 0
                ex      de,hl
                pop     ix                  ; IX = cursor (bridge back to ev_f's convention)
                jp      flt_int_result      ; INSTR returns an int even when a float rode
                                            ; in via p or a nested STR$ arg (float.asm;
                                            ; clobbers A only, then ret to the caller)

; ===========================================================================
; String compare: the six relational operators on two string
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

; --- type_mismatch_set: a string compared with a number, or a string with no relational
; operator after it, where a number is needed: Type mismatch. An operand's own fault was
; raised before (`WIDTH 0*(1/0)+(A$<5)` is Division by zero; docs/spec-basic-tmfp.md).
type_mismatch_set:
                ld      a,ERRNO_TYPEMM      ; Type mismatch
                jp      raise_now

; --- DSKO$ d,s: write the sector buffer to sector s --------------------------
; (docs/spec-basic-dskio.md.)
; H.DSKO is called as MS-BASIC calls it (HL past DSKO$, A = its byte): the disk ROM
; parses, writes and leaves through NEWSTT, as KILL (ex_kill). Unclaimed (no disk
; ROM): Illegal function call, before any argument is read.
ex_dsko:
                ; Evidence: evidence/AE_sliceB_hooks.out.
                call    zb_chrgtr
                call    H_DSKO
                jp      gb_illegal

