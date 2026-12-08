; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; fcbname-body.inc — the build_83_name 8.3-FCB-name builder body.
; ===========================================================================
; Shared, byte-identical, between the (retired) lean 16 KB cart, inline, and the
; sub-ROM page-1 tenant (sub/fcbname.asm, SUBROM_IDX_FCBNAME; see
; docs/spec-basic-interrupt-traps.md §10.4). The repack main ROM does not include this
; body: it carries only the resident marshalling shim (basic/bload.asm IF branch), which
; stores the source pointer to BN_PTR, subrom_calls the tenant, and reloads BN_PTR /
; converts BN_STAT back to CF.
;
; The one external callee is `fcb_upcase`. Resident it is a zero-byte EQU onto
; basic/interp.asm's `upcase`; in the page-1 tenant (main page 1 switched out, the sub's
; own `upcase` clone in the unmapped page-0 island) it is a co-located page-1 clone label.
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
;   - a second '.' while the extension is still filling, or an empty name, is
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
                ; --- name part: up to 8 chars, until '.', '"', or NUL --------
                ld      de,DISK_FCB_NAME    ; DE -> name field write cursor
                ld      b,8                 ; max name chars remaining
bn_name:
                ld      a,(hl)
                cp      '"'
                jr      z,bn_done           ; end of filename, no extension
                or      a
                jr      z,bn_done           ; NUL (defensive) -> end
                cp      '.'
                jr      z,bn_ext            ; start of extension
                cp      '*'
                jr      z,bn_star_name      ; '*' -> fill the rest of the name with '?'
                ; another name char
                call    bn_chk              ; illegal-set test
                jr      c,bn_reject
                ld      c,a                 ; consumed even if the field is full
                ld      a,b
                or      a
                ; A full name is not a reject: it is where the extension starts,
                ; positionally, dot neither required nor consumed. Measured on both references:
                ; `SAVE"TOOLONGNAME.BAS"` creates `TOOLONGN.AME`. The '.' test above must stay
                ; first: `ABCDEFGH.IJK` has its dot at position 8 and takes the separator path.
                jr      z,bn_ext_pos        ; name full -> extension, positionally
                ld      a,c                 ; typed case is kept; disk.rom upper-cases
                ld      (de),a              ; where the name meets the disk
                inc     de
                inc     hl
                dec     b
                jr      bn_name
bn_ext:
                ; HL -> '.'; skip it, write up to 3 ext chars
                inc     hl
bn_ext_pos:                                 ; or entered with no dot, HL on the first
                                            ; ext char (name-full path)
                ld      de,DISK_FCB_NAME + 8 ; DE -> ext field write cursor
                ld      b,3                 ; max ext chars remaining
bn_ext_loop:
                ; The full test comes before the '.' test: once three extension chars are in,
                ; everything left is ignored, including the dot in `TOOLONGNAME.BAS` after `AME`.
                ld      a,b
                or      a
                jr      z,bn_skip           ; ext full -> swallow the rest, not an
                                            ; error (bn_skip ends on '"' / NUL)
                ld      a,(hl)
                cp      '"'
                jr      z,bn_done
                or      a
                jr      z,bn_done
                cp      '.'
                jr      z,bn_reject         ; second '.' while filling: `A.B.C` is
                                            ; `Bad file name` on the reference
                cp      '*'
                jr      z,bn_star_ext       ; '*' -> fill the rest of the ext with '?'
                call    bn_chk              ; illegal-set test
                jr      c,bn_reject
                ld      (de),a              ; typed case kept
                inc     de
                inc     hl
                dec     b
                jr      bn_ext_loop
bn_done:
                ; reject an empty name (e.g. "" or ".EXT" or "A:")
                ld      a,(DISK_FCB_NAME)
                cp      ' '
                ret     nz                  ; CF clear = success: a stored char is
                                            ; never below ' ' (bn_chk refuses them)
                scf                         ; first name char still space -> empty
                ret
bn_skip:
                ; the 8.3 field is full; consume the rest of the quoted name and report
                ; success. Both overflow forms are silent on the reference (`SAVE"AB.EXTRA"`
                ; creates `AB.EXT`), measured.
                ld      a,(hl)
                cp      '"'
                jr      z,bn_done
                or      a
                jr      z,bn_done
                inc     hl
                jr      bn_skip
bn_reject:
                scf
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
; Evidence: scratchpad/fspecchar_probe.py.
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

; bn_star_name / bn_star_ext — expand a '*' wildcard (FILES/KILL pattern): fill the
; remaining positions of the current field with '?', then swallow source chars up to
; '.' / '"' / NUL (CP/M FCB '*' semantics).
; in: DE = field write cursor, B = positions left in the field, HL -> the '*'.
bn_star_name:
                call    bn_star_fill        ; DE[0..B) := '?'
bn_star_nskip:
                inc     hl                  ; skip source chars until '.', '"' or NUL
                ld      a,(hl)
                cp      '.'
                jr      z,bn_ext            ; extension follows
                cp      '"'
                jr      z,bn_done
                or      a
                jr      z,bn_done
                jr      bn_star_nskip
bn_star_ext:
                call    bn_star_fill        ; DE[0..B) := '?'
bn_star_eskip:
                inc     hl                  ; skip source chars until '"' or NUL
                jr      bn_skip
; bn_star_fill — write '?' to (DE) B times (B may be 0 = field already full).
bn_star_fill:
                ld      a,b
                or      a
                ret     z                   ; field full -> nothing to fill
                ld      a,'?'
bsf_loop:
                ld      (de),a
                inc     de
                djnz    bsf_loop
                ret
