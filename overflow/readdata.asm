; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; readdata.asm -- how READ finds its next DATA item (page 0 of the overflow ROM), for
; overflow/strheap.asm's sh_read.
;
; Page-0 clean: it walks the program in RAM, with no eval, no float pack and no BIOS.
; Clean-room: this is our own code. No disassembly.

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
di_seek:
                ld      a,(hl)
                or      a
                jr      z,di_line
                cp      DATA_TOKEN
                jr      z,di_item
                call    tok_skip
                jr      di_seek
di_line:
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
                inc     hl                  ; past the comma or DATA
                call    skip_spaces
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

; --- sub-local skip_spaces (the resident's is page 1) ----------------------
skip_spaces:
                ld      a,(hl)
                cp      9                       ; TAB
                jr      z,sks_inc
                cp      10                      ; LF
                jr      z,sks_inc
                cp      ' '
                ret     nz
sks_inc:
                inc     hl
                jr      skip_spaces

; --- sub-local tok_skip (page 0's copy of the shared body) -----------------
                include "basic/tokskip-body.inc"
