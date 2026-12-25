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
; Evidence: probes/basic/basic_probe_usr.py, evidence/usrdac_probe.py, evidence/usrdef_run.out.
clear_usrtab:
                ; The `:` before the direct-mode buffer: with the 0 before the first line (interp.asm) the bytes
                ; SAVTXT names at a line's start, as MS-BASIC keeps it (rp_ran, basic/program.asm).
                ld      a,':'
                ld      (KBFMIN),a
                ; FN_FEND is the "an FN call is in progress" gate every scalar
                ; reference consults (basic/varfind.asm); this is its cold-boot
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
                inc     hl
                call    eval_addr           ; POKE's address reader: Overflow outside
                                            ; -32768..65535, raised before the store
                pop     af                  ; A = index
                push    hl                  ; guard cursor across the store
                call    usr_setslot         ; USRTAB[index] = DE
                jp      pop_exec            ; continue the line
; Alias of ee_synerr_pop (byte-identical, position-independent), shared across the
; low <-> page-1 boundary.
; Evidence: evidence/crossreg_probe.py, tools/dupspan_indep.py.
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

; --- ev_usr_index: optional USR number 0..9 from the IX stream -------------
; The default arm is usr_index's (usi_dflt), shared rather than copied. Safe because
; that tail touches no index register (this routine walks IX, usr_index walks HL):
; if usi_dflt ever grows past `xor a` / `ret`, it must stay index-register-free or
; the two must split.
; Evidence: evidence/contusr_run.out.
ev_usr_index:
                call    ev_sp
                cp      INT_DIGIT_BASE      ; $11
                jr      c,usi_dflt
                cp      $1A+1
                jr      nc,usi_dflt
                sub     INT_DIGIT_BASE
                inc     ix
                ret

; usr_ret (the USR routine's return, ev_usr's continuation) sits here to fill the pad in front of the FRMQNT pin.
usr_ret:
                ; the result is DAC, typed by VALTYP
                pop     ix                  ; restore the cursor
                ld      a,(VALTYP_PUB)
                cp      3
                jr      z,ur_str
                cp      4
                jp      z,fac_is_typ     ; a float result is already in FAC (= DAC):
                cp      8                   ; FACTYP := A, DE = the rounded int
                jp      z,fac_is_typ
                ld      de,(DAC+2)          ; an integer result
                jp      flt_int_result      ; FACTYP := 2
ur_str:                                     ; a string result: DAC+2 = its descriptor
                ld      hl,(DAC+2)
                ld      (STRPTR),hl
                ret

; FRMQNT ($542F), MS-BASIC's "evaluate an address" (MSX2 Technical Handbook, App. 2), for code outside BASIC:
; HL = the text; out: DE = the value as an address, -32768..65535 (65535 and -1 alike), HL past the expression.
; A string is Type mismatch, a value outside the range Overflow, both raised at once.
    IF BASICINT_PINS
                ds      $542F - $, $00
zb_frmqnt:
                call    eval
                push    hl
                call    fac_to_int_addr     ; DE = the address; outside the range: Overflow
                pop     hl
                ret
; $5439: the value in DAC, of type VALTYP; out: HL = it as an address. Errors as FRMQNT's. The MSX2's sub-ROM calls it.
; Evidence: evidence/mainentry_probe.out (the same on MSX1).
                ds      $5439 - $, $00
                ld      de,(DAC+2)          ; where an integer is
                call    fac_to_int_addr
                ex      de,hl
                ret
    ENDIF

; --- ev_usr: USR[n](arg) factor (called from expr.asm ev_f, IX = cursor) ----
; in:  IX -> the USR token. out: DE = result, IX advanced past ')'.
ev_usr:
                inc     ix                  ; past USR token
                call    ev_usr_index        ; A = index 0..9 (IX advanced)
                push    af                  ; save index
                call    ev_sp
                cp      '('
                jr      nz,ev_usr_err
                inc     ix
                call    ev_logic            ; the argument, of either type
                call    ev_sp
                cp      ')'
                jr      nz,ev_usr_err
                inc     ix
                ; The argument's type travels to the routine; usr_ret decides the result's
                ; type from VALTYP. A string goes as DAC+2 = its [len][ptr] descriptor (for a
                ; variable its own one), as on the VG-8020.
                ; Evidence: evidence/usrstr_measure.out.
                ld      a,(FACTYP)
                cp      3
                jr      nz,evu_go
                ld      hl,(STRPTR)
                ld      (DAC+2),hl
evu_go:
                pop     af                  ; A = index
                jr      usr_call            ; perform the call (preserves IX) -> DE
ev_usr_err:
                pop     af                  ; discard saved index
                jp      ev_f_empty          ; a bare `A=USR` / `USR1` / `USR+1` is Syntax
                                            ; error on the VG-8020

; --- usr_call: call USRTAB[A] with the argument in DAC; the result is DAC ---
; in:  A = index, DE = argument. out: DE = result. IX (the cursor) preserved.
; A vector of 0 is jumped to: `DEFUSR=0:A=USR(0)` is the MSX reset, as on the CF-3300
; (loaders re-boot that way). An unset slot is &H475A, the error entry.
; Evidence: evidence/roboirq_fix15.out.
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
; Which verb it was: deftype_tenant (overflow/deftype.asm) reads the byte one below the
; cursor it is handed, (DEFT_PTR-1). That is always this statement's token, since
; this routine only steps over it before handing HL over; so the type survives the
; CALSLT (which clobbers every register) without a flag cell.
ex_deftype:
                ; The body is an overflow ROM tenant (docs/spec-eviction-g6-space.md): a pure
                ; parse + DEFTBL fill with no BIOS and no float work, on a cold path, so
                ; the CALSLT round trip is cheap. HL (the token cursor) goes in and
                ; comes back through DEFT_PTR, since CALSLT clobbers the registers.
                ld      (DEFT_PTR),hl
                call    sc_inl1             ; tenant call
                db      low (OVF_ENTRY_BASE_P1 + 3*OVF_IDX_DEFTYPE) ; page 1
                ld      a,(DEFT_STATUS)
                or      a
                jp      nz,stmt_error       ; malformed mnemonic / empty or reversed range
                ld      hl,(DEFT_PTR)       ; the tenant advanced the cursor
                jp      exec_stmt
