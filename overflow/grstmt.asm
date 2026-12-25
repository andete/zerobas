; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, from black-box measurements: evidence/drawcalls_probe.out (which published BIOS calls the references make for
; each drawing statement, and how often), evidence/circcells_probe.out and evidence/circcount_probe.out (what CIRCLE's published
; work-area cells hold). No disassembly.
;
; grstmt.asm -- LINE and CIRCLE, in our overflow ROM's page 1. Every dot goes through the BIOS's pixel calls, as on the references:
; SCALXY puts a point on the screen (and in SCREEN 3 into blocks), MAPXYC puts the cursor there, SETC sets the dot in ATRBYT, and
; RIGHTC, LEFTC and DOWNC move the cursor. They keep every register but AF (MAPXYC: D and HL too).
;
; Entered from scr_tenant (overflow/scrstmt.asm), with its contract: C = the statement's token, HL = the text, out: DE = where main goes on.
; Main's routines are called through p1cb; a raise there never comes back.

GR_FETCHC       equ     $0114
GR_STOREC       equ     $0117
GR_SCALXY       equ     $010E
GR_MAPXYC       equ     $0111
GR_SETC         equ     $0120
GR_NSETCX       equ     $0123
GR_RIGHTC       equ     $00FC
GR_LEFTC        equ     $00FF
GR_DOWNC        equ     $0108

; LINE [(x,y)]-(x,y)[,colour][,B|BF]. HL = behind the token.
gr_line:
                ei
                ld      ix,p0_coord_first
                call    p1cb
                ld      (GFX_X1),bc
                ld      (GFX_Y1),de
                call    ovf_skipsp
                cp      MINUS_TOKEN
                jp      nz,ls_trsyntax
                inc     hl
                ld      ix,p0_parse_coord   ; the second point is the last point from here on: GRPACX, GRPACY
                call    p1cb
                ld      (GFX_X2),bc
                ld      (GFX_Y2),de
                call    gr_colour
                ld      c,0
                cp      ','
                jr      nz,gr_ln_end
                call    p0_chrgtr
                cp      'B'
                jp      nz,ls_trsyntax
                inc     c
                call    p0_chrgtr
                jr      z,gr_ln_go
                cp      'F'
                jp      nz,ls_trsyntax
                inc     c
                inc     hl
                jr      gr_ln_go
gr_ln_end:
                ld      ix,p0_stmt_must_end
                call    p1cb
gr_ln_go:
                push    hl
                ld      hl,ls_pop_exec
                push    hl
                dec     c
                jp      m,gr_seg
                jr      nz,gr_fill
; The box's outline: top, bottom, left and right, each a whole side.
                ld      hl,(GFX_Y1)
                ld      de,(GFX_Y2)
                push    hl
                push    de
                ld      (GFX_Y2),hl
                call    gr_seg
                pop     hl
                ld      (GFX_Y1),hl
                ld      (GFX_Y2),hl
                call    gr_seg
                pop     hl
                ld      (GFX_Y1),hl
                ld      hl,(GFX_X2)
                push    hl
                ld      hl,(GFX_X1)
                ld      (GFX_X2),hl
                call    gr_seg
                pop     hl
                ld      (GFX_X1),hl
                ld      (GFX_X2),hl
                jr      gr_seg

; The filled box, a row at a time from the top. GXPOS, GYPOS: its lower right corner, on the screen.
; Evidence: evidence/linecells_probe.py.
gr_fill:
                call    gr_ends
                ld      a,h
                cp      d
                jr      nc,gr_f_y
                ld      h,d
                ld      d,a
gr_f_y:
                ld      a,l
                cp      e
                jr      nc,gr_f_x
                ld      l,e
                ld      e,a
gr_f_x:                                     ; DE = the upper left, HL = the lower right
                call    gr_pos
                ld      a,h
                sub     d
                inc     a
                ld      b,a                 ; the rows
                ld      a,l
                sub     e
                ld      l,a
                ld      h,0
                inc     hl                  ; the dots in a row, 1 to 256
                push    bc
                push    hl
                call    gr_map
                pop     de
                pop     bc
gr_f_row:
                call    GR_FETCHC
                push    hl
                push    af
                push    de
                push    bc
                ex      de,hl
                call    GR_NSETCX
                pop     bc
                pop     de
                pop     af
                pop     hl
                call    GR_STOREC
                call    GR_DOWNC
                djnz    gr_f_row
                ret

; GXPOS, GYPOS := the dot HL, as gr_ends gives it. Clobbers AF.
gr_pos:
                ld      a,l
                ld      (GXPOS),a
                ld      a,h
                ld      (GYPOS),a
                xor     a
                ld      (GXPOS+1),a
                ld      (GYPOS+1),a
                ret

; The two ends GFX_X1/Y1 and GFX_X2/Y2, on the screen: DE and HL, y in the high byte and x in the low one.
gr_ends:
                ld      bc,(GFX_X1)
                ld      de,(GFX_Y1)
                call    GR_SCALXY
                ld      d,e
                ld      e,c
                push    de
                ld      bc,(GFX_X2)
                ld      de,(GFX_Y2)
                call    GR_SCALXY
                ld      h,e
                ld      l,c
                pop     de
                ret

; The cursor on the dot DE, as gr_ends gives it. Clobbers AF, BC, DE, HL.
gr_map:
                ld      c,e
                ld      e,d
                ld      b,0
                ld      d,b
                jp      GR_MAPXYC

; The segment GFX_X1/Y1 - GFX_X2/Y2, both ends included, from its upper end down; at equal height from the second point.
; Over dots that are there already the colours depend on that. The longer side moves with every dot, the other one when the error,
; half the longer side at first, reaches it. Clobbers everything.
; Evidence: probes/basic/basic_probe_hrun.py.
gr_seg:
                call    gr_ends
                ld      a,d
                cp      h
                jr      c,gr_s_down
                ex      de,hl
gr_s_down:
                push    hl
                push    de
                call    gr_map
                pop     de
                pop     hl
                ld      a,h
                sub     d
                ld      b,a                 ; the height
                ld      c,1
                ld      a,l
                sub     e
                jr      nc,gr_s_right
                neg
                ld      c,$FF
gr_s_right:
                ld      h,a                 ; the width
                ld      l,b
                ld      a,c
                ld      (GFX_SX),a
                ld      a,h
                cp      l
                sbc     a,a                 ; $FF: higher than wide
                ld      (GFX_STEEP),a
                jr      z,gr_s_wide
                ld      a,h
                ld      h,l
                ld      l,a
gr_s_wide:                                  ; H = the longer side, L = the other one
                ld      b,h
                ld      c,h
                srl     c
gr_s_dot:
                call    GR_SETC
                ld      a,b
                or      a
                ret     z
                dec     b
                ld      a,(GFX_STEEP)
                or      a
                jr      nz,gr_s_steep
                call    gr_s_x
                call    gr_s_err
                call    c,GR_DOWNC
                jr      gr_s_dot
gr_s_steep:
                call    GR_DOWNC
                call    gr_s_err
                call    c,gr_s_x
                jr      gr_s_dot
gr_s_x:
                ld      a,(GFX_SX)
                rla
                jp      c,GR_LEFTC
                jp      GR_RIGHTC
; C-flag: the shorter side moves too.
gr_s_err:
                ld      a,c
                add     a,l
                jr      c,gr_s_less
                cp      h
                ld      c,a
                ccf
                ret     nc
gr_s_less:
                sub     h
                ld      c,a
                scf
                ret

; [,colour]: A = the character behind it.
gr_colour:
                ld      ix,p0_gfx_mode_gate
                call    p1cb
                ld      ix,p0_gfx_attr_fg
                jp      p1cb

; ===========================================================================
; CIRCLE (x,y),radius[,colour][,start][,end][,aspect]. HL = on the token.
;
; The radius r and the published cells: CNPNTS = r * .707107, the dots in an eighth of the circle. The dots are counted from the
; right, counterclockwise: 8 * CNPNTS go round. CSTCNT and CENCNT are the counts of the start and the end, $FFFF without an end; when
; the end comes first they change places and CPLOTF says so. A dot is set if its count is between them, or, with CPLOTF, if it is
; not; the two themselves always are. CLINEF: bit 0 and bit 7, a line from the centre at CSTCNT and CENCNT. ASPECT: the
; shorter axis in 256ths, x's if CSCLXY is not 0. CRCSUM: the error of the midpoint method. The centre is the last point.
; ===========================================================================
gr_circle:
                ei
                ld      ix,p0_coord_first
                call    p1cb
                call    ovf_skipsp
                cp      ','
                jp      nz,ls_trsyntax
                inc     hl
                ld      ix,p0_gfx_eval_int16
                call    p1cb
                res     7,d
                ld      (GXPOS),de          ; r
                push    hl
                ld      hl,DAC
                call    dbl_int
                ld      hl,gr_c_eighth
                call    ld_arg
                call    fp_mul
                call    flt_to_int16
                ld      (CNPNTS),de
                ld      hl,0
                ld      (CSTCNT),hl
                dec     hl
                ld      (CENCNT),hl
                xor     a
                ld      (CLINEF),a
                ld      (CPLOTF),a
                ld      hl,(ASPCT2)         ; the aspect of the screen's dots
                ld      a,h
                or      a
                jr      z,gr_c_asp
                ld      hl,(ASPCT1)
                ld      a,1
gr_c_asp:
                call    gr_c_setasp
                pop     hl
                call    gr_colour
                call    gr_c_arg
                jr      c,gr_c_end
                ld      a,1
                call    gr_c_angle
                ld      (CSTCNT),de
gr_c_end:
                call    gr_c_arg
                jr      c,gr_c_aspect
                ld      a,$80
                call    gr_c_angle
                ld      (CENCNT),de
gr_c_aspect:
                call    gr_c_arg
                jp      c,ls_trsyntax
                push    hl
                ld      a,(DAC)
                dec     a
                jp      m,ls_illegal        ; 0 or negative
                cp      64
                ld      a,0
                jr      c,gr_c_ratio
                call    math_steps          ; 1 or more: 1/aspect, for x
                db      M_ST+M_T,M_LD+K_ONE,M_DIV+M_T,0
                ld      a,1
gr_c_ratio:
                push    af
                ld      de,256
                call    gr_c_times
                pop     af
                ex      de,hl
                bit     0,h
                jr      z,gr_c_less
                xor     a                   ; exactly 1
gr_c_less:
                call    gr_c_setasp
                pop     hl
gr_c_go:
                push    hl
                ld      hl,(CSTCNT)
                ld      de,(CENCNT)
                ex      de,hl
                or      a
                sbc     hl,de
                jr      nc,gr_c_draw
                add     hl,de
                ld      (CSTCNT),hl
                ld      (CENCNT),de
                ld      a,(CLINEF)
                ld      b,a
                rlca
                rrc     b
                or      b
                ld      (CLINEF),a
                ld      a,$FF
                ld      (CPLOTF),a
gr_c_draw:
                ld      bc,(GXPOS)          ; y = r
                ld      hl,1
                or      a
                sbc     hl,bc
                ld      (CRCSUM),hl
                ld      de,0                ; x = 0
gr_c_step:
                ld      h,b
                ld      l,c
                or      a
                sbc     hl,de
                jp      m,ls_pop_exec       ; past the eighth
                push    bc
                push    de
                ; x dots along from each of the four axes: (y,-x), counted x
                ld      h,d
                ld      l,e
                call    gr_c_neg_de
                call    gr_c_four
                ; and x dots before the next axis: (x,-y), counted 2 * CNPNTS - x
                pop     bc
                pop     de
                push    de
                push    bc
                call    gr_c_neg_de
                ld      hl,(CNPNTS)
                add     hl,hl
                or      a
                sbc     hl,bc
                call    gr_c_four
                pop     de
                pop     bc
                ld      hl,(CRCSUM)
                bit     7,h
                push    af
                add     hl,de
                add     hl,de
                inc     hl
                inc     hl
                inc     hl
                pop     af
                jr      nz,gr_c_x
                dec     bc
                or      a
                sbc     hl,bc
                or      a
                sbc     hl,bc
gr_c_x:
                ld      (CRCSUM),hl
                inc     de
                jr      gr_c_step

; The dots (BC,DE), (DE,-BC), (-BC,-DE) and (-DE,BC) from the centre, HL = the count of the first; a quarter further each.
gr_c_four:
                ld      a,4
gr_c_quarter:
                push    af
                push    hl
                push    de
                push    bc
                call    gr_c_dot
                pop     de                  ; the old BC, to be negated
                pop     bc
                call    gr_c_neg_de
                pop     hl
                push    bc
                ld      bc,(CNPNTS)
                add     hl,bc
                add     hl,bc
                pop     bc
                pop     af
                dec     a
                jr      nz,gr_c_quarter
                ret
gr_c_neg_de:
                xor     a
                sub     e
                ld      e,a
                sbc     a,a
                sub     d
                ld      d,a
                ret

; The dot (BC,DE) from the centre with the count HL, if the arc has it. Clobbers everything.
gr_c_dot:
                push    de
                ld      a,(CLINEF)
                ld      de,(CSTCNT)
                or      a
                sbc     hl,de
                jr      z,gr_c_isend        ; bit 0: a line
                add     hl,de
                ld      de,(CENCNT)
                ccf                         ; C-flag: before the start
                jr      nc,gr_c_out
                or      a
                sbc     hl,de
                jr      z,gr_c_isend7
gr_c_out:                                   ; NC: outside
                sbc     a,a
                ld      hl,CPLOTF
                cp      (hl)
                pop     de
                ret     z
                xor     a
                jr      gr_c_place
gr_c_isend7:                                ; bit 7
                rlca
gr_c_isend:
                pop     de
                and     1
gr_c_place:                                 ; A = 1: a line from the centre
                push    af
                ld      a,(CSCLXY)
                or      a
                push    de
                jr      z,gr_c_keepx
                ld      d,b
                ld      e,c
                call    gr_c_scale
                ld      b,d
                ld      c,e
gr_c_keepx:
                pop     de
                ld      a,(CSCLXY)
                or      a
                call    z,gr_c_scale
                ld      hl,(GRPACX)
                add     hl,bc
                ld      b,h
                ld      c,l
                ld      hl,(GRPACY)
                add     hl,de
                ex      de,hl
                pop     af
                jr      nz,gr_c_line
                call    GR_SCALXY
                ret     nc
                call    GR_MAPXYC
                jp      GR_SETC
gr_c_line:
    IF DEFINED MSX2_BASIC
                ld      a,(SCRMOD)
                cp      5
                jr      c,gr_c_pixels
                ld      hl,(GRPACX)
                ld      (GXPOS),hl
                ld      hl,(GRPACY)
                ld      (GYPOS),hl
                ld      ix,$0085            ; DOGRPH, by EXTROM
                jp      $015F
gr_c_pixels:
    ENDIF
                ld      (GFX_X2),bc
                ld      (GFX_Y2),de
                ld      hl,(GRPACX)
                ld      (GFX_X1),hl
                ld      hl,(GRPACY)
                ld      (GFX_Y1),hl
                call    gr_ends
                ld      a,h
                cp      d
                jr      nc,gr_cl_low
                ex      de,hl
gr_cl_low:
                call    gr_pos              ; GXPOS, GYPOS: the lower end, at equal height the dot (evidence/circgrp1_probe.out)
                jp      gr_seg

; DE := DE * ASPECT / 256, rounded, with its sign. Keeps BC. Clobbers AF, HL.
gr_c_scale:
                ld      a,(ASPECT+1)
                or      a
                ret     nz                  ; 256
                bit     7,d
                jr      z,gr_c_mag
                call    gr_c_neg_de
                call    gr_c_mag
                jp      gr_c_neg_de
gr_c_mag:
                push    bc
                ld      a,(ASPECT)
                ld      hl,0
                ld      c,l                 ; C:HL = the product
                ld      b,8
gr_c_mbit:
                add     hl,hl
                rl      c
                add     a,a
                jr      nc,gr_c_mskip
                add     hl,de
                jr      nc,gr_c_mskip
                inc     c
gr_c_mskip:
                djnz    gr_c_mbit
                ld      e,128
                ld      d,b
                add     hl,de
                ld      a,c
                adc     a,b
                ld      e,h
                ld      d,a
                pop     bc
                ret

; ASPECT := HL, CSCLXY := A.
gr_c_setasp:
                ld      (ASPECT),hl
                ld      (CSCLXY),a
                ret

; The next argument. At the end of the statement: straight on to the drawing. C-flag: left out. Else DAC = its value, a double.
gr_c_arg:
                call    ovf_skipsp
                or      a
                jr      z,gr_c_last
                cp      COLON
                jr      z,gr_c_last
                cp      ','
                jp      nz,ls_trsyntax
                inc     hl
                call    ovf_skipsp
                cp      ','
                scf
                ret     z
                or      a
                jp      z,scr_missing
                cp      COLON
                jp      z,scr_missing
                ld      ix,p0_eval
                call    p1cb
                push    hl
                call    dac_dbl
                pop     hl
                or      a
                ret
gr_c_last:
                pop     de
                jp      gr_c_go

; DE = the count of the angle in DAC: |angle| * .159155, cut off at six digits, * 8 * CNPNTS. A = CLINEF's bit for a negative one.
gr_c_angle:
                push    hl
                ld      hl,DAC
                bit     7,(hl)
                jr      z,gr_ca_pos
                res     7,(hl)
                ld      hl,CLINEF
                or      (hl)
                ld      (hl),a
gr_ca_pos:
                ld      hl,gr_ca_max
                call    ld_arg
                call    fp_cmp
                dec     a
                jp      nz,ls_illegal       ; more than 2 pi
                call    dac_sng
                call    dac_dbl
                ld      hl,gr_ca_turn
                call    ld_arg
                call    fp_mul
                ld      hl,0
                ld      (DAC+4),hl
                ld      (DAC+6),hl
                ld      hl,(CNPNTS)
                add     hl,hl
                add     hl,hl
                add     hl,hl
                ex      de,hl
                call    gr_c_times
                pop     hl
                ret
gr_ca_max:      db      $41,$62,$83,$24,$50,0,0,0           ; 6.283245
gr_c_eighth:    db      $40,$70,$71,$07,0,0,0,0             ; .707107
gr_ca_turn:     db      $40,$15,$91,$55,0,0,0,0             ; 1 / (2 pi)

; DE := DE * DAC, cut off.
gr_c_times:
                ld      hl,ARG
                call    dbl_int
                call    fp_mul
                jp      flt_to_int16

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
