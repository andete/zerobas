; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; deftype.asm -- DEFINT / DEFSNG / DEFDBL / DEFSTR as an overflow ROM tenant
; (OVF_IDX_DEFTYPE), included in sub PAGE 1. docs/spec-eviction-g6-space.md.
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
; works out the type code. No memory-ABI flag byte carries
; the verb (see ex_deftype in basic/usr.asm).
;
; Clean-room: this is our own code, relocated. No disassembly.

; Evidence: evidence/g6_carve_scout.py.
deftype_tenant:
                ld      hl,(DEFT_PTR)       ; the resident's token cursor
                xor     a
                ld      (DEFT_STATUS),a     ; 0 = ok until something rejects
                ; ex_deftype only does `inc hl` past the statement token before
                ; handing the cursor over, so the byte just BELOW it is that
                ; token: $AB DEFSTR, $AC DEFINT, $AD DEFSNG, $AE DEFDBL. They
                ; are contiguous (basic/sysvars.inc: do not reorder), so
                ; `sub DEFSTR_TOKEN` gives 0..3.
                ;
                ; No range check: the only caller is ex_deftype, which the
                ; dispatch table reaches from exactly these four token rows.
                ld      a,(hl)              ; the statement token itself
                inc     hl                  ; step over it -> range-list text
                sub     DEFSTR_TOKEN        ; $AB..$AE -> 0..3
                ld      b,a
                ld      a,DEFTBL_STR        ; 0: DEFSTR
                jr      z,edt_code
                ld      a,1                 ; 1..3: 2 integer, 4 single, 8 double
edt_dbl:
                add     a,a
                djnz    edt_dbl
edt_code:
                ld      c,a                 ; C = DEFTBL type code for this verb
                ; fall into edt_list
; --- range-list parser: C = type code (preserved by skip_spaces/is_letter/upcase)
edt_list:
edt_item:
                call    edt_letter          ; each item must start with a letter
                ld      b,a                 ; B = range-start letter
                inc     hl
                ld      d,b                 ; D = range-end (default = start, single letter)
                call    ovf_skipsp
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
                call    ovf_skipsp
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
                call    ovf_skipsp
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

; ovf_skipsp: HL past blanks, tabs and line feeds; A = what stands there. Keeps the rest.
ovf_skipsp_inc:
                inc     hl
ovf_skipsp:
                ld      a,(hl)
                cp      ' '
                jr      z,ovf_skipsp_inc
                cp      9
                jr      z,ovf_skipsp_inc
                cp      10
                jr      z,ovf_skipsp_inc
                ret
