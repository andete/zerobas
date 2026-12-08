; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; cascap-body.inc -- cas_capture_name, shared by main (basic/cload.asm) and the
; sub-ROM BLOAD tenant (sub/bload.asm), which needs its own copy because main
; page 1 is switched out while it runs.
;
; Clean-room: our own code, moved verbatim from basic/cload.asm (see that file's
; header for the cassette file-format provenance). No reference ROM byte read.

; --- cas_capture_name: parse a quoted tape name into CAS_WANT -----------------
; Entry: HL -> the first char of the name (past the opening '"' or the "CAS:"
; prefix). Copies up to 6 chars, case preserved (the CF-3300 compare is
; byte-exact, spec §A.5), into CAS_WANT, space-padded to 6. CAS_WANT_ON = 1 iff
; at least one name char was present (else 0 = load next).
; Stops ON the closing '"' or a NUL, leaving HL there for the caller (chars
; beyond 6 are skipped, not stored). Clobbers A, BC, DE, HL.
cas_capture_name:
                ld      de,CAS_WANT
                ld      bc,$0600            ; b = slots left, c = chars copied
ccn_lp:
                ld      a,(hl)
                or      a
                jr      z,ccn_pad           ; NUL -> stop
                cp      '"'
                jr      z,ccn_pad           ; closing quote -> stop
                ld      a,b
                or      a
                jr      z,ccn_over          ; CAS_WANT full -> skip extra chars
                ld      a,(hl)
                ld      (de),a              ; store name char
                inc     de
                dec     b
                inc     c
ccn_over:
                inc     hl
                jr      ccn_lp
ccn_pad:
                ld      a,b
                or      a
                jr      z,ccn_flag          ; no slots left -> nothing to pad
ccn_pad_lp:
                ld      a,' '               ; space-pad the remaining slots
                ld      (de),a
                inc     de
                djnz    ccn_pad_lp          ; djnz sets no flags; ccn_flag redefines
                                            ; them. The `or a` guard above keeps B >= 1,
                                            ; so the B=0 wrap is unreachable.
ccn_flag:
                ld      a,c                 ; A = name-char count
                or      a
                jr      z,ccn_set           ; empty name -> 0 (load next file)
                ld      a,1                 ; a name was given -> match it
ccn_set:
                ld      (CAS_WANT_ON),a
                ret
