; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, from black-box measurements: evidence/cartentry_probe.out (the addresses called with registers of our own, and
; the picture they leave). No disassembly.
;
; drawentry.asm -- the drawing routines that programs made from BASIC call at their addresses in the BASIC ROM. The colour is in
; ATRBYT, a point in BC (x) and DE (y), and LINE's other point in GXPOS and GYPOS. HL, BC and DE are kept.

; PSET. BC and DE come back as SCALXY leaves them.
; ms_posint -- MS-BASIC's $4756, the number at HL as 0..32767: DE = it, HL past it. A disk ROM's OPEN ,LEN= calls it.
; Negative: Illegal function call.
ms_posint:
                call    eval_int16_checked
de_posint:                                  ; DE negative: Illegal function call
                bit     7,d
                ret     z
                jp      err_illegal
; comma_byte: a comma first. A call of it takes no more of the stack than one of eval_byte_arg: FRE(0) in the argument counts it.
comma_byte:
                rst     $08
                db      ','
                jp      eval_byte_arg

                ds      $57F5 - $, $00
gr_dot:
                push    hl
                call    GR_SCALXY           ; C-flag set iff it is on the screen
                jr      nc,gr_dot_off
                call    GR_MAPXYC
                call    GR_SETC
gr_dot_off:
                pop     hl
                ret

; LINE ,,BF
; lg_apply: HL = lhs, DE = rhs, BC = apply leaf -> DE = result.
; The byte loop is shared; each leaf is the 2-3 byte ALU core that actually
; distinguishes the six operators. `ld e,d` slides the rhs high byte into E so
; every leaf can name its operand as `e` in both passes.
lg_apply:
                ld      a,l
                call    lg_go
                ld      l,a
                ld      a,h
                ld      e,d
                call    lg_go
                ld      h,a
                ex      de,hl               ; DE = result
                ret

; A statement handler: page 1 is always BASIC's when it runs, and ex_on / ex_ff_stmt reach it by `jp`.
; --- STRIG(n) ON | OFF | STOP -----------------------------------------------------
ex_strig_stmt:
                rst     $08
                db      '('
                call    eval_byte_arg
                cp      5                   ; triggers 0..4
                jp      nc,err_illegal       ; STRIG(5..255) -> ERR 5
                add     a,ZTI_STRIG0
                push    af
                rst     $08
                db      ')'
                pop     af
                call    tt_entry_paren      ; HL = the entry, DE = the cursor, A = the state
                jp      trap_state_done     ; set_state, then the rest of the line

; RUN name, LOAD name [,R] and MERGE name.
ex_run_file:                                ; HL = the name
                or      1
                push    af
                call    lod_name
                dec     e                   ; $FF: run it
                jr      lod_opt
ex_merge:
                xor     a                   ; Z = MERGE, NZ = LOAD and RUN
ex_load:
                or      a
                push    af                  ; a disk ROM's loader looks at this word
                call    lod_name
lod_opt:
                call    skip_comma
                jr      z,lod_run
                call    stmt_must_end
                ld      a,1                 ; NLONLY's: file 0 stays open while it is read
                jr      lod_open
lod_run:
                pop     af
                push    af
                jp      z,err_syntax        ; MERGE has no `,R`
                ld      a,'R'
                call    opt_letter
                ld      e,$FF
                ld      a,$81               ; and with ,R the other files too
lod_open:
                ld      (NLONLY),a
                push    de
                ld      e,1
                call    file_open0
                pop     de
                ld      a,e
                ld      (FILNAM),a          ; the mark the end of the file looks at
                ld      hl,(PTRFIL)
                ld      de,7
                add     hl,de
                bit     7,(hl)
                jr      z,lod_lines
                pop     af                  ; a program in tokens: the disk ROM's, which doesn't come back for LOAD and RUN
                jr      z,lod_badmode
                push    af
                call    H_BINL              ; without a disk ROM it is read like any other: a cartridge's device that sets the bit counts on it
                jr      lod_lines
lod_badmode:
                xor     a
                call    fch_do_close_ch
                jp      gp_bfm              ; Bad file mode
lod_lines:
                pop     af
                call    nz,new_prog
                ld      e,0
                call    fch_use
                call    curlin_direct
repl_file:
                jp      repl_quiet          ; the prompt reads the lines

; Placed here to fill the pad ahead of the $3297 pin: a self-contained wrapper
; entered only by `call`; basic/float-arith.asm has the other copy in its ELSE arm.
; Evidence: tools/pin_plan.py.
eval_addr:
                call    eval_any            ; a string is refused after H.FRQI, as on the references
                push    hl
                call    fac_to_int_addr
                pop     hl
                ret

dskf_hook:
                call    H_DSKF              ; a disk ROM leaves past our `call`; unclaimed (RETs) it returns:
                jp      err_illegal          ; no disk ROM -> Illegal function call
                ; (The range rule -- 5 for a value that is not a byte, 62 for a byte that is no drive -- lives
                ; with the body, disk/kernel-rdblk.asm hk_dskf.)

; get_vram_arg: FAC -> DE = a VRAM address 0..16383, else abort (ERR 6 if >int16,
; ERR 5 if in-int16 but outside 0..16383 -- top two address bits set, incl. any
; negative). Serves VPOKE (statement) and VPEEK (function; see expr.asm). A/HL kept.
get_vram_arg:
                call    get_int16_checked
                ld      a,d
                and     $C0                 ; 0..16383 iff $0000..$3FFF (top 2 bits clear)
                ret     z
                jp      err_illegal

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    11
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    29
                include "basic/mcl.asm"
    ENDIF
                ds      $58C1 - $, $00
                ld      a,2
                jr      de_line
; LINE
                include "basic/screen.asm"
                ds      $58FC - $, $00
                xor     a
                jr      de_line
; LINE ,,B
; --- fn_int: INT(x) -> the largest whole number not above x, of x's own type; a negative single that lost a fraction
; becomes a double, as on the references ---
fn_int:
                call    num_only
                ret     m                   ; an integer is whole already
                jp      ms_int

evh_done:
                pop     bc                  ; the operand is done: back to who asked for it
                jr      eva_value
ev_f_attr:
                call    attr_hook
eva_value:
                push    hl
usr_ret:
                call    usr_value
                pop     hl                  ; the text
                ret

                ds      $5912 - $, $00
                ld      a,1
de_line:
                push    hl
                push    bc
                push    de
    IF DEFINED MSX2_BASIC
                ld      l,a
                ld      a,(SCRMOD)
                cp      5
                ld      a,l
                jr      c,de_dots
                ld      ix,$0085            ; the sub-ROM's DOGRPH
                or      a
                jr      z,de_sub
                ld      ix,$00C9            ; NVBXLN
                dec     a
                jr      z,de_sub
                ld      ix,$00CD            ; NVBXFL
de_sub:
                call    $015F               ; EXTROM
    ELSE
                jr      de_dots
    ENDIF
de_done:
                pop     de
                pop     bc
                pop     hl
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    15
                include "basic/mcl.asm"
    ENDIF
                ds      $593C - $, $00
                xor     a                   ; the line once more, for programs that call it here
                jr      de_line
de_dots:
                push    af
                call    gr_screen
                push    de
                ld      bc,(GXPOS)
                ld      de,(GYPOS)
                call    gr_screen
                pop     hl
                ex      de,hl
                pop     af
                call    gr_draw
                jr      de_done

; PAINT, the border's colour in BDRATR.
; --- ev_f_point: POINT(x,y) function -> the pixel's colour ------------------
; Reached from expr.asm's function dispatch (HL on the word). No SCREEN-mode precheck
; (works in any mode). Off-screen -> -1. POINT is read-only: it resolves STEP
; against the last point but does not move it. Returns DE = value with FACTYP int.
ev_f_point:
                inc     hl                  ; past the POINT token
                push    af                  ; five words as the references hold: FRE(0) in a coordinate counts the stack
                push    af
                push    af
                push    af
                push    af
                call    coord_read          ; BC = x, DE = y (int16, STEP resolved); HL past ')'
                pop     af
                pop     af
                pop     af
                pop     af
                pop     af
                push    hl                  ; save the advanced cursor across the call
                call    $010E               ; SCALXY: C-flag set iff it is on the screen. The BIOS's pixel calls
                jr      nc,pt_offscreen     ; leave GXPOS / GYPOS and GRPAC alone, as both references do
                call    $0111               ; MAPXYC
                call    $011D               ; READC
                ld      e,a
                ld      d,0
                jr      pt_return
pt_offscreen:
                ld      de,$FFFF            ; off-screen POINT -> -1 (signed int16)
pt_return:
                ld      a,2
                ld      (FACTYP),a          ; result is an int16
                pop     hl                  ; HL = advanced cursor
                ret

; BC, DE := the last point + (BC,DE), for STEP, DRAW and CIRCLE. Clobbers HL, F.
gr_from_last:
                ld      hl,(GRPACX)
                add     hl,bc
                ld      b,h
                ld      c,l
                ld      hl,(GRPACY)
                add     hl,de
                ex      de,hl
                ret

; --- auto_num: the number of the next line, for AUTO --------------------------
; docs/spec-basic-editverb.md §3.3. AUTFLG becomes the character behind the number: a space, or `*` when
; the line exists. The line is read from column 1 on, so the number is part of it; dispatch_line drops the
; `*`. Clobbers all.
auto_num:
                ld      de,(AUTLIN)
                push    de
                call    list_num
                pop     bc
                call    find_line_bc        ; CF set = that line exists
                ld      a,' '
                jr      nc,an_mark
                ld      a,'*'
an_mark:
                ld      (AUTFLG),a
                rst     $18
                ret

tap_wordin:                                 ; HL = the next two bytes
                call    tap_in
                ld      l,a
                call    tap_in
                ld      h,a
                ret

; --- ev_f_con: the number CHRGTR ($4666) has read, for an evaluator that starts at $46E6; the text goes on at CONTXT.
ev_f_con:
                ld      hl,CONTYP
                ld      a,(hl)
                inc     hl
                call    vlf_value
                ld      hl,(CONTXT)
                ret

; DRAW and PLAY's parts here
    IF NOT DEFINED MSX2_BASIC
MCL_PART        defl    41
                include "basic/mcl.asm"
MCL_PART        defl    22
                include "basic/mcl.asm"
    ELSE
MCL_PART        defl    39
                include "basic/mcl.asm"
MCL_PART        defl    6
                include "basic/mcl.asm"
    ENDIF
                ds      $59E3 - $, $00
                ld      a,(BRDATR)
                jp      paint_at

; CIRCLE, DE = the radius, the centre in GRPACX and GRPACY; HL = the text behind the radius, and it comes back behind what was read.
; isc_slow -- ISCNTC and CKCNTC, and the run loop between two statements, with INTFLG not 0 (iscntc, basic/biosfnk.asm, is the
; front). 3 is CTRL-STOP: the break below. Anything else is STOP: the pause, which another STOP ends, and then A = 4 and INTFLG 0, or
; CTRL-STOP, and then the break. BC, DE, HL kept; interrupts on.
; Evidence: evidence/stopinput_a.out, evidence/brkcont_probe.out.
isc_slow:
                cp      3
                call    nz,stop_pause       ; A = 4 (resumed, INTFLG 0) or 3 (CTRL-STOP)
                cp      3
                ret     nz
                jp      rp_break

; --- ev_f_play: the PLAY(n) FUNCTION ---------------------------------------
; `PLAY(n)` reports the background-queue state; a different surface from the PLAY
; statement. Measured on both references (docs/spec-basic-playfn.md):
;
;   PLAY(0)   -1 iff ANY of the three voices is still sounding, else 0
;   PLAY(1..3)  -1 iff THAT voice is, else 0
;   PLAY(4), PLAY(-1)               ERR 5
;   the argument truncates toward zero: PLAY(2.7) reads voice 2, PLAY(3.7) reads voice 3
;
; The state is already maintained: playsvc.asm's H.TIMI servicer clears each voice's
; MUSICF bit at OP_END, so MUSICF's bits 0/1/2 (voices A/B/C) are the answer.
; The mask is a table, not a shift loop, because n=0 means all three voices.
ev_f_play:
                rst     $10                 ; past the PLAY token
                call    g8_open_paren       ; DE = n, HL past ')'; ERR 13 on a string
                push    hl                  ; [the text]
                ld      a,$FC               ; 0..3: only the low two bits may be set
                call    gfx_chk_dom         ; A = E; ERR 5 (err_illegal = err_illegal) if not
                ld      hl,pl_fn_mask
                add     hl,de               ; D is 0, checked above
                ld      a,(hl)
                ld      hl,MUSICF
                and     (hl)                ; the voices asked about that are sounding
                add     a,255               ; CF iff any of them is
                sbc     a,a                 ; $FF (playing) / $00 (idle)
                ld      e,a
                ld      d,a                 ; DE = -1 / 0, set_factyp2's convention
                pop     hl
                jp      set_factyp2

                include "basic/numwrite.asm"
                include "basic/onerror.asm"
                ds      $5B19 - $, $00
                jp      gr_c_radius
