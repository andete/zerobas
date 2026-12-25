; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; data.asm -- the walk through the program's DATA items, for READ; in front of the fixed address $542F (basic/usr.asm).
; CLEAN-ROOM: our own code; the behaviour is measured on the reference machines from the outside.
; Basis: basic/PROVENANCE.md.

; --- data_item: the next DATA item ---------------------------------------------
; in:  HL = DATPTR: the end of the last item read, or the zero in front of the line where the
;      search starts (RUN, RESTORE). (VARTYPE) = the target's type.
; out: CF set: DE = the item's first byte, B = its length, HL = its end: a comma if another one
;      follows. CF clear: no DATA is left. (DATLIN) = the number of the line it is in.
; Clobbers A, C.
;
; The rule is measured and not symmetric (docs/spec-basic-readvar.md): leading spaces are
; skipped, then the bytes up to the next comma or the end of the statement are the item, so
; `DATA PAD  ,X` reads back as 'PAD  '. A leading '"' delimits instead, for a string target
; only: `DATA "5"` into a number is refused with its quote.
data_item:
                ld      a,(hl)
                cp      ','
                jr      z,di_item
                ld      c,DATA_TOKEN
di_seek:
                call    tok_skip_to
                or      a
                jr      nz,di_item
                inc     hl                  ; the next line's link
                ld      a,(hl)
                inc     hl
                or      (hl)
                ret     z                   ; the program ends here (CF clear)
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      (DATLIN),de
                jr      di_seek
di_item:
                rst     $10                 ; past the comma or DATA, and any spaces
                ld      b,0
                cp      '"'
                jr      nz,di_plain
                ld      a,(VARTYPE)
                cp      DEFTBL_STR
                jr      nz,di_plain
                inc     hl
                ld      d,h
                ld      e,l
di_quoted:
                ld      a,(hl)
                or      a
                jr      z,di_end            ; the line's end closes it too
                inc     hl
                cp      '"'
                jr      z,di_end
                inc     b
                jr      di_quoted
di_plain:
                ld      d,h
                ld      e,l
di_lp:
                ld      a,(hl)
                or      a
                jr      z,di_end
                cp      ','
                jr      z,di_end
                cp      COLON
                jr      z,di_end
                inc     hl
                inc     b
                jr      di_lp
di_end:
                call    skip_spaces         ; after a closing quote: `DATA "A" ,7`
                scf
                ret
