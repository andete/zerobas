; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; island-font.asm -- island 1: BASIC code in C-BIOS's padding before the font (pad_font..$1BBE).
; CLEAN-ROOM: original code, placed in C-BIOS's padding (cbios/src/main_msx1_eu_basic.asm places it).

; --- LEFT$(a$,n), RIGHT$(a$,n), MID$(a$,p[,n]), entered with IX on the token -------------
; str_arg_open: `(a$,n`: A = E = n, 0..255, HL = the word that keeps a$ (str_hold) while the numbers are evaluated.
str_arg_open:
                call    ixsp_open
                call    ev_logic
                call    str_only
                call    str_hold
                push    hl
                call    ev_comma_byte
                pop     hl
                ret
; str_fit: the `)`; HL = a$'s descriptor, A = its length, E = n or the length if that is less.
str_fit:
                call    ev_close
                call    str_resolve
                ld      a,(hl)
                cp      e
                ret     nc
                ld      e,a
                ret
str_fn_left:
                call    str_arg_open
                call    str_fit
                xor     a
                jr      str_cut
str_fn_right:
                call    str_arg_open
                call    str_fit
                sub     e                   ; the start = the length - the count
str_cut:                                    ; A = the start, E = the count
                ld      d,a
                call    str_piece
                jp      str_is
; a p past the end gives ""; without n, all the rest.
str_fn_mid:
                call    str_arg_open        ; E = p, from 1
                or      a
                jp      z,gb_illegal
                push    hl                  ; [a$]
                push    de                  ; [a$][p]
                call    sfm_count
                call    ev_close
                ld      c,e                 ; C = n
                pop     de
                pop     hl
                call    str_resolve
                dec     e                   ; E = the 0-based start
                ld      a,(hl)
                sub     e                   ; A = what is left from there
                jr      nc,sfm_left
                add     a,e                 ; past the end: the start is the length,
                ld      e,a
                xor     a                   ; and nothing is left
sfm_left:
                cp      c
                jr      c,sfm_all           ; less than n is left: all of it
                ld      a,c
sfm_all:
                ld      c,a
                ld      a,e
                ld      e,c
                jr      str_cut
sfm_count:                                  ; E = n behind its `,`; none: 255, never less than what is left
                call    ev_sp
                ld      e,$FF
                cp      ','
                ret     nz
                call    ev_comma_byte       ; a call: the stack is the references' here too
                ret

; ctl_reset -- no FOR and no GOSUB: SAVSTK is at the stack's bottom, the zero word under STKTOP that ends every search,
; as on the references. No FN call is running either (the string collector walks FNSP's chain). Out: HL = (SAVSTK).
ctl_reset:
                ld      hl,0
                ld      (FNSP),hl
                ld      hl,(STKTOP)
                dec     hl
                ld      (hl),0
                dec     hl
                ld      (hl),0
                ld      (SAVSTK),hl
                ret

; --- raise_now: A = an ERR number -> raise it, from main or from a math routine of the
; overflow ROM. Errors are raised where they are found, so of two faults in a statement the
; first is the one reported (docs/spec-basic-penderr.md).
; VALTYP ($F663) is what machine code in H.ERRO reads at the error: the type of
; whatever the reference last evaluated (8 after `/`, SQR / LOG and (-x)^frac; 3 after
; ASC(""); 2 after `\` and 0^-1). raise_now8 sets it first, to 8.
; Evidence: evidence/herro_run2.out.
raise_now8:
                ld      e,8                 ; the double the reference leaves
                ld      hl,FACTYP
                ld      (hl),e              ; VALTYP as the reference has it
raise_now:
                ld      e,a
                in      a,($A8)             ; a math tenant may be in page 1: main (slot 0) back. The
                and     $F3                 ; stack is reset by the raise, so the tenant's frame is let go
                out     ($A8),a
                ld      a,e
                jp      raise_error

; --- heap_reset: the string space empty, no temporaries ----------------------
; Also publishes the cells that follow from MEMSIZ (heap_cells, basic/main.asm). Called by
; clear_vars and vars_reset. Clobbers A, B, C, H, L.
heap_reset:
                call    heap_cells
                ld      hl,TEMPPOOL         ; empty pool: TEMPPT at its base
                ld      (TEMPPT),hl
                ret

; --- pu_deref_body: HL = a [len:1][ptr:2] descriptor address -> HL = its current
; body address (the ptr tail dereferenced). The shared "[len][ptr] -> bytes" reader
; for every page-1 string consumer (print_strval, PRINT USING string fields, LSET/RSET,
; CVI). Preserves every register except HL. Preserving A is load-bearing:
; ex_print_using's format copy keeps the format length in A across this call as the
; ldir count. See docs/spec-print-hash-using.md.
pu_deref_body:
                push    af                  ; keep the caller's A (the format length)
                inc     hl
                ld      a,(hl)              ; ptr-lo
                inc     hl
                ld      h,(hl)              ; ptr-hi
                ld      l,a                 ; HL = body
                pop     af
                ret

                include "basic/initext.asm"

; --- pure-data blocks in the font island ---------------
; Read only by absolute `ld` sites. `rn_in` is an equ alias of in_msg in
; basic/program.asm (overflow/pgmedit.asm imports it as p0_rn_in).
in_msg:         db      " in ",0
brk_msg:        db      "Break",0

    IF $ > $1BBF
                db      ISLAND_BEFORE_FONT_OVERRAN_1BBF__IT_WOULD_OVERWRITE_THE_FONT
    ENDIF
