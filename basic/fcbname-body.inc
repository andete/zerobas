; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; fcbname-body.inc — the build_83_name 8.3-FCB-name builder body.
; ===========================================================================
; Shared, byte-identical, between the (retired) lean 16 KB cart, inline, and the
; sub-ROM page-1 tenant (sub/fcbname.asm, SUBROM_IDX_FCBNAME; see
; docs/spec-basic-interrupt-traps.md §10.4). The main ROM does not include this
; body: it carries only the resident marshalling shim (basic/bload.asm IF branch), which
; stores the source pointer to BN_PTR, subrom_calls the tenant, and reloads BN_PTR /
; converts BN_STAT back to CF.
;
; The body calls nothing outside itself: the name keeps its typed case and disk.rom
; upper-cases where it meets the disk.
;
; CLEAN-ROOM: original code, extracted verbatim from our own basic/bload.asm.
; Rules quarantined in basic/PROVENANCE.md §disk-BLOAD scratch FCB. No
; reference-ROM disassembly. See basic/PROVENANCE.md / sub/PROVENANCE.md.
; ===========================================================================

; build_83_name — convert the filename at HL into the 11-byte 8.3 field at
; DISK_FCB_NAME (8 name + 3 ext, space-padded $20, upper-case).
;   in:  HL -> first filename char (the byte after any drive prefix)
;   out: HL -> the closing '"' (so parse_close_run resumes there);
;        CF clear on success, CF set if the name doesn't fit 8.3 or is empty.
; Rules (own design, in PROVENANCE.md §disk-BLOAD scratch FCB):
;   - split on the first '.'; up to 8 chars before -> name, up to 3 after -> ext
;   - no '.' -> all-name, ext = 3 spaces
;   - the filename ends at the closing '"' (or NUL, defensively)
;   - more than 8 name chars: the extension starts there, positionally
;     (`TOOLONGNAME.BAS` -> `TOOLONGN.AME`, measured on both references)
;   - more than 3 ext chars: the remainder is ignored (`AB.EXTRA` -> `AB.EXT`)
;   - a blank is allowed only at the end of a field (`A .TXT` yes, `A B` no); dots right
;     after the first one are ignored (`A..B` is A.B)
;   - a later '.' while the extension is still filling, or an empty name, is
;     rejected (CF set); the caller raises `Bad file name` (ERR 56)
build_83_name:
                ; pre-fill the 11-byte field with spaces
                ld      de,DISK_FCB_NAME
                ld      b,11
                ld      a,' '
bn_fill:
                ld      (de),a
                inc     de
                djnz    bn_fill
                ld      de,DISK_FCB_NAME
                ld      bc,$0800           ; 8 places; the character before is no blank
                call    bn_fld
bn_dots:
                cp      '.'                 ; `A..B` is A.B
                jr      nz,bn_ext
                inc     hl
                ld      a,(hl)
                jr      bn_dots
bn_ext:
                ld      de,DISK_FCB_NAME + 8
                ld      bc,$0300
                call    bn_fld
                inc     b
                dec     b
                jr      z,bn_skip         ; full: swallow the rest
                cp      '.'
                scf
                ret     z                   ; a second `.` while filling
bn_skip:
                call    bn_end
                jr      z,bn_done
                inc     hl
                jr      bn_skip
bn_done:
                ld      a,(DISK_FCB_NAME)
                cp      ' '
                ret     nz                  ; a name: CF clear
                scf                         ; empty
                ret
; bn_fld -- one field of the name: HL -> DE, at most B characters, C = the character before. Ends at the closing
; mark, at a `.` or when the field is full, HL and A on the character it ends at. A blank stands only at a field's
; end. A `*` fills the field with `?` and skips up to a `.`; B = 1 when that `.` follows at once, which the
; extension refuses like a second one (`A.*.C`). An illegal character leaves build_83_name with CF.
bn_fld:
                call    bn_end
                ret     z
                cp      '.'
                ret     z
                inc     b
                dec     b
                ret     z
                call    bn_chk
                jr      c,bn_rej
                cp      ' '
                jr      z,bn_put
                ld      a,c
                cp      ' '
                jr      z,bn_rej
                ld      a,(hl)
                cp      '*'
                jr      z,bn_star
bn_put:
                ld      (de),a
                ld      c,a
                inc     de
                inc     hl
                dec     b
                jr      bn_fld
bn_star:
                ld      a,'?'
bn_sfill:
                ld      (de),a
                inc     de
                djnz    bn_sfill
                inc     b
bn_sskip:
                inc     hl
                call    bn_end
                ret     z
                cp      '.'
                ret     z
                ld      b,0
                jr      bn_sskip
bn_rej:
                pop     de
                scf
                ret
; bn_end -- A = (HL); Z at the closing `"` or a NUL.
bn_end:
                ld      a,(hl)
                cp      '"'
                ret     z
                or      a
                ret

; --- bn_chk: is this byte legal in an 8.3 field? ---
; in:  A = the candidate byte.   out: CF set if the byte is illegal. A preserved
; (neither `cp` nor `cpir` writes it), DE untouched, BC/HL saved across.
;
; The domain was measured (47 byte values as `FILES CHR$(n)+"BC.TXT"`) on the CF-3300 and
; here. The reference refuses the whole $01..$1F control band, the nine separators below,
; and $FF, and accepts everything else, including lower case, `! # $ % & ' ( ) - < > ? @
; ^ _ ` { | } ~`, $7F and $80.
;
; Not rules, both measured: $80 is accepted while $FF is refused, so this is not a
; high-bit test; and `<` and `>` are both accepted, not a separator pair.
;
; Four bytes are disposed of before this is reached and so are absent from the table:
; `"` and NUL are terminators, `.` is the 8.3 separator, and a leading space is caught by
; bn_done's empty-name test. Listing any of them here would turn a terminator into a reject.
; Evidence: evidence/fspecchar_probe.py.
bn_chk:
                cp      ' '
                ret     c                   ; $01..$1F -> CF set by the compare
                push    bc
                push    hl
                ld      hl,bn_badchars
                ld      bc,BN_NBAD
                cpir                        ; Z if A is in the table (A untouched)
                pop     hl
                pop     bc
                scf
                ret     z                   ; illegal
                or      a                   ; legal -> CF clear
                ret
bn_badchars:
                db      '+', ',', '/', ':', ';', '=', '[', $5C, ']', $FF
BN_NBAD         equ     10
