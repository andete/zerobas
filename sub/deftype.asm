; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; deftype.asm -- DEFINT / DEFSNG / DEFDBL / DEFSTR as a sub-ROM tenant
; (SUBROM_IDX_DEFTYPE), included in sub PAGE 1. docs/spec-eviction-g6-space.md.
;
; A token peek plus a DEFTBL fill: no eval, no BIOS, no float work, so its
; transitive closure stays off page 0 (spec §8). It runs once per declaration,
; so a CALSLT round trip per execution costs nothing.
; The token cursor arrives and leaves through DEFT_PTR (CALSLT clobbers
; registers); a rejected statement is a status the resident stub raises as
; stmt_error, and success is a normal return.
;
; skip_spaces is duplicated sub-locally; is_letter / upcase's verdict is inline
; in edt_letter, since the page-0 copies are unmapped on sub page 1.
;
; All four DEF<type> verbs crunch to single-byte tokens ($AB..$AE, matching the reference),
; so this tenant reads the token back from below the handed-over cursor and
; indexes a 4-byte type-code table. No memory-ABI flag byte carries
; the verb (see ex_deftype in basic/usr.asm).
;
; Clean-room: this is our own code, relocated. No disassembly.

; Evidence: scratchpad/g6_carve_scout.py.
deftype_tenant:
                ld      hl,(DEFT_PTR)       ; the resident's token cursor
                xor     a
                ld      (DEFT_STATUS),a     ; 0 = ok until something rejects
                ; ex_deftype only does `inc hl` past the statement token before
                ; handing the cursor over, so the byte just BELOW it is that
                ; token: $AB DEFSTR, $AC DEFINT, $AD DEFSNG, $AE DEFDBL. They
                ; are contiguous (basic/sysvars.inc: do not reorder), so
                ; `sub DEFSTR_TOKEN` gives a 0..3 index into edt_codes.
                ;
                ; No range check: the only caller is ex_deftype, which the
                ; dispatch table reaches from exactly these four token rows.
                ld      a,(hl)              ; the statement token itself
                inc     hl                  ; step over it -> range-list text
                sub     DEFSTR_TOKEN        ; $AB..$AE -> 0..3
                push    hl
                ld      hl,edt_codes
                add     a,l                 ; index (the table cannot straddle a
                ld      l,a                 ;  page: 4 bytes, see the align note)
                ld      c,(hl)              ; C = DEFTBL type code for this verb
                pop     hl
                ; fall into edt_list
; --- range-list parser: C = type code (preserved by skip_spaces/is_letter/upcase)
edt_list:
edt_item:
                call    edt_letter          ; each item must start with a letter
                ld      b,a                 ; B = range-start letter
                inc     hl
                ld      d,b                 ; D = range-end (default = start, single letter)
                call    edt_skip_spaces
                cp      MINUS_TOKEN         ; "X-Y" range? ('-' crunched to $F2)
                jr      nz,edt_fill
                inc     hl                  ; past '-'
                call    edt_letter
                ld      d,a                 ; D = range-end letter
                inc     hl
edt_fill:
                ld      a,d
                sub     b                   ; A = end - start
                jr      c,edt_fail          ; start > end -> reversed range, reject
                inc     a                   ; the count = span + 1
                push    hl                  ; guard the token cursor across the fill
                ld      e,b
                ld      d,0
                ld      hl,DEFTBL-'A'
                add     hl,de               ; HL -> DEFTBL[start]
                ld      b,a                 ; B = count
edt_fill_lp:
                ld      (hl),c              ; DEFTBL[letter] = type code
                inc     hl
                djnz    edt_fill_lp
                pop     hl                  ; restore the token cursor
                call    edt_skip_spaces
                cp      ','                 ; more items?
                jr      z,edt_comma
                ; An item may end only at ',', ':' or EOL; anything else
                ; rejects the whole statement. Otherwise `DEFINT AC=7` would
                ; fill A and then run `C=7` (ERR 2 on both references).
                or      a                   ; end of line -> done
                jr      z,edt_ok
                cp      COLON               ; ':' -> the next statement runs
                jr      z,edt_ok
                jr      edt_fail            ; junk glued to the item -> ERR 2
edt_comma:
                inc     hl                  ; past ','
                jr      edt_item

; --- tenant tails: a status, not an interpreter jump ------------------------
edt_ok:
                ld      (DEFT_PTR),hl       ; hand the advanced cursor back
                ret
; edt_letter: skip blanks; the letter at HL, upper-cased -> A (HL stays on it).
; Not a letter: drop the caller's return and fail the statement.
edt_letter:
                call    edt_skip_spaces
                ; `and $DF` folds a..z onto A..Z (is_letter's own test) and
                ; leaves A upper-cased
                and     $DF
                cp      'A'
                jr      c,edt_notl
                cp      'Z'+1
                ret     c                   ; a letter, upper-cased
edt_notl:
                pop     af
edt_fail:
                ld      a,1
                ld      (DEFT_STATUS),a     ; -> the stub raises stmt_error
                ret

; --- sub-local skip_spaces ---------------------------------------------------
edt_skip_spaces:
                ld      a,(hl)
                cp      ' '
                ret     nz
                inc     hl
                jr      edt_skip_spaces

; Type codes in token order ($AB DEFSTR, $AC DEFINT, $AD DEFSNG, $AE DEFDBL):
; 2 int / 4 single / 8 double / DEFTBL_STR string (basic/sysvars.inc). The index
; add in deftype_tenant is 8-bit (`add a,l`), so these four bytes must not cross
; a 256-byte boundary. The pad below enforces that (at most 3 bytes; it emits
; nothing when already clear) and the asserts after it prove it; if one fires,
; this pad broke. An edit to an earlier sub file once moved the table onto a
; page boundary: docs/deffn-impl-2026-08-22.md §4.5.
    IF (low $) > 252
                ds      256 - (low $), $00
    ENDIF
edt_codes:
                db      DEFTBL_STR          ; $AB DEFSTR
        IF ((edt_codes + 3) / 256) - (edt_codes / 256)
                ERROR   "edt_codes crosses a 256-byte boundary (deftype_tenant's 8-bit add)"
        ENDIF
                db      2                   ; $AC DEFINT
                db      4                   ; $AD DEFSNG
                db      8                   ; $AE DEFDBL
    IF (high edt_codes) != (high (edt_codes+3))
                db      EDT_CODES_STRADDLES_A_PAGE__ADD_A_L_INDEX_IS_8_BIT
    ENDIF
