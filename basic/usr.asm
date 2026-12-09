; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; usr.asm -- DEF USR[n]=addr (statement) and USR[n](arg) (expression function), and
; the DEFINT / DEFSNG / DEFDBL / DEFSTR type statements (ex_deftype, which have their
; own tokens). ex_def hands DEF FN to basic/deffn.asm. clear_usrtab, which sets the
; ten USR vectors at boot, is also here.
;
;   DEFUSR[n] = <addr>      ; store a machine-code entry address (USR0..USR9)
;   x = USR[n](<arg>)       ; call that routine; the non-,R way a loader stub
;                           ; jumps into freshly BLOAD'ed code
;
; The vectors live in the documented USRTAB sysvar ($F39A, 10x2 bytes; see
; sysvars.inc).
;
; Tokens (MSX2 Technical Handbook Table 2.20): DEF = $97, USR = $DD. `DEFUSR` is two
; tokens ($97 $DD); an optional USR number 0..9 follows as a digit token ($11+n).
;
; Calling convention (measured black-box on the Philips VG-8020; observed outputs
; only, no disassembly): an integer argument goes to DAC+2..3 (16-bit LE at offset 2
; of the 8-byte DAC $F7F6, DAC+0..1 = 0) with VALTYP ($F663) = 2; a float argument is
; the whole DAC with VALTYP 4/8 (FAC already holds the same BCD bytes); the routine
; is entered with HL = DAC and A = VALTYP. The RESULT is DAC again, typed by VALTYP,
; which the routine may change -- HL on return means nothing. A routine that never
; RETs is fine.
;
; Clean-room: original code; DEF USR / USR *semantics* from the public MSX-BASIC
; language reference; tokens from Table 2.20; USRTAB from C-BIOS sysvars. No
; disassembly.

; --- clear_usrtab: the 10 USR vectors at boot ------------------------------
; Every vector points at $475A, the "Illegal function call" entry (usr_fcerr,
; basic/vars.asm), as the VG-8020 holds them at power-on: an unset USR is ERR 5.
; A vector set to 0 by `DEFUSR=0` is still jumped to (a $0000 jump resets the MSX).
; Called from init.
; Evidence: probes/basic/basic_probe_usr.py, scratchpad/usrdac_probe.py, scratchpad/usrdef_run.out.
clear_usrtab:
                ; FN_FEND is the "an FN call is in progress" gate every scalar
                ; reference consults (sub/arrays.asm scv_find); this is its cold-boot
                ; reset (raise_error resets it on every fault).
                ld      a,low FN_PAREA
                ld      (FN_FEND),a
                ; ASPCT1 / ASPCT2 read $100 / $100 on the VG-8020 from the prompt on
                ; (GTASPC returns them; C-BIOS never sets them).
                ld      hl,$0100
                ld      (ASPCT1),hl
                ld      (ASPCT2),hl
                ld      hl,USRTAB
                ld      b,10
cut_lp:
                ld      (hl),low usr_fcerr
                inc     hl
                ld      (hl),high usr_fcerr
                inc     hl
                djnz    cut_lp
                ret

; --- ex_def: DEF USR[n] = <addr> -------------------------------------------
; HL -> the DEF token. `DEF USR` (USR is its own token, $DD) stores a machine-code
; vector; the DEF<type> verbs have their own tokens ($AB..$AE) and dispatch to
; ex_deftype. Anything after DEF that is not FN or USR is a syntax error. On success
; continues the line.
ex_def:
                rst    $10                ; past the DEF token
                cp      FN_TOKEN            ; DEF FN -> basic/deffn.asm
                jp      z,ex_deffn
                cp      USR_TOKEN           ; DEF USR -> machine-code vector
                jp      nz,stmt_error       ; anything else is a syntax error
                inc     hl                  ; past USR
                call    usr_index           ; A = vector index 0..9 (HL advanced)
                push    af                  ; save index across '=' + eval
                call    skip_eq             ; '=' crunches to $EF
                jp     nz,ex_def_err
                inc     hl                  ; POKE's address reader (-32768..65535, FPERR=1
                call    eval_addr           ; past it) and its check, before the store:
                call    check_fperr_only    ; `DEF USR=70000` is Overflow on the VG-8020
                pop     af                  ; A = index
                push    hl                  ; guard cursor across the store
                call    usr_setslot         ; USRTAB[index] = DE
                jp      pop_exec            ; continue the line
; Alias of ee_synerr_pop (byte-identical, position-independent), shared across the
; low <-> page-1 boundary.
; Evidence: scratchpad/crossreg_probe.py, tools/dupspan_indep.py.
ex_def_err      equ     ee_synerr_pop

; --- usr_index: read an optional USR number 0..9 from (HL) ------------------
; out: A = index (0 if none present); HL advanced past a digit token if taken.
; The number crunches to a digit token ($11..$1A).
usr_index:
                call    skip_spaces
                cp      INT_DIGIT_BASE      ; $11
                jr      c,usi_dflt
                cp      $1A+1               ; $11..$1A -> digits 0..9
                jr      nc,usi_dflt
                sub     INT_DIGIT_BASE      ; A = 0..9
                inc     hl
                ret
usi_dflt:                                   ; shared: ev_usr_index's default arm jumps here too
                xor     a                   ; default USR0
                ret

; --- usr_setslot: USRTAB[A] = DE -------------------------------------------
; Clobbers A, HL. (Caller guards the token cursor.)
;
; The index add is 8-bit: the index is 0..9 (usr_index / ev_usr_index clamp it to the
; digit tokens), so the offset is 0..18, and USRTAB's low byte $9A + 18 = $AC stays
; inside the page. H is left as USRTAB's own (usr_call has the same sequence). The
; assert below fails the build if USRTAB moves to a low byte above $ED.
    IF (low USRTAB) + 18 > 255
                db      USRTAB_TOO_CLOSE_TO_A_PAGE_END__8BIT_SLOT_INDEX_WOULD_CARRY
    ENDIF
usr_setslot:
                add     a,a                 ; index * 2 (0..18)
                ld      hl,USRTAB
                add     a,l                 ; low byte only -- cannot carry (assert)
                ld      l,a                 ; HL = slot address
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ret

; usr_ret (the USR routine's return, ev_usr's continuation) sits here to fill the pad in front of the FRMQNT pin.
usr_ret:
                ; the result is DAC, typed by VALTYP
                pop     ix                  ; restore the cursor
ur_disp:
                ld      a,(VALTYP_PUB)
                cp      3                   ; a string result: FACTYP 3, DAC+2 the
                ret     z                   ; descriptor -- the caller decides
                                            ; (str_usr: the string; ev_usr_num: 13)
                cp      4
                jp      z,fac_typ_int16     ; a float result is already in FAC (= DAC):
                cp      8                   ; FACTYP := A, DE = the rounded int
                jp      z,fac_typ_int16
                ld      de,(DAC+2)          ; an integer result
                jp      flt_int_result      ; FACTYP := 2

; FRMQNT ($542F), MS-BASIC's "evaluate an address" (MSX2 Technical Handbook, App. 2), for code outside BASIC:
; HL = the text; out: DE = the value as an address, -32768..65535 (65535 and -1 alike), HL past the expression.
; A string is Type mismatch, a value outside the range Overflow, both raised at once.
    IF BASICINT_PINS
                ds      $542F - $, $00
zb_frmqnt:
                call    eval
                call    check_expr_errors   ; a string or a pending error: raised
                push    hl
                call    fac_to_int_addr     ; DE = the address; outside the range: Overflow
                pop     hl
                ret
    ENDIF

; --- ev_usr: USR[n](arg) factor (called from expr.asm ev_f, IX = cursor) ----
; in:  IX -> the USR token. out: DE = result, IX advanced past ')'.
; --- str_usr: a USR met by a STRING probe ----------------------------------
; in: HL = cursor AT the USR token. The VG-8020 makes USR a string when the
; routine leaves VALTYP 3 (`PRINT USR1("ABC")` prints ABC), and only the routine can
; say so, so it runs here, once:
;   a string -> CF set, STRPTR = its descriptor, HL past `USR(...)`;
;   a number -> the cache [USRC_KEY = HL, USRC_AFTER, USRC_TYPE] and a decline
;   (CF clear, HL as given); the numeric re-parse of this cursor reaches
;   ev_usr, which takes the cached result instead of calling again.
; Declines at once when the cache already names HL (`USR(USR(5))`'s outer fallback
; probes the inner USR a second time). IX is the caller's: kept.
str_usr:
                ld      de,(USRC_KEY)
                or      a
                sbc     hl,de
                add     hl,de               ; Z iff HL = the key (add keeps Z),
                ret     z                   ; and CF clear: decline, cache kept
                push    ix
                push    hl                  ; [ix][key]
                push    hl
                pop     ix
                call    set_factyp2         ; as `eval` would: usr_call reads FACTYP != 2
                                            ; as "a float is already in DAC", so a stale
                                            ; FACTYP must not survive
                call    ev_usr              ; the routine runs; FACTYP 3 = a string
                ld      a,(FACTYP)
                cp      3
                jr      z,su_str
                ld      (USRC_TYPE),a
                ld      (USRC_AFTER),ix
                pop     hl                  ; HL = the key
                ld      (USRC_KEY),hl       ; written LAST: now the cache is live
                pop     ix
                or      a                   ; CF clear: not a string operand
                ret
su_str:
                ld      hl,(DAC+2)          ; the descriptor the routine left
                ld      (STRPTR),hl
                push    ix
                pop     hl                  ; HL past `USR(...)`
                pop     de                  ; drop the key
                pop     ix
                scf
                ret

; ev_usr_num: USR in a NUMBER's place. A string result is error 13, as on the VG-8020;
; ev_usr itself hands a string back as FACTYP 3.
ev_usr_num:
                call    ev_usr
                ld      a,(FACTYP)
                cp      3
                ret     nz
                call    set_factyp2         ; a number-shaped 0 behind the error
                jp      ev_f_tmm

ev_usr:
                ; Cache hit: str_usr already ran this USR for a string probe that then
                ; declined; take its result once.
                push    ix
                pop     hl
                ld      de,(USRC_KEY)
                or      a
                sbc     hl,de
                jr      nz,evu_run
                ld      ix,(USRC_AFTER)     ; past `USR(...)`
                xor     a
                ld      (USRC_KEY+1),a      ; consumed (high byte < $80)
                ld      a,(USRC_TYPE)
                ld      (VALTYP_PUB),a      ; eval reset FACTYP in the window
                jp      ur_disp             ; the value is still in DAC
evu_run:
                inc     ix                  ; past USR token
                call    ev_usr_index        ; A = index 0..9 (IX advanced)
                push    af                  ; save index
                call    ev_sp
                cp      '('
                jr      nz,ev_usr_err
                inc     ix
                ; --- a STRING argument ----------------------------------------
                ; As on the VG-8020, `X=USR(S$)` passes DAC+2 = the string's [len][ptr]
                ; descriptor (for a variable its own one) with VALTYP 3. Probe for a
                ; string that is the whole argument; anything else (`USR("A"="B")`, a
                ; number) goes the numeric way from the same start, IX restored, since
                ; str_eval may decline with IX moved.
                ; Evidence: scratchpad/usrstr_measure.out.
                push    ix                  ; the argument's start
                call    str_eval_ix         ; CF = a string, HL past it
                jr      nc,evu_num
                push    hl
                pop     ix
                call    ev_sp
                cp      ')'
                jr      nz,evu_num          ; more after it: not ours
                inc     ix
                pop     af                  ; drop the start
                ld      hl,(STRPTR)
                ld      (DAC+2),hl          ; the descriptor's address
                ld      a,3
                ld      (FACTYP),a          ; usr_call passes it on as VALTYP 3
                pop     af                  ; A = index
                jr      usr_call
evu_num:
                pop     ix                  ; back to the argument's start
                call    ev_logic            ; DE = argument (full expression)
                call    ev_sp
                cp      ')'
                jr      nz,ev_usr_err
                inc     ix
                ; The argument's type travels to the routine (FACTYP stands from
                ; ev_logic); usr_ret decides the result's type from VALTYP.
                pop     af                  ; A = index
                jr      usr_call            ; perform the call (preserves IX) -> DE
ev_usr_err:
                pop     af                  ; discard saved index
                jp      ev_f_empty          ; the checked deferred syntax error, DE = 0: a
                                            ; bare `A=USR` / `USR1` / `USR+1` is Syntax
                                            ; error on the VG-8020

; --- ev_usr_index: optional USR number 0..9 from the IX stream -------------
; The default arm is usr_index's (usi_dflt), shared rather than copied. Safe because
; that tail touches no index register (this routine walks IX, usr_index walks HL):
; if usi_dflt ever grows past `xor a` / `ret`, it must stay index-register-free or
; the two must split.
; Evidence: scratchpad/contusr_run.out.
ev_usr_index:
                call    ev_sp
                cp      INT_DIGIT_BASE      ; $11
                jp      c,usi_dflt
                cp      $1A+1
                jp      nc,usi_dflt
                sub     INT_DIGIT_BASE
                inc     ix
                ret

; --- usr_call: call USRTAB[A] with the argument in DAC; the result is DAC ---
; in:  A = index, DE = argument. out: DE = result. IX (the cursor) preserved.
; A vector of 0 is jumped to: `DEFUSR=0:A=USR(0)` is the MSX reset, as on the CF-3300
; (loaders re-boot that way). An unset slot is &H475A, the error entry.
; Evidence: scratchpad/roboirq_fix15.out.
usr_call:
                push    ix                  ; the cursor must survive the routine
                add     a,a                 ; index * 2 (0..18)
                ld      hl,USRTAB           ; 8-bit index add -- see usr_setslot's
                add     a,l                 ; assert for why no carry is possible
                ld      l,a                 ; HL = slot
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = routine address (0 too: a reset)
                ; The published convention, as measured on the VG-8020: the argument in
                ; DAC with its type in VALTYP, HL = DAC, A = VALTYP.
    IF VALTYP_PUB != FACTYP
                db      VALTYP_PUB_IS_NOT_FACTYP__USR_CALL_MUST_STORE_IT
    ENDIF
                call    factyp_is2          ; A = FACTYP, Z iff an int (F as `cp 2`)
                jr      nz,uc_go            ; a float/string is already in DAC (FAC is DAC,
                                            ; sysvars.inc); A = FACTYP = 3, 4 or 8
                ld      hl,0
                ld      (DAC),hl            ; DAC+0..1 = 0, as the VG-8020
                ld      (DAC+2),de          ; the integer argument
uc_go:                                      ; VALTYP_PUB = FACTYP ($F663): A is published
                ld      hl,DAC              ; HL = DAC on entry
                ld      de,usr_ret          ; continuation after the routine RETs
                push    de
                push    bc                  ; routine entry
                ; USR: user machine code in RAM; gets HL = DAC, A = VALTYP
                ; z80flow: targets external reads=HL,A
                ret                         ; -> routine; its RET -> usr_ret
; --- ex_deftype: DEFINT|DEFSNG|DEFDBL|DEFSTR <ranges> ----------------------
; HL -> the statement's own token, one of DEFSTR/DEFINT/DEFSNG/DEFDBL ($AB..$AE);
; interp.asm's dispatch table hands the token itself and all four rows point here.
; Stepping over the token lands on the range-list text (e.g. " A-Z"). Then: a
; comma-list of `letter` or `letter-letter` range items, writing the type code into
; DEFTBL for every first-letter in each range (docs/keywords/DEFINT.md).
; On success continues the line; an empty or reversed range -> stmt_error. DEFTBL is
; consulted at every later variable reference (var_name_key / var_str_type), so
; redeclaring a letter orphans values held under its old type. Clobbers
; A,B,C,D,E,H,L.
;
; Which verb it was: deftype_tenant (sub/deftype.asm) reads the byte one below the
; cursor it is handed, (DEFT_PTR-1). That is always this statement's token, since
; this routine only steps over it before handing HL over; so the type survives the
; CALSLT (which clobbers every register) without a flag cell.
ex_deftype:
                ; The body is a sub-ROM tenant (docs/spec-eviction-g6-space.md): a pure
                ; parse + DEFTBL fill with no BIOS and no float work, on a cold path, so
                ; the CALSLT round trip is cheap. HL (the token cursor) goes in and
                ; comes back through DEFT_PTR, since CALSLT clobbers the registers.
                ld      (DEFT_PTR),hl
                call    sc_inl1             ; tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_DEFTYPE) ; page 1
                ld      a,(DEFT_STATUS)
                or      a
                jp      nz,stmt_error       ; malformed mnemonic / empty or reversed range
                ld      hl,(DEFT_PTR)       ; the tenant advanced the cursor
                jp      exec_stmt
