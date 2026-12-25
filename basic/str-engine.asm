; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; str-engine.asm -- the string expression engine.
; ===========================================================================
; This file is assembled into the reclaimed page-0 low region. The string-VALUE
; layer it builds on is basic/strvar.asm, and strings are made by basic/strmake.asm. It
; holds the string
; functions (LEN, ASC, VAL, CHR$, STR$, LEFT$, RIGHT$, MID$ and the MID$ statement,
; HEX$, OCT$, BIN$, SPACE$, INKEY$, STRING$), heap_reset, frame_room, and several error-raising helpers.
; See docs/spec-basic-arrays-slice4a-string-heap.md and basic/PROVENANCE.md.
; Every string descriptor is a uniform 3-byte [len:1][ptr:2] triple; `ptr` points at a
; body in the string heap (a compacting allocator in the overflow ROM tenant,
; overflow/strheap.asm) or somewhere stable outside it (a token-stream literal, STRSCR,
; STR_EMPTY, a channel's record for a FIELDed variable). Temporaries live on a
; temp-descriptor stack (§6). An operand that has to survive another evaluation is held
; by one word (str_hold) and never copied for it; each operation makes one new string
; from its operands where they are, as on the VG-8020.
;
; Clean-room: original code. Concatenation SEMANTICS are from the public MSX-BASIC language
; reference; the temp-descriptor stack, the heap descriptor layout, and the
; GC are zerobas's own design (overflow/strheap.asm's own header has the full
; provenance/deviation notes). No disassembly.
; ===========================================================================

; ===========================================================================
; String-heap glue (main-ROM side, spec §9/§10): a thin wrapper around the
; OVF_IDX_STRHEAP tenant (the collector lives in overflow/strheap.asm) plus the
; temp-descriptor stack (§6). Every string-producing routine below ends in
; basic/strmake.asm.
; ===========================================================================

; ixsp_paren_req -- `(` is required: anything else is a Syntax error, raised. Shared
; with basic/expr.asm.
ixsp_paren_req:
                call    ixsp_paren
ixsp_unwind:
                ret     z                   ; Z: `(` was present
                jp      ev_f_empty          ; Syntax error

; --- sh_go: run string-heap op A on a Z80-stack parameter block ---------------
; The tenant's arguments and results ride in a block pushed here for the length of
; one op; its address goes to the tenant in HL (ovf_call and CALSLT pass HL) and
; the tenant addresses it through IY.
;   in : A = the op; HL / DE / BC = the three argument words (layout per op: the
;        SHB_* equates in overflow/strheap.asm); L = the length for the ops that take one.
;        Op 9 also takes a 4th word (START / COUNT) pushed right before
;        `call sh_go`.
;   out: A = the ERR slot (or CMP's bits), Z iff 0, CF = 0; HL / DE / BC = the three
;        words as the tenant left them -- its results, or the caller's own values
;        where the op writes none (an op that writes no BC keeps it).
; Clobbers IX, IY.
; Expression-time ops enter through `sh_go_g` (basic/main.asm), which tests the stack
; first. This raw entry serves the statement-time users: MID$()= and mid_own, INPUT's
; inp_val, ctl_reset, ms_blk's statement callers.
; Evidence: tools/pin_plan.py.
sh_go:
                push    bc                  ; blk+6
                push    de                  ; blk+4
                push    hl                  ; blk+2
                ld      h,a
                push    hl                  ; blk+0 = L, blk+1 = the op
                ld      hl,0
                add     hl,sp               ; HL = the block
                ld      ix,OVF_ENTRY_BASE_P0 + 3*OVF_IDX_STRHEAP
                call    ovf_call
                pop     af                  ; A = blk+1: ERR (the tenant overwrote the op)
                pop     hl
                pop     de
                pop     bc
                or      a                   ; Z iff ERR = 0, CF = 0
                ret

; --- frame_room -- are DE bytes free between the variables and the newest frame? CF=1: no. -
; Out: HL = (SAVSTK). Clobbers A, DE. No wrap: STREND < $FF00.
frame_room:
                ld      hl,(STREND)
                add     hl,de
                ex      de,hl
                ld      hl,(SAVSTK)
                rst     $20
                ret
; --- pdf_badname: a structurally malformed 8.3 filename -> ERR 56 ----------
; Raises `Bad file name` and stops (KILL/LOAD/SAVE/OPEN/FILES). The message is
; overflow/errmsg.asm em_bad_filename; err_msgtab[56] is the err_subhosted marker.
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

; --- the string stores: STRSCR's bytes, or the string at HL, into (TGT_ADDR); the string in hand (STRPTR) into HL ---
; Bytes that lie in the program text are stored by reference and cost no string space, as on the VG-8020 (a literal, a
; DATA item); an edit, NEW or LOAD clears the variables, so no reference can dangle. Any other string is copied.
; Evidence: probes/basic/basic_probe_litref.py, probes/basic/basic_probe_readref.py.
tgt_store_str:
                call    strscr_desc
tgt_store_desc:
                ld      (STRPTR),hl
                ld      hl,(TGT_ADDR)
let_ref_at:
                push    hl                  ; [the target]
                ld      hl,(STRPTR)
                push    hl                  ; [the target][the string]
                call    desc_in_text        ; Z: the bytes are in the program text
                pop     hl
                pop     de
                jr      nz,lra_copy
                ld      bc,3
                ldir
                ret
lra_copy:
                ld      bc,(TEMPPT)
                push    bc
                call    str_store
                pop     hl
                ld      (TEMPPT),hl         ; the string's temporary goes
                ret

; ===========================================================================
; Shared low-region helpers. Page 1 reaches them by ordinary in-slot call (page 1 and
; the low region are the main ROM's co-mapped slot-0 pages). Not reachable from a
; page-0 overflow ROM tenant; every caller is main-ROM code.
; ===========================================================================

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
; never mutated, and its ptr sits outside the string space so it is never a GC root).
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
                ld      (STRPTR),hl
; the tail of a string operand read with the cursor in HL: it is on the stack
sfi_done:
                pop     hl
                jp      str_eval_ok

; --- print_strval: emit the [len][ptr] descriptor at STRPTR via pchar.
; print.asm / printusing reach it by in-slot call.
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
                rst     $18                 ; screen, printer or file; preserves all
                inc     hl
                djnz    psv_lp
                ret

; --- lpt_flush: end a partial PRINTER line -----------------------------------
; If the printer head is mid-line, send CR/LF and return it to column 0. Called from
; `repl` on every return to command level: a partial line is flushed there, not at the
; end of the statement (docs/lptverb-msx1-characterization.md §2.9: `LPRINT"A";` then
; a separate `PRINT LPOS(0)` reads 0, the same two on one line read 3).
;
; Calls LPTOUT directly, not pchar: `repl` clears PRTFLG right afterwards and the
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

; curlin_direct: from here on what runs is a typed line: no line number, ERL 65535. No statement runs yet: SAVTXT names
; MS-BASIC's empty one, so RESUME NEXT after an error in crunching ends the line. Clobbers HL.
; Evidence: evidence/runcells_probe.out.
curlin_direct:
                ld      hl,$FFFF
                ld      (CURLIN),hl
                ld      hl,ENDPRG
                ld      (SAVTXT),hl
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
; listed via kwtable.inc; these are the handlers.
;
; Clean-room: original code. The verb semantics (1-based MID$, LEFT$/RIGHT$
; head/tail clamps, ASC "" = error, VAL's leading-parse, STR$'s leading blank for
; non-negatives) are from the public MSX-BASIC language reference; CHR$'s 0..255
; domain and VAL's float parse follow the reference as measured. Results transit
; the heap-backed temp-descriptor stack, zerobas's own design. No disassembly.
; ===========================================================================

; --- helpers ---------------------------------------------------------------

; fn_str: a string is wanted: HL = its descriptor. A temporary is used up; its bytes stay until the next one is made.
fn_str:
                call    str_only
                ld      hl,(STRPTR)
                jp      str_release_top     ; keeps HL
fn_len:
                call    fn_str
                ld      a,(hl)
                jp      ev_ret_e
fn_asc:
                call    fn_first
                jp      ev_ret_e
fn_first:                                   ; A = the string's first character; none is Illegal function call
                call    fn_str
                ld      a,(hl)
                or      a
                jp      z,gb_illegal
                call    pu_deref_body
                ld      a,(hl)
                ret
; VAL: the number at the string's start (str_val). It never refuses, except a base
; literal: `VAL("&")` and `VAL("&17")` are Syntax error, `VAL("&H1FFFF")` is Overflow, on both references.
fn_val:
                call    fn_str
                ld      e,(hl)              ; the length
                ld      d,0
                call    pu_deref_body
                call    str_val
                ret     nc
                jp      raise_now           ; A = the error number

; str_val: val_read for DE bytes (255 at most) at HL. A 0 stands behind them for as long as that takes.
; out: CF clear: as val_read, and A = the first character behind the number that is no blank, 0 and Z for none. CF set: A = the error.
str_val:
                push    hl
                add     hl,de
                ld      b,(hl)
                ld      (hl),d
                ex      (sp),hl             ; [the end]
                push    bc                  ; [the byte that was there]
                call    val_read
                jr      c,sv_back
                call    nr_char
                or      a
sv_back:
                pop     bc
                pop     hl
                ld      (hl),b
                ret

fn_chr:
                call    get_byte_arg
                ld      a,1
                jp      shx_fill            ; E = the character

; STR$(n): the decimal text of n as PRINT shows it, without the blank behind it.
; Evidence: evidence/strflt_probe.py.
fn_strd:
                call    fn_num
                jr      nz,fst_float
                ld      a,d                 ; C = 1 for the blank in front of 0 and up
                cpl
                rlca
                and     1
                ld      c,a
                call    pu_fmt_int          ; DE = the text, a `-` and the digits; B = its length; C kept
                ex      de,hl
                jr      fst_make
fst_float:
                call    flt_fmt             ; HL = the text with its blank or sign, ending in a blank and 0
                push    hl
                ld      bc,$FE00
fst_len:
                inc     b
                ld      a,(hl)
                inc     hl
                or      a
                jr      nz,fst_len
                pop     hl
fst_make:                                   ; HL = the text, B = its length, C = the blanks in front
                push    hl
                ld      a,b
                add     a,c
                push    bc
                call    str_temp_alloc      ; HL = the temporary, DE = its bytes
                pop     bc
                ld      (STRPTR),hl
                pop     hl
                ld      a,c
                or      a
                jr      z,fst_copy
                ld      a,' '
                ld      (de),a
                inc     de
fst_copy:
                ld      c,b
                ld      b,0
                ldir
                jp      str_is

; --- ev_optab: the evaluator's operand tokens ---------------------------------
; Read by ev_disp (basic/expr.asm): first the $FF functions by their second byte, then the
; tokens USR .. POINT. Pure data.
ev_optab:
                dw      str_fn_left         ; $81 LEFT$
                dw      str_fn_right        ; $82 RIGHT$
                dw      str_fn_mid          ; $83 MID$
                dw      fn_sgn              ; $84 SGN
                dw      fn_int              ; $85 INT
                dw      fn_abs              ; $86 ABS
                dw      fn_sqr              ; $87 SQR
                dw      fn_rnd              ; $88 RND
                dw      fn_sin              ; $89 SIN
                dw      fn_log              ; $8A LOG
                dw      fn_exp              ; $8B EXP
                dw      fn_cos              ; $8C COS
                dw      fn_tan              ; $8D TAN
                dw      fn_atn              ; $8E ATN
                dw      fn_fre              ; $8F FRE
                dw      fn_inp              ; $90 INP
                dw      fn_pos              ; $91 POS
                dw      fn_len              ; $92 LEN
                dw      fn_strd             ; $93 STR$
                dw      fn_val              ; $94 VAL
                dw      fn_asc              ; $95 ASC
                dw      fn_chr              ; $96 CHR$
                dw      fn_peek             ; $97 PEEK
                dw      fn_vpeek            ; $98 VPEEK
                dw      fn_space            ; $99 SPACE$
                dw      fn_oct              ; $9A OCT$
                dw      fn_hex              ; $9B HEX$
                dw      fn_lpos             ; $9C LPOS
                dw      fn_bin              ; $9D BIN$
                dw      fac_to_int_strict_reset ; $9E CINT
                dw      fac_to_sng          ; $9F CSNG
                dw      fac_to_dbl          ; $A0 CDBL
                dw      fn_fix              ; $A1 FIX
    IF I1_RESIDENT
                dw      fn_stick            ; $A2 STICK
                dw      fn_strig            ; $A3 STRIG
    ELSE
                dw      trap_syntax, trap_syntax
    ENDIF
                dw      fn_pdl              ; $A4 PDL
                dw      fn_pad              ; $A5 PAD
                dw      fn_dskf             ; $A6 DSKF
                dw      fn_fpos             ; $A7 FPOS
                dw      fn_cvi              ; $A8 CVI
                dw      fn_cvs              ; $A9 CVS
                dw      fn_cvd              ; $AA CVD
                dw      fn_eof              ; $AB EOF
                dw      fn_loc              ; $AC LOC
                dw      fn_lof              ; $AD LOF
                dw      fn_mki              ; $AE MKI$
                dw      fn_mks              ; $AF MKS$
                dw      fn_mkd              ; $B0 MKD$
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

; maxf_set: MAXFILES = A, the string space as it is. Keeps HL.
maxf_set:
                push    hl
                push    af
                ld      hl,(MEMSIZ)
                ld      de,(STKTOP)
                or      a
                sbc     hl,de
                ld      b,h
                ld      c,l
                ld      de,(HIMEM)
                pop     af
                push    af
                call    mem_layout
                ld      bc,MAXF_ROOM
                call    mem_fit
                call    mem_set
                pop     af
                ld      (MAXF),a
                pop     hl
                ret

; heap_cells: the cells that follow from MEMSIZ: FRETOP = MEMSIZ (nothing in the string
; space), FILTAB = MEMSIZ + 2 with its table, and the next word (NULBUF) = FCB #0 + 9 =
; FILTAB + 2*(MAXF+1) + 9. Clobbers A, B, C, H, L.
heap_cells:
                ld      hl,(MEMSIZ)
                ld      (FRETOP),hl
                inc     hl
                inc     hl
                ld      (FILTAB),hl
                ld      a,(MAXF)
                inc     a
                add     a,a
                add     a,9
                ld      c,a
                ld      b,0
                add     hl,bc
                ld      (FILTAB+2),hl       ; NULBUF
                jp      filtab_fill         ; ... and FILTAB's table (float.asm)

; filtab_fill: entry (heap_cells' tail jump); the rest is float.asm ftf_a.
filtab_fill:
                push    de
                ld      hl,(FILTAB)
                ld      a,(MAXF)
                inc     a
                jp      ftf_a

; mxf_require_end: MAXFILES's operand must be the last thing in the statement.
; Callers: files.asm (MAXFILES) and basic/save.asm bsv_open (BSAVE's disk arm, which
; must refuse trailing junk before disk.rom opens the file, in the CF-3300's order).
; `stmt_bare_end` (interp.asm) does its own `inc hl`, so the `dec hl` cancels it and
; leaves HL where eval_byte_arg left it. On the Z path HL has been walked past any
; spaces onto the ':' or the $00, which is what exec_stmt wants.
; Evidence: evidence/bsave_hook_run.out.
mxf_require_end:
                dec     hl
                call    stmt_bare_end       ; Z iff the statement ends here
                ret     z
                jp      stmt_error          ; anything else -> ERR 2, raised before
                                            ; the CLEAR that would eat the variables

; msg_redo: data, read by `ld hl,msg_redo` only (basic/input.asm).
; Evidence: tools/pin_plan.py.
msg_redo:       db      "?Redo from start",0
; rn_undefined -- RENUM's report text; read through p0cb from overflow/pgmedit.asm.
rn_undefined:   db      "Undefined line ",0

; --- flt_neg: flip FAC's sign bit (a value-0 lead byte is exempt) ----------------
flt_neg:
                ld      a,(FAC)
                or      a
                ret     z
                xor     $80
                ld      (FAC),a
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
                ret                         ; `in` preserves HL, so no guard is
                                            ; needed (as in do_out below)

; --- ex_copy: COPY "src" TO "dst" ---------------------------------------------
; Calls the hook the way MS-BASIC does: HL = the text past the token, A = its first
; byte (CHRGTR's). The disk ROM does the rest (names, errors, exit through NEWSTT),
; so the same handler serves a foreign BASIC. A claimed cell never returns here; an
; unclaimed one is a bare `ret`.
; Evidence: evidence/AE_fbhook1.out.
ex_copy:
    IF DEFINED MSX2_BASIC
                rst     $10
                ld      ix,$018D            ; the sub-ROM's COPY: the screen, arrays, and those with a file
                call    $015F               ; EXTROM
                ret     nc
                dec     hl                  ; a file to a file: HL is on what follows the word again
    ENDIF
                ld      de,H_COPY
                jp      stmt_hook

    IF BASICINT_PINS
; STRINI ($6627), MS-BASIC's string-result start (a disk ROM's MKI$ / MKS$ / MKD$ call it through CALBAS):
; A bytes of string space, with a descriptor for them at DSCTMP (our RVDESC). Measured on the reference:
; in A = the length; out DE = the body, HL = DSCTMP = [length, body], A = the length, FRETOP fallen by
; the length (evidence/AE_nmscalbas_ref.out). No room after a collection: Out of string space.
ms_strini:
                call    str_room
                ld      hl,RVDESC
                push    hl
                call    sst_put
                pop     hl
                ret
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
; are not supported (spec §7). Uses str_target_parse (LHS), eval (n/m)
; and str_eval (RHS). Clean-room: original code; semantics from the public MSX-BASIC
; reference. No disassembly.
;
; Entered with HL on the selector byte, past the $FF prefix: ex_ff_stmt
; (basic/program.asm) has already consumed it. Clobbers A, BC, DE, HL.
;
; A$ and B$ are [len:1][ptr:2] descriptors. The write target is A$'s current body
; (dereferenced from (TGT_ADDR), +n-1 for the 1-based position); the overwrite is in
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
                call    str_target_parse    ; it exists from here on, whatever fails below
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
                jp      nz,stmt_error
                ; skip_spaces is needed here: nothing ahead of this separator
                ; skips spaces, and `MID$(A$,2) ="X"` must be accepted. The other
                ; separators need no skip: str_target_parse and eval leave HL past
                ; trailing spaces.
                rst    $10                 ; past ')' and any spaces
                cp      EQ_TOKEN            ; '=' crunches to $EF
                jp      nz,stmt_error
                call    str_eval_next       ; past '=', STRPTR -> RHS
                                            ; B$; HL = post-B$ cursor, CF=ok
                ; --- compute + copy. HL = the continue cursor (keep it). ---
                ; The range checks, the avail/cap derivation, k=min(cap,Lb) and the
                ; byte overwrite are done by the overflow ROM tenant (overflow/strheap.asm
                ; sh_mid_store, op 9; an ERR is its range error).
                pop     de                  ; DE = m           stack: [n]
                ex      (sp),hl             ; HL = n, stack: [cursor] (guarded
                                            ; across the call)
                push    hl                  ; [cursor][n]: n (full 16-bit; sub-side range-
                                            ; checks 1..255 itself)
                push    de                  ; [cursor][n][m]
                ld      hl,(STRPTR)
                push    hl                  ; [cursor][n][m][B$]
                ld      hl,(TGT_ADDR)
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
; from FCB #0 = (FILTAB) + 2*(MAXF+1). The disk ROM (disk/kernel-chanout.asm dout_blk) and ms_blk
; find a channel's block here.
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
; string points at the DATA text (tgt_store_desc), and on the VG-8020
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

; --- fn_hex / fn_oct / fn_bin: the radix-text family -------------
; HEX$(n) / OCT$(n) / BIN$(n) -> text of n viewed as an unsigned 16-bit value,
; base 16 / 8 / 2, no leading zeros, always >=1 digit (HEX$(0)="0",
; HEX$(-1)="FFFF"). One body, three entries: the only parameter is the mask of a
; digit's bits, kept across `eval` on the stack.
fn_hex:
                ld      c,$0F
                jr      fn_radix
fn_oct:
                ld      c,$07
                jr      fn_radix
fn_bin:
                ld      c,$01
fn_radix:                                   ; C = the mask
                push    bc
                call    fac_to_int_addr     ; DE = n: the address domain
                pop     bc
                ex      de,hl
                call    radix_text
                push    de                  ; [the digits]
                ld      a,low (FOUTBUF+16)
                sub     e                   ; A = how many
                call    str_temp_alloc
                ld      (STRPTR),hl
                pop     hl
                ld      c,a
                ld      b,0
                ldir
                jr      str_is
; radix_text: HL in base C+1 (C = 1, 7 or 15) -> DE = its digits, which end at FOUTBUF+16 with a 0 behind them.
; Clobbers A, B, HL.
radix_text:
                ld      de,FOUTBUF+16       ; they go in backwards from here (16 at most)
                xor     a
                ld      (de),a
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
                ret

; --- shx_fill: the last step of CHR$, SPACE$ and STRING$: A times the character E.
shx_fill:
                push    de
                call    str_temp_alloc
                ld      (STRPTR),hl
                pop     bc                  ; C = the character
                or      a
                jr      z,str_is
                ld      b,a
shf_lp:
                ld      a,c
                ld      (de),a
                inc     de
                djnz    shf_lp
str_is:                                     ; the operand is a string, at STRPTR
                ld      a,3
                ld      (FACTYP),a
                ret

fn_space:
                call    get_byte_arg        ; A = the count
                ld      e,' '
                jr      shx_fill

; str_fn_inkey: INKEY$ -> a 0- or 1-character string. Samples the keyboard once,
; non-blocking: CHSNS ($009C) reports Z = buffer empty / NZ = a key waits; on a
; key, CHGET ($009F) consumes it (non-blocking because CHSNS just saw it). No
; arguments/parens: HL just steps past the INKEY_TOKEN. Control keys pass through
; as their raw code. Entered with IX on the INKEY_TOKEN ($EC).
str_fn_inkey:
                inc     ix
                ld      hl,STR_EMPTY        ; no key: the shared "", no temporary
                ld      (STRPTR),hl
                call    CHSNS               ; Z = keyboard buffer empty
                jr      z,str_is
                call    CHGET               ; A = the waiting key
                ld      e,a
                ld      a,1
                jr      shx_fill

; STRING$(n,c) / STRING$(n,x$) -> n copies of a character, given as its code or as a string's first character. An empty
; string is Illegal function call, after the test for the `)`. Entered with IX on the token.
; Evidence: evidence/stringempty_run.out.
str_fn_string:
                call    ixsp_open
                call    ev_byte
                push    af                  ; [the count]
                call    ev_comma
                call    ev_logic
                ld      a,(FACTYP)
                cp      3
                jr      z,sfg_str
                call    get_byte_arg        ; E = the character
                call    ev_close
                jr      sfg_fill
sfg_str:
                call    ev_close
                call    fn_first
                ld      e,a
sfg_fill:
                pop     af
                jr      shx_fill

; ev_comma: a `,` must follow; IX past it. ev_comma_byte: a `,` and a byte. ev_byte: a byte: A = E = it, 0..255.
ev_comma_byte:
                call    ev_comma
ev_byte:
                call    ev_logic
                jp      get_byte_arg
ev_comma:
                call    ev_sp
                cp      ','
                jp      nz,ev_f_empty
                inc     ix
                jp      set_factyp2         ; as eval: a digit does not say it is an integer

; INSTR([p,]a$,b$) -> the 1-based place of b$ in a$, from place p (1) on; 0 if it is not there. The first argument's
; type tells the forms apart. a$ is held as one word (str_hold) while b$ is evaluated. Entered with IX on the token.
ev_f_instr:
                call    ixsp_open
                call    ev_logic
                ld      a,(FACTYP)
                cp      3
                jr      nz,efi_place
                ld      de,1
                push    de                  ; [p]
                jr      efi_have_a
efi_place:
                call    get_byte_arg
                or      a
                jp      z,gb_illegal
                push    de                  ; [p]
                call    ev_comma
                call    ev_logic
                call    str_only
efi_have_a:
                call    str_hold            ; HL = the word that keeps a$
                push    hl                  ; [p][a$]
                call    ev_comma
                call    ev_logic
                call    str_only
                call    ev_close
                ; Nothing is evaluated after b$, so its descriptor is used where it is.
                pop     hl
                call    str_resolve         ; HL = a$'s descriptor, where it is now
                pop     bc                  ; C = p
                ld      de,(STRPTR)         ; DE = b$'s
                push    ix
                call    instr_search        ; HL = the 1-based match, or 0
                pop     ix
                ex      de,hl
                jp      set_factyp2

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
                ld      de,H_DSKO
                jp      stmt_hook

