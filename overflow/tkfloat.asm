; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; zerobas-overflow — tkfloat.asm  (float literal crunch; docs/spec-basic-overflow-rom.md)
; ===========================================================================
; The float literal crunch (tk_float): ASCII literal -> tokenised BCD value bytes,
; with no FAC involved. It runs in overflow ROM page 0, reached by an in-slot
; `jp tk_float` from tk_loop; its exits are `jp tk_loop` / `jp tk_end` back into the
; co-located tokeniser (basic/tokenise.inc), or `ret` in VAL mode (see tkf_done).
;
; Why it is sub-side: a page-0 overflow ROM tenant runs with the BIOS and low region
; switched out, so it must be pure computation. The crunch runs only at tokenise
; time (line edit / program load), which is cold, so it is the right thing to page
; out; the PRINT formatter is runtime-hot and stays resident.
;
; Pure leaf: it may touch only page-2/3 RAM and co-located overflow ROM code. Its
; page-1 callee `upcase` (basic/interp.asm) is duplicated below as a byte-identical
; own-design clone. The tkf_ref32767 bound table lives inside this body; the
; resident float arithmetic keeps its own copy, so there is no cross-ROM reference.
;
; RAM cells (TKPOS/TKDIG/TKPC/TKLEAD/TKOVF/TKSRCSAVE/TKFLAGS/...) are the same
; addresses as in the main ROM (shared sysvars.inc, included by sub.asm), so
; nothing is marshalled.
;
; CLEAN-ROOM: the crunch algorithm is own-design (copied verbatim from our own
; basic/float.asm); classification/format rules are oracle-pinned + MSX2 TH; the
; token bytes are oracle-pinned. No disassembly.
; ===========================================================================

SGL_DIGITS      equ     6       ; single mantissa digit count (MSX2 TH number format)
DBL_DIGITS      equ     14      ; double mantissa digit count (MSX2 TH number format)

tk_float:
                push    de                  ; save the TOKBUF destination cursor
                ld      bc,0                ; zero the scan state in pairs (BC is dead: tk_loop
                ld      (TKPOS),bc          ; reloads B, VAL pushes BC); the first three
                ld      (TKHAVESIG),bc      ; stores cover TKPOS..TKEXP+1 (five cells),
                ld      (TKEXP),bc          ; then TKNZPOS/TKDCOUNT
                ld      (TKNZPOS),bc        ; and TKSTORED/TKFLAGS
                ld      (TKSTORED),bc
    IF TKINTLEN != TKPOS+1 || TKHAVESIG != TKPOS+2 || TKEXP != TKPOS+3 || TKDCOUNT != TKNZPOS+1 || TKFLAGS != TKSTORED+1
                db      TKF_INIT_PAIRS_NOT_ADJACENT
    ENDIF
                ld      ix,TKDIG            ; TKDIG write cursor (own scratch)
                call    tkf_scan_digits     ; integer-part digits
                ld      a,(TKPOS)
                ld      (TKINTLEN),a        ; P = integer-part digit count
                push    hl                  ; the dot is reachable across a blank run,
                call    tkf_fetch           ; from either side
                cp      '.'                 ; (`1 .5` and `1. 5` are both 1.5)
                jr      z,tkf_dot
                pop     hl                  ; not ours: the run stays in the source
                jr      tkf_nodot
tkf_dot:
                pop     af                  ; accept: the run belonged to the number
                inc     hl
                ld      a,1                 ; bit0 = has_dot (TKFLAGS is still 0 here)
                ld      (TKFLAGS),a
                call    tkf_scan_digits     ; fractional-part digits (pos continues)
tkf_nodot:
                call    tkf_try_exponent    ; consumes E/D exponent if well-formed
                ld      a,(TKFLAGS)
                bit     1,a                 ; has_exp?
                jr      nz,tkf_classify     ; exponent present -> no suffix check (oracle)
                call    tkf_try_suffix      ; consumes !/#/% if present
tkf_classify:
                ld      (TKSRCSAVE),hl      ; scanning done: park the source cursor (the
                                             ; routines below use HL as scratch; see sysvars.inc TKSRCSAVE)
                ld      a,(TKFLAGS)
                bit     5,a                 ; percent?
                jr      nz,tkf_check_percent
                bit     3,a                 ; bang? Never set with hash (one suffix
                jr      nz,tkf_single       ; char) or expD (no suffix scan after an
                                            ; exponent), so testing it first is safe
                cp      4                   ; bits 5/3 clear and 6/7 never set, so
                jr      nc,tkf_double       ; A >= 4 <=> hash (bit4) or expD (bit2)
                or      a                   ; dot (bit0) or E exponent (bit1)?
                jr      nz,tkf_bydcount
                ; plain literal, no forcing suffix/dot/exponent: maybe int
                ld      a,(TKDCOUNT)
                cp      5
                jr      c,tkf_go_int        ; D<=4 -> always int
                jr      nz,tkf_bydcount     ; D>5 -> not int-eligible
                call    tkf_cmp32767        ; D==5: CF set iff TKDIG[0..4] <= 32767
                jr      c,tkf_go_int
                jr      tkf_bydcount
tkf_check_percent:
                ; `%` truncates. The integer part is TKDIG[0 .. TKINTLEN-TKNZPOS-1]:
                ; TKINTLEN is the integer part's character count and TKNZPOS the number of
                ; skipped leading zeros. TKDCOUNT counts every significant digit, fraction
                ; included, so it is overwritten with that integer count (`1.7%` is 1,
                ; `.5%` is 0, `40000.5%` is Overflow). Two clamps: a first significant digit
                ; past the dot makes the difference negative (`.5%`, `0.7%`), and `0%` has
                ; TKINTLEN=1 with nothing stored, so never more than TKDCOUNT digits.
                ; Overwriting TKDCOUNT is safe only on this path: what follows reads it in
                ; the `cp 5` below and in tkf_int_value, and tkf_cmp32767 does not use it.
                ; The range check runs on the truncated value.
                ld      a,(TKINTLEN)
                ld      hl,TKNZPOS
                sub     (hl)
                jr      nc,tkcp_pos
                xor     a                   ; the number starts past the dot
tkcp_pos:
                ld      hl,TKDCOUNT
                cp      (hl)
                jr      c,tkcp_set
                ld      a,(hl)              ; never more digits than were stored
tkcp_set:
                ld      (hl),a              ; HL = TKDCOUNT on both paths
                cp      5
                jr      c,tkf_go_int
                jr      nz,tkf_overflow
                call    tkf_cmp32767
                jr      c,tkf_go_int
                jr      tkf_overflow
tkf_bydcount:
                ld      a,(TKDCOUNT)
                cp      7
                jr      nc,tkf_double
                ; falls through: D<=6 -> single
tkf_single:
                ld      a,SGL_DIGITS
                jr      tkf_prec
tkf_double:
                ld      a,DBL_DIGITS
tkf_prec:
                ld      (TKPC),a
                call    tkf_calc_and_round  ; -> TKLEAD + TKDIG[0..PC-1]; may not return
                                             ; (jp tkf_overflow on dec_exp>63); clobbers HL
                pop     de
                ld      a,(TKPC)            ; the token from the precision: 6>>2 = 1 and
                srl     a                   ; 14>>2 = 3, so SNG_TOKEN-1 + that is
                srl     a                   ; SNG_TOKEN / DBL_TOKEN (asserted below)
                add     a,SNG_TOKEN-1
                ld      (de),a
                inc     de
                ld      a,(TKLEAD)
                ld      (de),a
                inc     de
                call    tkf_emit_mantissa   ; also clobbers HL (own TKDIG walk)
                ld      hl,(TKSRCSAVE)      ; restore the source cursor for tk_loop
                jp      tkf_done             ; continue tokenising (HL/DE advanced)
    IF DBL_TOKEN != SNG_TOKEN+2 || SGL_DIGITS != 6 || DBL_DIGITS != 14
                db      TKF_PREC_TOKEN_ARITHMETIC_BROKEN
    ENDIF
tkf_overflow:
                pop     de                  ; nothing of this literal was emitted yet,
                                             ; so DE is exactly the line-truncation point
                ; TKOVF holds the reject reason, which is the ERR code (tk_end's contract in
                ; basic/tokenise.inc), so 6 (Overflow), not a bare flag: `20 A=1E99` then
                ; `PRINT ERR` reads 6 on the VG-8020 and the CF-3300. Any nonzero value passes
                ; tk_end's "first reject wins" test (`or a`); tokenise zeroes TKOVF at entry.
                ld      a,6
                ld      (TKOVF),a
                jp      tkf_rej              ; end the line here (TKOVF flags the reject;
                                             ; DE is the truncation point for the 0 term)
tkf_go_int:
                call    tkf_int_value       ; DE = value (0..32767); clobbers HL
                ld      b,d
                ld      c,e                 ; BC = value
                pop     de                  ; DE = TOKBUF destination cursor
                ld      hl,(TKSRCSAVE)      ; restore the source cursor for tk_loop
                ; falls through into tkf_emit_int_bc
; --- tkf_emit_int_bc: BC = value (0..32767) -> int token(s) at (DE) --------
; Same encoding as tk_number's tail (basic/interp.asm): $11+n / $0F,<byte> /
; $1C,<word LE>. Tail-calls tkf_done.
; tk_emit3 is also the three-byte emitter for basic/tokenise.inc's &H/&O and
; line-number references (A = token, BC = value); tkf_done is `jp tk_loop` there
; because tokenise zeroes TKVALEND at entry.
tkf_emit_int_bc:
                ld      a,b
                or      a
                jr      nz,tei_w
                ld      a,c
                cp      10
                jr      nc,tei_b
                add     a,INT_DIGIT_BASE
                jr      tei_last
tei_w:
                ld      a,INT2_TOKEN
tk_emit3:                                   ; A = token, BC = value: emit A, C, B
                ld      (de),a
                inc     de
                ld      a,c
                ld      (de),a
                inc     de
                ld      a,b
                jr      tei_last
tei_b:
                ld      a,INT1_TOKEN
                ld      (de),a
                inc     de
                ld      a,c
tei_last:
                ld      (de),a
                inc     de
                jr      tkf_done             ; continue tokenising (HL/DE advanced)

; --- tkf_scan_digits: consume a run of ASCII digits at (HL) -----------------
; Shared by the integer-part and fractional-part scans. TKPOS continues across the
; '.', so intlen (P) and the first-nonzero position (f) come out right on either
; side of the dot (own-design, derived from the oracle captures: dec_exp =
; P - f + explicit_exp reproduces every §9.2 example). Leading zeros are skipped
; (not stored, not counted in D); from the first nonzero digit on, every digit
; (trailing zeros too) is stored into TKDIG (capped at 24 bytes). TKDCOUNT keeps
; counting past the cap (saturating at 200) so a very long literal still classifies
; as single/double. IX = TKDIG write cursor (free during tokenise). Clobbers A, B.
tkf_scan_digits:
                push    hl                  ; the digit run is blank-transparent
                call    tkf_fetch           ; (docs/spec-basic-decblank.md §4): `1 0`
                call    is_digit_cf         ; is the single literal 10 on both
                jr      nc,tksd_stop        ; references, as unblanked `10`
                ; Extract the digit before the discard: `pop af` is how the pushed HL is
                ; thrown away, but it loads A, so it must come after the `sub '0'`.
                sub     '0'
                ld      b,a                 ; B = digit value 0..9
                pop     af                  ; a digit follows: the run was the
                                            ; number's, so keep the advanced HL
                ld      a,(TKHAVESIG)
                or      a
                jr      nz,tksd_have
                or      b                   ; A was 0: A = the digit
                jr      z,tksd_advance      ; leading zero: not stored, not counted
                ld      a,1
                ld      (TKHAVESIG),a
                ld      a,(TKPOS)
                ld      (TKNZPOS),a         ; f = position of the first nonzero digit
tksd_have:
                ld      a,(TKDCOUNT)
                cp      200
                jr      nc,tksd_dsat
                inc     a
                ld      (TKDCOUNT),a        ; D += 1 (saturating)
tksd_dsat:
                ld      a,(TKSTORED)
                cp      24
                jr      nc,tksd_advance     ; TKDIG full -> still counted in D, not stored
                ld      (ix+0),b
                inc     ix
                inc     a
                ld      (TKSTORED),a
tksd_advance:
                ld      a,(TKPOS)
                inc     a
                ld      (TKPOS),a
                inc     hl                  ; HL is at the digit (tkf_fetch left it
                jr      tkf_scan_digits     ; there), so this is still one past it
tksd_stop:
                ; The run is not ours and every blank of it stays: `20 A=1 +2` stores
                ; `<12> <F1><13>` and `20 A=1  +2` keeps both blanks, on the VG-8020 and the
                ; CF-3300. Unlike a leading line number, a decimal literal eats no blank
                ; (docs/decblank-msx1-characterization.md §1.1).
                pop     hl
                ret

; --- tkf_fetch: the next character, skipping any run of blanks --------------
; in:  HL = source cursor.
; out: A  = the first non-blank character at or after (HL); HL = its address.
; Clobbers A, HL only (IX = the TKDIG cursor and DE = the exponent accumulator
; are live across calls to this).
;
; The cursor finally reported is one past the last character actually consumed:
; lookahead may cross blanks, only consumption commits them. So every caller pushes
; HL first and then either
;   pop af   -- accept: the blank run belonged to the number, HL stays here
;   pop hl   -- reject: the run is not ours, the source is untouched
; `pop af` on the reject path would swallow the blanks of a scan that finds nothing;
; `pop hl` on the accept path would rewind every iteration.
; This is the only place tk_float reads the source (its other `ld a,(hl)` sites
; read TKDIG), so the VAL-mode bound (TKVALEND) is tested here and nowhere else. It
; is a position test, not a counter: callers `pop hl` to rewind across a rejected
; blank run, which would put a counter out of step with the cursor.
; A blank is space, TAB (9) or LF (10): the VG-8020 skips all three wherever it
; skips a space in a number, in VAL, in READ of a DATA item and in the tokeniser.
; Other control characters are not blanks. The `cp ' '` stays last, so every caller
; classifies the returned character by its flags.
; Evidence: evidence/readtab_probe.py.
tkf_fetch:
                dec     hl                  ; pre-step: the loop's `inc` lands on (HL)
tkf_f_lp:
                inc     hl
                call    tkf_inrange
                jr      nc,tkf_eos
                ld      a,(hl)
                cp      9                   ; TAB
                jr      z,tkf_f_lp
                cp      10                  ; LF
                jr      z,tkf_f_lp
                cp      ' '
                jr      z,tkf_f_lp
                ret
; Out of bounds: return what a real 0 terminator would give, A = 0 and the flags
; `cp ' '` leaves on it, so no caller needs to know the bound exists.
tkf_eos:
                xor     a
                cp      ' '
                ret
; CF set = HL is within the source. A zero TKVALEND means "no bound", which is
; every use except VAL's. HL and DE are preserved.
tkf_inrange:
                push    de
                ld      de,(TKVALEND)
                ld      a,d
                or      e
                scf                         ; no bound: always in range (SCF keeps Z)
                jr      z,tki_out
                ld      a,l
                sub     e
                ld      a,h
                sbc     a,d                 ; CF iff HL < TKVALEND
tki_out:
                pop     de
                ret

; --- tkf_done / tkf_rej: the two exits, which return in VAL mode ------------
; Each is `jp tk_loop` (success) / `jp tk_end` (the TKOVF reject) when tokenising,
; and `ret` in VAL mode, where VAL reaches tk_float by an ordinary `call`. The `ret`
; is safe only then: in ordinary tokenising tk_float is entered by `jp` from tk_loop
; and has no return address, hence the test on TKVALEND.
tkf_done:
                push    hl
                ld      hl,(TKVALEND)
                ld      a,h
                or      l
                pop     hl
                ret     nz                  ; VAL mode: hand the token back
                jp      tk_loop
tkf_rej:
                push    hl
                ld      hl,(TKVALEND)
                ld      a,h
                or      l
                pop     hl
                ret     nz                  ; VAL mode: TKOVF says "no number here"
                jp      tk_end

; --- tkf_try_exponent: consume an optional E/D exponent (§9.2 rule 6) ------
; HL -> the char right after the mantissa digits. If E/e/D/d is followed by an
; optional sign and then zero or more digits, all of it is consumed: TKFLAGS bit1
; (has_exp) [+bit2 (expD), forces double] is set, the signed magnitude is
; accumulated into TKEXP (16-bit, saturated at +-9999, far outside the legal +-63
; dec_exp range), and HL advances past it. Only the absence of a marker leaves HL
; unchanged. The one failure case: an `E` in front of `L`/`Q` is not a marker at
; all (tke_mark_e).
;
; The digits are optional and there is no rollback (docs/spec-basic-expbad.md;
; docs/expbad-msx1-characterization.md), measured on both references:
;   1E     -> <1D>A<10><00><00>            a SINGLE 1.0, marker eaten
;   1E+    -> the same; the sign goes too
;   1D     -> <1F>A<10>x6                  a DOUBLE: the precision survives
;   1E#    -> <1D>A<10><00><00> then '#'   the suffix scan is skipped, as it is
;                                          for a well-formed exponent (below)
;   12345EX-> a SINGLE, not the two-byte INT the digit count alone would give
; The last two rows say has_exp must be set, not merely the marker consumed, and
; `1D` is the only row that says the precision is remembered. This does not apply
; to line-number references (`GOTO 1EX` keeps `EX` on both references) or DATA.
;
; Oracle-pinned quirk (VG-8020, `bload"cas:",r:a=<lit>`, KBUF tail): once an
; exponent is consumed, a trailing !/#/% is not a suffix but a raw verbatim byte:
;   1e10# -> 1D 4B 10 00 00 23 00...   ($23 = '#', uneaten)
;   1e5#  -> 1D 46 10 00 00 23 00...
;   1e1#  -> 1D 42 10 00 00 23 00...
;   1d5!  -> 1F 46 10 00 00 00 00 00 00 21 00...   ($21 = '!', uneaten)
; i.e. the classification is as if no suffix were present (E does not force a
; precision; D forces double); tk_float skips tkf_try_suffix whenever TKFLAGS bit1
; is set. Clobbers A, B, C, DE.
;
; The marker, its sign and its digits are all reachable across a blank run: `1 E2`,
; `1 E 2`, `1E -2`, `1E- 2` and `1E 2 3` (= 1E23), measured on both references. The
; `push` at the top keeps a run that leads to no marker in the source.
tkf_try_exponent:
                push    hl                  ; restore target if there is NO marker
                call    tkf_fetch
                call    upcase
                cp      'E'
                jr      z,tke_mark_e
                cp      'D'
                jr      z,tke_mark_d
                pop     hl                  ; no marker: the run is not ours
                ret
tke_mark_d:
                ld      a,1
                ld      (TKEXPD),a
                jr      tke_go
tke_mark_e:
                ; An `E` in front of `L` or `Q` is not a marker (docs/spec-basic-expkw.md).
                ; `ELSE` and `EQV` are the only reserved words that begin with `E`, and both
                ; references hardcode the two letters rather than matching the words,
                ; measured over the whole second-letter alphabet
                ; (docs/expkw-msx1-characterization.md §2):
                ;   1 EL / 1 EQ  -> `A<EF><12> EL`   kept, and neither is a keyword
                ;   1 ERL/1 DIM  -> marker eaten,    and both are keywords
                ;   1 D<c>       -> eaten, 26/26.    `D` has no protected letter
                ; so `match_kw` here would be wrong and dearer (it emits to (DE)). Without
                ; this test `0 EQV 0` and `IF..THEN..ELSE` would be misread.
                ; The lookahead is blank-transparent and sits at the character immediately
                ; after the marker only: behind a consumed sign the ordinary rules resume
                ; (`1 E+L` is a single 1.0 then `L`). It is tested before TKEXPD is stored,
                ; so a rejected marker writes nothing, and has_exp stays clear so `1EL%`
                ; keeps its suffix scan.
                push    hl                  ; HL is ON the marker
                inc     hl
                call    tkf_fetch
                call    upcase
                cp      'L'
                jr      z,tke_notmark
                cp      'Q'
                jr      z,tke_notmark
                pop     hl                  ; not L/Q: the E arm runs as before
                xor     a
                ld      (TKEXPD),a
                jr      tke_go
tke_notmark:
                pop     hl                  ; discard the lookahead cursor
                pop     hl                  ; the routine's own pre-blank target --
                ret                         ; blanks, marker and letter all stay in
                                            ; the source (`1 E L` is verbatim)
tke_go:
                inc     hl                  ; past E/D, the last consumed character
                xor     a
                ld      (TKEXPSIGN),a       ; 0 = positive
                ; Sign lookahead: the same push/accept/reject shape as every other fetch
                ; (docs/spec-basic-expbad.md §4.1). Committing unconditionally would eat a
                ; blank, since tkf_fetch advances past the run: both references keep it in
                ; `1E X` but drop it in `1E -X`, where it sits before a consumed sign.
                push    hl
                call    tkf_fetch
                cp      '+'
                jr      z,tke_sign
                cp      '-'
                jr      nz,tke_nosign
                ld      a,1
                ld      (TKEXPSIGN),a       ; 1 = negative
tke_sign:
                pop     af                  ; accept: any blank run before the sign
                                            ; belonged to it (`pop af` loads A, safe here
                                            ; because tke_commit reloads it from TKFLAGS)
                inc     hl                  ; past the sign
                jr      tke_commit
tke_nosign:
                pop     hl                  ; no sign: the blank run is not ours; the
                                            ; exponent's digits (if any) are fetched by
                                            ; tke_dloop, which push/pops on its own
tke_commit:
                ; The exponent grammar is `[EeDd] [+-]? digit*` with the digits optional
                ; (docs/expbad-msx1-characterization.md §1): `1E` is a single 1.0 with the
                ; marker eaten, `1E+` eats the sign too, and `1D` is a double, so the
                ; precision survives a failure that consumes no digits.
                pop     de                  ; discard the marker's rollback slot
                ld      a,(TKFLAGS)
                or      2                   ; bit1 = has_exp
                ld      (TKFLAGS),a
                ld      a,(TKEXPD)
                or      a
                jr      z,tke_accum
                ld      a,(TKFLAGS)
                or      4                   ; bit2 = expD (forces double)
                ld      (TKFLAGS),a
tke_accum:
                ld      de,0                ; DE = exponent magnitude accumulator
tke_dloop:
                push    hl                  ; the exponent's digit run is
                call    tkf_fetch           ; blank-transparent too: `1E 2 3` is
                call    is_digit_cf         ; 1E23 on both references
                jr      nc,tke_dstop
                sub     '0'                 ; (extract before the discard: `pop af`
                ld      c,a                 ;  loads A -- see tkf_scan_digits)
                pop     af                  ; accept: commit the blank run
                push    hl                  ; save source cursor
                ; Saturate before the multiply: DE is at most 9999 here, so DE > 999
                ; already makes DE*10+digit exceed the clamp, and DE*10 is mod 65536, so a
                ; running 6554..9999 would wrap below it (`1E65540` must be Overflow, as on
                ; the VG-8020, not 1E4).
                ld      hl,999
                or      a
                sbc     hl,de               ; CF <=> DE > 999
                jr      c,tke_dsat
                call    tkf_mul10           ; DE = DE_old*10 + digit (< 10000)
                ld      hl,9999
                or      a
                sbc     hl,de               ; CF <=> DE > 9999
                jr      nc,tke_dnext
tke_dsat:
                ld      de,9999             ; saturate
tke_dnext:
                pop     hl                  ; restore source cursor
                inc     hl                  ; (HL is on the digit tkf_fetch found)
                jr      tke_dloop
tke_dstop:
                ; The digit run is over (a blank run that merely trails it is not the
                ; exponent's).
                pop     hl
                ld      a,(TKEXPSIGN)
                or      a
                jr      z,tke_esdone
                xor     a                   ; DE = -DE, in A only: HL is the source
                sub     e                   ; cursor here and must not be touched, so
                ld      e,a                 ; this (not an HL-based negate) is
                sbc     a,a                 ; deliberate. sbc a,a = -borrow, then
                sub     d                   ; -d: the same 0 - d - borrow
                ld      d,a
tke_esdone:
                ld      (TKEXP),de
                ret

; --- tkf_try_suffix: consume an optional !/#/% type suffix -----------------
; Only called when tkf_try_exponent found none (see its header). Sets TKFLAGS
; bit3 (!) / bit4 (#) / bit5 (%) and advances HL past the char.
;
; The suffix is reachable across a blank run, and it decides the token's type:
; `20 A=1 #` is a double on both references. The three arms converge on one accept
; tail: each loads its flag bit into E first, so there is one OR and one store. E,
; not B: DE is dead here (tkf_try_exponent already clobbered it, and every tk_float
; exit pops the TOKBUF cursor into DE), while B can reach a VAL-mode return on the
; `%`->overflow path. Clobbers A, E.
tkf_try_suffix:
                push    hl
                call    tkf_fetch
                ld      e,8
                cp      '!'
                jr      z,tks_set
                ld      e,16
                cp      '#'
                jr      z,tks_set
                ld      e,32
                cp      '%'
                jr      z,tks_set
                pop     hl                  ; no suffix: every blank stays put
                ret
tks_set:
                ld      a,(TKFLAGS)
                or      e
                ld      (TKFLAGS),a
                pop     af                  ; accept: the run belonged to the number
                inc     hl
                ret

; --- tkf_cmp32767: are the 5 stored digits TKDIG[0..4] <= 32767? -----------
; out: CF set iff <=32767. Clobbers A, B, D, E, HL.
tkf_cmp32767:
                ld      de,tkf_ref32767
                ld      hl,TKDIG
                ld      b,5
tkf_cmp_lp:
                ld      a,(de)
                cp      (hl)                ; ref - stored: Z equal, CF iff stored > ref
                ccf                         ; CF iff stored <= ref (Z unchanged)
                ret     nz                  ; the first difference decides
                inc     hl
                inc     de
                djnz    tkf_cmp_lp
                ret                         ; all equal: CF set by the last ccf
tkf_ref32767:
                db      3,2,7,6,7
; Only the 32767 bound is needed here; the 65535 / 32768 bounds belong to the
; resident float arithmetic, outside the overflow ROM closure.

; --- tkf_int_value: TKDIG[0..D-1] (D=TKDCOUNT, <=5 here) -> DE = value -----
; Same *10+digit accumulation idiom as tk_number (interp.asm); safe from
; 16-bit overflow because every caller has already confirmed D<=5 and, for
; D==5, value<=32767 (tkf_cmp32767, tk_float's int classification).
; Clobbers A, B, C, HL.
tkf_int_value:
                ld      de,0
                ld      a,(TKDCOUNT)
                or      a
                ret     z
                ld      b,a
                ld      hl,TKDIG
tiv_lp:
                ld      c,(hl)
                push    hl
                call    tkf_mul10
                pop     hl
                inc     hl
                djnz    tiv_lp
                ret

; --- tkf_calc_and_round: dec_exp + rounded mantissa -> TKLEAD/TKDIG --------
; in: TKPC = target precision (6/14), TKHAVESIG/TKINTLEN/TKNZPOS/TKEXP/
; TKDCOUNT/TKDIG (raw significant digits) from the scan.
; out: TKLEAD = final lead byte (0..127); TKDIG[0..TKPC-1] = the rounded/
; padded mantissa digit VALUES (0-9 each, not yet packed). On dec_exp>63
; (post-rounding) jumps to tkf_overflow and does not return.
; dec_exp = TKINTLEN - TKNZPOS + TKEXP (signed). dec_exp == -64 gives TKLEAD=0
; with the mantissa still computed (`1e-65` reads as 0, no error); dec_exp < -64 or
; > 63 overflows. Clobbers A, B, C, HL, DE.
tkf_calc_and_round:
                ld      a,(TKHAVESIG)
                or      a
                jr      nz,tcr_go
                ; value 0: lead=0, mantissa all zero (14 covers both PC cases)
                xor     a
                ld      (TKLEAD),a
                ld      hl,TKDIG
                ld      b,14
tcr_zero_lp:
                ld      (hl),a
                inc     hl
                djnz    tcr_zero_lp
                ret
tcr_go:
                ld      a,(TKINTLEN)
                ld      hl,TKNZPOS
                sub     (hl)                ; A = P - f (mod 256), CF = borrow
                ld      l,a
                sbc     a,a                 ; 0 / $FF: P and f are both 0..255, so the
                ld      h,a                 ; borrow is the exact sign -- HL = P - f
                ld      de,(TKEXP)
                add     hl,de               ; HL = dec_exp (pre-round)
                ld      (TKDEXP),hl
                call    tkf_round_mantissa  ; may bump TKDEXP by +1 (double carry-out)
                ld      hl,(TKDEXP)
                ; --- range check: dec_exp must be -64..63 ---------------------
                ; Measured on both references: 1E-64 prints 1E-64, 1E-65 prints 0, and
                ; 1E-66 and below refuse with `Overflow`. In dec_exp terms dec_exp == -64
                ; (`1E-65`) gets TKLEAD 0 from the `+64` below with no special case.
                ; One add decides both ends: the legal range -64..63 is dec_exp+64 in
                ; 0..127, so H must be 0 (H=$FF is below -64) and bit 7 of L must be clear
                ; (64..191 is above 63). dec_exp is within +-10255 (P-f +-255, TKEXP
                ; saturated at +-9999, +1 from the double carry-out), so the add cannot wrap.
                ld      de,64
                add     hl,de
                ld      a,h
                or      a
                jr      nz,tcr_ovf          ; dec_exp <= -65 (or far above 63)
                ld      a,l
                cp      128
                jr      nc,tcr_ovf          ; dec_exp > 63
                ld      (TKLEAD),a
                ret

; --- tcr_ovf: the overflow exit, one frame deeper than tkf_overflow expects -
; tkf_overflow's first act is `pop de`, expecting the TOKBUF destination pushed at
; tk_float's entry. Reached from inside tkf_calc_and_round (a `call`), the top of
; the stack is this routine's own return address instead, so it is discarded first.
; In tokenise mode a leaked word is absorbed by the error path's stack reset, but in
; VAL mode tkf_rej ends in `ret`, which would go to the wrong place.
tcr_ovf:
                inc     sp                  ; discard tkf_calc_and_round's own
                inc     sp                  ; return address
                jp      tkf_overflow

; --- tkf_round_mantissa: round/pad TKDIG to TKPC digits, half-up -----------
; D<=PC: pad TKDIG[D..PC-1] with zeros, no rounding. D>PC: keep TKDIG[0..PC-1],
; round on TKDIG[PC] (>=5 rounds up, carrying through the kept digits). A full
; carry-out (every kept digit was 9) does NOT renormalise for single (TKDEXP
; unchanged -- the oracle-pinned `9999995!` -> 1000000 quirk) but DOES for
; double (TKDEXP += 1); either way the carried mantissa is "1" + (PC-1) zeros.
; Clobbers A, B, C, HL, DE.
tkf_round_mantissa:
                ld      a,(TKPC)
                ld      hl,TKDCOUNT
                cp      (hl)
                jr      nc,trm_pad          ; PC >= D: pad, no rounding
                ; D > PC: round using TKDIG[PC]
                ld      c,a                 ; C = PC, kept to the end
                ld      b,0
                ld      hl,TKDIG
                add     hl,bc               ; HL -> TKDIG[PC], the rounding digit
                ld      a,(hl)
                cp      5
                ret     c                   ; rounding digit < 5 -> truncate as-is
                ; TKDIG[0..PC-1] += 1 (big-decimal), right to left
                ld      b,c
trm_inc_lp:
                dec     hl
                ld      a,(hl)
                inc     a
                cp      10
                jr      c,trm_inc_done
                ld      (hl),0
                djnz    trm_inc_lp
                ; carried out of all PC digits: every one is 0 now and HL = TKDIG,
                ; so the carried mantissa "1" + (PC-1) zeros is this one store
                ld      (hl),1
                ld      a,c
                cp      DBL_DIGITS
                ret     nz                  ; single: quirk -- dec_exp unchanged
                ld      hl,(TKDEXP)
                inc     hl
                ld      (TKDEXP),hl
                ret
trm_inc_done:
                ld      (hl),a
                ret
trm_pad:                                    ; A = PC, HL = TKDCOUNT
                sub     (hl)                ; A = PC - D
                ret     z
                ld      b,a
                ld      e,(hl)
                ld      d,0
                ld      hl,TKDIG
                add     hl,de               ; HL -> first pad slot
trm_pad_lp:
                ld      (hl),0
                inc     hl
                djnz    trm_pad_lp
                ret

; --- tkf_emit_mantissa: TKDIG[0..PC-1] -> PC/2 packed-BCD bytes at (DE) ----
; 2 digits/byte, left-justified (MSX2 TH §9.1). Clobbers A, B, HL.
tkf_emit_mantissa:
                ld      a,(TKPC)
                rrca                        ; PC is even: A = PC/2
                ld      b,a                 ; B = byte count
                ld      hl,TKDIG
tem_lp:
                ld      a,(hl)
                add     a,a
                add     a,a
                add     a,a
                add     a,a                 ; A = digit<<4 (digit<=9, no wraparound)
                inc     hl
                or      (hl)                ; | next digit (0..9)
                inc     hl
                ld      (de),a
                inc     de
                djnz    tem_lp
                ret

; --- sub-local upcase (byte-identical clone of basic/interp.asm upcase) ----
; A -> uppercase if 'a'..'z'. Resident copy is in page 1 (invisible here).
upcase:
                cp      'a'
                ret     c
                cp      'z'+1
                ret     nc
                sub     $20
                ret

; --- tkf_mul10: DE = DE*10 + C (mod 65536) ---------------------------------
; The *10+digit accumulation shared by tkf_int_value, the exponent digit loop
; (tke_dloop) and basic/tokenise.inc's line-number reference (bl_ac_char).
; Clobbers HL only (A, B, C kept: tiv_lp's djnz counter rides B).
tkf_mul10:
                ld      h,d
                ld      l,e
                add     hl,hl
                add     hl,hl
                add     hl,de
                add     hl,hl
                ld      e,c
                ld      d,0
                add     hl,de
                ex      de,hl
                ret

; --- is_digit_cf: CF=1 iff A is '0'..'9'. Keeps A. ---------------------------------
is_digit_cf:
                cp      '0'
                ccf                         ; below '0' -> CF clear
                ret     nc
                cp      '9'+1               ; CF iff <= '9'
                ret
