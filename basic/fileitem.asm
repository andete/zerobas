; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; fileitem.asm -- the items of INPUT # and LINE INPUT #; in the low region, for room.
; CLEAN-ROOM: our own code; the behaviour is measured on the reference machines from the outside.
; Basis: basic/PROVENANCE.md.

; --- file_item: an item of INPUT # or LINE INPUT # into BUF, a 0 behind it, whatever the device -----------------
; in: C = 0 a line, `,` a string, ` ` a number: what ends the item besides a CR (and the LF behind it).
; A zero byte is no data. Item 255 bytes long: the rest is the next item. The file at its end and not one byte read: Input past end.
; A string: leading blanks and LFs are shed, and an LF inside it. A `"` as the first byte opens a quoted one, inside which every byte
; is data, CR and LF too, until the closing `"`; after it come the blanks and ONE comma, or ONE CR with its LF. Any other byte
; (`"AB"CD`) belongs to the next item.
; A number: leading blanks, CRs and LFs are skipped, but behind an LF a blank ends an empty item, and stays. It ends at a blank too;
; then what may follow it goes, as behind a quote.
; A line keeps a lone LF (`A<LF>B` is 3 characters).
; Evidence: evidence/inputbuf_probe.out, evidence/AE_casnum.out, evidence/inpquote_cas_run.out, evidence/inpquote_run.out,
; evidence/inplf_grid2.out, evidence/tapecells_probe.out.
file_item:
                ld      hl,BUF
                call    fit_first
                ld      (hl),0
                ret     nc
                ld      a,l
                cp      low BUF
                ret     nz
                jp      gp_past_eof
fit_first:
                ld      a,c
                or      a
                jr      z,fit_body
                cp      ','
                jr      z,fit_string
                call    ni_peek
                ret     c
fit_number:
                call    ni_peek
                jp      c,fit_ok            ; the end after skipping: an empty item
                cp      ' '
                jr      z,fnu_skip
                cp      $0D
                jr      z,fnu_skip
                cp      $0A
                jr      nz,fit_body
fnu_lf:
                call    ni_take             ; an LF: from here on no blank is skipped
                call    ni_peek
                jr      c,fit_ok
                cp      ' '
                jr      z,fit_ok
                cp      $0D
                jr      z,fnu_lf
                cp      $0A
                jr      z,fnu_lf
                jr      fit_body
fnu_skip:
                call    ni_take
                jr      fit_number
fst_skip:
                call    ni_take
fit_string:
                call    ni_peek
                ret     c
                cp      ' '
                jr      z,fst_skip
                cp      $0A
                jr      z,fst_skip
                cp      '"'
                jr      nz,fit_body
                call    ni_take             ; the opening quote
fst_quoted:
                call    ni_take
                ret     c                   ; an unclosed quote: to the end, line ends included
                cp      '"'
                jr      z,fit_tail
                call    fit_put
                jr      nz,fst_quoted
                ret
fit_body:
                call    ni_take
                ret     c
                cp      $0D
                jr      z,fit_cr
                inc     c
                dec     c
                jr      z,fit_data
                cp      $0A
                jr      z,fit_body
                cp      ','
                ret     z                   ; (CF clear)
                cp      c
                jr      z,fit_tail
fit_data:
                call    fit_put
                jr      nz,fit_body
                ret
fit_put:                                    ; A into the item; Z, CF clear: it is full
                or      a
                jr      z,fpt_room
                ld      (hl),a
                inc     hl
fpt_room:
                ld      a,l
                cp      low (BUF+STRMAX)
                ret
fta_blank:
                call    ni_take
fit_tail:
                call    ni_peek
                jr      c,fit_ok
                cp      ' '
                jr      z,fta_blank
                cp      ','
                jr      z,fta_eat
                cp      $0D
                jr      nz,fit_ok           ; the next item's byte: leave it
                call    ni_take
fit_cr:
                call    ni_peek
                jr      c,fit_ok
                cp      $0A
                jr      nz,fit_ok
fta_eat:
                call    ni_take             ; the comma, or the CR's LF
fit_ok:
                or      a
                ret
