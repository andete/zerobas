; float.asm — math float pack: resident half (included inside
; basic/main.asm). See docs/concepts/numbers.md.
;
; The float literal crunch (tk_float) lives in the sub-ROM (sub/tkfloat.asm), reached by an
; in-slot `jp tk_float` from tk_loop; `tokenise` in basic/interp.asm is the sole sub-ROM
; entry. What stays here is runtime-hot float code that must not pay a per-call CALSLT:
;   * flt_fmt: the PRINT formatter (FAC/FACTYP -> FOUTBUF), resident because every float
;     PRINT uses it;
;   * flt_to_int16 and neg_de: per-factor glue (flt_neg is at the end of the low region in
;     basic/main.asm; flt_int_result is an alias set in basic/aliases-early.inc)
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
; cal_gb_past -- cal_getbyte (basic/cload.asm) asked at the latched terminal EOF: answer without crossing
; and mark (2 -> 3+). A reader that asks past the end never met the Ctrl-Z, so the data
; stopped early. (basic/field.asm's; it sits here for room.)
cal_gb_past:
                inc     (hl)
                scf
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

; --- flt_to_int16: FAC/FACTYP -> DE, truncating toward zero, address domain
; (-32769<x<65536; a value >=32768 wraps by -65536 first, spec §10.3). Runs eagerly on
; every float factor (ev_f_float, expr.asm), including inside pure-float expressions that
; must not abort, so it is silent: out of domain -> DE=0, no error flag (the fallback value
; unwired int consumers see; wired ones dispatch on FACTYP). The reference truncates
; (oracle capture, spec §10.3). A thin wrapper over float-arith.asm's domain_convert_core
; in its ADDRESS-domain mode: the checked callers (fac_to_int_addr for POKE/VPOKE/HEX$)
; turn its CF out-of-domain signal into an error; this one ignores it.
; Evidence: tests/test_float.py.
flt_to_int16:
                ld      a,1
                ld      (CVT_MODE),a
                jp      domain_convert_core

; flt_neg is at the end of the low region, in basic/main.asm.

; --- flt_int_result: FACTYP := 2 (int). Clobbers A only. -------------------
; Called at the tail of every FUNCTION factor that returns an int after its argument eval
; may have set FACTYP (PEEK/VPEEK/INP/EOF/LOF/DSKF via ev_ff_arg, USR, BASE, CVI, INSTR,
; LEN/ASC/VAL via ev_str_arg, and the string-relational result); without it
; `PRINT PEEK(40000.)` would print the sticky FAC (40000). Parens and unary minus
; deliberately do NOT reset: `PRINT (1.5)` stays a float.
; An alias for evsgn_settype across the low <-> page-1 boundary (equ in
; basic/aliases-early.inc): byte-identical and position-independent
; (tools/dupspan_indep.py); check_tenant_closure.py gates reaching it from a tenant whose
; mapping switches the target page out.
; Evidence: evidence/crossreg_probe.py.
