; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-overflow — punum.asm  (PRINT USING numeric renderer)
; ===========================================================================
; docs/spec-basic-pufloat.md §5. Renders PRINT USING's numeric field from the FAC
; float: values past int16 print in full and a fraction rounds half-up, as on both
; references, instead of truncating.
;
; Page 1 of the overflow ROM: a page-1 tenant runs with page 0 still holding slot 0, so
; main's low region is callable by absolute address (as overflow/grstmt.asm does).
; `flt_fmt` ($305E, basic/float.asm) is low-region and arrives through the generated
; overflow/basic-resident-abi.inc, so a low-region shift cannot leave a stale address.
;
; Rounding the rendered text is exact: MSX floats are BCD, so `flt_fmt`'s decimal
; output is the value, with no binary representation error and no tie-breaking to
; reproduce. `1.5` -> 2 and `2.5` -> 3 on both references pin the direction as
; half-up, not banker's.
;
; CLEAN-ROOM: original code. The rounding direction is a black-box reading of both
; references; the rendering is our own flt_fmt. No disassembly.
; ===========================================================================

; --- pu_num_tenant: the live numeric value -> PU_NUM, to PU_DEC places -------
;   in   FAC / FACTYP hold the evaluated argument
;        PU_FLAGS bit6 = a `.` was scanned; PU_DEC = how many places
;   out  PU_NUM = "[-]digits[.digits]",0 ; A = its length. Clobbers AF, BC, DE, HL.
;
; `flt_fmt` leaves FOUTBUF as a sign column (`-` or a space), the digits, then one
; trailing space. A `-` is kept, the space column dropped, and the digits copied.
;
; The digits are built contiguously and the point is inserted last, so rounding at
; N places is one carry walk over one array. C carries the integer-digit count
; throughout; a carry that grows the number (9.5 -> 10.) increments it.
;
; DIGSTART is recomputed (pnt_digstart), not stacked: it is PU_NUM, or PU_NUM+1
; when a `-` leads.
;
; `##.` (a point with zero places) still prints the point (` 2.`, measured).
;
; A format with an empty integer part (`.##`) never reaches here: ptf_num only
; starts a numeric field on a `#`, so a leading `.` is scanned as a literal; that case
; (`d.lead`) stays divergent from the references until the scanner has the entry.
pu_num_tenant:
                ld      a,(PU_DEC)
                and     a                   ; bit7 = the `^^^^` marker
                jp      m,pnt_exp
                call    flt_fmt             ; HL -> FOUTBUF
                call    pnt_norm            ; HL -> the text in fixed form
                ld      de,PU_NUM
                ld      a,(hl)
                cp      '-'
                jr      nz,pnt_nosign
                ld      (de),a              ; keep the minus
                inc     de
pnt_nosign:
                inc     hl                  ; past the sign column either way
                ld      c,0                 ; C = integer digits written
pnt_int:
                ld      a,(hl)
                call    pnt_isdig
                jr      nc,pnt_intdone
                ld      (de),a
                inc     de
                inc     hl
                inc     c
                jr      pnt_int
pnt_intdone:
                ; `$$.##` has an integer column (`$0.50` on the VG-8020) although
                ; the scanner marked it as the `.##` case
                ld      a,(PU_TYPE)
                and     $04
                jr      nz,pnt_int_col
                ; --- `.##` has no integer column ---------------------------------
                ; It prints neither a leading zero of its own nor flt_fmt's: `.##`
                ; with .5 is `.50` and with 0 is `.00`, while `#.##` is `0.50` and
                ; `0.00`. The zero belongs to the column, not the value. A value
                ; with a real integer digit keeps it and overflows the field
                ; (`.##` with 1.5 is `%1.50`), so only a lone `0` is dropped.
                ld      a,(PU_DEC)
                bit     6,a
                jr      z,pnt_int_col
                ld      a,c
                dec     a
                jr      nz,pnt_places       ; no digits, or several -> leave them
                dec     de
                ld      a,(de)
                cp      '0'
                jr      z,pnt_dropz
                inc     de                  ; a real digit: put it back
                jr      pnt_places
pnt_dropz:
                ld      c,0
                jr      pnt_places
pnt_int_col:
                ld      a,c
                or      a
                jr      nz,pnt_places
                ld      a,'0'               ; a pure fraction: emit the column's 0
                ld      (de),a
                inc     de
                inc     c
pnt_places:
                ld      b,0                 ; B = decimal places wanted
                ld      a,(PU_FLAGS)
                bit     6,a
                jr      z,pnt_atdot
                ld      a,(PU_DEC)
                and     $3F                 ; mask the `^^^^` marker bit
                ld      b,a
pnt_atdot:
                ld      a,(hl)              ; step past the source `.`
                cp      '.'
                jr      nz,pnt_frac
                inc     hl
pnt_frac:
                ld      a,b
                or      a
                jr      z,pnt_round
pnt_frlp:
                ld      a,(hl)
                call    pnt_isdig
                jr      nc,pnt_frpad
                inc     hl                  ; a real source digit
                jr      pnt_frput
pnt_frpad:
                ld      a,'0'               ; source exhausted: pad without advancing HL
                                        ; (so the rounding digit below stays absent)
pnt_frput:
                ld      (de),a
                inc     de
                djnz    pnt_frlp
pnt_round:
                ld      a,(hl)              ; first source digit past the cut
                cp      '5'
                jr      c,pnt_comma         ; below half -> plain truncation
                call    pnt_digstart        ; HL = first digit, the carry floor
                call    pnt_cwalk
                jr      nz,pnt_comma        ; absorbed
                ; every digit carried: the number gains a place (9.5 -> 10.).
                ; The run is all '0' now, so growing it is a write, not a move.
                ld      a,'0'
                ld      (de),a
                inc     de
                ld      (hl),'1'            ; HL is still the first digit
                inc     c                   ; one more integer digit
; --- group the INTEGER digits in threes --------------------------------------
; Runs after rounding (so a carry that grows the number regroups correctly) and
; before the point is inserted (so the point still lands at C, which this pass
; widens by the commas it adds).
;
; Grouping is every three from the right; the format's own `,` positions are not
; used. `USING"####,####";12345678` is `%12,345,678` on both references, so the
; every-three rule overflows a 9-wide field where commas at the format's positions
; would have fitted.
pnt_comma:
                ld      a,(PU_FLAGS)
                bit     7,a
                jr      z,pnt_point
                ld      a,c                 ; K = (integer digits - 1) / 3
                dec     a
                ld      b,-1
pnt_ck:
                inc     b                   ; B = the successful subtractions
                sub     3
                jr      nc,pnt_ck
                ld      a,b
                or      a
                jr      z,pnt_point         ; 3 digits or fewer: no comma at all
                ld      (PU_COMMAS),a
                ld      h,d                 ; HL = the NEW end = old end + K
                ld      l,e
                add     a,l
                ld      l,a
                jr      nc,pnt_cne
                inc     h
pnt_cne:
                push    hl                  ; kept for the finish
                push    hl
                pop     ix                  ; IX = write cursor, walking down
                call    pnt_digstart        ; HL = DIGSTART
                ld      a,e                 ; B = fraction bytes = L - C
                sub     l
                sub     c
                ld      b,a
                or      a
                jr      z,pnt_cint          ; an integer-only field
pnt_cfrac:
                dec     de                  ; the fraction moves right unchanged
                dec     ix
                ld      a,(de)
                ld      (ix+0),a
                djnz    pnt_cfrac
pnt_cint:
                ld      b,c                 ; B = integer digits still to place
                ld      l,3                 ; L = digits left in this group
pnt_clp:
                dec     de
                dec     ix
                ld      a,(de)
                ld      (ix+0),a
                dec     b
                jr      z,pnt_cdone         ; tested before the group count, so the
                                        ; leftmost group gets no leading comma: `123` stays `123`
                dec     l
                jr      nz,pnt_clp
                ld      l,3
                dec     ix
                ld      (ix+0),','
                jr      pnt_clp
pnt_cdone:
                ld      a,(PU_COMMAS)
                add     a,c
                ld      c,a                 ; the point now sits K columns later
                pop     de                  ; DE = the new end
pnt_point:
                ld      a,(PU_FLAGS)
                bit     6,a
                jr      z,pnt_term          ; no `.` in the format at all
                ; fraction length = end - DIGSTART - C. PU_NUM lies within one page,
                ; so neither low-byte subtraction borrows.
                call    pnt_digstart
                ld      a,e
                sub     l
                sub     c
                ld      b,a                 ; B = fraction digits (may be 0: `##.`)
                call    pnt_putpt
pnt_term:
                xor     a
                ld      (de),a              ; 0-terminate
                ld      hl,PU_NUM
                ld      a,e
                sub     l
; --- a sign with no room takes the column's `0` -----------------------------
; `#.##` with -.5 is `-.50` on the VG-8020, not `%-0.50`; -.004 is `-.00`, `#.#`
; with -.04 is `-.0`, and `+.##` with .5 is `+.50`. With room (`##.##`) it is
; `-0.50`, and a value with a real integer digit still overflows (-.996 rounds to
; `%-1.00`). So a lone `0.` loses its `0`, and only when the finished field would
; not fit: the emitter's own test, with a floating `$` counted as a column and the
; sign tenant's coming `+` (or trailing character) counted as one more for a value
; that has no `-` yet. The `0` is the one pnt_int_col put there for the column.
; Evidence: evidence/puneglead_measure.out.
                ld      c,a                 ; C = the length
                ld      b,a
                ld      a,(PU_TYPE)
                and     $04
                jr      z,pnt_lz_s
                inc     b                   ; the floating `$`
pnt_lz_s:
                ld      a,(PU_FLAGS)
                bit     3,a
                jr      z,pnt_lz_w          ; no sign specifier
                ld      a,(PU_NUM)
                cp      '-'
                jr      z,pnt_lz_w          ; the `-` is already counted
                inc     b                   ; the `+` (or trailing char) to come
pnt_lz_w:
                ld      a,(PU_W)
                cp      b
                jr      nc,pnt_lz_ok        ; it fits
                call    pnt_digstart        ; HL = the first digit
                ld      a,(hl)
                cp      '0'
                jr      nz,pnt_lz_ok
                inc     hl
                ld      a,(hl)
                cp      '.'
                jr      nz,pnt_lz_ok
                ld      d,h
                ld      e,l
                dec     de                  ; DE = the `0`
                dec     c                   ; one char shorter
pnt_lz_mv:
                ld      a,(hl)              ; move the rest down, the 0 included
                ld      (de),a
                inc     hl
                inc     de
                or      a
                jr      nz,pnt_lz_mv
pnt_lz_ok:
                ld      a,c
                ret

; pnt_digstart -- HL = PU_NUM's first DIGIT, stepping past a leading `-`.
; Clobbers AF and HL only, which is why it can be called from inside the carry
; walk without disturbing DE, BC or the count in C.
; --- pnt_norm: flt_fmt's text in fixed notation ------------------------------
; flt_fmt writes what PRINT shows, and PRINT switches to E form for a small or a
; large magnitude (` 3.38081E-15 `, ` 1E+15 `). The fixed-point walk reads digits,
; a point and digits and would stop at the `E`, so the text is converted first
; (`USING"+#.#####"` of COS(PI/2) is `-0.00000` on the VG-8020).
;   in   HL = FOUTBUF (the sign column first)
;   out  no `E`:  HL unchanged
;        `E-nn`:  HL = PU_DIG, the same value as `[sign].000ddd ` -- n-1 zeros,
;                 then the mantissa's digits, at most 28 digits in all (the
;                 walk needs places + 1, and PU_DIG is 32 B)
;        `E+nn`:  RETURNS FROM pu_num_tenant with PU_NUM = `% ` + the E text,
;                 A = its length. Measured on the VG-8020: any field, any width
;                 -- `%`, a space where the sign would be (a `-` is dropped),
;                 PRINT's own text, unpadded; `+`, a trailing `-`, `**` and `$$`
;                 do nothing. overflow/printusing.asm passes a PU_NUM that starts with
;                 `%` through unchanged.
; Evidence: evidence/putiny_measure.out.
pnt_norm:
                push    hl
                inc     hl                  ; past the sign column (a SPACE when +)
pnn_find:
                ld      a,(hl)
                cp      ' ' + 1             ; the trailing space, or the 0
                jr      c,pnn_plain
                inc     hl
                cp      'E'
                jr      nz,pnn_find
                ld      a,(hl)
                cp      '-'
                jr      z,pnn_small
                pop     hl                  ; E+: the raw overflow form
                inc     hl                  ; past the sign column: it is dropped
                ld      de,PU_NUM
                ld      a,'%'
                ld      (de),a
                inc     de
                ld      a,' '
pnn_big:
                ld      (de),a
                inc     de
                ld      a,(hl)
                inc     hl
                cp      ' ' + 1
                jr      nc,pnn_big
                xor     a
                ld      (de),a
                ld      a,e
                sub     low PU_NUM          ; A = the length (PU_NUM lies within
                                            ; one page)
                pop     hl                  ; drop pnt_norm's return: this ends
                ret                         ; pu_num_tenant
pnn_plain:
                pop     hl
                ret
pnn_small:
                inc     hl
                call    pnt_x_e2            ; A = n
                pop     hl                  ; FOUTBUF
                ld      de,PU_DIG
                ld      c,a
                ld      a,(hl)              ; the sign column, as flt_fmt wrote it
                ld      (de),a
                inc     de
                inc     hl
                ld      a,'.'
                ld      (de),a
                inc     de
                ld      b,28                ; digits still allowed
                dec     c                   ; n-1 leading zeros
                jr      z,pnn_mant
pnn_zero:
                ld      a,'0'
                ld      (de),a
                inc     de
                dec     b
                jr      z,pnn_end
                dec     c
                jr      nz,pnn_zero
pnn_mant:
                ld      a,(hl)
                inc     hl
                cp      '.'
                jr      z,pnn_mant          ; the mantissa's own point
                call    pnt_isdig
                jr      nc,pnn_end          ; the `E`, or anything else
                ld      (de),a
                inc     de
                djnz    pnn_mant
pnn_end:
                ld      a,' '
                ld      (de),a
                inc     de
                xor     a
                ld      (de),a
                ld      hl,PU_DIG
                ret

pnt_digstart:
                ld      hl,PU_NUM
                ld      a,(hl)
                cp      '-'
                ret     nz
                inc     hl
                ret

; --- `^^^^`, the exponent form ------------------------------------------------
; docs/spec-basic-pufloat.md §14.
;
; The mantissa carries (field columns before the point) - 1 integer digits,
; counting `#`, `,`, `**` and a leading sign alike: `#,###` is five columns and the
; mantissa gets four integer digits, while the comma itself is never printed.
;
; It needs no new RAM: n is derived from existing cells,
;     n = PU_W - 4 (the `E+dd`) - 1 (the sign column) - (1 + places, if a point)
;
; No float scaling: the value's decimal text comes from flt_fmt and the point is
; shifted symbolically. flt_fmt's text is not uniform (measured): `PRINT 1.5E+10`
; is ` 15000000000 ` but `PRINT 1.5E-10` is ` 1.5E-10 ` -- already exponential --
; so the parser accepts an `E+-dd` on its own input.
;
; The point prints on `##.^^^^` (` 2.E+00`), so "has a point" is PU_FLAGS bit6 and
; not "places > 0".
pnt_exp:
                ; flt_fmt first, then n: n's inputs are all in RAM, while BC is not
                ; preserved across the call.
                call    flt_fmt             ; HL -> FOUTBUF
                ld      a,(PU_DEC)
                and     $3F
                ld      b,a                 ; B = places
                ld      a,(PU_W)
                sub     5                   ; the `E+dd` and the leading column
                ld      c,a
                ld      a,(PU_FLAGS)
                bit     6,a
                jr      z,pnt_x_n
                ld      a,c
                sub     b
                dec     a                   ; ...and the point's own column
                ld      c,a
pnt_x_n:
                ; --- the sign and a filling `0` -------------------------------
                ; Nothing for the sign of a positive value: pu_sign_tenant puts its
                ; `+` in front, and `**` fills the column. A `0` is printed where
                ; no digit of the value goes:
                ;   n = -1 (`.##` without a sign of its own): the first decimal is
                ;     the `0`, so 5 is `.05E+02`;
                ;   n = 0 and no decimals (`#`, `#.`): the `0` is the whole mantissa;
                ;   n = 0 and a positive value: the `0` fills the sign's column
                ;     (`#.#`: `0.1E+01`, `-.1E+01`), if there is one (not in `+.#`).
                ld      a,(PU_FLAGS)        ; bit 3: the field has a sign of its own
                and     $08
                ld      e,a
                ld      a,(PU_DEC)          ; bit 6: no column before the point
                and     $40
                or      e
                ld      e,a                 ; 0: there is a column for the sign
                ld      a,(hl)
                inc     hl                  ; past flt_fmt's own sign column
                cp      '-'
                ld      a,e
                ld      de,PU_NUM
                jr      nz,pnt_x_pos
                ld      a,'-'               ; (not 0: the `-` has taken the column)
                ld      (de),a
                inc     de
pnt_x_pos:
                or      c
                jr      z,pnt_x_fill
                ld      a,c
                or      b
                jr      z,pnt_x_fill
                bit     7,c
                jr      z,pnt_x_sgnd
pnt_x_fill:
                ld      a,'0'
                ld      (de),a
                inc     de
pnt_x_sgnd:
                push    de
                pop     ix                  ; IX = the first mantissa digit, and
                                        ; the floor the carry walk stops at
                push    bc                  ; n, places
                ; --- the significant digits -> PU_DIG, B = P ------------------
                ; The value is 0.<digits> x 10^P.
                ld      de,PU_DIG
                ld      b,0
pnt_x_ip:
                ld      a,(hl)
                call    pnt_isdig
                jr      nc,pnt_x_ipd
                ld      (de),a
                inc     de
                inc     hl
                inc     b                   ; P counts the INTEGER digits
                jr      pnt_x_ip
pnt_x_ipd:
                ld      a,(hl)
                cp      '.'
                jr      nz,pnt_x_ex
                inc     hl
pnt_x_fp:
                ld      a,(hl)
                call    pnt_isdig
                jr      nc,pnt_x_ex
                ld      (de),a
                inc     de
                inc     hl
                jr      pnt_x_fp
pnt_x_ex:
                xor     a
                ld      (de),a              ; terminate PU_DIG: exhaustion is a byte test
                ld      a,(hl)
                cp      'E'
                jr      nz,pnt_x_strip
                inc     hl
                ld      a,(hl)
                cp      '-'
                jr      nz,pnt_x_eplus
                inc     hl
                call    pnt_x_e2
                ld      c,a
                ld      a,b
                sub     c
                ld      b,a
                jr      pnt_x_strip
pnt_x_eplus:
                cp      '+'
                jr      nz,pnt_x_e2go
                inc     hl
pnt_x_e2go:
                call    pnt_x_e2
                add     a,b
                ld      b,a
pnt_x_strip:
                ; leading zeros are not significant; each one lowers P
                ld      hl,PU_DIG
pnt_x_sl:
                ld      a,(hl)
                cp      '0'
                jr      nz,pnt_x_have
                inc     hl
                dec     b
                jr      pnt_x_sl
pnt_x_have:
                ld      a,(hl)
                or      a                   ; Z = a ZERO value (no digit left)
                ld      a,b                 ; A = P (ld keeps the flags)
                pop     bc                  ; C = n, B = places
                jr      nz,pnt_x_pnz
                ld      a,c                 ; a ZERO value: one digit before the point
                cp      2                   ; at most (n = -1 is $FF: kept), and
                jp      m,pnt_x_z1          ; exponent 0, by taking P as n
                ld      c,1
pnt_x_z1:
                ld      a,c
pnt_x_pnz:
                sub     c
                ld      (PU_COMMAS),a       ; the displayed exponent = P - n.
                                        ; PU_COMMAS is free here: the exponent form never groups (measured)
                ld      a,b
                add     a,c
                ld      b,a                 ; B = wanted significant digits
                ; --- copy that many digits, padding when the source runs out ---
                push    ix
                pop     de                  ; DE = where the mantissa begins
                or      a
                jr      nz,pnt_x_cl
                ld      a,(hl)              ; no digit to round: a carry only raises
                cp      '5'                 ; the exponent
                jr      nc,pnt_x_up
                jr      pnt_x_pt
pnt_x_cl:
                ld      a,(hl)
                or      a
                jr      z,pnt_x_cpad
                inc     hl                  ; a real digit: advance the source
                jr      pnt_x_cput
pnt_x_cpad:
                ld      a,'0'
pnt_x_cput:
                ld      (de),a
                inc     de
                djnz    pnt_x_cl
                ld      a,(hl)              ; first digit past the cut (0 when the
                cp      '5'                 ; source was exhausted: no rounding)
                jr      c,pnt_x_pt
                push    ix
                pop     hl                  ; HL = the carry floor
                call    pnt_cwalk
                jr      nz,pnt_x_pt         ; absorbed
                ld      (hl),'1'            ; 999 -> 100: one more integer digit,
pnt_x_up:                                   ; which the exponent absorbs, not the field
                ld      a,(PU_COMMAS)
                inc     a
                ld      (PU_COMMAS),a
pnt_x_pt:
                ; --- the point, if the format carries one ----------------------
                ld      a,(PU_FLAGS)
                bit     6,a
                jr      z,pnt_x_e
                ld      a,(PU_DEC)
                and     $3F
                ld      b,a                 ; the fraction moves right by one
                call    pnt_putpt
pnt_x_e:
                ; --- `E`, the sign, and two exponent digits --------------------
                ld      a,'E'
                ld      (de),a
                inc     de
                ld      a,(PU_COMMAS)
                ld      c,'+'
                or      a
                jp      p,pnt_x_epl
                neg                         ; A = the magnitude
                ld      c,'-'
pnt_x_epl:
                ex      de,hl               ; HL = the write cursor
                ld      (hl),c              ; the sign
                inc     hl
                ld      b,'0' - 1
pnt_x_tens:
                inc     b
                sub     10
                jr      nc,pnt_x_tens
                add     a,10 + '0'
                ld      (hl),b              ; tens
                inc     hl
                ld      (hl),a              ; units
                inc     hl
                ld      (hl),0
                ld      a,l
                ld      hl,PU_NUM
                sub     l                   ; A = the length
                ret

; pnt_x_e2 -- the two exponent digits at HL as a binary value in A; HL advances.
; Clobbers C, which the caller has already spilled.
pnt_x_e2:
                ld      a,(hl)
                sub     '0'
                ld      c,a
                add     a,a
                add     a,a
                add     a,c
                add     a,a                 ; A = 10 * the first digit
                inc     hl
                ld      c,a
                ld      a,(hl)
                sub     '0'
                add     a,c
                inc     hl
                ret

; pnt_isdig -- CF set iff A is '0'..'9'; A kept. The digit test of every walk.
pnt_isdig:
                cp      '0'
                ccf                         ; below '0' -> CF clear
                ret     nc
                cp      '9' + 1             ; CF iff <= '9'
                ret

; pnt_cwalk -- round the digit run [HL, DE) up by one unit in its last place.
; out: NZ = absorbed; Z = carried out of the first digit (the run is all '0'
; now and the caller grows it). DE, HL, BC kept; A clobbered.
pnt_cwalk:
                push    de                  ; the end of the digits
pnt_cw_lp:
                dec     de
                ld      a,(de)
                cp      '9'
                jr      z,pnt_cw_9
                inc     a                   ; '1'..'9': NZ
                ld      (de),a
                pop     de
                ret
pnt_cw_9:
                ld      a,'0'
                ld      (de),a              ; 9 -> 0 and keep carrying
                ld      a,d
                cp      h
                jr      nz,pnt_cw_lp
                ld      a,e
                cp      l
                jr      nz,pnt_cw_lp
                pop     de                  ; Z: carried out
                ret

; pnt_putpt -- insert the `.` B bytes before the end DE, moving the fraction
; right by one. in: DE = end, B = fraction bytes (may be 0: `##.`).
; out: DE = end + 1, HL = the `.`. Clobbers AF, B.
pnt_putpt:
                push    de                  ; the shift moves DE
                ld      h,d
                ld      l,e
                inc     hl                  ; HL = the new end
                ld      a,b
                or      a
                jr      z,pnt_pp_dot        ; no fraction to move
pnt_pp_sh:
                dec     de
                dec     hl
                ld      a,(de)
                ld      (hl),a
                djnz    pnt_pp_sh
pnt_pp_dot:
                dec     hl
                ld      (hl),'.'            ; lands where the fraction began
                pop     de
                inc     de                  ; one byte longer overall
                ret
