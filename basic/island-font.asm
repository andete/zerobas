; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; island-font.asm -- island 1: BASIC code in C-BIOS's padding before the font (pad_font..$1BBE).
; CLEAN-ROOM: original code, placed in C-BIOS's padding (cbios/src/main_msx1_eu_basic.asm places it).

; --- str_arg_open: the prologue LEFT$ / RIGHT$ / MID$ share ---
; The `(` test, both empty-argument tests, the source string, held while the numbers are
; evaluated (str_arg_hold), and the `,`.
;   in:  HL = cursor ON the function's selector byte.
;   out: CF set: BC = the word that keeps the source, HL = cursor just past the ','.
;        CF clear: malformed call; the caller goes to str_arg_empty (Syntax error).
; Each level first asks stk_room (basic/main.asm): a source nest such as LEFT$(LEFT$(...
; recurses through here. No room raises Out of memory, as on the VG-8020.
str_arg_open:
                call    stk_room            ; room for one more level, or Out of memory
                call    inc_skip_paren     ; past the name and any spaces before '('
                jr      nz,sao_empty
                rst     $10                 ; past '(' and any spaces (both references); A = the byte.
                                            ; An empty first argument is a Syntax error.
                                            ; Evidence: evidence/argspace_run.out.
                cp      ')'
                ret     z                   ; Z from an equal cp => CF clear: malformed
                cp      ','
                ret     z                   ; (same: CF clear)
                call    str_arg_hold        ; BC = the word that keeps the source
                call    skip_comma          ; Z iff ','; skips spaces first
                jr      nz,sao_empty
                inc     hl
                scf                         ; CF set = a well-formed call
                ret
sao_empty:
                or      a                   ; CF clear -> the caller raises
                ret

; LEFT$(a$,n): the first min(n,len) bytes.
str_fn_left:
                call    str_lr_open         ; HL = the source's descriptor, E = the count;
                                            ; D = 0, the start         stack: [cursor]
str_cut:
                jp      shx_piece           ; the last step LEFT$, RIGHT$ and MID$ share

; RIGHT$(a$,n): the last min(n,len) bytes.
str_fn_right:
                call    str_lr_open         ; (as above); A = the length
                sub     e
                ld      d,a                 ; D = the start = the length - the count
                jr      str_cut

; str_lr_open: "(a$,n)" for LEFT$ and RIGHT$, HL on the selector byte -> HL = a$'s
; descriptor, A = its length, D = 0, E = min(n, the length), and the cursor past the `)`
; pushed under the return address.
str_lr_open:
                call    str_arg_open        ; BC = the source's word; HL past the ','
                jp      nc,str_arg_empty
                push    bc                  ; [ret][word]
                call    eval_byte_arg       ; DE = n, 0..255, or raises
                ld      a,(hl)
                cp      ')'
                jp      nz,str_arg_empty
                inc     hl                  ; HL = the cursor past the ')'
                pop     bc                  ; [ret]
                ex      (sp),hl             ; [cursor]
                push    hl                  ; [cursor][ret]
                ld      h,b
                ld      l,c
                call    str_resolve
                ld      a,(hl)
                cp      e
                ret     nc                  ; n <= the length
                ld      e,a
                ret

; MID$(a$,p[,n]): n bytes from the 1-based position p, or all the rest without n.
; p is 1..255 (eval_pos_arg raises on 0); a p past the end gives "".
str_fn_mid:
                call    str_arg_open        ; BC = the source's word; HL past the ','
                jp      nc,str_arg_empty
                push    bc                  ; [word]
                call    eval_pos_arg        ; DE = p, 1..255, or raises. p is the family's
                                            ; one 1-based argument: MID$("abc",0) raises
                                            ; where 255 does not.
                push    de                  ; [word][p]
                call    skip_comma          ; Z iff ','; skips spaces first
                ld      e,$FF               ; no n: 255, never less than what is left
                jr      nz,sfm_close        ; (`ld` keeps the flags)
                inc     hl
                call    eval_byte_arg       ; E = n, 0..255, or raises
sfm_close:
                ld      a,(hl)
                cp      ')'
                jp      nz,str_arg_empty
                inc     hl                  ; HL = the cursor past the ')'
                ld      c,e                 ; C = n (or 255)
                pop     de                  ; E = p                    [word]
                ex      (sp),hl             ; HL = the word            [cursor]
                call    str_resolve         ; HL = the source's descriptor
                ld      a,(hl)              ; A = its length
                dec     e                   ; E = p-1, the 0-based start
                sub     e                   ; A = what is left from there
                jr      nc,sfm_start
                add     a,e                 ; past the end: the start is the length,
                ld      e,a
                xor     a                   ; and nothing is left
sfm_start:
                ld      d,e                 ; D = the start
                cp      c
                jr      c,sfm_count         ; less than n is left: all of it
                ld      a,c
sfm_count:
                ld      e,a                 ; E = the count
                jr      str_cut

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
; ASC(""); 2 after `\` and 0^-1). The entries above set it first: raise_now8
; (E = 8) and raise_now_t (E = the type).
; Evidence: evidence/herro_run2.out.
raise_now8:
                ld      e,8                 ; the double the reference leaves
raise_now_t:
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
