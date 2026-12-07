; float.asm — math float pack: RESIDENT half (repack build only, included inside
; basic/main.asm. docs/spec-basic-float-core.md.
;
; The float LITERAL CRUNCH (tk_float) was evicted to the sub-ROM as a cold,
; pure-computation page-0 tenant (subrom S2b, sub/tkfloat.asm). WAVE 1 kept a thin
; main-side dispatch STUB here (a per-literal CALSLT); WAVE 2 evicted the WHOLE
; tokeniser to the sub-ROM too, so the crunch is now reached by an in-slot
; `jp tk_float` from the co-located tk_loop and the main-side stub is GONE (spec
; §5 — `tokenise` in basic/interp.asm is the sole sub-ROM entry now). What stays
; HERE is the runtime-hot / resident float code that must not pay a per-call
; CALSLT:
;   * flt_fmt   — the PRINT formatter (FAC/FACTYP -> FOUTBUF; PRINT prints it).
;     RUNTIME-HOT (every float PRINT), so it stays resident (it is NOT paged out
;     — the user's "never evict a hot path" rule, spec §WAVE-1 AMENDMENT);
;   * flt_to_int16 and neg_de — the hot per-factor glue (flt_neg now lives at the
;     end of the low region, in basic/main.asm; flt_int_result is an alias set in
;     basic/aliases-early.inc);
;   * the tkf_ref* bound tables, which float-arith.asm's domain_convert_core reads
;     and the crunch (which owns the originals) cannot supply from the sub-ROM.
;     The tables themselves are in basic/islands.asm.
;
; Representation and all format/classification RULES are unchanged and live with
; their code (crunch rules in sub/tkfloat.asm; format rules below). Own-design
; algorithms; number FORMAT is MSX2 TH; token bytes oracle-pinned. No disassembly.

; --- tkf_ref*: RESIDENT copy of the 5-digit bound tables -------------------
; Byte-identical to the copy inside sub/tkfloat.asm. float-arith.asm's
; domain_convert_core (dcc_bound5) reads these; keeping a resident copy avoids a
; cross-ROM reference now that the crunch lives in the sub-ROM. Unpacked digits,
; one per byte (MSX2 TH number format; oracle-pinned bounds).
; tkf_ref32767 / tkf_ref65535 / tkf_ref32768 -- MOVED to basic/islands.asm (D-ISLDATA2, 2026-10-03): pure data,
; read only by absolute `ld` from main; now in the font island.

; =============================================================================
; Sign space/'-' + digits + ONE trailing space; E notation for BOTH
; precisions (never D on this reference); FIXED form iff -1<=dec_exp<=14,
; else E form. Value 0 (lead byte 0; also the dec_exp<=-64 crunch-time
; underflow case, mantissa retained but unprinted per §9.2 rule 6) -> "0".
; Clobbers A, B, C, D, E, H, L.
; --- D-STRFLT: flt_out became a two-liner over flt_fmt ---------------------
; STR$ needs the TEXT, not the printing. `flt_fmt` builds FOUTBUF and returns
; HL pointing at it; `flt_out` was what PRINT called, until D-PRNUMWRAP below.
; 🟢 THE SPLIT COSTS ~2 BYTES, because the two `jp print_string` tails below
; become `ret`. FOUTBUF is safe across STR$'s own temp allocation: the only
; writers are this file and the math pack (via the SQRT_R / MATH_R aliases),
; and neither is on `str_temp_alloc`'s path.
; 🔴 D-PRNUMWRAP (2026-10-06): `flt_out` (flt_fmt + print_string) IS GONE. PRINT,
; its only caller, now formats, asks pnum_fit (basic/print.asm) whether the text
; fits the rest of the line, and prints -- so flt_fmt is the one entry.
flt_fmt:
                ; --- C8 (2026-10-03): the unpack IS widen_fac_to -----------------
                ; This used to open-code what float-arith.asm's widen_fac_to already
                ; does -- lead byte -> sign / signed dec_exp / one digit per byte --
                ; into TKDEXP/TKDIG, with its own FACTYP->TKPC/FOMBYTES dispatch and
                ; its own nibble loop (a byte-for-byte twin of wsrc_unpack). Now the
                ; value is widened into ARGA, the FPNUM record the float pack already
                ; owns, and the flo_* readers below read the record's fields.
                ; WHY ARGA IS DEAD HERE (space plan B-10 rewrote this; the first
                ; draft said domain_convert_core "already widens into it" -- it
                ; widens into CVT, $F0C8, not ARGA). Checked at every ARGA writer:
                ; each one either packs ARGA straight back (arga_widen followed by
                ; round_and_finalize / round_single_and_pack / fp_trunc+pack) or
                ; hands it to a leaf that never evaluates (the evmc_* math tenants,
                ; the combine_* operators -- whose LHS lives in the push_lhs_frame
                ; stack frame, never in ARGA, while the RHS is evaluated). The one
                ; writer that RESUMES parsing with ARGA loaded is CIRCLE's DREQ 3
                ; (basic/graphics.asm), and its tenant copies ARGA out
                ; (cpt_angle_from_arga / the aspect) on resume, before it requests
                ; the next argument. So when STR$ formats mid-expression, PRINT
                ; formats an evaluated item, or the PRINT USING tenant runs after
                ; round_and_finalize packed ARGA into FAC, nothing still reads it.
                ; ⚠️ A NEW ARGA WRITER THAT EVALUATES BEFORE CONSUMING IT BREAKS
                ; THIS -- `VAL(STR$(x))` as that argument would overwrite it here.
                ; The precision dispatch is gone too: widen_fac_to zero-pads the
                ; record to 15 digits, so the trailing-zero strip simply starts at
                ; 15 and lands on the same last nonzero digit for either precision.
                ; Cost: the pad (9 B for a single, 1 for a double) and up to nine
                ; extra strip iterations for a SINGLE -- on the PRINT path only, the
                ; wsrc_unpack loop itself is untouched.
                ld      a,(FAC)
                or      a
                jr      z,flo_zero
                ld      hl,ARGA
                call    widen_fac_to        ; ARGA := sign / dec_exp / 15 digits
                ; strip trailing zeros -> s (>=1: lead<>0 guarantees a nonzero digit)
                ; 🎯 A POINTER WALK DOWN FROM THE LAST DIGIT (space plan B-10). C8
                ; made every value strip from 15 (widen_fac_to pads a single), and
                ; the loop this replaces recomputed ARGA+FPNUM_DIG+c-1 on every
                ; pass (~82 cycles): `PRINT VAL("1E3")` paid 9 extra passes and its
                ; whole-row time went 1.8x -> 2.2x the VG-8020's. ~40 cycles a pass
                ; here, so 14 passes cost about what the old 5 did, and 7 B less.
                ; DE is no longer written; the emitters below write it before any read.
                dec     hl                  ; widen_fac_to's zero_fill left HL = ARGA+18 -> dig[14]
                ld      b,15                ; (D-REREAD batch 10)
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
                ; 💰 D-REREAD (2026-10-31): dec_exp is -64..63 here (widen_fac_to makes it
                ; `(lead & $7F) - 64`), so its low byte is all of it: +1 maps -1..14 onto
                ; 0..15 and every other value onto 16..64 or $C1..$FF -- one unsigned
                ; compare. (Was flo_is_fixed; inlined, with the E emitter, in batch 10.)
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
                ret                         ; D-STRFLT: HL = the formatted text
flo_zero:
                ld      hl,FOUTBUF
                ld      (hl),' '
                inc     hl
                ld      (hl),'0'
                inc     hl
                jr      flo_finish          ; its trailing space + terminator +
                                            ; HL = FOUTBUF, verbatim (D-SEQEOF
                                            ; funding carve, -7 B)

; --- flo_emit_fixed: write the FIXED-form digits at (HL), HL advanced -----
; dec_exp<=0: '.' + (-dec_exp) zeros + digits. dec_exp>0 & s<=dec_exp:
; digits + (dec_exp-s) zeros, no point. Else: digits[0..dec_exp) + '.' +
; digits[dec_exp..s). Entered only after flo_is_fixed (-1 <= dec_exp <= 14).
; Clobbers A, B, C, D, E.
flo_emit_fixed:                             ; A = dec_exp+1 (0..15), B = s (D-REREAD b10)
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
; 📌 $3297 = `pop hl / ret` (D-BASICINT; Punch & Judy, Harry Fox call it -- docs/
; game-internal-addresses.md). FIXED ADDRESS: since the D-CBIOS032 rebase (BASIC from
; $2BAF) $3297 falls inside this file, so the pin sits here, after an unconditional
; `ret` (tools/pin_plan.py); the `ds` is its pad.
; filtab_fill -- MS-BASIC's FILE TABLE, filled as the CF-3300's BASIC fills it (D-COPYSLOW step 1a, Joost
; 2026-11-28 "Fill FILTAB, read it"; scratchpad/AE_bfiles_tab.out -- after MAXFILES=2 its FILTAB DB56 -> DB5C DC65
; DD6E): the word at (FILTAB) + 2*i = FCB #i's block, i = 0..MAXF, FCH_BLKSZ apart from FCB #0 = (FILTAB) +
; 2*(MAXF+1), sh_chan_addr's own layout. The disk ROM finds a channel's block here (disk/kernel-chanout.asm dout_blk).
; heap_cells' tail (main.asm), so every clear_vars -- boot, CLEAR, MAXFILES. 🔴 IN PAGE 0: heap_cells is in the
; page-1 tenant's resident closure (basic-reloc's escape check failed the first build, which had it in page 1 --
; switched out while a tenant runs). Split across the low region's two holes: this set-up in front of the $3297
; pin (most of it: ftf_a, the loop and the exit), the entry at the low region's end (main.asm) -- rebalanced
; when switch-build-check's five switched-off variants overran the tail by 3 B. Keeps heap_cells' contract: clobbers A, B, C, H, L.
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
                ; ...and FALLS THROUGH into flo_write_digits

; --- flo_write_digits: B = s -> write all s digits from ARGA's digits[0..]
flo_write_digits:
                ld      a,b
                or      a
                ret     z                   ; s = 0 (degenerate): nothing, as before
                ld      de,ARGA+FPNUM_DIG
                ; ...and FALLS THROUGH into flo_write_digits_range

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
; --- neg_de: DE = -DE (two's complement). Clobbers A. ----------------------
neg_de:
                xor     a
                sub     e
                ld      e,a
                ld      a,0                 ; 🔴 NOT `xor a`: 16-bit negate, the
                                            ; borrow from `sub e` must reach the
                                            ; `sbc a,d` below (D-PEEPHOLE).
                sbc     a,d
                ld      d,a
                ret

; =============================================================================
; flt_to_int16 / flt_neg (spec §9.4, corrected per §10.3 — see below)
; =============================================================================

; --- flt_to_int16: FAC/FACTYP -> DE, TRUNCATING toward zero, address domain
; (-32769<x<65536, a value >=32768 wraps by -65536 first — spec §10.3). Runs
; EAGERLY on every float factor (ev_f_float, expr.asm), including inside
; pure-float expressions that must not abort, so it stays SILENT: out of
; domain -> DE=0, no error flag (this is the fallback value unwired int
; consumers see; wired ones dispatch on FACTYP instead).
;
; F1 shipped this routine with HALF-UP rounding, reasoned from the published
; POKE/HEX$ -32768..65535 argument range but not oracle-pinned (see the
; superseded header this replaces, kept in git history). F2's oracle capture
; (basic_probe_float_arith.py, spec §10.3) corrected that: the reference
; TRUNCATES. The body is now a thin wrapper over float-arith.asm's
; domain_convert_core (the same domain/wrap/truncate logic fac_to_int_addr
; uses for POKE/VPOKE/HEX$'s CHECKED conversion, in its ADDRESS-domain mode)
; — this call site just ignores the CF (out-of-domain) signal instead of
; turning it into FPERR, which is exactly the silent-vs-checked distinction
; the two callers need. tests/test_float.py's flt_to_int16 matrix was
; updated to the truncating contract in the same review that made this
; change.
flt_to_int16:
                ld      a,1
                ld      (CVT_MODE),a
                jp      domain_convert_core

; flt_neg -- MOVED to the end of the low region (basic/main.asm, D-BIOSINT
; 2026-10-17), with input.asm's msg_redo: 28 B left the stretch in front of the
; $3297 pin when the repacked C-BIOS grew 28 B and BASIC_ORG with it.

; --- flt_int_result: FACTYP := 2 (int). Clobbers A only. -------------------
; Called at the tail of every FUNCTION factor that returns an int after its
; argument eval may have set FACTYP (PEEK/VPEEK/INP/EOF/LOF/DSKF via
; ev_ff_arg, USR, BASE, CVI, INSTR, LEN/ASC/VAL via ev_str_arg, and the
; string-relational result) — without this, `PRINT PEEK(40000.)` would print
; the STICKY FAC (40000) instead of the function's int result (caught live in
; F1 review; the fmt matrix had no function-over-float case). Parens and
; unary minus deliberately do NOT reset — `PRINT (1.5)` stays a float.
; D-XREG: an ALIAS across the low <-> page-1 boundary. Byte-identical to
; evsgn_settype and POSITION-INDEPENDENT (tools/dupspan_indep.py), and the
; REGION question -- is this label reached from a tenant whose mapping
; switches the target page OUT? -- is answered by scratchpad/crossreg_probe.py
; and GATED by check_tenant_closure.py, whose K-XR1 knife proves it can see an
; `equ` (it resolves addresses from the sym, not from the source form).
; (flt_int_result = evsgn_settype: its equ is in basic/aliases-early.inc -- pasmo 0.5.3, D-PASMO053)

; flt_guard (F1's sticky-FACTYP combine guard, interim divergence D-F1-3) is
; REMOVED — F2 replaces every one of its 12 call sites in expr.asm with real
; float-aware combine logic (float-arith.asm's combine_add/combine_sub/
; combine_mul/combine_div_float/combine_cmp, plus fac_to_int_strict at the
; logical/\/MOD sites), so no site is left that needs "float arithmetic
; isn't implemented yet" as its fallback.