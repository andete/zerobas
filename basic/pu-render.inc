; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; pu-render.inc — PRINT USING format scanners (shared render body).
;
; pu_to_field and pu_emit_tail emit the format's literal characters (everything
; outside a #/!/&/\..\ field) and, for pu_to_field, identify the next field's
; type and width. Both are leaves over the PU_* RAM sysvars and `pchar`: no
; eval, no pu_deref_body, no div10 (docs/spec-evict-printusing.md).
;
; Included from sub-ROM page 0 (sub/printusing.asm): `pchar` is re-bound to a
; DETOKBUF append, and the resident stubs drain DETOKBUF through the real
; print_string (honouring PRDEST, so PRINT# USING still reaches the file).
; The includer defines BACKSLASH.
;
; Clean-room: our own code, no disassembly of any reference ROM.

; pu_to_field — emit literal format chars from PU_POS until a field; on reaching the
; format end, wrap to 0 once (format reuse). Out: CF clear + PU_TYPE/PU_W set +
; PU_POS advanced past the field; CF set if no field exists (after one wrap).
; Clobbers A, B, C, DE, HL.
pu_to_field:
                ld      a,(PU_FLAGS)
                and     $01                 ; keep bit0 (trailing separator, per statement); bits 1-6
                                            ; (wrapped, `**`, sign, decimal) are per-field state
                ld      (PU_FLAGS),a
                xor     a
                ld      (PU_TYPE),a         ; bit2 (floating `$`) is per-field state too; only this clears it
ptf_scan:
                ld      a,(PU_POS)
                ld      b,a
                ld      a,(PU_FMTLEN)
                cp      b
                jr      z,ptf_wrap          ; at end of format
                ld      e,b
                call    pu_fmte             ; HL = format body + E
                ld      a,(hl)
                cp      '#'
                jr      z,ptf_num
                ; --- `.##`: a field with no integer column ----------
                ; Only when a `#` follows, so a bare `.` stays literal. ptf_num copes with a
                ; zero-length `#` run: the width comes out 1 + places.
                cp      '.'
                jr      nz,ptf_notdot
                ld      a,(PU_FMTLEN)
                dec     a
                cp      b
                jr      z,ptf_notdot2       ; the `.` is the last character
                inc     hl
                ld      a,(hl)
                cp      '#'
                jr      z,ptf_num
ptf_notdot2:
                ld      a,'.'
ptf_notdot:
                cp      '!'
                jp      z,ptf_bang
                cp      '&'
                jp      z,ptf_amp
                cp      BACKSLASH
                jp      z,ptf_back
                cp      '*'
                jp      z,ptf_star
                cp      '$'
                jp      z,ptf_dollar
                cp      '+'
                jp      z,ptf_plus
                call    pu_pchar            ; literal -> emit
                ld      hl,PU_POS           ; (ptf_scan reloads A and HL)
                inc     (hl)
                jr      ptf_scan
ptf_wrap:
                ld      a,(PU_FLAGS)
                bit     1,a
                jr      nz,ptf_nofield      ; already wrapped -> no field at all
                set     1,a
                ld      (PU_FLAGS),a
                xor     a
                ld      (PU_POS),a
                jr      ptf_scan
ptf_nofield:
                ld      a,1                 ; the tenant's answer: no field
                scf
                ret
ptf_num:
                ; width = run of '#' from PU_POS (bounded by the format end).
                xor     a
                ld      (PU_DEC),a          ; per field: bit7 marks an exponent field, so a stale
                                            ; one would make the next plain field exponential
                ld      a,(PU_POS)
                ld      c,a                 ; C = scan index
                ld      b,0                 ; B = width
ptf_num_lp:
                ld      a,(PU_FMTLEN)
                cp      c
                jr      z,ptf_num_done
                call    pu_fmtc             ; HL = format body + C
                ld      a,(hl)
                cp      '#'
                jr      z,ptf_num_wide
                ; --- `,` inside the run joins the field -----------
                ; Measured (`m.trail`): `USING"##,";5` is `  5`, three wide: the comma is
                ; consumed by the field and takes a column even when none is printed. A leading
                ; one is a literal (`m.lead`: `USING",##";5` is `, 5`); that needs no test, as
                ; the caller only enters ptf_num on a `#`.
                cp      ','
                jr      nz,ptf_num_done
                ld      a,(PU_FLAGS)
                set     7,a
                ld      (PU_FLAGS),a
ptf_num_wide:
                inc     b                   ; `#` and `,` both take a column
                inc     c
                jr      ptf_num_lp
ptf_num_done:
                ; --- `.` and its own `#` run, right after this one ----
                ; `##.##` is five wide: the point and each decimal place take a column. The
                ; count goes in PU_DEC for the renderer.
                ld      a,(PU_FMTLEN)
                cp      c
                jr      z,ptf_num_caret     ; format ended: no decimal part
                call    pu_fmtc             ; HL = format body + C
                ld      a,(hl)
                cp      '.'
                jr      nz,ptf_num_caret
                inc     c                   ; consume the point
                ; Count straight into PU_DEC, do not borrow B: B holds the integer width and C
                ; the scan cursor, so `push bc` / `ld b,0` / `pop bc` would rewind the cursor and
                ; the scanner would re-read the decimal `#`s instead of the character after them
                ; (seen only on `##.##-`, where the trailing sign is never reached).
ptf_dec_lp:
                ld      a,(PU_FMTLEN)
                cp      c
                jr      z,ptf_dec_done
                call    pu_fmtc             ; HL = format body + C
                ld      a,(hl)
                cp      '#'
                jr      nz,ptf_dec_done
                ld      a,(PU_DEC)
                inc     a
                ld      (PU_DEC),a
                inc     c
                jr      ptf_dec_lp
ptf_dec_done:
                ld      a,b
                or      a
                jr      nz,ptf_dec_f        ; the run had `#` columns
                ld      a,(PU_FLAGS)
                and     $0C
                jr      nz,ptf_dec_f        ; `**` or a sign already claims one
                ld      a,(PU_DEC)
                or      $40                 ; no integer column at all
                ld      (PU_DEC),a
ptf_dec_f:
                ld      a,(PU_FLAGS)
                set     6,a                 ; a decimal part is present
                ld      (PU_FLAGS),a
ptf_num_caret:
                ; --- exactly four `^` make the field exponential -------
                ; Measured: three carets stay literal (`e.car3` -> ` 1.50^^^`) and five consume
                ; four, leaving one literal (`e.car5`).
                ld      a,(PU_FMTLEN)
                sub     c
                cp      4
                jr      c,ptf_num_sign      ; fewer than four characters left
                call    pu_fmtc             ; HL = format body + C
                ld      e,4                 ; not B: B is the field width
ptf_car_lp:
                ld      a,(hl)
                cp      '^'
                jr      nz,ptf_num_sign
                inc     hl
                dec     e
                jr      nz,ptf_car_lp
                ld      a,c
                add     a,4
                ld      c,a                 ; consume the four
                ld      a,b
                add     a,4
                ld      b,a                 ; and they occupy four columns
                ld      a,(PU_DEC)
                or      $80                 ; mark the field exponential
                ld      (PU_DEC),a
                ld      a,(PU_FLAGS)
                set     7,a                 ; bit7 already means "needs the renderer, not
                                            ; pu_fmt_int" and adds no width, so the exponent
                                            ; field reuses it; the tenant tells the two apart
                                            ; on PU_DEC bit7 and takes the exponent path
                                            ; before any comma pass
                ld      (PU_FLAGS),a
ptf_num_sign:
                ; --- a trailing `+` or `-` right after the run --------
                ld      a,(PU_FMTLEN)
                cp      c
                jr      z,ptf_num_fill      ; format ended: no trailing sign
                call    pu_fmtc             ; HL = format body + C
                ld      a,(hl)
                ld      e,$38               ; bit3 a sign, bit4 TRAILING, bit5 `+`
                cp      '+'
                jr      z,ptf_num_tsgn
                ld      e,$18               ; bit3 a sign, bit4 TRAILING
                cp      '-'
                jr      nz,ptf_num_fill
ptf_num_tsgn:
                ; A leading sign already claimed the field, so this one is a literal after it:
                ; `+.##+`;-.25 is `-.25+` and `+#.##-`;.25 is `+0.25-` on the VG-8020.
                ; Evidence: scratchpad/puneglead_both.out.
                ld      a,(PU_FLAGS)
                bit     3,a
                jr      nz,ptf_num_fill
                or      e
                ld      (PU_FLAGS),a
                inc     c                   ; consume it
ptf_num_fill:
                ; the two dollars count toward the width as the two asterisks do: `$$###`
                ; with 42 is `  $42` on the VG-8020, five columns. Done before the PU_FLAGS
                ; load below because that load's A is read again by `bit 3` and `bit 6`.
                ld      a,(PU_TYPE)
                and     $04
                jr      z,ptf_num_nodol
                inc     b
                ld      a,(PU_TYPE)
                and     $08                 ; `**$` is one column
                jr      nz,ptf_num_nodol
                inc     b
ptf_num_nodol:
                ; the two asterisks count toward the field width: `PRINT USING"**##";5` is
                ; `***5`, four wide, and `**##` with 1234 is `1234` with no fill.
                ld      a,(PU_FLAGS)
                bit     2,a
                jr      z,ptf_num_sw
                inc     b
                inc     b
ptf_num_sw:
                ; the sign character occupies a position too: `+##` with 5 is ` +5`.
                bit     3,a
                jr      z,ptf_num_dw
                inc     b
ptf_num_dw:
                ; the point plus every decimal place
                bit     6,a
                jr      z,ptf_num_w
                inc     b                   ; the `.` itself
                push    af
                ld      a,(PU_DEC)
                and     $3F                 ; bits 7/6 are the exponent / no-integer-column markers
                add     a,b
                ld      b,a
                pop     af
ptf_num_w:
                ; --- a field over 24 wide is ERR 5 ----------------------
                ; Measured on the VG-8020: 24 columns print and 25 are ERR 5, counting every
                ; `#`, the point, commas, a leading `+`, `**` and `$$`, but not `^^^^` and not a
                ; trailing sign (`#`x21 + `^^^^` and `#`x24 + `-` both print). It also bounds
                ; PU_NUM, which an exponent field fills to its width.
                ld      a,(PU_FLAGS)
                and     $10                 ; a trailing sign took a column
                ld      a,b
                jr      z,ptf_w_nt
                dec     a
ptf_w_nt:
                ld      e,a
                ld      a,(PU_DEC)
                rla                         ; CF = the exponent marker
                ld      a,e
                jr      nc,ptf_w_ne
                sub     4                   ; ...and so did the four carets
ptf_w_ne:
                cp      25
                jr      nc,ptf_wide
                ld      a,b
                ld      (PU_W),a
                ld      a,c
                ld      (PU_POS),a
                ld      a,(PU_TYPE)
                and     $04                 ; numeric, keeping bit2 (floating `$`)
                ld      (PU_TYPE),a         ; (`and` clears CF)
                ret
ptf_wide:
                ld      a,2                 ; the tenant's answer: ERR 5
                scf
                ret
; --- ptf_star: `**` before a `#` run selects asterisk fill --------
; docs/spec-basic-pufloat.md. Both characters are consumed and both count toward
; the width; the emitter (basic/printusing.asm pu_do_number) reads PU_FLAGS bit 2
; and pads with `*` instead of a space.
; A lone `*`, or one at the very end of the format, stays a literal; only the
; pair is a specifier, so `PRINT USING"*#";5` keeps its asterisk.
ptf_star:
                ld      a,(PU_POS)
                inc     a
                ld      c,a                 ; C = index of the SECOND character
                ld      a,(PU_FMTLEN)
                cp      c
                jr      z,ptf_star_lit      ; `*` was the last char -> literal
                call    pu_fmtc             ; HL = format body + C
                ld      a,(hl)
                cp      '*'
                jr      nz,ptf_star_lit     ; not a PAIR -> literal
                ld      a,(PU_FLAGS)
                set     2,a
                ld      (PU_FLAGS),a
                inc     c                   ; C = index past BOTH asterisks
                ; `**$`: asterisk fill with a floating dollar. On the VG-8020 the `$` sits right
                ; before the digits, after any sign: `**$##.##`;5 is `***$5.00`, -5 is
                ; `**-$5.00`. So a `$` right after the pair, followed by `#` or `.`, is the
                ; floating dollar (PU_TYPE bit2) of one column (bit3), consumed with the pair.
                ; Evidence: scratchpad/pustardol_measure.out.
                ld      a,(PU_FMTLEN)
                sub     c
                cp      2
                jr      c,ptf_star_go       ; fewer than 2 chars left: no `$#`
                inc     hl
                ld      a,(hl)
                cp      '$'
                jr      nz,ptf_star_go
                inc     hl
                ld      a,(hl)
                cp      '#'
                jr      z,ptf_star_dol
                cp      '.'
                jr      nz,ptf_star_go
ptf_star_dol:
                ld      a,(PU_TYPE)
                or      $0C                 ; bit2 the floating `$`, bit3 one column
                ld      (PU_TYPE),a
                inc     c                   ; past the `$`
ptf_star_go:
                ld      a,c
                ld      (PU_POS),a          ; past the asterisks (and the `$`)
                jp      ptf_scan
ptf_star_lit:
                ld      a,'*'
                jr      ptf_lit             ; (shares ptf_dollar_lit's emit + step)

; --- ptf_dollar: `$$` before a `#` run selects the floating dollar ----------
; docs/spec-basic-pudollar.md. Same construct as `**`: a two-character prefix
; that reserves its own two columns. Both characters are consumed and both count
; toward the width; the emitter (sub/printusing.asm pu_emit_tenant) puts a `$`
; immediately before the digits, floating against the number rather than fixed at
; the field's left edge (`  $42` versus `$$ 42`).
; The CF-3300 does not implement this specifier (it renders `**###`;42 as `***42`,
; so it has the construct but not this member), so the VG-8020 is followed.
; A lone `$`, or one at the very end of the format, stays a literal -- measured,
; on both references: `USING"$###"` with 42 is `$ 42` on all three machines and
; `USING"##$"` is `42$`.
; Unlike `ptf_star`, the pair must be followed by `#` (or `.`): `USING"###$$";42`
; reads ` 42$$` here and ` 42` on the VG-8020, which consumes a trailing pair;
; that row is out of scope (spec §4), and requiring the `#` leaves it as it was.
ptf_dollar:
                ld      a,(PU_POS)
                inc     a
                ld      c,a                 ; C = index of the SECOND character
                ld      a,(PU_FMTLEN)
                cp      c
                jr      z,ptf_dollar_lit    ; `$` was the last char -> literal
                call    pu_fmtc             ; HL = format body + C
                ld      a,(hl)
                cp      '$'
                jr      nz,ptf_dollar_lit   ; not a PAIR -> literal
                inc     c                   ; C = index past BOTH dollars
                ld      a,(PU_FMTLEN)
                cp      c
                jr      z,ptf_dollar_lit    ; the pair ends the format
                inc     hl
                ld      a,(hl)
                cp      '#'
                jr      z,ptf_dollar_go
                cp      '.'                 ; `$$.##`;-.5 is `-$.50`
                jr      nz,ptf_dollar_lit   ; not a numeric field -> literal
ptf_dollar_go:
                ld      a,(PU_TYPE)
                or      $04
                ld      (PU_TYPE),a
                ld      a,c
                ld      (PU_POS),a          ; past BOTH dollars
                jp      ptf_scan
ptf_dollar_lit:
                ld      a,'$'
ptf_lit:                                    ; A = a literal char: emit it, step past
                call    pu_pchar            ; (jr-reached, at the scanner's own depth,
                ld      hl,PU_POS           ; as pu_pchar's abort needs)
                inc     (hl)
                jp      ptf_scan

; --- ptf_plus: a leading `+` before a `#` run --------------------
; One character, consumed, and it counts toward the width. A `+` not followed
; by `#` stays a literal, so `PRINT USING"+A#";5` keeps its plus.
ptf_plus:
                ld      a,(PU_POS)
                inc     a
                ld      c,a
                ld      a,(PU_FMTLEN)
                cp      c
                jr      z,ptf_plus_lit      ; `+` was the last char -> literal
                call    pu_fmtc             ; HL = format body + C
                ld      a,(hl)
                cp      '#'
                jr      z,ptf_plus_sign
                ; The sign may also be followed by the floating-dollar prefix: the VG-8020 reads
                ; `+$$###`;42 as `  +$42`, six columns with the `+` inside the field.
                cp      '*'                 ; `+**$##.##`;5 is
                jr      z,ptf_plus_sign     ; `***+$5.00` -- the `+` is the sign
                cp      '.'                 ; `+.##`;-.5 is `-.50`
                jr      z,ptf_plus_sign
                cp      '$'
                jr      nz,ptf_plus_lit
ptf_plus_sign:
                ld      a,(PU_FLAGS)
                set     3,a                 ; sign present, leading (bit4 clear)
                set     5,a                 ; and the character is `+`
                ld      (PU_FLAGS),a
                ld      a,c
                ld      (PU_POS),a          ; past the `+`
                jp      ptf_scan
ptf_plus_lit:
                ld      a,'+'
ptf_lit_far:
                jr      ptf_lit

ptf_bang:
                ld      a,1
                ld      (PU_W),a
                inc     a                   ; type 2 = '!'
                jr      ptf_typ_inc
ptf_amp:
                ld      a,1                 ; type 1 = '&'
ptf_typ_inc:
                ld      hl,PU_POS           ; one character, consumed (the tenant
                inc     (hl)                ; drops A and HL on a field: NC)
ptf_typ:
                ld      (PU_TYPE),a
                or      a                   ; CF clear
                ret
ptf_back:
                ; find the closing '\' from PU_POS+1; width = closepos-PU_POS+1.
                ld      a,(PU_POS)
                ld      c,a
                inc     c                   ; scan from the char after the opening '\'
ptf_back_lp:
                ld      a,(PU_FMTLEN)
                cp      c
                jr      z,ptf_back_unterm   ; no closing '\' before the end
                call    pu_fmtc             ; HL = the format's body + C
                ld      a,(hl)
                cp      BACKSLASH
                jr      z,ptf_back_close
                inc     c
                jr      ptf_back_lp
ptf_back_close:
                ld      a,c
                ld      hl,PU_POS
                sub     (hl)
                inc     a                   ; width = (close - open) + 1  (>= 2)
                ld      (PU_W),a
                inc     c                   ; PU_POS past the closing '\'
                ld      a,c
                ld      (PU_POS),a
                ld      a,3                 ; type 3 = '\..\'
                jr      ptf_typ
ptf_back_unterm:
                ; lone '\' with no close -> treat it as a literal and keep scanning.
                ld      a,BACKSLASH
                jr      ptf_lit_far         ; (ptf_lit itself is out of jr range)

; pu_emit_tail — emit literal format chars from PU_POS up to (not including) the next
; field or the format end. No wrap. Clobbers A, B, DE, HL.
pu_emit_tail:
                ld      a,(PU_POS)
                ld      b,a
                ld      a,(PU_FMTLEN)
                cp      b
                ret     z                   ; end of format
                ld      e,b
                call    pu_fmte             ; HL = format body + E
                ld      a,(hl)
                cp      '#'
                ret     z
                cp      '!'
                ret     z
                cp      '&'
                ret     z
                cp      BACKSLASH
                ret     z
                call    pu_pchar
                ld      hl,PU_POS           ; (pu_emit_tail reloads A and HL)
                inc     (hl)
                jr      pu_emit_tail
