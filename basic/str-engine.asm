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
; body in the string space (basic/strmake.asm, collected by basic/strspace.asm) or somewhere stable outside it (a token-stream literal, STRSCR,
; STR_EMPTY, a channel's record for a FIELDed variable). Temporaries live on a
; temp-descriptor stack (§6). An operand that has to survive another evaluation is held
; by one word (str_hold) and never copied for it; each operation makes one new string
; from its operands where they are, as on the VG-8020.
;
; Clean-room: original code. Concatenation SEMANTICS are from the public MSX-BASIC language
; reference; the temp-descriptor stack, the heap descriptor layout, and the
; collector are zerobas's own design. No disassembly.
; ===========================================================================

; --- frame_room -- are DE bytes free between the variables and the newest frame? CF=1: no. -
; Out: HL = (SAVSTK). Clobbers A, DE. No wrap: STREND < $FF00.
frame_room:
                ld      hl,(STREND)
                add     hl,de
                ex      de,hl
                ld      hl,(SAVSTK)
                rst     $20
                ret
; desc_in_text -- DE = the bytes of the descriptor at HL; Z iff they lie, an empty string's too, below VARTAB, i.e. in the program text (mid_own uses the same rule). Such a string costs
; the string space nothing when assigned, as on the VG-8020: the rule is where the
; bytes are, not what kind of operand it was.
;   in: HL = a descriptor. Clobbers A, DE, HL.
desc_in_text:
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

; --- the string stores: the text in BUF, or A bytes at HL, into the target at DE; the string in hand (STRPTR) into HL ---
; Bytes that lie in the program text are stored by reference and cost no string space, as on the VG-8020 (a literal, a
; DATA item); an edit, NEW or LOAD clears the variables, so no reference can dangle. Any other string is copied.
; Evidence: probes/basic/basic_probe_litref.py, probes/basic/basic_probe_readref.py.
buf_string:                                 ; the text in BUF, up to its 0
                ld      hl,BUF
                call    text_len
buf_store:                                  ; A bytes at HL
                call    mk_rvdesc           ; (DE is kept)
                ex      de,hl
let_ref_at:
                push    hl                  ; [the target]
                ld      hl,(STRPTR)
                push    hl                  ; [the target][the string]
                call    desc_in_text        ; Z: the bytes are in the program text
                pop     hl
                pop     de
                push    hl
                jr      nz,lra_copy
                ld      bc,3
                ldir
                jr      lra_drop
lra_copy:
                call    str_store
                pop     hl
                jp      c,str_drop          ; a temporary's bytes went over to the variable
                call    str_drop
                ld      de,RVDESC           ; a copy was made: the references free its descriptor too
                jp      H_FRET
lra_drop:
                pop     hl
                jp      str_drop            ; the string's temporary goes

; ===========================================================================
; Shared low-region helpers. Page 1 reaches them by ordinary in-slot call (page 1 and
; the low region are the main ROM's co-mapped slot-0 pages).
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
                ld      (STRPTR),hl
                ret

; str_eval_plus (a leading `+` on a string operand) is in basic/main.asm.

; --- str_eval_lit: a '"'-quoted literal -> a [len][ptr] rvalue descriptor -----
; over the literal's bytes in place in the tokenised line (zero-copy: a literal is
; never mutated, and its ptr sits outside the string space so it is never a GC root).
; Entered with HL on the opening quote; advances HL past the closing quote.
; ev_f reaches it by jp.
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
                pop     de                  ; DE = the literal's bytes
                push    hl                  ; guard the advanced cursor
                call    str_push            ; a temporary, as on the references: eleven of them open are too many
                jp      sfi_done


; --- print_strval: emit the [len][ptr] descriptor at STRPTR via pchar.
; print.asm / printusing reach it by in-slot call.
; Clobbers A, B, HL.
print_strval:
                call    fn_str
                ld      b,(hl)              ; B = length
                ld      a,b
                or      a
                ret     z                   ; empty string -> nothing to print
                call    pu_deref_body       ; HL = body
psv_lp:
                ld      a,(hl)
                rst     $18                 ; screen, printer or file; preserves all
                cp      13
                call    z,cr_col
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

; --- str_hold / str_resolve: a string operand kept while more is evaluated ----
; str_hold: (STRPTR) = the operand -> HL = the one word to keep. A scalar or a temp
; stays put, so the word is its descriptor's address. An array element moves when a
; new scalar shifts the arrays, but never within them: the word is its distance from
; ARYTAB, below $8000. A literal is a temporary. Anything else is copied.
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
                ld      hl,(STRPTR)
                ld      de,PARM1
                rst     $20                 ; above the temporaries lie only a running call's formals: a call
                ret     nc                  ; inside it puts them back in their place
shl_other:
                jp      str_own             ; a temp stays, a work cell is copied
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
fn_asc:
                call    fn_first
                jp      ev_ret_e
fn_first:                                   ; A = the string's first character; none is Illegal function call
                call    fn_str
                ld      a,(hl)
                call    err_ill_0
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
; Evidence: evidence/strflt_probe.py@75c35e018.
fn_strd:
                call    num_text
fn_text:                                    ; the text at HL, up to its 0, as a new string
                call    str_text            ; a temporary for it where it is, and one with a copy
                ld      e,a
                ld      d,0
                call    str_piece
                jp      str_is
; str_text: the text at HL, up to its 0 -> HL = a temporary for it, A = its length
str_text:
                call    text_len
                ex      de,hl
                jp      str_push
; text_len: A = the length of the text at HL, up to its 0. Clobbers BC; HL is kept.
text_len:
                push    hl
                xor     a
                ld      b,a
                ld      c,a
                cpir
                ld      a,c
                cpl
                pop     hl
                ret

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
                dw      fac_to_int_strict ; $9E CINT
                dw      fac_to_sng          ; $9F CSNG
                dw      fac_to_dbl          ; $A0 CDBL
                dw      fn_fix              ; $A1 FIX
                dw      fn_stick            ; $A2 STICK
                dw      fn_strig            ; $A3 STRIG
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
                dw      err_syntax          ; $DF no operand
                dw      evnf_not            ; $E0 NOT
                dw      ev_f_erlfn          ; $E1 ERL
                dw      ev_f_errfn          ; $E2 ERR
                dw      str_fn_string       ; $E3 STRING$
                dw      err_syntax          ; $E4 no operand
                dw      ev_f_instr          ; $E5 INSTR
                dw      err_syntax          ; $E6 no operand
                dw      ev_f_varptr         ; $E7 VARPTR
                dw      ev_f_csrlin         ; $E8 CSRLIN
                dw      ev_f_attr           ; $E9 ATTR$: an extension's
                dw      str_dski            ; $EA DSKI$
                dw      err_syntax          ; $EB no operand
                dw      str_fn_inkey        ; $EC INKEY$
                dw      ev_f_point          ; $ED POINT
; --- str_cmp_bits: compare two strings ----------------------------------------
; in: HL = the left descriptor, DE = the right one. out: A = 1 (left < right), 2 (equal),
; 4 (left > right), the encoding of cmp16_bits (basic/expr.asm). Unsigned bytes; when one
; string is the other's beginning the shorter is less. BC is kept; clobbers DE, HL, F.
str_cmp_bits:
                push    bc
                ld      b,(hl)              ; B = the left length
                call    pu_deref_body
                ex      de,hl
                ld      c,(hl)              ; C = the right length
                call    pu_deref_body       ; HL = the right bytes, DE = the left ones
                inc     b
                inc     c
                or      a
scb_lp:
                dec     b
                jr      z,scb_left
                dec     c
                jr      z,scb_ne            ; only the right one ended: greater
                ld      a,(de)
                cp      (hl)
                inc     de
                inc     hl
                jr      z,scb_lp
scb_ne:
                pop     bc
                jp      rel_ne
scb_left:                                   ; the left one ended: the right one too?
                dec     c
                scf
                jr      nz,scb_ne
                pop     bc
                ld      a,2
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
                call    mem_layout
                ld      bc,MAXF_ROOM
                call    mem_fit
                pop     af
                ld      (MAXF),a
                call    mem_set
                pop     hl
                ret

; mxf_require_end: MAXFILES's operand must be the last thing in the statement.
; `stmt_bare_end` (interp.asm) does its own `inc hl`, so the `dec hl` cancels it and
; leaves HL where eval_byte_arg left it. On the Z path HL has been walked past any
; spaces onto the ':' or the $00, which is what exec_stmt wants.
; Evidence: evidence/bsave_hook_run.out.
                                            ; the CLEAR that would eat the variables

; msg_redo: data, read by `ld hl,msg_redo` only (basic/input.asm).
; Evidence: tools/pin_plan.py.
msg_redo:       db      "?Redo from start",13,10,0
; rn_undefined -- RENUM's report text.
rn_undefined:   db      "Undefined line ",0

; --- flt_neg: flip FAC's sign bit (a value-0 lead byte is exempt) ----------------
flt_neg:
                ld      a,(FAC)
                or      a
                ret     z
                xor     $80
                ld      (FAC),a
                ret

                include "basic/csave.asm"
    IF NOT DEFINED MSX2_BASIC
                include "basic/lineseg.asm"
    ENDIF
; MS-BASIC's three moves by VALTYP, which a disk ROM calls directly in page 0 (the NMS 1200's CVI / CVS /
; CVD use $2F08, its MKI$ / MKS$ / MKD$ $2F10 and $2EF3). Each copies VALTYP bytes; "DAC" is DAC+2 for
; VALTYP 2 or 3 and DAC for 4 or 8. Measured on the reference: out HL and DE past the bytes, B = 0,
; C kept, A the last byte (evidence/mathpack_bb.py, evidence/AE_nmscalbas_ref.out).
; get_byte2 -- get_byte_arg, and the value in hand is an integer.
get_byte2:
                call    get_byte_arg
                jp      set_factyp2

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    53
                include "basic/mcl.asm"
    ENDIF
; The descriptor of every string that was never set: its length, 0. In page 0, as the references have theirs, where a
; cartridge in page 1 can read it.
STR_EMPTY:      db      0
; --- neg_de: DE = -DE (two's complement). Clobbers A. ----------------------
; Below $4000: IMULT and IDIV need it, which games call with their own memory in page 1.
neg_de:
                xor     a
                sub     e
                ld      e,a
                sbc     a,a                 ; the borrow
                sub     d
                ld      d,a
                ret
; --- a ,R program that loads a BASIC program ---------------------------------
; Such a program is machine code that loads its BASIC program itself and sets the
; published VARTAB to the program's end. ARYTAB would still sit at the old end, inside
; the new program's text, so when it lies below VARTAB there are no variables and no
; arrays. (On the VG-8020 the variables are unusable after such a move too, until the
; RUN resets them.) The $6CF3 pin comes here too (it jumps to lh_back).
lh_adopt:                                   ; HL = the statement cursor
                push    hl
                ld      hl,(ARYTAB)
                ld      de,(VARTAB)
                rst     $20
                call    c,vars_empty
                pop     hl
                ret
; comma_addr -- a comma and an address, BSAVE's (basic/tapefile.asm)
comma_addr:
                rst     $08
                db      ','
                jp      eval_addr
    IF DEFINED MSX2_BASIC
; exr_go -- a function of the sub-ROM's RAM disk (basic/extdev.asm): H.GEND is called for it too, as for GRP:, CRT:, LPT: and CAS:
exr_go:
                call    H_GEND
                ld      ix,SUB_MEMDEV
                ld      iy,(EXBRSA - 1)     ; IYh = its slot
                jp      CALSLT
    ENDIF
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
lg_eqv:         xor     e
                cpl                         ; EQV = NOT (a XOR b)
                ret

                ds      $2F08 - $, $00
ms_movfm:                                   ; $2F08: (HL) to "DAC"
                ex      de,hl
                call    mvm_dac
                jr      mvm_count
lg_and:         and     e
                ret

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
; CKCNTC ($00BD): ISCNTC (basic/biosfnk.asm), and after a break there is nowhere for CONT to go on. WAIT and INPUT$ use it. In page 0.
; Evidence: evidence/brkcont_probe.out.
ckcntc:
                push    hl
                ld      hl,0
                call    iscntc
                pop     hl
                ret

; --- ex_copy: COPY "src" TO "dst" ---------------------------------------------
; Calls the hook the way MS-BASIC does: HL = the text past the token, A = its first
; byte (CHRGTR's). The disk ROM does the rest (names, errors, exit through NEWSTT),
; so the same handler serves a foreign BASIC. A claimed cell never returns here; an
; unclaimed one is a bare `ret`.
; Evidence: evidence/AE_fbhook1.out.
    IF DEFINED MSX2_BASIC
ex_copy:
                ld      ix,$018D            ; the sub-ROM's COPY: the screen, arrays, and those with a file
                call    $015F               ; EXTROM
                ret     nc
                ld      bc,err_illegal       ; a file to a file is the disk ROM's
                push    bc
                dec     hl
                rst     $10
                jp      H_COPY
    ELSE
                ex_copy equ     H_COPY
    ENDIF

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
; lg_apply: HL = lhs, DE = rhs, BC = apply leaf -> DE = result.
; The byte loop is shared; each leaf is the 2-3 byte ALU core that actually
; distinguishes the six operators. `ld e,d` slides the rhs high byte into E so
; every leaf can name its operand as `e` in both passes.
lg_apply:
                ld      a,l
                call    lg_go
                ld      l,a
                ld      a,h
                ld      e,d
                call    lg_go
                ld      h,a
                ex      de,hl               ; DE = result
                ret

ex_lfiles:
                ld      bc,err_illegal
                push    bc
                ld      a,1                 ; (`ld` keeps CHRGTR's flags)
                ld      (PRTFLG),a          ; the disk ROM prints through OUTDO
                jp      H_FILE
; ===========================================================================
; Sequential file channel. Verbs:
;   OPEN "name" FOR INPUT  AS #n       open the named file for sequential read
;   OPEN "name" FOR OUTPUT AS #n       create/truncate the file for sequential write
;   OPEN "name" FOR APPEND AS #n       open it for writing at its end
;   LINE INPUT #n, A$                  read one line (to CR) into a string var
;   INPUT #n, v[,v...]                 read fields (to ',' or CR) into numeric or
;                                      string variables
;   PRINT #n, <items>                  write PRINT-formatted items to the file
;   CLOSE [#n]                         close the channel
; PRINT# reuses the screen PRINT item loop, whose bytes `pchar` (basic/print.asm)
; sends to the file PTRFIL names. Every disk channel's
; bytes live in disk.rom (its FCB, one row per channel).
;
; Clean-room: original code; verb *semantics* + the FCB-by-name / sequential
; read+write model from the public MSX-BASIC language reference and the black-box
; CF-3300 DSKIO trace (file-channel-protocol.md §2/§3); the byte stream reuses
; fat.asm. No disassembly. See basic/PROVENANCE.md §file channel.
;
; Divergences (own design, quarantined; documented in PROVENANCE.md):
;   * up to FCH_CEIL channels open at once (FCH_CEIL is 15, the reference's
;     ceiling). Channel numbers are range-checked to MAXF. MAXFILES charges
;     267 B of FRE(0) a channel, the reference's figure
;     (evidence/fcbs12_chancost.out).
;   * a value longer than STRMAX is truncated (the string layer's own limit).

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
SCREEN_PART     defl    3
                include "basic/screenmsx1.asm"
    ENDIF
                ds      $2F5C - $, $00
; XDCOMP ($2F5C), the math pack's: DAC against ARG, both doubles. A = $FF with S and carry, 0 with Z, or 1. Evidence: evidence/dblentry_probe.py.
                call    fp_cmp
                sub     2
                ret     z
                ret     c
                dec     a
                ret
; --- ex_cont: CONT statement -- resume a STOPped / broken program ------------
; If a CONT resume point is live (recorded by cont_record at the last run stop,
; and not invalidated by RUN / NEW / CLEAR / a program edit), restore CURLIN and
; go on at OLDTXT. Otherwise report "Can't CONTINUE".
; Reached as a direct-mode statement from the REPL.
; CONT does not consume the resume point (docs/spec-basic-cont-record.md §2.1): a second bare CONT
; re-resumes the
; same point, and after a run that has finished that point is the $0000 end
; marker, so it resumes past the end, runs nothing and returns silently to Ok.
ex_cont:
                ld      hl,(OLDTXT)
                ld      a,h
                or      l
                jr      z,ex_cont_no        ; nothing to continue
                ; The control stack is as the run left it. go_stmt drops what is after CONT on the typed
                ; line, as the VG-8020 does.
                ld      de,(OLDLIN)
                ld      (CURLIN),de
                jp      go_stmt
ex_cont_no:
                ld      a,17                ; Can't CONTINUE, an ordinary error, typed or not
                jp      raise_error         ; (as the VG-8020). Evidence: evidence/contusr_run.out.

pch_filo:
                push    hl
                push    de
                push    bc
                push    af                  ; the byte, in the high half
                call    H_FILO
                pop     af                  ; unclaimed (no disk ROM, so no disk file is open):
                pop     bc                  ; the four words are still stacked
                pop     de
                pop     hl
                ret

                ds      $2F8A - $, $00
                jp      ms_frcint           ; $2F8A: FRCINT (basic/pubent-math.inc)
; RND's multiplier (basic/math-rnd.asm), MSD first, as a double, whose lead byte nothing reads
RND_A:          db      $40,$21,$13,$24,$86,$54,$05,$19
msc0_back:                                  ; where ms_close_a's work ends, for a disk's file and a cartridge's
                ei
                jp      out_nofile          ; no file is current after a close, as in the references: PTRFIL := 0, A = 0

                ds      $2F99 - $, $00
makint:                                     ; $2F99
; MAKINT ($2F99), a published entry (MSX2 Technical Handbook): DAC := the integer HL. A disk ROM's EOF
; (the NMS 1200's, through CALLF) answers -1 through it. Measured on the reference: DAC+2 = HL,
; VALTYP = 2, A = 2, flags and BC / DE / HL kept (evidence/AE_nmscalbas_ref.out); ours the same.
; It must be here in page 0: a CALLF to it maps only page 0, page 1 stays the caller's.
ms_makint:
                ld      (DAC+2),hl
                jp      set_factyp2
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
; (dereferenced from its descriptor, +n-1 for the 1-based position); the overwrite is in
; place inside A$'s own heap body, so no realloc is needed.
; Evidence: evidence/midextra_run.out.
                                            ; (`MID$(5,1)="X"` is 2 on the VG-8020)
                                            ; byte = 0; any D>0 also caps at avail)
                ; skip_spaces is needed here: nothing ahead of this separator
                ; skips spaces, and `MID$(A$,2) ="X"` must be accepted. The other
                ; separators need no skip: str_target_parse and eval leave HL past
                ; trailing spaces.
ex_mid_stmt:                                ; HL behind the token, from ex_ff_stmt
                rst     $08
                db      '('
                call    ptr_named           ; the variable exists from here on, whatever fails below; called from here, not through
                call    str_only            ; str_target_parse: FRE(0) in a subscript counts the stack
                push    de                  ; [the target]
                call    mid_own             ; a string in the program's text gets a copy first, whatever fails below
                call    comma_byte       ; DE = n, 0..255 (or aborts)
                call    err_ill_0
                push    de                  ; [the target][n]
                push    de                  ; a word as the references hold: FRE(0) in m counts the stack
                call    skip_comma
                ld      e,$FF               ; no m: 255
                call    z,eval_byte_arg     ; DE = m, 0..255 (or aborts)
                pop     bc
                pop     bc
                ld      b,e
                push    bc                  ; [the target][m and n]
                rst     $08
                db      ')'
                rst     $08
                db      EQ_TOKEN
                call    str_eval            ; STRPTR -> the new text
                                            ; B$; HL = post-B$ cursor, CF=ok
                ; n characters in, as many as m, the rest of A$ and B$ allow are written over A$'s bytes; its length stays.
                pop     de
                ex      (sp),hl             ; [the cursor], HL = the target
                ld      a,d
                ld      c,a                 ; C = m, E = n
                or      a
                jr      z,ems_end           ; m = 0: nothing is done, wherever n is
                push    hl
                ld      a,(hl)
                sub     e
                jp      c,ems_bad            ; n is behind A$'s end
                inc     a                   ; the characters from n on
                cp      c
                jr      nc,ems_cap
                ld      c,a
ems_cap:
                ld      hl,(STRPTR)
                ld      a,(hl)
                cp      c
                jr      nc,ems_count
                ld      c,a
ems_count:                                  ; C = how many
                ex      (sp),hl             ; [B$], HL = the target
                push    bc
                dec     e
                push    de                  ; [B$][how many][n-1]
                call    pu_deref_body       ; HL = its bytes
                pop     de
                ld      d,0
                add     hl,de
                ex      de,hl               ; DE = where to write
                pop     bc
                pop     hl
                ld      a,c
                or      a
                call    nz,str_copy_n
ems_end:
                call    fn_str              ; B$'s temporary goes
                pop     hl
                ret


; $3042, a math-pack entry a disk ROM calls directly (the NMS 1200's LOF / LOC): DAC to a double.
; The body is basic/pubent-math.inc's; 
; fch_check -- E = a channel number, a byte: the whole rule, for the verbs with no
; exception for channel 0.
fch_check:
                ld      a,e
                or      a
                jp      z,err_notopen_raise ; channel 0 -> ERR 59: a legal number that is
                                            ; merely not open
; fch_check_nz -- entered directly by CLOSE and OPEN, which have already disposed
; of channel 0 themselves. Falls in from fch_check above.
fch_check_nz:
                ld      b,a
                ld      a,(MAXF)
                cp      b                   ; CF set iff ch > MAXF
                jp      c,oo_fail_bfn       ; -> ERR 52
                ld      a,b
                ret

; --- run_prog: execute the stored program (RUN) ------------------------------
; RUN closes the files, clears the variables and the control stacks, then runs lines from the one in HL on.
;
; Where a run is, is two cells, as in MS-BASIC (evidence/runcells_probe.out): CURLIN, the number of the line,
; $FFFF for a typed one, and the place in the text. A place is always a separator: the `:` before a
; statement, or the end byte of the line before, behind which the next line's link and number follow.
; The loop goes from line to line by the text alone, not by the links, as MS-BASIC does.
;
; There is one place where a program goes on: go_line for GOTO, GOSUB, a trap and an error handler, go_stmt
; for RETURN, NEXT, RESUME and CONT. They jump to it from whatever depth they are at: the stack is taken
; back to SAVSTK, the newest FOR or GOSUB frame, as on the references. What ends a run (END, a Break,
; an error) goes to the prompt the same way (repl, basic/repl.asm).
run_prog:
                call    ms_runc             ; HL = the end byte before the first line; (RUN <lineno> does not call H.RUNC)
                inc     hl
; go_line: HL = the line to go on with (its link field).
go_line:
                dec     hl                  ; the end byte before it
; go_stmt: HL = the place to go on at, a `:` or a line's end byte; CURLIN = the line it is in. A statement that moved
; SAVSTK ends here too (FOR, the end of a NEXT loop).
go_stmt:
                ld      sp,(SAVSTK)
; STOP, CTRL-STOP and the traps are looked at by exec_stmt, on every separator.
                jp      exec_stmt

; boot_run -- $4173's routine, where a disk ROM's hand-over jumps after its banner (page 1 = main, the line it
; wrote at BUF+10): the stack from STKTOP, then the hand-over line, RUN or RUN"AUTOEXEC.BAS, whose RUN calls
; H.STKE (MemMan's message lands there), and the prompt.
; Evidence: docs/archive/disk/disk-basic-hooks.md "The hand-over at boot", evidence/AE_zbnms_boot.out.
boot_run:
                ld      sp,(SAVSTK)
                call    autoexec_run        ; the hand-over's RUN"AUTOEXEC.BAS (cload.asm)
                jp      repl                ; read/eval loop (never returns)

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    48
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    48
                include "basic/mcl.asm"
    ENDIF
                ds      $3042 - $, $00
ms_todbl_ent:                               ; $3042
                jp      ms_todbl

; --- relop_bit: A = token -> CF set & B = relation bit, else CF clear -------
; '<' -> 1 (less), '=' -> 2 (equal), '>' -> 4 (greater). --- relop_id: A = the token - GT_TOKEN, one of the three.
relop_bit:
                sub     GT_TOKEN
                cp      3
                ret     nc
relop_id:
                ld      b,a
                inc     b
                ld      a,8
rb_down:
                rrca
                djnz    rb_down
                ld      b,a
                scf
                ret

; --- cmp16_bits: signed compare HL(lhs) vs DE(rhs) -> A = 1/2/4 -------------
; 1 = lhs<rhs, 2 = equal, 4 = lhs>rhs. Clobbers A, HL, flags (DE preserved).
;
; Lives in basic/float-arith.asm (page-0 low region), so the page-0 float core can reach it
; while main-ROM page 1 is switched out; callers here resolve to it by label.

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    46
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    43
                include "basic/mcl.asm"
    ENDIF
; radix_text: HL in base C+1 (C = 1, 7 or 15) -> DE = its digits, which end at FOUTBUF+16 with a 0 behind them.
; Clobbers A, B, HL.
radix_text:
                ld      de,FOUTBUF+16       ; they go in backwards from here (16 at most)
                xor     a
                ld      (de),a
sfr_digit:
                ld      a,l
                and     c
                cp      10                  ; 0..15 to `0`..`9`, `A`..`F`, by a decimal subtraction
                sbc     a,$69
                daa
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

sfi_done:                                   ; the same, and the text is on the stack
                pop     hl
str_is:                                     ; the operand is a string, at STRPTR
                ld      a,3
                jp      fac_is_typ

fn_space:
                call    get_byte_arg        ; A = the count
                ld      e,' '
; --- shx_fill: the last step of CHR$, SPACE$ and STRING$: A times the character E.
shx_fill:
                push    de
                call    str_temp_alloc
                pop     bc                  ; C = the character
                or      a
                jr      z,str_is
                ld      b,a
shf_lp:
                ld      a,c
                ld      (de),a
                inc     de
                djnz    shf_lp
                jr      str_is

; str_fn_inkey: INKEY$ -> a 0- or 1-character string. Samples the keyboard once,
; non-blocking: CHSNS ($009C) reports Z = buffer empty / NZ = a key waits; on a
; key, CHGET ($009F) consumes it (non-blocking because CHSNS just saw it). No
; arguments/parens: HL just steps past the INKEY_TOKEN. Control keys pass through
; as their raw code. Entered with HL on the INKEY_TOKEN ($EC).
str_fn_inkey:
                inc     hl
                ld      de,STR_EMPTY        ; no key: the shared "", no temporary
                ld      (STRPTR),de
                call    CHSNS               ; Z = keyboard buffer empty
                jr      z,str_is
                call    CHGET               ; A = the waiting key
                ld      e,a
                ld      a,1
str_fill:                                   ; shx_fill, and HL is kept
                push    hl
                call    shx_fill
                pop     hl
                ret

; $30D1, the math pack's INT behind its test of the type: DAC := the largest whole number that is not above it. A disk ROM calls it
; with its own code in page 1, so all of it is in page 0. fp_trunc cuts toward 0; a negative number that lost digits by it is one
; less, and a double. Clobbers A, BC, DE, HL. Evidence: evidence/dbldiv_probe.py.
                ds      $30D1 - $, $00
ms_int:
                call    dac_dbl
                ld      de,(DAC)            ; E bit 7 = the sign; fp_trunc keeps DE
                call    fp_trunc            ; CF: a fraction was dropped
                ret     nc
                bit     7,e
                ret     z
                ld      hl,ARG
                ld      de,1
                xor     a
                call    dbl_uint
                jp      fp_sub

; STRING$(n,c) / STRING$(n,x$) -> n copies of a character, given as its code or as a string's first character. The `)` is
; looked for before the character: a code above 255 or an empty string is Illegal function call after that. Entered with HL on the token.
; Evidence: evidence/stringempty_run.out.
str_fn_string:
                rst     $10
                rst     $08
                db      '('
                call    ev_byte
                push    af                  ; [the count]
                rst     $08
                db      ','
                call    ev_arg
                rst     $08
                db      ')'
                push    hl
                rst     $28
                jr      z,sfg_str
                call    get_byte_arg
                jr      sfg_fill
sfg_str:
                call    fn_first
                ld      e,a
sfg_fill:                                   ; E = the character
                pop     hl
                pop     af
                jr      str_fill

; ev_byte: a byte: A = E = it, 0..255.
ev_byte:
                call    ev_arg
                jp      get_byte_arg

; --- BEEP: the BIOS's BEEP, which stops the music and resets the PSG and PLAY's settings (GICINI), as on the
; references. On MSX2 it sounds what SET BEEP chose.
; Evidence: evidence/soundreset_probe.out.
ex_beep:
                push    hl
                call    BEEP
                pop     hl
                ret

ex_out:
                call    eval_addr
                call    vdp_comma_byte      ; BC = the port, DE = the byte value. No HL
                                            ; guard around `out (c),a` (out preserves HL).
                ld      a,e                 ; A = low byte of value
                out     (c),a               ; raw Z80 port write
                ret                         ; HL still the cursor (out preserves it)

