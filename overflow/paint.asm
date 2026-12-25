; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; CLEAN-ROOM: own code, from black-box measurements: evidence/paintorder_probe.out (which published BIOS calls the references make
; for PAINT, with which registers, and what the published work-area cells hold at each). No disassembly.
;
; paint.asm -- PAINT in SCREEN 2 to 4, in our overflow ROM's page 1 (entered as overflow/grstmt.asm's statements). It looks at the screen with the
; BIOS's SCANR and SCANL only, a stretch of a row at a time, in the references' order: up first, a stretch that is wider than the one
; it came from goes back the other way at once, and what is left to look at waits on the stack.
;
; A stretch on the stack is 6 bytes: its first pixel (CLOC), the way to go (as PDIREC) and CMASK, its length.
; The published cells: PDIREC, bit 7 up, else down, 0 behind the last stretch; CSAVEA, CSAVEM and MOVCNT, the stretch just painted;
; SKPCNT, what SCANR left of the length it was given; LFPROG and RTPROG, not 0 when SCANL and SCANR met another colour than the
; paint; LOHADR, LOHMSK, LOHCNT and LOHDIR, the part that sticks out to the left, LOHDIR 0 without one.
; Evidence: evidence/paintorder_probe.py.

PAINT_TUPC         equ     $0105
PAINT_TDOWNC       equ     $010B
PAINT_PNTINI       equ     $0129
PAINT_SCANR        equ     $012C
PAINT_SCANL        equ     $012F

; PAINT [STEP](x,y)[,[colour][,border]]. HL = on the token.
gr_paint:
                ei
                inc     hl
                ld      ix,p0_coord_first
                call    p1cb
                call    gr_colour
                cp      ','
                jr      z,paint_border
                ld      ix,p0_end_or_syntax
                call    p1cb
                ld      a,(ATRBYT)
                jr      paint_start
paint_border:
                call    p0_chrgtr
                jp      z,scr_missing
                cp      ','
                jp      z,ls_trsyntax
                ld      ix,p0_eval_byte_arg
                call    p1cb
paint_start:
                push    hl
                ld      hl,ls_pop_exec
                push    hl
                call    PAINT_PNTINI        ; SCREEN 2 and 4: the border is the paint, whatever is given
                jp      c,ls_illegal
                ld      bc,(GXPOS)
                ld      de,(GYPOS)
                call    GR_SCALXY
                jp      nc,ls_illegal
                call    GR_MAPXYC
                ld      de,1
                ld      b,d
                call    paint_scanr
                ret     z                   ; on the border
                call    paint_left
                ld      h,0
                push    hl
                push    hl                  ; behind the last stretch: the way to go is 0
                push    hl
                ld      a,$40
                call    paint_hold          ; down, after everything above
                ld      a,$C0
                call    paint_hold
                jr      paint_pop

; The part that sticks out to the left, or else the last one on the stack.
paint_loh:
                ld      a,(LOHDIR)
                or      a
                jr      z,paint_pop
                ld      (PDIREC),a
                ld      hl,(LOHADR)
                ld      de,(LOHCNT)
                ld      a,(LOHMSK)
                jr      paint_go

; The next stretch from the stack.
paint_pop:
                pop     hl
                pop     bc
                pop     de
                ld      a,b
                ld      (PDIREC),a
                or      a
                ret     z
                ld      a,c
; DE pixels to look at next to the ones from HL, A on, the way PDIREC says.
paint_go:
                call    GR_STOREC
                ld      a,(PDIREC)
                rla
                ld      hl,paint_there
                push    hl
                jp      c,PAINT_TUPC
                jp      PAINT_TDOWNC
paint_there:
                jr      c,paint_pop         ; the edge of the screen
                ld      b,0
                call    paint_scanr
                jr      z,paint_pop
                ex      de,hl
                or      a
                sbc     hl,de
                push    hl                  ; what is behind the run, below 0 when the run is longer
                xor     a
                ld      (LOHDIR),a
                call    paint_left
                ld      hl,-2
                add     hl,de
                jr      nc,paint_row        ; one pixel to the left is behind the border's corner: not back for it
                ld      (LOHCNT),de
                ld      hl,(CSAVEA)
                ld      (LOHADR),hl
                ld      a,(CSAVEM)
                ld      (LOHMSK),a
                ld      a,(PDIREC)
                cpl
                ld      (LOHDIR),a
paint_row:
                pop     de
                bit     7,d
                jr      nz,paint_wide
                call    paint_keep
                ld      a,d
                or      e
                jr      z,paint_loh
                ld      b,1                 ; the rest of the row's stretch
                call    paint_scanr
                jr      z,paint_loh
                ex      de,hl
                or      a
                sbc     hl,de
                push    hl
                xor     a
                ld      (LFPROG),a
                jr      paint_row
paint_wide:
                call    paint_keep
                ld      a,e
                cpl
                ld      e,a
                inc     d                   ; DE = the pixels beyond, less the one next to it
                or      a
                jp      z,paint_loh
                push    de                  ; those go back the other way
                ld      b,e
paint_w_left:
                call    GR_LEFTC
                djnz    paint_w_left
                call    GR_FETCHC
                ld      c,a
                ld      a,(PDIREC)
                cpl
                ld      b,a
                push    bc
                push    hl
                call    paint_room
                jp      paint_loh

; SCANR, B and DE as it takes them. Out: as SCANR; Z: no run.
paint_scanr:
                call    PAINT_SCANR
                ld      (SKPCNT),de
                ld      (MOVCNT),hl
                ld      a,c
                ld      (RTPROG),a
                ld      a,h
                or      l
                ret

; Behind SCANR: SCANL from the run's first pixel. CSAVEA, CSAVEM, MOVCNT := the whole stretch, DE = its pixels left of the run.
paint_left:
                call    GR_FETCHC
                push    hl
                push    af
                ld      hl,(CSAVEA)
                ld      a,(CSAVEM)
                call    GR_STOREC
                call    PAINT_SCANL
                ld      a,c
                ld      (LFPROG),a
                ex      de,hl
                call    GR_FETCHC
                ld      (CSAVEA),hl
                ld      (CSAVEM),a
                pop     af
                pop     hl
                call    GR_STOREC
                ld      hl,(MOVCNT)
                add     hl,de
                ld      (MOVCNT),hl
                ret

; The stretch goes on the stack, to go on the same way; not one that had the colour already. paint_hold: always, the way A.
; DE kept.
paint_keep:
                ld      a,(LFPROG)
                ld      b,a
                ld      a,(RTPROG)
                or      b
                ret     z
                ld      a,(PDIREC)
paint_hold:
                ld      b,a
                ld      a,(CSAVEM)
                ld      c,a
                pop     ix
                ld      hl,(MOVCNT)
                push    hl
                push    bc
                ld      hl,(CSAVEA)
                push    hl
                push    ix
; Out of memory when the stack comes within PAINT_ROOM of the arrays: at the free memory where the VG-8020 gives it. BC lost.
; Evidence: evidence/paintmem_probe.py.
PAINT_ROOM      equ     104
paint_room:
                ld      hl,(STREND)
                ld      bc,PAINT_ROOM
                add     hl,bc
                sbc     hl,sp
                ret     c
                ld      a,7
                jp      ls_raise
