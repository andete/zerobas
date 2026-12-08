; float.asm — math float pack: resident half (repack build only, included inside
; basic/main.asm). See docs/spec-basic-float-core.md.
;
; The float literal crunch (tk_float) lives in the sub-ROM (sub/tkfloat.asm), reached by an
; in-slot `jp tk_float` from tk_loop; `tokenise` in basic/interp.asm is the sole sub-ROM
; entry (spec §5). What stays here is runtime-hot float code that must not pay a per-call CALSLT:
;   * flt_fmt: the PRINT formatter (FAC/FACTYP -> FOUTBUF), resident because every float
;     PRINT uses it (spec §WAVE-1 AMENDMENT);
;   * flt_to_int16 and neg_de: per-factor glue (flt_neg is at the end of the low region in
;     basic/main.asm; flt_int_result is an alias set in basic/aliases-early.inc);
;   * the tkf_ref* bound tables, read by float-arith.asm's domain_convert_core.
;
; Own-design algorithms; number FORMAT is MSX2 TH; token bytes oracle-pinned. No disassembly.

; --- tkf_ref*: resident copy of the 5-digit bound tables -------------------
; Byte-identical to the copy in sub/tkfloat.asm; float-arith.asm's domain_convert_core
; (dcc_bound5) reads it, which avoids a cross-ROM reference. Unpacked digits, one per byte
; (MSX2 TH number format; oracle-pinned bounds). tkf_ref32767 / tkf_ref65535 / tkf_ref32768
; are in basic/islands.asm.

; =============================================================================
; flt_fmt: FAC/FACTYP -> FOUTBUF; returns HL = FOUTBUF, the 0-terminated text.
; Sign space/'-' + digits + ONE trailing space; E notation for BOTH
; precisions (never D on this reference); FIXED form iff -1<=dec_exp<=14,
; else E form. Value 0 (lead byte 0; also the dec_exp<=-64 crunch-time
; underflow case, mantissa retained but unprinted per §9.2 rule 6) -> "0".
; Clobbers A, B, C, D, E, H, L.
; FOUTBUF is safe across STR$'s temp allocation: its only writers are this file and the
; math pack (via the SQRT_R / MATH_R aliases), neither on str_temp_alloc's path.
flt_fmt:
                ; The value is widened into ARGA (the FPNUM record) by widen_fac_to; the flo_*
                ; code reads the record's fields.
                ; ARGA is dead here. Every ARGA writer either packs it straight back (arga_widen
                ; then round_and_finalize / round_single_and_pack / fp_trunc+pack) or hands it
                ; to a leaf that never evaluates (the evmc_* math tenants, the combine_*
                ; operators, whose LHS lives in the push_lhs_frame stack frame). The one writer
                ; that resumes parsing with ARGA loaded is CIRCLE's DREQ 3 (basic/graphics.asm);
                ; its tenant copies ARGA out (cpt_angle_from_arga / the aspect) before it
                ; requests the next argument. So when STR$ formats mid-expression, PRINT
                ; formats an evaluated item, or PRINT USING runs, nothing still reads ARGA.
                ; (domain_convert_core widens into CVT, $F0C8, not ARGA.)
                ; A new ARGA writer that evaluates before consuming it breaks this:
                ; `VAL(STR$(x))` as that argument would overwrite it here.
                ; widen_fac_to zero-pads the record to 15 digits, so the trailing-zero strip
                ; starts at 15 for either precision and lands on the same last nonzero digit.
                ld      a,(FAC)
                or      a
                jr      z,flo_zero
                ld      hl,ARGA
                call    widen_fac_to        ; ARGA := sign / dec_exp / 15 digits
                ; strip trailing zeros -> s (>=1: lead<>0 guarantees a nonzero digit)
                ; A pointer walk down from the last digit, ~40 cycles a pass: recomputing the
                ; address each pass (~82) made `PRINT VAL("1E3")`'s row 2.2x the VG-8020's
                ; time, not 1.8x (measured). DE is not written; the emitters write it first.
                dec     hl                  ; widen_fac_to's zero_fill left HL = ARGA+18 -> dig[14]
                ld      b,15                ; digit count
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
                ld      a,(ARGA+FPNUM_SIGN) ; 0 / $80 -- widen_fac_to masked it
                or      a
                jr      z,flo_possign
                ld      (hl),'-'
flo_possign:
                inc     hl
                ; dec_exp is -64..63 here (widen_fac_to makes it `(lead & $7F) - 64`), so its low
                ; byte is all of it: +1 maps -1..14 onto 0..15 and every other value outside
                ; that, so one unsigned compare decides.
                ld      a,(ARGA+FPNUM_DEXP)
                inc     a
                cp      16                  ; CF iff -1 <= dec_exp <= 14: FIXED form
                jr      c,flo_do_fixed      ; A = dec_exp+1, B = s: flo_emit_fixed's inputs
                ; --- E form: digit0 [+ '.' + digits[1..s)] + 'E' + sign + 2-digit |dec_exp-1|
                ld      de,ARGA+FPNUM_DIG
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
                ld      a,(ARGA+FPNUM_DEXP)
                dec     a                   ; A = dec_exp-1: -65..62, never 0; S = its sign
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
flo_zero:
                ld      hl,FOUTBUF
                ld      (hl),' '
                inc     hl
                ld      (hl),'0'
                inc     hl
                jr      flo_finish          ; shares its trailing space, terminator and HL = FOUTBUF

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
                ld      de,ARGA+FPNUM_DIG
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

; --- flo_write_digits: B = s -> write all s digits from ARGA's digits[0..]
flo_write_digits:
                ld      a,b
                or      a
                ret     z                   ; s = 0 (degenerate): nothing
                ld      de,ARGA+FPNUM_DIG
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
; Evidence: scratchpad/crossreg_probe.py.
