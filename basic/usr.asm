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
; This is the other common loader-stub shape: `DEFUSR=&Hxxxx : … : A=USR(0)`
; instead of `BLOAD"…",R`. The vectors live in the documented USRTAB sysvar
; ($F39A, 10×2 bytes; see sysvars.inc), so DEF USR is observable and matches the
; real home of the value.
;
; Tokens (MSX2 Technical Handbook Table 2.20): DEF = $97, USR = $DD. In the
; crunched stream `DEFUSR` is two tokens ($97 $DD), exactly as a real ROM crunches
; it; an optional USR number 0..9 follows as a digit token ($11+n).
;
; CALLING CONVENTION — THE PUBLISHED ONE SINCE 2026-09-25 (D-ADDR29 DAC, Joost
; 2026-09-24: "USR then finds its argument in DAC"). Oracle-measured black-box on
; the Philips VG-8020 (probes/basic/basic_probe_usr.py for the entry side,
; scratchpad/usrdac_probe.py for the return side; observed outputs only, no
; disassembly): an integer argument goes to DAC+2..3 (16-bit LE at offset 2 of the
; 8-byte DAC $F7F6, DAC+0..1 = 0) with VALTYP ($F663) = 2; a float argument is the
; whole DAC with VALTYP 4/8 (zerobas's FAC already holds the same BCD bytes); the
; routine is entered with HL = DAC and A = VALTYP. The RESULT is DAC again, typed
; by VALTYP, which the routine may change -- HL on return means nothing. A
; never-returning routine (the typical "the game takes over" case) simply never
; RETs, which is fine.
; 🔁 IT USED TO BE AN OWN DESIGN: the argument in HL, the result whatever HL held,
; DAC and VALTYP untouched, integer-only. Machine code written for MSX read the
; argument from DAC and got 0 (usrdac_probe.py `inc`: 1 where the reference says
; 6), and a float result read 0.
;
; Clean-room: original code; DEF USR / USR *semantics* from the public MSX-BASIC
; language reference; tokens from Table 2.20; USRTAB from C-BIOS sysvars. No
; disassembly.

; --- clear_usrtab: the 10 USR vectors at boot ------------------------------
; 🎯 D-USRDEF (2026-11-04): EVERY VECTOR POINTS AT $475A, the published "Illegal
; function call" entry (usr_fcerr, basic/vars.asm), exactly as the VG-8020 holds
; them at power-on -- all ten read 475A with PEEK, CLEAR and NEW keep them, and
; `USR(0)` / `USR9(1)` / `USR("A")` with no DEFUSR are ERR 5 there
; (scratchpad/usrdef_run.out). They were zeroed here, which usr_call refused to
; jump through, so an unset USR quietly returned its own argument. A vector set
; to 0 by `DEFUSR=0` is still refused (a $0000 jump resets the MSX). Called from
; init.
clear_usrtab:
                ; D-DEFFN rides the one boot-time pass that was already here.
                ; FN_FEND is the "an FN call is in progress" gate EVERY scalar
                ; reference consults (sub/arrays.asm scv_find), so power-on RAM
                ; garbage in it would make ordinary variables resolve against
                ; nine slots of garbage. raise_error resets it on every fault;
                ; this is the cold-boot half.
                ld      a,low FN_PAREA
                ld      (FN_FEND),a
                ; 🧮 D-NUMBUFASPCT (2026-11-09) rides it too: ASPCT1 / ASPCT2 read $100
                ; / $100 on the VG-8020 from the prompt on (GTASPC returns them;
                ; C-BIOS never sets them). Here, not beside ATRBYT in init: that
                ; region (before vars.asm's $475A pin) has no room -- 9 B there
                ; overran the pin and emptied the image.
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
; HL -> the DEF token. `DEF USR` (USR is its own token, $DD) stores a machine-
; code vector, and after D-DEFTYPETOK that is the ONLY thing DEF_TOKEN means:
; all four DEF<type> verbs crunch to their own tokens ($AB..$AE) and dispatch
; to ex_deftype below, so none of them arrives here as ASCII text any more.
; Anything after DEF that is not USR (incl. DEF FN) hits stmt_error. On
; success continues the line.
ex_def:
                rst    $10                ; past the DEF token
                cp      FN_TOKEN            ; D-DEFFN: DEF FN -> basic/deffn.asm
                jp      z,ex_deffn
                cp      USR_TOKEN           ; DEF USR -> machine-code vector
                jp      nz,stmt_error       ; DEF<type> has its own token now;
                                            ; anything else is a syntax error
                inc     hl                  ; past USR
                call    usr_index           ; A = vector index 0..9 (HL advanced)
                push    af                  ; save index across '=' + eval
                call    skip_eq             ; '=' crunches to $EF
                jp     nz,ex_def_err
                inc     hl                  ; D-DEFUSRRANGE (2026-10-27): POKE's own address
                call    eval_addr           ; reader -- -32768..65535, FPERR=1 past it -- and
                call    check_fperr_only    ; its check, BEFORE the store: `DEF USR=70000` is
                                            ; Overflow on the VG-8020 and stored garbage here
                pop     af                  ; A = index
                push    hl                  ; guard cursor across the store
                call    usr_setslot         ; USRTAB[index] = DE
                jp      pop_exec            ; continue the line
; D-XREG: an ALIAS across the low <-> page-1 boundary. Byte-identical to
; ee_synerr_pop and POSITION-INDEPENDENT (tools/dupspan_indep.py), and the
; REGION question -- is this label reached from a tenant whose mapping
; switches the target page OUT? -- is answered by scratchpad/crossreg_probe.py
; and GATED by check_tenant_closure.py, whose K-XR1 knife proves it can see an
; `equ` (it resolves addresses from the sym, not from the source form).
ex_def_err      equ     ee_synerr_pop

; --- usr_index: read an optional USR number 0..9 from (HL) ------------------
; out: A = index (0 if none present); HL advanced past a digit token if taken.
; The number crunches to a digit token ($11..$1A). (Only 0..9 are valid USR
; numbers, so the one-byte $0F form never arises here.)
usr_index:
                call    skip_spaces
                cp      INT_DIGIT_BASE      ; $11
                jr      c,usi_dflt
                cp      $1A+1               ; $11..$1A -> digits 0..9
                jr      nc,usi_dflt
                sub     INT_DIGIT_BASE      ; A = 0..9
                inc     hl
                ret
usi_dflt:                                   ; ⚠️ SHARED: ev_usr_index's own default
                xor     a                   ; default USR0
                ret                          ; arm jr's here too (D-DEFTYPETOK trim)

; --- usr_setslot: USRTAB[A] = DE -------------------------------------------
; Clobbers A, HL. (Caller guards the token cursor.)
;
; ⚠️ THE INDEX ADD IS 8-BIT, AND THAT IS PROVED RATHER THAN HOPED (D-DEFTYPETOK
; funding trim). The obvious form -- `ld l,a` / `ld h,0` / `ld bc,USRTAB` /
; `add hl,bc` -- is a 16-bit add costing 8 B; it is only needed if the offset
; can carry out of the low byte, and here it cannot: the index is 0..9
; (usr_index / ev_usr_index clamp it to the $11..$1A digit tokens), so the
; offset is 0..18, and USRTAB's own low byte is $9A -- $9A + 18 = $AC, still
; inside the page. So the low byte alone can be added and H left as USRTAB's
; own. 6 B instead of 8, at BOTH slot sites (usr_call has the identical
; sequence), which is 4 of the 6 bytes that paid for DEFSNG/DEFDBL/DEFSTR's
; dispatch rows. The assert below is what keeps it proved: move USRTAB to an
; address whose low byte is above $ED and the BUILD says so, instead of this
; silently indexing into the wrong sysvar.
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

; --- ev_usr: USR[n](arg) factor (called from expr.asm ev_f, IX = cursor) ----
; in:  IX -> the USR token. out: DE = result, IX advanced past ')'.
; --- str_usr: a USR met by a STRING probe (D-USRSTRRES) -------------------
; in: HL = cursor AT the USR token. The VG-8020 makes USR a string when the
; routine leaves VALTYP 3 (`PRINT USR1("ABC")` prints ABC, usrstr_measure.out
; rows C / D), and only the routine can say so -- so it runs HERE, ONCE:
;   a string -> CF set, STRPTR = its descriptor, HL past `USR(...)`;
;   a number -> the cache [USRC_KEY = HL, USRC_AFTER, USRC_TYPE] and a DECLINE
;   (CF clear, HL as given); the numeric re-parse of this cursor reaches
;   ev_usr, which takes the cached result instead of calling again.
; Declines at once when the cache already names HL: `USR(USR(5))`'s outer
; fallback probes the inner USR a second time. IX is the caller's: kept.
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
                call    set_factyp2         ; as `eval` would: ev_usr is normally
                                            ; reached INSIDE eval, and usr_call reads
                                            ; FACTYP != 2 as "a float is already in
                                            ; DAC" -- a stale 8 from `Y=5` handed the
                                            ; routine Y instead of the argument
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

; ev_usr_num: USR in a NUMBER's place. A string result is 13, as on the VG-8020
; (D-USRSTR); ev_usr itself now hands a string back as FACTYP 3.
ev_usr_num:
                call    ev_usr
                ld      a,(FACTYP)
                cp      3
                ret     nz
                call    set_factyp2         ; a number-shaped 0 behind the error
                jp      ev_f_tmm

ev_usr:
                ; D-USRSTRRES: the cache hit -- str_usr already ran this USR for
                ; a string probe that then declined; take its result, ONCE.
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
                ; --- D-USRSTR: a STRING argument ------------------------------
                ; `X=USR(S$)` is Type mismatch here and works on the VG-8020:
                ; DAC+2 = the string's [len][ptr] descriptor -- for a variable its
                ; OWN one (`USR(S$)=VARPTR(S$)`) -- with VALTYP 3
                ; (scratchpad/usrstr_measure.out, found by the ladder's
                ; L4_machine). Probe for a string that is the WHOLE argument;
                ; anything else (`USR("A"="B")`, a number) goes the numeric way
                ; from the same start, IX restored -- str_eval may decline with
                ; IX moved (the BUG C note at ev_logic's own probe).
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
                ; D-ADDR29 DAC: the argument's TYPE now travels to the routine
                ; (FACTYP stands from ev_logic), so it is no longer forced to an
                ; int here -- usr_ret decides the result's type from VALTYP.
                pop     af                  ; A = index
                jr      usr_call            ; perform the call (preserves IX) -> DE
ev_usr_err:
                pop     af                  ; discard saved index
                jp      ev_f_empty          ; D-USRBARE (2026-10-24): the CHECKED deferred
                                            ; syntax error, DE = 0. A bare `A=USR` / `USR1`
                                            ; / `USR+1` is Syntax error on the VG-8020;
                                            ; errmark_ret0's bare $DD landmark is read by
                                            ; nothing on this path, so it ran on with 0
                                            ; (scratchpad/contusr_run.out). Same 3 B.

; --- ev_usr_index: optional USR number 0..9 from the IX stream -------------
; ⚠️ THE DEFAULT ARM IS usr_index's, NOT A COPY (D-DEFTYPETOK funding trim).
; `evui_dflt` was a byte-identical `xor a` / `ret` sitting 83 B below usi_dflt
; -- inside jr range, so both arms simply target the one tail and the duplicate
; is gone (2 B of the 6 that paid for the DEF<type> dispatch rows). Safe
; because the tail touches NO index register: this routine walks IX and
; usr_index walks HL, but the shared code only sets A and returns, so neither
; cursor is in play. If usi_dflt ever grows past a `xor a`/`ret`, it must stay
; index-register-free or these two must split again.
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
; 🔴 D-ROBOREG (2026-11-13): a vector of 0 IS JUMPED TO -- `DEFUSR=0:A=USR(0)` is the
; MSX reset, and ROBOCOP.DSK's loader re-boots itself that way: the CF-3300 reaches
; $0000 from the program's line (scratchpad/roboirq_fix15.out, RST0), zerobas raised
; instead and ran on into the next line (roboirq_fix16.out, USR usrtab=0000). The
; zero guard predates D-USRDEF, when the slots started at 0; an unset slot is
; &H475A now, the error entry, so nothing un-DEF'd reaches a 0 here.
usr_call:
                push    ix                  ; the cursor must survive the routine
                add     a,a                 ; index * 2 (0..18)
                ld      hl,USRTAB           ; 8-bit index add -- see usr_setslot's
                add     a,l                 ; assert for why no carry is possible
                ld      l,a                 ; HL = slot
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = routine address (0 too: a reset)
                ; 🏗️ D-ADDR29 DAC (2026-09-25): the PUBLISHED convention, as the
                ; VG-8020 measures -- the argument in DAC with its type in VALTYP,
                ; HL = DAC, A = VALTYP. The HL-argument convention this replaces
                ; was zerobas's own; machine code written for MSX reads DAC.
    IF VALTYP_PUB != FACTYP
                db      VALTYP_PUB_IS_NOT_FACTYP__USR_CALL_MUST_STORE_IT
    ENDIF
                call    factyp_is2          ; A = FACTYP, Z iff an int (F as `cp 2`)
                jr      nz,uc_go            ; a float/string is ALREADY in DAC: FAC IS
                                            ; DAC (sysvars.inc); A = FACTYP = 3, 4 or 8
                ld      hl,0
                ld      (DAC),hl            ; DAC+0..1 read 00 00 on the reference
                ld      (DAC+2),de          ; the integer argument
uc_go:                                      ; VALTYP_PUB IS FACTYP ($F663): A is published
                ld      hl,DAC              ; HL = DAC on entry, as the reference
                ld      de,usr_ret          ; continuation after the routine RETs
                push    de
                push    bc                  ; routine entry
                ; USR: user machine code in RAM; the published convention hands it HL = DAC,
                ; A = VALTYP (the argument itself is in DAC, memory)
                ; z80flow: targets external reads=HL,A
                ret                         ; -> routine; its RET -> usr_ret
usr_ret:
                ; the RESULT is DAC, typed by VALTYP (the routine may change both)
                pop     ix                  ; restore the cursor
ur_disp:
                ld      a,(VALTYP_PUB)
                cp      3                   ; a STRING result: FACTYP 3, DAC+2 the
                ret     z                   ; descriptor -- the CALLER decides
                                            ; (str_usr: the string; ev_usr_num: 13)
                cp      4
                jp      z,fac_typ_int16     ; a float result is already in FAC (= DAC):
                cp      8                   ; FACTYP := A, DE = the rounded int (D-TAILIX2)
                jp      z,fac_typ_int16
                ld      de,(DAC+2)          ; an integer result
                jp      flt_int_result      ; FACTYP := 2
; --- ex_deftype: DEFINT|DEFSNG|DEFDBL|DEFSTR <ranges> ----------------------
; (repack build only; docs/spec-basic-float-core.md §11.1) HL -> the statement's
; OWN token, one of DEFSTR/DEFINT/DEFSNG/DEFDBL ($AB..$AE) -- interp.asm's
; dispatch table hands the token itself, and all FOUR of its rows point here
; (D-DEFINTTOK brought DEFINT, D-DEFTYPETOK the other three). Each of the four
; crunches to a single byte matching the reference, so there is no mnemonic
; TEXT left in the buffer to parse: stepping over the token lands directly on
; the range-list text (e.g. " A-Z"). Which of the four it was is not lost --
; the tenant reads the token back (see below) to pick the type code. Then: a
; comma-list of `letter` or `letter-letter` range items, writing that code into
; DEFTBL for every first-letter in each range. On success continues the line; an
; empty or reversed range -> stmt_error. The DEFtbl is consulted at every later
; variable reference (var_name_key / var_str_type), so redeclaring a letter
; orphans values held under its old type (spec §11.1). Clobbers A,B,C,D,E,H,L.
;
; ⚠️ HOW THE TENANT LEARNS WHICH VERB THIS WAS, AND WHY IT COSTS NOTHING.
; deftype_tenant (sub/deftype.asm) reads the byte ONE BELOW the cursor it is
; handed, `(DEFT_PTR-1)`. That byte is always this statement's token, because
; the only thing this routine does before handing HL over is step over it --
; which is how the type survives the CALSLT that clobbers every register,
; without a flag byte, an ABI cell, or a cold-boot reset. A DEFT_PRESET cell
; was drafted first and MEASURED TOO EXPENSIVE for main page 1 (a `ld a,n`/
; `ld (nn),a` pair here plus a reset in `init`, ~9 B against the handful of
; bytes this window has). The peek needs none of that, and it is also what lets
; all four dispatch rows share ONE handler instead of needing four.
;
; ⚠️ THREE DISPATCH ROWS ARE THE ENTIRE MAIN-ROM COST OF DEFSNG/DEFDBL/DEFSTR.
; Everything else those three needed -- three kwtable rows and the token ->
; type-code lookup -- is SUB-ROM, which has room; this window does not.
ex_deftype:
                ; The body is a sub-ROM tenant (docs/spec-eviction-g6-space.md; page 1
                ; since D-KWIDXCARVE, 2026-11-11 -- page 0 needed the room):
                ; DEFtype is a pure parse + DEFTBL fill with no BIOS and no float
                ; work, so its whole closure stays off page 0 -- the one thing a
                ; page-0 tenant may not touch. It is also a COLD path (a declaration
                ; run once at the top of a program), so the CALSLT round trip costs
                ; nothing that matters. HL (the token cursor) goes in and comes back
                ; through DEFT_PTR, since CALSLT clobbers the registers.
                ld      (DEFT_PTR),hl
                call    sc_inl1             ; D-STUBINL: D-SCCALL: tenant call + absent raise
                db      low (SUBROM_ENTRY_BASE_P1 + 3*SUBROM_IDX_DEFTYPE) ; page 1 (D-KWIDXCARVE)
                ld      a,(DEFT_STATUS)
                or      a
                jp      nz,stmt_error       ; malformed mnemonic / empty or reversed range
                ld      hl,(DEFT_PTR)       ; the tenant advanced the cursor
                jp      exec_stmt
