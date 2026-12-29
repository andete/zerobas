; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; graphics.asm -- the graphics statements and functions in the main ROM: PSET, PRESET, POINT, SPRITE (statement and function), PUT
; SPRITE, VDP(n) and BASE(n) with their assignments, and PAINT's arguments. LINE, CIRCLE and PAINT are in files
; of their own, DRAW in basic/mcl.asm. Everything on the screen goes through the BIOS's published calls.
;
;   PSET (x,y)[,c]      plot one pixel
;   PRESET (x,y)[,c]    = PSET whose default colour is BAKCLR (not FORCLR)
;   POINT(x,y)          function -> the pixel's colour (off-screen -> -1)
;
; Coordinates are int16. An off-screen coordinate (300, -1) is a silent no-op, not
; clipped; only a coordinate outside int16 raises (Overflow, ERR 6, inside
; get_int16_checked). SCREEN 0/1 -> Illegal function call (ERR 5). The
; last-referenced point (GRPACX/GRPACY) and the pending-target cells (GXPOS/GYPOS)
; move to the resolved (unclipped) coordinate on every PSET/PRESET, drawn or not, as
; on the VG-8020: PSET(10,20):PSET(300,100) leaves GRPAC = (300,100). Only the
; pixel plot is gated by the on-screen range test.
;
; Clean-room: own-design. PSET/PRESET/POINT + STEP semantics are the public
; MSX-BASIC language reference; the colour-clash rule, the clip/last-point behaviour
; and the tokens are black-box VG-8020 pins (spec §11.3/§11.4/§11.8/§11.9); the
; parser + marshalling are zerobas's own. No disassembly. See basic/PROVENANCE.md.

; --- ex_pset / ex_preset: the pixel-plot statements -------------------------
; Entry: HL on the PSET/PRESET token. The two differ only in the default colour
; used when `,c` is omitted (FORCLR vs BAKCLR).
    IF (BAKCLR - FORCLR) != (PRESET_TOKEN - PSET_TOKEN) || (high FORCLR) != (high BAKCLR)
                db      PSET_DEFAULT_COLOUR_LOOKUP_NEEDS_BAKCLR_AT_FORCLR_PLUS_TOKEN_DELTA
    ENDIF
                ; A = the statement token (exec_stmt's dispatch contract, asserted
                ; per token by tests/test_stmt_dispatch.py): PSET -> FORCLR, PRESET
                ; -> BAKCLR, the default colour
ex_pset:
ex_preset:
                ld      a,c
                add     a,low (FORCLR - PSET_TOKEN)
                ld      e,a
                ld      d,high FORCLR
                ld      a,(de)
    IF DEFINED MSX2_BASIC
                ld      ix,$006D
                call    gfx_bitmap
    ENDIF
                and     $0F
                push    af                  ; [the default colour]
                call    parse_coord         ; BC = x, DE = y (int16, STEP resolved); HL past ')'
                ; Work area := the point, THEN the SCREEN-2 gate: a bad coordinate
                ; expression must raise its own error before ERR 5, and a later
                ; colour fault must leave GRPAC on the point, as both references do
                ; (spec-basic-lineerr.md §2).
                call    gfx_mode_gate       ; BC/DE/HL preserved
                pop     af
                call    gfx_attr            ; the colour; BC/DE preserved
                jp      gr_dot

    IF DEFINED MSX2_BASIC
; --- gfx_bitmap: in SCREEN 5 and up the statement is C-BIOS's sub-ROM's, at IX --------
; In: HL = the text, A = what the entry gets. Below SCREEN 5 back, with both as they were.
gfx_bitmap:
                push    af
                ld      a,(SCRMOD)
                cp      5
                jr      nc,gfx_bitmap_sub
                pop     af
                ret
gfx_bitmap_sub:
                pop     af
                pop     de                  ; not back to the statement
                jp      exc_sub
    ENDIF

; --- dispatch_line: decide what to do with the freshly read LINEBUF ----------
; Called by the REPL after read_line. Leading digit -> store/replace/delete a
; numbered line; anything else -> direct execution.
; Tail-calls into a handler that returns to the REPL.
dispatch_line:
                ld      hl,LINEBUF
                call    skipsp_test
                ret     z                   ; blank line -> nothing to do, no prompt
                cp      '0'
                jr      c,dl_cmd
                cp      '9'+1
                jr      c,dl_store          ; leading digit -> numbered line
dl_cmd:
                ; direct mode: crunch the whole line and execute it now, RUN and NEW as any other
                ; docs/spec-basic-direct-ctrl.md §3: the typed line runs as a line of its own
                ; through the run loop, so GOTO, RETURN and NEXT work from it.
                call    dl_crunch           ; an error here ends the line before it starts
                xor     a
                ld      (AUTFLG),a          ; a command ends an AUTO, one that is refused does not
                ld      hl,KBFMIN           ; the `:` before the line
                push    hl
                call    H_DIRD              ; a typed line is about to run
                call    isflio              ; (no file is in use here)
                pop     hl
                ld      sp,(SAVSTK)         ; takes back room a CLEAR gave; unwinds to the REPL at end of line
                jp      es_typed
dl_store:
                call    parse_lineno        ; HL -> first digit; BC = number, HL at the
                                            ; body (parse_lineno eats the one separator
                                            ; blank itself, so no skip_spaces here)
                ; A typed line number past 65529 is refused (as both references): `Syntax error`,
                ; nothing stored, ERR reads 2. parse_lineno stops in front of the digit that would
                ; pass it, so a digit is left at HL then and only then.
                ld      a,(hl)
                sub     '0'
                cp      10
                jr      nc,dl_lnok
                call    curlin_direct
                jp      err_syntax
dl_file:                                    ; a line of a text file, HL on its number: what is left
                call    parse_lineno        ; of a number past 65529 begins the body
dl_lnok:
                push    de                  ; [the line's number]
                push    hl
                call    curlin_direct       ; an error in storing the line is a typed line's
                pop     hl
                call    tokenise            ; the rest of the line; DE = its last zero
                pop     bc
                push    de
                ld      hl,KBFMIN
                call    H_DIRD              ; the line is crunched, as for one that runs
                ; AUTLIN is the number of the next line, with or without an AUTO, as on the references. An AUTO
                ; ends where there is none, past LINENO_CEIL, and does not store a line without text.
                ; Evidence: evidence/autocells_probe.out.
                ld      hl,(AUTINC)
                add     hl,bc
                jr      c,dl_last
                ld      (AUTLIN),hl
                ld      de,-(LINENO_CEIL+1)
                add     hl,de               ; CF set = past it
dl_last:
                ld      hl,AUTFLG
                ld      a,(hl)
                jr      nc,dl_next
                ld      (hl),0
dl_next:
                pop     de
                or      a
                jr      z,dl_put            ; no AUTO: a number alone deletes the line
                ld      a,(TOKBUF)
                or      a
                ret     z
dl_put:
                jp      store_line          ; (basic/linestore.asm)

; A field takes the next value. [the format][state][cursor][2 words]
pu_field:
                pop     af
                pop     af
                pop     hl
                dec     hl
                rst     $10                 ; Z: the statement ends here
                jr      z,pu_last
                ld      a,d
                or      a
                jr      z,pu_narrow             ; a string field: any width
                ld      a,e
                add     a,c
                cp      25
                jp      nc,err_illegal
pu_narrow:
                pop     af
                ld      a,c
                ld      c,d
                ld      d,e
                ld      e,a
                push    bc                      ; [the format][what is left, num_fmt's format]
                push    de
                call    eval_any                ; (an integer is in DE)
                pop     bc                      ; the columns and the places
                ex      (sp),hl
                push    hl                      ; [the format][cursor][what is left, num_fmt's format]
                ld      a,l
                or      a
                jr      z,pu_strval
                call    num_fmt
                call    print_string
                jr      pu_sep
pu_strval:
                call    str_only
                ld      e,b
                ld      hl,(STRPTR)
                ld      b,(hl)
                call    pu_deref_body
                ld      a,e
                or      a
                jr      nz,pu_strlp
                ld      e,b
                or      b
                jr      z,pu_strend
pu_strlp:                                       ; E columns, B characters
                ld      a,b
                or      a
                ld      a,' '
                jr      z,pu_strput
                ld      a,(hl)
                inc     hl
                dec     b
pu_strput:
                rst     $18
                dec     e
                jr      nz,pu_strlp
pu_strend:
                call    str_release_top
pu_sep:
                pop     bc
                pop     hl
                dec     hl
                rst     $10                 ; Z: the statement ends here
                ld      c,1
                jr      z,pu_state
                inc     c
                cp      ';'
                jr      z,pu_sepok
                cp      ','
                jp      nz,err_syntax
pu_sepok:
                inc     hl
pu_state:
                ld      a,c
                push    af
                push    hl                      ; [the format][state][cursor]
                ld      a,b
                or      a
                jp      nz,pu_resume
pu_end:                                         ; the format's end
                pop     hl
                pop     af
                or      a
                jp      z,err_illegal
                push    af
                dec     hl
                rst     $10                 ; Z: the statement ends here
                jp      nz,pu_again
pu_last:                                        ; no value left: [the format][state]
                pop     af
                or      a
                jp      z,req_operand           ; there was none at all
                dec     a
                call    z,print_crlf
                ex      (sp),hl
                call    str_drop                ; the format's temporary goes
                pop     hl
                jp      exp_done

; Z: the statement ends at HL.

pu_next:
                inc     hl
                dec     b
; A = the character at HL, 0 when the format is at its end (B = 0).
pu_char:
                ld      a,b
                or      a
                ret     z
                ld      a,(hl)
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    53
                include "basic/mcl.asm"
MCL_PART        defl    52
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    5
                include "basic/mcl.asm"
    ENDIF
; --- ex_line_gfx: LINE's drawing form. HL = behind the token. The drawing is basic/line.asm's. ---
ex_line_gfx:
    IF DEFINED MSX2_BASIC
                ld      ix,$0075
                call    gfx_bitmap
    ENDIF
                jp      gr_line

; PAINT [STEP](x,y)[,[colour][,border]]. HL = on the token.
ex_paint:
    IF DEFINED MSX2_BASIC
                ld      ix,$0069
                call    gfx_bitmap
    ENDIF
                call    coord_first
                call    gr_colour
                cp      ','
                jr      z,paint_border
                call    stmt_must_end
                ld      a,(ATRBYT)
                jp      paint_start
paint_border:
                rst     $10
                call    eval_byte_arg
                jp      paint_start

                include "basic/tapename.asm"
                include "basic/pubent-ptrget.inc"

; --- shared error tails -----------------------------------------------------
; err_illegal is an alias of interp.asm's err_illegal (basic/aliases-early.inc).
; Evidence: tools/dupspan_indep.py.

; blk_ext -- HL = a block: CF = 1 when ext_call has to do with its file: a cartridge's, or one on GRP:, CRT:, LPT: or CAS:. All
; registers are kept.
blk_ext:
                push    bc
                ld      b,a
                call    blk_dev
                jr      c,bex_yes
                cp      (16 + 1) * 4 + 4    ; page 1 of slot 1
                ccf
bex_yes:
                ld      a,b
                pop     bc
                ret

; --- BEEP: the BIOS's BEEP, which stops the music and resets the PSG and PLAY's settings (GICINI), as on the
; references. On MSX2 it sounds what SET BEEP chose.
; Evidence: evidence/soundreset_probe.out.
ex_beep:
                push    hl
                call    BEEP
                pop     hl
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    31
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    14
                include "basic/mcl.asm"
    ENDIF
; --- gfx_eval_colour: a colour, 0..15 (ERR 5 if outside) -> A. HL = the text, in and out. Clobbers BC, DE.
gfx_eval_colour:                            ; eval + strict int16 + 0..15 + GFX_C, the
                ; Evidence: docs/archive/spec-basic-graphics-g5.md §8.
                call    eval                ; three colour sites' pair
                call    get_int16_checked   ; DE = int16, ERR 6 -- two calls, not
                                            ; eval_int16_checked, so the depth under eval
                                            ; is unchanged
    IF DEFINED MSX2_BASIC
                xor     a                   ; a byte; SETATR refuses what the mode does not have
    ELSE
                ld      a,$F0               ; the 0..15 domain
    ENDIF
; --- gfx_chk_dom: the shared "is this int16 inside its domain?" leaf ---------
; (docs/spec-basic-paintbord.md.) in: DE = an already-eval'd +
; get_int16_checked'd value; A = the high-nibble mask that names the domain --
;
;     A = $F0  ->  0..15    (a colour nibble)
;     A = $00  ->  0..255   (a byte)
;
; out: A = E, the checked value. ERR 5 (Illegal function call) if outside.
;
; Every domain here is "the value fits in k low bits", so `mask AND e OR d` is zero
; exactly when it does; `or d` folds in the >255/negative half, because such an
; int16 has a non-zero high byte. One routine serves the colour rule (0..15) and
; PAINT's border rule (0..15 in MULTICOLOUR, 0..255 in SCREEN 2), which differ only
; in the mask.
; It does not set flags for the caller: A is the value on return, so a caller that
; wants to compare it must do so itself.
gfx_chk_dom:
                and     e
                or      d                   ; non-zero -> outside the domain
                jp      nz,err_illegal
                ld      a,e
                ret

; --- gfx_attr_fg / gfx_attr: the optional ",c" of PSET, PRESET, LINE, CIRCLE and PAINT ---
; In: HL = the cursor after the coordinates (CIRCLE: the radius); gfx_attr: A = the default colour, which is
; the foreground for gfx_attr_fg. Out: ATRBYT = the colour, HL at the next byte that is not a blank, A =
; that byte: a comma, the end, or leftover text after a given colour. BC and DE kept.
; ATRBYT is set as soon as the colour is known, so an error later in the statement leaves it. Text where a comma or
; the end should be is a Syntax error here, before anything is drawn and with ATRBYT as it was.
gfx_attr_fg:
                ld      a,(FORCLR)
    IF NOT DEFINED MSX2_BASIC
                and     $0F
    ENDIF
gfx_attr:
                push    bc
                push    de
                push    af                  ; [the default]
                call    skip_comma
                jr      z,ga_comma
                call    stmt_must_end
ga_default:
                pop     af
                jr      ga_set
ga_comma:
                call    req_operand         ; nothing after the comma: Missing operand
                cp      ','
                jr      z,ga_default
                pop     af
                call    gfx_eval_colour
ga_set:
    IF DEFINED MSX2_BASIC
                call    $011A               ; SETATR: ATRBYT
                jp      c,err_illegal
    ELSE
                ld      (ATRBYT),a
    ENDIF
                pop     de
                pop     bc
                ld      a,(hl)
                ret


; ===========================================================================
; G7 -- SPRITES: SPRITE$(n)= / SPRITE$(n) / PUT SPRITE / SPRITE ON|OFF|STOP
; docs/spec-basic-graphics-g7.md. The places in video memory come from the BIOS's CALPAT, CALATR and GSPSIZ.
;
; Every rule is a black-box measurement (evidence/g7_sprite_notes.md), never a
; disassembly.
; ===========================================================================
; --- err_syntax: a trappable Syntax error (ERR 2) ---
; Not `jp err_syntax`: that prints and aborts the RUN, so `ON ERROR GOTO` never sees
; it; the reference raises a trappable ERR 2 for every malformed sprite statement.
; err_syntax = err_syntax (play.asm); its equ is in basic/aliases-early.inc.


; --- ex_sprite: the statement forms that start with the SPRITE token ---
; `SPRITE$(n) = <string$>` (the pattern write) and `SPRITE ON|OFF|STOP`, which
; arm the sprite trap;
; all are legal in every mode, SCREEN 0 included. A bare `SPRITE` is ERR 2.
ex_sprite:
                cp      '$'                      ; the `$` is a character of its own
                jr      z,spr_assign
                call    tt_onoff            ; a bare SPRITE is a Syntax error
                ; SPRITE is a level sampled in each frame (sprtrap.asm): a collision already there when `SPRITE ON` runs is seen.
                ; `SPRITE STOP` does not remember one (docs/spec-traps-t4-sprite.md §1.3).
                ld      hl,ZTRAP+ZTI_SPRITE*ZTRAP_ENTSZ
                jp      trap_state_done

; --- SPRITE$(n) = <string$> ------------------------------------------------
; Writing needs a graphics mode (SCREEN 0 -> ERR 5) although reading does not.
; Short strings zero-pad, long ones truncate.
spr_assign:
                rst     $10
                ld      a,(SCRMOD)
                or      a
                jp      z,err_illegal          ; SPRITE$= in SCREEN 0 -> ERR 5
                call    spr_index           ; DE = n; HL past ')'
                                            ; (SPRITE$(0)=5 -> ERR 13)
                push    de                  ; [n]
                rst     $08
                db      EQ_TOKEN
                call    str_eval            ; STRPTR -> [len][ptr]; `SPRITE$(0)=5` is ERR 13
                pop     de
                push    hl                  ; [the text]
                ld      a,e
                call    CALPAT              ; HL = its place in VRAM, A = its size
                ld      c,a
                ld      b,0
                push    bc                  ; [the size]
                push    hl                  ; [the place]
                xor     a
    IF DEFINED MSX2_BASIC
                call    $016B               ; BIGFIL: past the first 16K and in the active page
    ELSE
                call    FILVRM
    ENDIF
                pop     de
                pop     bc
                push    de
                call    fn_str
                pop     de
                ld      a,(hl)              ; the string's length: a longer one is cut
                or      a
                jr      z,spa_done
                cp      c
                jr      nc,spa_copy
                ld      c,a
spa_copy:
                call    pu_deref_body
                call    LDIRVM
spa_done:
                pop     hl
                ret

; --- ev_f_sprite: SPRITE$(n) as a string FACTOR -----------------------------
; Reached from ev_f_nonlet_far (basic/files.asm) with HL ON the SPRITE token. The
; result is EXACTLY the entry size -- never the length that was
; assigned (§3). Legal in every screen mode, SCREEN 0 included.
ev_f_sprite:
                rst     $10                 ; past the SPRITE token
                rst     $08
                db      '$'
                call    spr_index           ; DE = n; HL past ')'
                push    hl                  ; [the text]
                ld      a,e
                call    CALPAT              ; HL = its place in VRAM, A = its size
                push    hl
                call    str_temp_alloc      ; HL = temp descriptor, DE = body; A is kept
                pop     hl
                ld      c,a
                ld      b,0
                call    LDIRMV
                jp      sfi_done            ; pop hl, then str_is

; $5F5D, a variable's place without making it, for code outside BASIC: HL = the name. Out as ptr_get, and DE = 0: there is no such
; variable. An array it does make.
; Evidence: evidence/cartentry_probe.out.
                ds      $5F5D - $, $00
ms_ptrval:
                call    req_letter
                call    vnk_paren
                jr      z,ptv_ary
                push    hl
                call    var_find_typed
                ex      de,hl
                pop     hl
                ret     c
                ld      de,0
                ret
ptv_ary:
                jp      ptg_ary

; --- ex_put_sprite: PUT SPRITE plane[,(x,y)|STEP(dx,dy)][,colour][,pattern] ---
; Reached from ex_put (basic/field.asm) with HL on the word SPRITE. Each part is in video memory before the next one is read, so an
; error in that leaves it there, as on the references (evidence/spritecalls_probe.out, evidence/spritereg_probe.out). The point is
; given modulo 256; GXPOS and GYPOS keep it whole.
ex_put_sprite:
                ld      a,(SCRMOD)
    IF DEFINED MSX2_BASIC
                ld      ix,$0151            ; SCREEN 4 and up: the sub-ROM's PUTSPRT
                cp      4
                jp      nc,exc_sub
    ENDIF
                inc     hl                  ; past the word SPRITE
                or      a
                jp      z,err_illegal          ; SCREEN 0 has no sprites
                call    ms_getbyt           ; A = the plane
                cp      32
                jp      nc,err_illegal
                push    hl
                call    CALATR              ; its four bytes: y, x, pattern, colour
                inc     hl
                inc     hl
                inc     hl
                ex      (sp),hl             ; [the colour's place]
                rst     $08
                db      ','
                cp      ','
                jr      z,psp_colour        ; `PUT SPRITE 3,,7`: the place stays
                call    coord_first         ; BC = x, DE = y
                ex      (sp),hl
                dec     hl
                dec     hl
                dec     hl
                ld      a,e
                call    WRTVRM
                inc     hl
                ld      a,c
                rl      b                   ; left of the screen: 32 to the right, and bit 7 of the colour
                ld      bc,$007F
                jr      nc,psp_x
                add     a,32
                ld      b,$80
psp_x:
                call    WRTVRM
                inc     hl
                inc     hl
                call    psp_merge
                jr      nz,psp_done
psp_colour:
                rst     $10
                cp      ','
                jr      z,psp_pattern
                call    ms_getbyt           ; A = the colour
                cp      16
                jp      nc,err_illegal
                ld      b,a
                ld      c,$80
                ex      (sp),hl
                call    psp_merge
                jr      nz,psp_done
psp_pattern:
                rst     $10
                call    ms_getbyt           ; E = the pattern
                call    GSPSIZ
                ld      a,e
                jr      nc,psp_put
                cp      64
                jp      nc,err_illegal
                add     a,a                 ; 16 x 16: four patterns each
                add     a,a
psp_put:
                ex      (sp),hl
                dec     hl
                call    WRTVRM
                ex      (sp),hl
psp_done:
                pop     af
                ret                         ; anything left on the line is a Syntax error there

; --- spr_index: "(n)" -> DE = n, 0..255, else ERR 5; HL past ')' ------------
spr_index:
                call    g8_open_paren       ; DE = n, HL past ')' (same grammar as VDP(n)/BASE(n))
                ld      a,d
                or      a
                ret     z
                jp      err_illegal

; =============================================================================
; G8 -- VDP(n) / BASE(n): the VDP-register and table-base pseudo-arrays.
; docs/spec-basic-graphics-g8.md. The reads are work-area fetches (RG0SAV and BASETAB); the writes go through the BIOS's WRTVDP and
; its SETTXT, SETGRP and SETMLT (evidence/spritecalls_probe.out).

; --- ev_f_vdp / ev_f_base: the function forms (expr.asm dispatch) --
; One body for both: they differ only in the index limit and in whether the
; result is a byte from the register mirrors, an integer, or a word from the table, a single.
    IF DEFINED MSX2_BASIC
; The sub-ROM has both on MSX2: HL = the text on the function's word in, behind the ')' out; the value in DAC and VALTYP.
ev_f_vdp:
                ld      ix,$0165
                jr      g8_fn
ev_f_base:
                ld      ix,$016D
g8_fn:
                call    $015F               ; EXTROM
                push    hl
                jp      usr_ret             ; the value as USR's
    ELSE
ev_f_vdp:
                ld      a,8                 ; VDP(n): n in 0..8
                jr      g8_fn
ev_f_base:
                ld      a,19                ; BASE(n): n in 0..19
g8_fn:
                push    af                  ; [the highest n]
                rst     $10                 ; past the word
                call    spr_index           ; DE = n, HL past ')'
                pop     af
                cp      e
                jp      c,err_illegal
                push    hl                  ; [the text]
                cp      19
                ld      hl,RG0SAV           ; RG0SAV..+7 = register mirrors, +8 = STATFL (VDP(8))
                jr      nz,g8_fn_byte
                ex      de,hl
                add     hl,hl               ; BASE: the word at BASETAB + 2n
                ld      de,BASETAB
                add     hl,de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                jp      ev_uint_sng
g8_fn_byte:
                add     hl,de
                ld      e,(hl)
                ld      d,0
                pop     hl
                jp      set_factyp2
    ENDIF


; --- g8_open_paren: HL at "(<expr>)" -> DE = value, HL past the ')' --------
; Shared by the function forms above, the assignment forms below and
; spr_index (`SPRITE$(n)` and `VDP(n)` are the same grammar), so it is
; assembled when either G7 or G8 is built.
; close_paren = skip_spaces / cp ')' / jp nz,ERR 2 / inc hl; also called by pc_
; (graphics) and exp_pos_arg (print). raise_error resets SP, so raising one frame
; deeper is the same raise.
g8_open_paren:
                rst     $08
                db      '('
                call    eval_int16_checked      ; DE = n (ERR 13 on a string, ERR 6 > int16)
                rst     $08
                db      ')'
                ret


; --- ex_vdp_assign / ex_base_assign: the STATEMENT forms -------------------
; A statement whose first token is VDP/BASE is the assignment (spec §2), so these
; hang off interp.asm's dispatch rather than ex_let. `LET VDP(0)=2` is ERR 2 on the
; reference and falls out for free: ex_letkw only accepts a variable name.
    IF DEFINED MSX2_BASIC
ex_vdp_assign:
                ld      ix,$0161
                jr      g8_assign
ex_base_assign:
                ld      ix,$0169
                jr      g8_assign
ex_set:                                     ; an extension's SET first: it drops the word under H.SETS and does the statement
                call    H_SETS
                ld      ix,$0179
                jr      g8_assign
ex_vpoke:
                ld      ix,$0171
g8_assign:
                jp      exc_sub
    ELSE
; The number is refused before the value is read.
ex_vdp_assign:
                ld      b,8
                call    g8_number           ; [the register], HL on the value
                call    ms_getbyt
                pop     bc
                ld      c,b
                ld      b,a
                jp      WRTVDP              ; `VDP(7)=17,2` writes, then is a Syntax error

; BASE(n)=address, five a mode: names, colours, patterns, sprite attributes, sprite patterns. The address has to be one the table can
; be at. When the mode is on the screen, the VDP gets it at once.
ex_base_assign:
                ld      b,20
                call    g8_number
                call    eval_int16_checked      ; DE = the address
                pop     bc
                ld      c,b                 ; C = n
                push    hl                  ; [the text]
                push    de                  ; [the address]
                ld      b,0
                ld      hl,g8_steps
                add     hl,bc
                ex      de,hl
                add     hl,hl               ; H = the address / 64, L what is below that
                jp      c,err_illegal
                add     hl,hl
                jp      c,err_illegal          ; past the 16 KB
                ld      a,(de)
                and     h
                or      l
                jp      nz,err_illegal
                pop     de
                ld      hl,BASETAB
                add     hl,bc
                add     hl,bc
                ld      (hl),e
                inc     hl
                ld      (hl),d
                ld      a,c
                dec     b
bsa_mode:
                inc     b
                sub     5
                jr      nc,bsa_mode
                ld      a,(SCRMOD)
                cp      b
                call    z,g8_set_mode
                pop     hl
                ret
; SCREEN 1's table brings SCREEN 2's registers, and SCREEN 2's those of SCREEN 3: as the VG-8020 does it.
g8_set_mode:
                or      a
                jp      z,SETTXT
                dec     a
                jp      z,SETGRP
                jp      SETMLT
; the step of each address / 64, less 1
g8_steps:
                db      $0F,0,$1F,1,$1F, $0F,0,$1F,1,$1F, $0F,$7F,$7F,1,$1F, $0F,0,$1F,1,$1F

; "(n)=" behind the statement's word at HL, for n below B: n goes on the stack, as the high byte. HL is on the value.
g8_number:
                push    bc
                call    spr_index
                pop     bc
                ld      a,e
                cp      b
                jp      nc,err_illegal
                pop     bc
                push    af                  ; [n]
                push    bc
                rst     $08                 ; `VDP(0)` alone / `VDP(0),1`: Syntax error
                db      EQ_TOKEN
                jp      req_operand         ; `VDP(0)=`: Missing operand
    ENDIF
