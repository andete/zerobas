; float.asm — math float pack: resident half (included inside
; basic/main.asm). See docs/concepts/numbers.md.
;
; A number's text is read by basic/number.asm. Here are:
;   * flt_fmt: the PRINT formatter (DAC/FACTYP -> FOUTBUF);
;   * neg_de (flt_neg is in basic/str-engine.asm, where there is room).
;
; Own-design algorithms; number FORMAT is MSX2 TH; token bytes oracle-pinned. No disassembly.

; =============================================================================
; flt_fmt: FAC/FACTYP -> FOUTBUF; returns HL = FOUTBUF, the 0-terminated text.
; Sign space/'-' + digits + ONE trailing space; E notation for BOTH
; precisions (never D on this reference); FIXED form iff -1<=dec_exp<=14,
; else E form. Value 0 (lead byte 0; also the dec_exp<=-64 crunch-time
; underflow case, mantissa retained but unprinted per §9.2 rule 6) -> "0".
; Clobbers A, B, C, D, E, H, L.
; FOUTBUF is safe across STR$'s temp allocation: its only writers are this file and the
; math pack (MATH_T / MATH_A / MATH_X), neither on str_temp_alloc's path.
flt_fmt:
                ld      a,(FAC)
                or      a
                jp      z,flo_zero
                ld      hl,FAC+1            ; the digits, one a byte, to FO_DIG
                ld      de,FO_DIG
                ld      a,(FACTYP)
                cp      8
                ld      b,7
                jr      z,flo_unpack
                ld      b,3
flo_unpack:
                ld      a,(hl)
                rrca
                rrca
                rrca
                rrca
                and     $0F
                ld      (de),a
                inc     e
                ld      a,(hl)
                and     $0F
                ld      (de),a
                inc     e
                inc     l
                djnz    flo_unpack
                ; strip trailing zeros -> s (>=1: a nonzero number has a nonzero digit)
                ex      de,hl
                ld      a,l
                sub     low FO_DIG
                ld      b,a                 ; digit count
                dec     hl                  ; the last digit
flo_strip:
                ld      a,(hl)
                or      a
                jr      nz,flo_strip_done
                dec     hl
                djnz    flo_strip
flo_strip_done:
                ld      a,b                 ; B = s: the emitters read B, not FOSIGCOUNT
                ld      (FOSIGCOUNT),a
                ; --- sign char, then dispatch fixed vs E form ---
                ld      hl,FOUTBUF
                ld      (hl),' '
                ld      a,(FAC)
                or      a
                jp      p,flo_possign
                ld      (hl),'-'
flo_possign:
                inc     hl
                ; dec_exp is (lead & $7F) - 64: +1 maps -1..14 onto 0..15 and every other value
                ; outside that, so one unsigned compare decides.
                and     $7F
                sub     63
                cp      16                  ; CF iff -1 <= dec_exp <= 14: FIXED form
                jr      c,flo_do_fixed      ; A = dec_exp+1, B = s: flo_emit_fixed's inputs
                ; --- E form: digit0 [+ '.' + digits[1..s)] + 'E' + sign + 2-digit |dec_exp-1|
                ld      de,FO_DIG
                ld      a,(de)
                add     a,'0'
                ld      (hl),a
                inc     hl
                inc     de                  ; DE -> digit[1]
                ld      a,b                 ; B = s (flo_strip)
                dec     a
                jr      z,flo_e_nodp        ; s = 1: no point
                ld      (hl),'.'
                inc     hl
                ld      b,a                 ; s-1 digits from digit[1]
                call    flo_write_digits_range
flo_e_nodp:
                ld      (hl),'E'
                inc     hl
                ld      a,(FAC)
                and     $7F
                sub     65                  ; A = dec_exp-1: -65..62, never 0; S = its sign
                ld      (hl),'+'            ; `ld (hl),n` leaves S alone
                jp      p,flo_e_pos
                ld      (hl),'-'
                neg                         ; 3..65
flo_e_pos:
                inc     hl
                ld      b,'0'-1
flo_e_tens:
                inc     b
                sub     10
                jr      nc,flo_e_tens       ; B = tens digit in ASCII, A = units-10
                add     a,'0'+10
                ld      (hl),b
                inc     hl
                ld      (hl),a
                inc     hl
                jr      flo_finish
flo_do_fixed:
                call    flo_emit_fixed
flo_finish:
                ld      (hl),' '            ; trailing space (MSX number format)
                inc     hl
                xor     a
                ld      (hl),a              ; 0-terminate
                ld      hl,FOUTBUF
                ret                         ; HL = the formatted text

; --- vars_reset: no variables and no arrays ---------------------------------
; The variables begin right after the program, so whenever VARTAB moves (every
; program edit) they are gone. Like stock MSX-BASIC, a program edit clears them all.
; Callers: new_prog and new_prog_quiet (basic/files.asm), run_prog, clr_done,
; relink (here and in the overflow ROM lineedit tenant).
; Also resets the string heap (heap_reset, basic/str-engine.asm): the whole
; chain (scalars, string scalars, arrays) is wiped, so nothing live can hold a
; reference into the heap and it is reclaimed at once. clear_vars (vars.asm)
; makes the same call, so run_prog/ex_clear see it twice (idempotent);
; relink and a standalone new_prog (LOAD) call vars_reset without clear_vars. In the low region, where the overflow ROM's
; page-1 tenants reach it.
; Clobbers A, B, C, H, L.
vars_reset:
                ; Clearing the variable world disarms `ON ERROR` (VG-8020, 14
                ; cases; docs/spec-basic-onelin-reset-scope.md §3/§4): RUN, NEW,
                ; CLEAR (direct or in-run, MAXFILES too: it ends `jp clr_done`)
                ; and every program edit disarm; DIM, string traffic, a plain
                ; direct statement and a STOP/CONT suspension do not. That is
                ; exactly this routine's callers, which is why the zero lives
                ; here and not in clear_vars: a program edit never reaches
                ; clear_vars. It is not an invalidation of a stale link address:
                ; the reference disarms on an append that moves nothing. Placed at
                ; the head so DIM/string traffic cannot reach it on its own.
                ld      hl,0
                ld      (ONELIN),hl
                ; The DATA position obeys the same rule: CLEAR and a program edit put it in
                ; front of the first line, as RESTORE does.
                ; Evidence: evidence/kwt3_datareset.py.
                ld      hl,(TXTTAB)
                dec     hl
                ld      (DATPTR),hl
                call    heap_reset
; vars_empty: no variables and no arrays, from the program's end on.
vars_empty:
                ld      hl,(VARTAB)
                ld      (ARYTAB),hl
                ld      (STREND),hl
                ret
    IF BASICINT_PINS
; $325C, a math-pack entry a disk ROM calls directly (the NMS 1200's LOF / LOC): DAC (a single) times
; BC:DE (a single), a double. The body is basic/pubent-math.inc's.
                ds      $325C - $, $00
ms_smul_ent:                                ; $325C
                jp      ms_smul
    ENDIF
flo_zero:
                ld      hl,FOUTBUF
                ld      (hl),' '
                inc     hl
                ld      (hl),'0'
                inc     hl
                jp      flo_finish          ; shares its trailing space, terminator and HL = FOUTBUF

; --- flo_emit_fixed: write the FIXED-form digits at (HL), HL advanced -----
; dec_exp<=0: '.' + (-dec_exp) zeros + digits. dec_exp>0 & s<=dec_exp:
; digits + (dec_exp-s) zeros, no point. Else: digits[0..dec_exp) + '.' +
; digits[dec_exp..s). Entered only for -1 <= dec_exp <= 14.
; Clobbers A, B, C, D, E.
flo_emit_fixed:                             ; A = dec_exp+1 (0..15), B = s
                cp      2
                jr      c,flo_fx_a          ; dec_exp <= 0: the '.'-led form
                dec     a
                ld      c,a                 ; C = dec_exp (1..14)
                sub     b                   ; A = dec_exp - s; NC iff dec_exp >= s
                jr      nc,flo_fx_case_b
                ; case (c): 0 < dec_exp < s
                neg                         ; A = s - dec_exp (> 0)
                ld      b,a
                push    bc                  ; B = tail count
                ld      b,c                 ; dec_exp (> 0)
                ld      de,FO_DIG
                call    flo_write_digits_range   ; digits[0..dec_exp); DE -> digit[dec_exp]
                ld      (hl),'.'
                inc     hl
                pop     bc
                jr      flo_write_digits_range   ; digits[dec_exp..s), DE already there
flo_fx_case_b:                              ; A = dec_exp - s, Z iff s = dec_exp; B = s
                push    af
                call    flo_write_digits    ; all s digits
                pop     af
                ret     z
                ld      b,a
flo_fx_b_zloop:
                ld      (hl),'0'
                inc     hl
                djnz    flo_fx_b_zloop
                ret
; $3297 must hold `pop hl / ret` (Punch & Judy and Harry Fox call it, docs/
; game-internal-addresses.md): a fixed address (tools/pin_plan.py), placed after an
; unconditional `ret`; the `ds` pads up to it.
    IF BASICINT_PINS
                ds      $3297 - $, $00
basicint_3297:
                pop     hl
                ret
    ENDIF
flo_fx_a:                                   ; A = 1 (dec_exp 0) / 0 (-1); B = s
                ld      (hl),'.'
                inc     hl
                dec     a                   ; Z iff dec_exp = 0
                jr      z,flo_write_digits
                ld      (hl),'0'            ; dec_exp = -1: one leading zero
                inc     hl
                ; ...and falls through into flo_write_digits

; --- flo_write_digits: B = s -> write all s digits from digits[0..]
flo_write_digits:
                ld      a,b
                or      a
                ret     z                   ; s = 0 (degenerate): nothing
                ld      de,FO_DIG
                ; ...and falls through into flo_write_digits_range

; --- flo_write_digits_range: write B (> 0) ASCII digits from (DE) at (HL)
; out: HL, DE advanced. Clobbers A, B.
flo_write_digits_range:
                ld      a,(de)
                add     a,'0'
                ld      (hl),a
                inc     hl
                inc     de
                djnz    flo_write_digits_range
                ret

; --- neg_de: DE = -DE (two's complement). Clobbers A. ----------------------
neg_de:
                xor     a
                sub     e
                ld      e,a
                ld      a,0                 ; NOT `xor a`: the borrow from `sub e` must reach `sbc a,d`
                sbc     a,d
                ld      d,a
                ret

; =============================================================================
; flt_to_int16 (spec §9.4, §10.3)
; =============================================================================

; --- flt_to_int16: the real number in FAC -> DE, truncated toward zero, for the overflow ROM's
; maths, which knows its value is small. No error: DE = 0 outside -32769 < x < 65536.
; Statements and functions convert with fac_to_int_strict / fac_to_int_addr, which raise.
; Evidence: tests/test_float.py.
flt_to_int16:
                ld      a,1
                ld      (CVT_MODE),a
                jp      domain_convert_core

; flt_neg is at the end of the low region, in basic/main.asm.
