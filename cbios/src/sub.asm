; C-BIOS subrom file...
;
; Copyright (c) 2002-2005 BouKiCHi.  All rights reserved.
; Copyright (c) 2004-2005 Maarten ter Huurne.  All rights reserved.
; Copyright (c) 2004-2005 Albert Beevendorp.  All rights reserved.
; Copyright (c) 2004 Manuel Bilderbeek.  All rights reserved.
; Copyright (c) 2004 Joost Yervante Damad.  All rights reserved.
; Copyright (c) 2004-2005 Jussi Pitkänen.  All rights reserved.
;
; Redistribution and use in source and binary forms, with or without
; modification, are permitted provided that the following conditions
; are met:
; 1. Redistributions of source code must retain the above copyright
;    notice, this list of conditions and the following disclaimer.
; 2. Redistributions in binary form must reproduce the above copyright
;    notice, this list of conditions and the following disclaimer in the
;    documentation and/or other materials provided with the distribution.
;
; THIS SOFTWARE IS PROVIDED BY THE AUTHOR ``AS IS'' AND ANY EXPRESS OR
; IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES
; OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED.
; IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY DIRECT, INDIRECT,
; INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT
; NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
; DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
; THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
; (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF
; THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
;

                include "hardware.asm"

; sub_msx2+.asm and sub_msxtr.asm define SUB_MSX2P and include this file.
        IF DEFINED SUB_MSX2P
VDP:            equ     V9958
        ELSE
VDP:            equ     V9938
        ENDIF
COMPILE_FONT:   equ     YES
CALL_SUB:       equ     NO
MODEL_MSX:      equ     MODEL_SUBROM

                include "systemvars.asm"
                include "hooks.asm"

                org     $0000
                db      "CD"
                dw      0               ; Initialisation routine.
                dw      0               ; Statement handler.
                dw      0               ; Device handler.
; $0008
                ds      $0008 - $,$C9

; $0010 CHRGTR
                ds      $0010 - $,0
                ; Simple implementation
                ld      a,(hl)
                or      a
                ret
; $0014 WRSLT
                ds      $0014 - $,0
                ret

; $0018
                ds      $0018 - $,0
                ret

; $001C CALSLT
                ds      $001C - $,0
                ret

; $0020 DCOMPR
                ds      $0020 - $,0
                ld      a,h
                sub     d
                ret     nz
                ld      a,l
                sub     e
                ret

; $0028
                ds      $0028 - $,0
                ret

; $0030 CALLF
                ds      $0030 - $,0
                ret

; $0038 Handler for maskable interrupt.
                ds      $0038 - $,$C9
                push    af
                push    bc
                push    de
                push    hl
                ex      af,af'
                exx
                push    af
                push    bc
                push    de
                push    hl
                push    ix
                push    iy
                ld      ix,$38
                ld      iy,($fcc0)
                call    calslt
                pop     iy
                pop     ix
                pop     hl
                pop     de
                pop     bc
                pop     af
                ex      af,af'
                exx
                pop     hl
                pop     de
                pop     bc
                pop     af
                reti

; $0066 Handler for non-maskable interrupt (not used on MSX).
                ds      $0066 - $,$C9
                call    H_NMI
                retn

; $0069 PAINT   (BASIC)
; $006D PSET    (BASIC)
; $0071 ATRSCN  (BASIC)
; $0075 GLINE   (BASIC)
; $0079 DOBOXF  (BASIC)
; $0081 BOXLIN  (BASIC)

; $0085 DOGRPH  Draws a line
                ds      $0085 - $,$C9
                ei
                jp      dogrph

; $0089 GRPPRT
                ds      $0089 - $,$C9
                ei
                jp      grpprt_sub

; $008D SCALXY
                ds      $008D - $,$C9
                ei
                jp      scalxy_sub

; $0091 MAPXYC
                ds      $0091 - $,$C9
                ei
                jp      mapxyc

; $0095 READC
                ds      $0095 - $,$C9
                ei
                jp      readc_sub

; $0099 SETATR
                ds      $0099 - $,$C9
                ei
                jp      setatr_sub

; $009D SETC
                ds      $009D - $,$C9
                ei
                jp      setc_sub

; $00A1 TRIGHT
                ds      $00A1 - $,$C9
                ei
                jp      tright

; $00A5 RIGHTC
                ds      $00A5 - $,$C9
                ei
                jp      rightc

; $00A9 TLEFTC
                ds      $00A9 - $,$C9
                ei
                jp      tleftc

; $00AD LEFTC
                ds      $00AD - $,$C9
                ei
                jp      leftc

; $00B1 TDOWNC
                ds      $00B1 - $,$C9
                ei
                jp      tdownc

; $00B5 DOWNC
                ds      $00B5 - $,$C9
                ei
                jp      downc

; $00B9 TUPC
                ds      $00B9 - $,$C9
                ei
                jp      tupc

; $00BD UPC
                ds      $00BD - $,$C9
                ei
                jp      upc

; $00C1 SCANR
                ds      $00C1 - $,$C9
                ei
                jp      scanr_sub

; $00C5 SCANL
                ds      $00C5 - $,$C9
                ei
                jp      scanl_sub

; $00C9 NVBXLN
                ds      $00C9 - $,$C9
                ei
                jp      nvbxln

; $00CD NVBXFL
                ds      $00CD - $,$C9
                ei
                jp      nvbxfl

; $00D1 CHGMOD Set screen mode.
                ds      $00D1 - $,$C9
                jp      chgmod_entry

; $00D5 INITXT Set VDP for 40x24 text mode (SCREEN0).
                ds      $00D5 - $,$C9
                jp      initxt_entry

; $00D9 INIT32 Set VDP for 32x24 text mode (SCREEN1).
                ds      $00D9 - $,$C9
                jp      init32_entry

; $00DD INIGRP Set VDP for graphics mode (SCREEN2).
                ds      $00DD - $,$C9
                jp      inigrp_entry

; $00E1 INIMLT Set VDP for multicolour mode (SCREEN3).
                ds      $00E1 - $,$C9
                jp      inimlt_entry

; $00E5 SETTXT Set VDP for 40x24 text mode (SCREEN0).
                ds      $00E5 - $,$C9
                ei
                jp      settxt

; $00E9 SETT32 Set VDP for 32x24 text mode (SCREEN1).
                ds      $00E9 - $,$C9
                ei
                jp      sett32

; $00ED SETGRP Set VDP for graphics mode (SCREEN2).
                ds      $00ED - $,$C9
                ei
                jp      setgrp

; $00F1 SETMLT Set VDP for multicolour mode (SCREEN3).
                ds      $00F1 - $,$C9
                ei
                jp      setmlt

; $00F5 CLRSPR Clear sprites.
                ds      $00F5 - $,$C9
                ei
                jp      clrspr

; $00F9 CALPAT Returns address of sprite pattern-table.
                ds      $00F9 - $,$C9
                ei
                jp      calpat

; $00FD CALATR Returns address of sprite attribute-table.
                ds      $00FD - $,$C9
                ei
                jp      calatr

; $0101 GSPSIZ Returns current sprite-size.
                ds      $0101 - $,$C9
                ei
                jp      gspsiz

; $0105 GETPAT
                ds      $0105 - $,$C9
                ei
                jp      getpat

; $0109 WRTVRM
                ds      $0109 - $,$C9
                ei
                jp      nwrvrm                  ; call 16 bit version

; $010D RDVRM
                ds      $010D - $,$C9
                ei
                jp      nrdvrm                  ; call 16 bit version

; $0111 CHGCLR Change colours.
                ds      $0111 - $,$C9
                ei
                jp      chgclr

; $0115 CLS
                ds      $0115 - $,$C9
                jp      cls_sub

; $0119 CLRTXT
                ds      $0119 - $,$C9
                jp      clrtxt

; $011D DSPFNK
                ds      $011D - $,$C9
                ei
                jp      dspfnk

; $0121 DELLNO
                ds      $0121 - $,$C9
                jp      dellno

; $0125 INSLNO
                ds      $0125 - $,$C9
                jp      inslno

; $0129 PUTVRM
                ds      $0129 - $,$C9
                jp      putvrm

; $012D WRTVDP Write to VDP register.
                ds      $012D - $,$C9
                ei
                jp      wrtvdp

; $0131 VDPSTA Read VDP status register.
                ds      $0131 - $,$C9
                ei
                jp      vdpsta_sub


; $0135 KYKLOK
                ds      $0135 - $,$C9
                jp      kyklok

; $0139 PUTCHR
                ds      $0139 - $,$C9
                jp      putchr

; $013D SETPAG Switches display page.
                ds      $013D - $,$C9
                ei
                jp      setpag

; $0141 INIPLT
                ds      $0141 - $,$C9
                ei
                jp      iniplt

; $0145 RSTPLT
                ds      $0145 - $,$C9
                ei
                jp      rstplt

; $0149 GETPLT
                ds      $0149 - $,$C9
                ei
                jp      getplt

; $014D SETPLT
                ds      $014D - $,$C9
                ei
                jp      setplt

; $0151 PUTSPRT (BASIC)
; $0155 COLOR   (BASIC)
; $0159 SCREEN  (BASIC)
; $015D WIDTHS  (BASIC)
; $0161 VDP     (BASIC)
; $0165 VDPF    (BASIC)
; $0169 BASE    (BASIC)
; $016D BASEF   (BASIC)
; $0171 VPOKE   (BASIC)
; $0175 VPEEK   (BASIC)
; $0179 SETS    (BASIC)

; $017D BEEP
                ds      $017D - $,$C9
                jp      beep

; $0181 PROMPT
                ds      $0181 - $,$C9
                ei
                jp      prompt

; $0185 SDFSCR Restore screen parameters from RTC
                ds      $0185 - $,$C9
                jp      sdfscr

; $0189 SETSCR Restore screen parameters from RTC and print welcome message
                ds      $0189 - $,$C9
                ei
                jp      setscr

; $018D SCOPY   (BASIC)

; $0191 BLTVV Copy from VRAM to VRAM
                ds      $0191 - $,$C9
                ei
                jp      bltvv

; $0195 BLTVM Copy from Memory to VRAM
                ds      $0195 - $,$C9
                ei
                jp      bltvm

; $0199 BLTMV Copy from VRAM to Memory
                ds      $0199 - $,$C9
                ei
                jp      bltmv

; $019D BLTVD Copy from Diskfile to VRAM
                ds      $019D - $,$C9
                ei
                jp      bltvd

; $01A1 BLTDV Copy from VRAM to Diskfile
                ds      $01A1 - $,$C9
                ei
                jp      bltdv

; $01A5 BLTMD Copy from Diskfile to Memory
                ds      $01A5 - $,$C9
                ei
                jp      bltmd

; $01A9 BLTDM Copy from Memory to Diskfile
                ds      $01A9 - $,$C9
                ei
                jp      bltdm

; $01AD NEWPAD
                ds      $01AD - $,$C9
                ei
                jp      newpad

; $01B1 GETPUT  (BASIC)

; $01B5 CHGMDP Set screen mode, initialise palette.
                ds      $01B5 - $,$C9
                ei
                jp      chgmdp

; $01BD KNJPRT
                ds      $01BD - $,$C9
                ei
                jp      knjprt

; $01F5 REDCLK
                ds      $01F5 - $,$C9
                ei
                jp      redclk

; $01F9 WRTCLK
                ds      $01F9 - $,$C9
                ei
                jp      wrtclk

; End of entry points, catch non-implemented calls.
                ds      $0200 - $,$C9

                include "util.asm"
                include "debug.asm"
                include "slot.asm"
                include "fontload.asm"
                include "video_sub.asm"
                include "video_shared.asm"

;-------------------------------------
; $0085 DOGRPH
; Function : Draws a line from (BC,DE) to (GXPOS,GYPOS) by one VDP LINE
;            command, in every screen mode
; Input    : BC, DE       - X and Y of one end
;            GXPOS, GYPOS - X and Y of the other end
;            ATRBYT       - colour
;            LOGOPR       - logical operation (the low four bits)
; Output   : A - the command byte
; Registers: AF
; Remark   : Both ends are first scaled and clipped as SCALXY does. The line
;            runs down, from the end with the smaller Y; when the Ys are
;            equal, from (GXPOS,GYPOS). Returns while the VDP is drawing.
dogrph:
        IF VDP = V9958
                call    yae_draw
        ENDIF
                push    hl
                push    de
                push    bc
                call    scalxy_sub
                push    bc              ; X of the one end
                push    de              ; its Y
                ld      bc,(GXPOS)
                ld      de,(GYPOS)
                call    scalxy_sub      ; BC, E = the other end
                pop     hl
                ld      a,l
                pop     hl              ; HL, A = the one end
                cp      e
                jr      c,dogrph_start
                ld      d,a             ; not above the other: swap them
                ld      a,e
                ld      e,d
                push    hl
                ld      h,b
                ld      l,c
                pop     bc
dogrph_start:                           ; from (HL,A) down to (BC,E)
                ld      d,a
                ld      a,e
                sub     d
                ld      e,a             ; E = the Y distance
                push    hl
                and     a
                sbc     hl,bc
                ld      a,0             ; ARG: to the right
                jr      z,dogrph_major
                ld      a,4             ; ARG: DIX, to the left
                jr      nc,dogrph_major
                pop     hl
                push    hl
                ld      a,c             ; to the right: the other difference
                sub     l
                ld      l,a
                ld      a,b
                sbc     a,h
                ld      h,a
                xor     a
dogrph_major:                           ; HL = the X distance
                ld      b,a
                inc     h
                dec     h
                jr      nz,dogrph_draw
                ld      a,e
                cp      l
                jr      c,dogrph_draw
                ld      e,l             ; Y is the longer, or as long
                ld      l,a
                inc     b               ; ARG: MAJ
dogrph_draw:                            ; HL = the long side, E = the short
                call    wait_ce
                di
                ld      a,36
                out     (VDP_ADDR),a
                ld      a,$80 + 17
                out     (VDP_ADDR),a
                ld      c,VDP_REGS      ; R#36 and up
                ex      (sp),hl
                out     (c),l           ; DX
                out     (c),h
                out     (c),d           ; DY
                ld      a,(ACPAGE)
                out     (c),a
                pop     hl
                out     (c),l           ; NX
                out     (c),h
                out     (c),e           ; NY
                xor     a
                out     (c),a
                ld      a,(ATRBYT)
                out     (c),a           ; CLR
                out     (c),b           ; ARG
                ld      a,(LOGOPR)
                and     $0F
                or      $70             ; LINE
                out     (c),a
                ei
                pop     bc
                pop     de
                pop     hl
                ret

;-------------------------------------
; $008D SCALXY
; Function : Clips a coordinate to the screen, as SCALXY in the main ROM, but
;            SCREEN 2 and 4 are scaled to the multicolour grid as SCREEN 3 is
; Input    : BC - X, DE - Y
; Output   : BC, DE - clipped; A = $80 and C-flag set if nothing was clipped,
;            else A = 0 and C-flag clear
; Registers: AF, BC, DE
scalxy_sub:
                call    scalxy
                push    af
                ld      a,(SCRMOD)
                cp      2
                jr      z,scalxy_sub_div
                cp      4
                jr      z,scalxy_sub_div
                pop     af
                ret
scalxy_sub_div:
                pop     af
                rlca                    ; the shifts leave S, Z and P/V
                srl     c
                srl     c
                srl     e
                srl     e
                rrca
                ret

;------------------------------
; $0089 GRPPRT
; Function:  Places a character on graphic screen, as an 8 x 8 cell at the
;            graphics accumulator, and moves that on
; Input:     A  - Character; 1 announces a graphic character, 13 starts a new
;                 line, the other codes below 32 do nothing
;            GRPACX, GRPACY for the position
;            FORCLR, BAKCLR for the colours
;            LOGOPR for logical operator
; Output:    ATRBYT = FORCLR if a character was printed
; Registers: F, IX
; Remark:    The cell ends at the right edge and at line 211. From an
;            accumulator outside the screen nothing is drawn or moved on. In
;            SCREEN 2-4 nothing is drawn. Interrupts are on afterwards.
grpprt_sub:
                push    hl
                push    de
                push    bc
                push    af

                push    iy
                ld      iy,(EXPTBL-1)
                ld      ix,$00AB        ; CNVCHR in the main ROM
                call    calslt
                pop     iy
                jr      nc,grpsub_done  ; the 1 before a graphic character
                jr      nz,grpsub_char  ; a graphic character
                cp      13
                jr      z,grpsub_line
                cp      32
                jr      c,grpsub_done
grpsub_char:
                call    getpat
                ld      a,(FORCLR)
                ld      (ATRBYT),a

                call    grpsub_lines
                jr      c,grpsub_done
                call    screen_width
                ld      hl,(GRPACX)
                and     a
                sbc     hl,de
                jr      nc,grpsub_done
                ld      a,(SCRMOD)
                cp      5
                jr      c,grpsub_drawn
                ld      hl,(GRPACX)     ; the graphics cursor goes along
                ld      (CLOC),hl
                ld      a,(GRPACY)
                ld      (CMASK),a
                call    grpsub_draw
grpsub_drawn:

                ld      hl,(GRPACX)
                ld      bc,8
                add     hl,bc
                ld      (GRPACX),hl
                call    screen_width
                and     a
                sbc     hl,de
                jr      c,grpsub_done
grpsub_line:
                call    grpsub_newline
grpsub_done:
                pop     af
                pop     bc
                pop     de
                pop     hl
                ei
                ret

; The accumulator to the start of the next cell line, or of the first
; Registers: AF, DE, HL
grpsub_newline:
                ld      hl,0
                ld      (GRPACX),hl
                ld      hl,(GRPACY)
                ld      de,8
                add     hl,de
                ld      de,212
                and     a
                sbc     hl,de
                add     hl,de
                jr      c,grpsub_down
                ld      hl,0
grpsub_down:
                ld      (GRPACY),hl
                ret

; B = the lines of a cell at GRPACY that are on the screen; C-flag set if none
; Registers: AF, B, DE, HL
grpsub_lines:
                ld      hl,(GRPACY)
                ld      de,212
                and     a
                sbc     hl,de
                ccf
                ret     c
                ld      a,l
                neg                     ; the lines left above 212, or more
                inc     h
                jr      nz,grpsub_whole ; than 255 of them
                cp      8
                jr      c,grpsub_part
grpsub_whole:
                ld      a,8
grpsub_part:
                ld      b,a
                and     a
                ret

; Draws the first B lines of the pattern in PATWRK.
; Registers: AF, BC, DE, HL
; Remark   : At the right edge the VDP goes on with the next line while the
;            pattern's own line is not finished, so a clipped character's
;            lines run into each other, as on the MSX2s measured.
grpsub_draw:
        IF VDP = V9958
                call    yae_draw
        ENDIF
grpsub_cell:
                ld      hl,(GRPACX)
                ld      (DX),hl
                ld      a,(ACPAGE)
                ld      hl,(GRPACY)
                ld      h,a
                ld      (DY),hl
                ld      hl,8
                ld      (NX),hl
                ld      l,b
                ld      (NY),hl
                xor     a
                ld      (ARG_),a
                ld      hl,PATWRK
                ld      d,(hl)
                call    grpsub_dot
                ld      (CDUMMY),a      ; the first pixel goes with the command
                push    bc
                push    hl
                call    exec_cmd
                ld      a,(LOGOPR)
                and     15
                or      $B0             ; LMMC
                out     (c),a
                ld      a,128 + 44
                out     (VDP_ADDR),a
                ld      a,128 + 17
                out     (VDP_ADDR),a
                ei
                pop     hl
                pop     bc
                ld      a,(ATRBYT)
                ld      c,a
                ld      e,8
                jr      grpsub_sent
grpsub_row:
                ld      d,(hl)
                ld      e,8
grpsub_pixel:
                rlc     d               ; as grpsub_dot, faster
                ld      a,(BAKCLR)
                jr      nc,grpsub_out
                ld      a,c
grpsub_out:
                out     (VDP_REGS),a
grpsub_sent:
                dec     e
                jr      nz,grpsub_pixel
                inc     hl
                djnz    grpsub_row
                ret

; A = the colour of the next pixel of the pattern line D
; Registers: AF, D
grpsub_dot:
                rlc     d
                ld      a,(ATRBYT)
                ret     c
                ld      a,(BAKCLR)
                ret

; DE = the pixels of a line: 512 in SCREEN 6 and 7, else 256
; Registers: AF, DE
screen_width:
                ld      de,256
                ld      a,(SCRMOD)
                and     6
                cp      6
                ret     nz
                inc     d
                ret

;-------------------------------------
; $0091 MAPXYC
; Function : Places the graphics cursor at a coordinate, as MAPXYC in the
;            main ROM, but SCREEN 2 and 4 are handled as SCREEN 3
; Input    : BC - X, DE - Y
; Output   : CLOC, CMASK, HL, A: see MAPXYC in the main ROM
; Registers: AF, HL
mapxyc:
                ld      a,(SCRMOD)
                cp      5
                jp      nc,mapxy_bitmap
                jp      mapxy_sc3

;-------------------------------------
; $011D DSPFNK
; Function : Turns the function key line on (CNSDFG := $FF) and, in SCREEN 0
;            and 1, draws it on row CRTCNT, in the text width's span: the
;            labels of keys 1-5, or 6-10 while SHIFT is down (FNKSWI := 1 or
;            0), each in a slot of (LINLEN + 1) / 5 cells and cut to one cell
;            less
; Registers: AF, BC, DE, IX. Returns with interrupts on
; Remark   : A label's $01 makes the next character of $40-$5F a graphic
;            one; control codes show as spaces. With the cursor on the key
;            line's row, the rows above it first scroll up one, and the
;            cursor with them. SCREEN 2 and up: only CNSDFG is set.
dspfnk:
                ld      a,$FF
                ld      (CNSDFG),a
                ld      a,(SCRMOD)
                cp      2
                jr      nc,dspfnk_ei
                push    hl
                ld      hl,CSRY
                ld      a,(CRTCNT)
                cp      (hl)
                jr      nz,dspfnk_row
                dec     (hl)
                ld      l,1             ; the text rows scroll up one
                call    dellno
dspfnk_row:
                ld      a,(CRTCNT)
                dec     a
                call    line_addr
                push    hl
                call    nsetwr
                ld      a,(LINLEN)
                ld      b,a
                ld      a,' '
dspfnk_blank:
                out     (VDP_DATA),a
                nop
                djnz    dspfnk_blank
                pop     hl
                call    nsetwr
                xor     a
                ld      (GRPHED),a      ; the key line ends a graphic header
                call    dspfnk_labels
                pop     hl
dspfnk_ei:
                ei
                ret

dspfnk_labels:
                ld      a,(LINLEN)
                inc     a
                ld      b,-1
dspfnk_slot:
                inc     b
                sub     5
                jr      nc,dspfnk_slot  ; B = the slot
                inc     b
                dec     b
                ret     z               ; LINLEN 1-3: no room for labels
                ld      de,FNKSTR
                ld      a,(NEWKEY+6)
                and     1               ; 0: SHIFT is down
                ld      (FNKSWI),a
                jr      nz,dspfnk_keys
                ld      de,FNKSTR+5*16
dspfnk_keys:
                ld      c,5
dspfnk_key:
                push    bc
                push    de
                jr      dspfnk_first    ; a label shows in slot - 1 cells
dspfnk_char:
                ld      a,(de)
                or      a
                jr      z,dspfnk_pad    ; the label's end: spaces after it
                inc     de
                cp      $20
                jr      nc,dspfnk_put
                dec     a
                jr      nz,dspfnk_pad   ; a control code shows as a space
                ld      a,(de)          ; $01: a graphic character
                or      a
                jr      z,dspfnk_pad
                inc     de
                sub     $40
                cp      $20
                jr      c,dspfnk_put    ; $40-$5F: $00-$1F
                add     a,$40           ; any other: itself
                db      $21             ; LD HL,nn: skips the LD A,' '
dspfnk_pad:
                ld      a,' '
dspfnk_put:
                out     (VDP_DATA),a
dspfnk_first:
                djnz    dspfnk_char
                pop     de
                pop     bc
                inc     de
                ld      a,e
                or      $0F
                ld      e,a             ; the next label: FNKSTR's start
                                        ; addresses all end in $F
                dec     c
                ret     z
                ld      a,' '           ; the slot's last cell
                out     (VDP_DATA),a
                jr      dspfnk_key

;-------------------------------------
; $00A1 TRIGHT
; Function : Moves the graphics cursor one multicolour cell half to the right,
;            stopping at the right edge of a 256-byte row. The same in every
;            screen mode (SCRMOD is not read).
; Input    : CLOC, CMASK
; Output   : CMASK bit 7 set: CMASK = $0F, CLOC kept.
;            Otherwise, when CLOC's low byte is $F8 or more: the stop, CLOC and
;            CMASK kept, A = $F8, C-flag set.
;            Otherwise CLOC + 8, CMASK = $F0.
;            On a move A = CMASK and F = the flags of "and a", C-flag clear.
; Registers: AF
tright:
                ld      a,(CMASK)
                add     a,a
                ld      a,$0F
                jr      c,tright_set
                ld      a,(CLOC)
                and     $F8
                cp      $F8
                scf
                ret     z
                ld      a,(CLOC)
                add     a,8
                ld      (CLOC),a
                ld      a,$F0
tright_set:
                ld      (CMASK),a
                and     a
                ret

;-------------------------------------
; $00A9 TLEFTC
; Function : Moves the graphics cursor one step to the left, stopping at the
;            left edge.
; Input    : CLOC, CMASK, SCRMOD
; Output   : SCREEN 5 and up: CLOC is the X. CLOC 0 is the stop (A = $FF,
;            C-flag set); otherwise CLOC - 1, CMASK kept, A = the new CLOC's
;            high byte and F = the flags of "or a".
;            Lower modes, the multicolour step: CMASK bit 7 clear gives
;            CMASK = $F0, CLOC kept; bit 7 set gives CLOC - 8 and CMASK = $0F,
;            or the stop (A = 0, C-flag set) when CLOC's low byte is below 8.
;            On a multicolour move A = CMASK and F = the flags of "and a".
;            Every move clears the C-flag.
; Registers: AF
tleftc:
                ld      a,(SCRMOD)
                cp      5
                jr      c,tleftc_cell
                push    hl
                ld      hl,(CLOC)
                ld      a,h
                or      l
                jr      z,tleftc_xstop
                dec     hl
                ld      (CLOC),hl
                ld      a,h
                pop     hl
                or      a
                ret
tleftc_xstop:
                pop     hl
                dec     a
                or      a
                scf
                ret
tleftc_cell:
                ld      a,(CMASK)
                add     a,a
                ld      a,$F0
                jr      nc,tright_set
                ld      a,(CLOC)
                cp      8
                jr      c,tleftc_cstop
                sub     8
                ld      (CLOC),a
                ld      a,$0F
                jr      tright_set
tleftc_cstop:
                xor     a
                scf
                ret

;-------------------------------------
; $00C1 SCANR
; Function : PAINT's scan to the right along the graphics cursor's row: skips
;            pixels of the border colour (BRDATR), then paints the run of
;            other pixels up to the next border pixel or the row's end in
;            ATRBYT
; Input    : DE - more than the most border pixels to skip
; Output   : HL - the run's length; 0 when the skip used up DE or reached the
;                 row's end (DE is then 0)
;            DE - counted down once for each border pixel skipped
;            C  - not 0 if a pixel was painted, 0 if there was no run or it
;                 was all ATRBYT already
;            CLOC, CMASK   - the border pixel after the run, or the row's
;                            last pixel
;            CSAVEA, CSAVEM - the run's first pixel
; Registers: AF, BC, DE, HL
; Remark   : SCREEN 5 and up use the VDP's commands; LOGOPR plays no part.
;            SCREEN 2-4 work on the multicolour grid. Interrupts are on
;            afterwards.
scanr_sub:
                ld      a,(SCRMOD)
                cp      5
                jr      c,scanr_mc
                ld      hl,(CLOC)
                ld      a,(BRDATR)
                ld      b,2             ; to the right, for another colour
                call    scan_srch       ; HL = the run's first pixel
                jr      nc,scanr_none
                push    hl
                ld      hl,(CLOC)
                add     hl,de
                pop     bc
                jr      c,scanr_none
                sbc     hl,bc           ; DE - the pixels skipped
                jr      c,scanr_none
                jr      z,scanr_none
                push    hl              ; DE on return
                ld      h,b
                ld      l,c
                call    scan_save
                push    hl
                ld      a,(BRDATR)
                ld      b,0             ; to the right, for this colour
                call    scan_srch       ; HL = the border
                ld      (CLOC),hl
                jr      c,scanr_length
                ld      hl,255
                ld      a,(SCRMOD)
                sub     6
                cp      2
                jr      nc,scanr_last
                inc     h               ; SCREEN 6 and 7: 511
scanr_last:
                ld      (CLOC),hl
                inc     hl
scanr_length:
                pop     de
                and     a
                sbc     hl,de
                ld      b,h
                ld      c,l             ; BC = the run's length
                ld      h,d
                ld      l,e
                ld      a,2
                call    scan_paint
                pop     de
                ret
scanr_none:
                ld      hl,0
                ld      d,h
                ld      e,l
                ld      c,l
                ret

scanr_mc:
                ld      hl,0
                ld      c,l             ; nothing painted
scanr_mc_skip:
                call    scan_mc_get
                jr      nz,scanr_mc_run
                dec     de
                ld      a,d
                or      e
                ret     z               ; DE ran out
                call    tright
                jr      nc,scanr_mc_skip
                ld      d,h             ; the row's end: DE = 0
                ld      e,l
                ret
scanr_mc_run:
                push    hl
                ld      hl,(CLOC)
                call    scan_save
                pop     hl
scanr_mc_count:
                inc     hl
                call    scan_mc_put
                call    tright
                ret     c               ; that was the row's last pixel
                call    scan_mc_get
                jr      nz,scanr_mc_count
                ret

; Saves the pixel HL, CMASK in CSAVEA and CSAVEM.
; Registers: AF
scan_save:
                ld      (CSAVEA),hl
                ld      a,(CMASK)
                ld      (CSAVEM),a
                ret

;-------------------------------------
; $00C5 SCANL
; Function : PAINT's scan to the left along the graphics cursor's row: paints
;            the pixels left of the cursor, up to the next one of the border
;            colour (BRDATR) or the row's start, in ATRBYT
; Output   : HL - the number of pixels
;            C  - not 0 if a pixel was painted, 0 if there was none or all
;                 were ATRBYT already
;            CLOC, CMASK - the leftmost of the pixels, or the start
;            DE - SCREEN 5 and up: CLOC, but $0054 when the row is all
;                 ATRBYT down to X 0; kept in SCREEN 2-4 and at X 0
; Registers: AF, BC, DE, HL
; Remark   : As SCANR.
scanl_sub:
                ld      hl,0
                ld      c,l             ; nothing painted
                ld      a,(SCRMOD)
                cp      5
                jr      c,scanl_mc
                ld      hl,(CLOC)
                ld      a,h
                or      l
                ret     z
                push    hl
                dec     hl
                push    hl
                ld      a,(BRDATR)
                ld      b,4             ; to the left, for this colour
                call    scan_srch
                jr      c,scanl_left
                ld      hl,-1
scanl_left:
                inc     hl
                ld      (CLOC),hl
                ex      de,hl           ; DE = the leftmost pixel
                pop     bc              ; the pixel left of the start
                pop     hl
                and     a
                sbc     hl,de
                push    hl
                ld      h,b
                ld      l,c
                pop     bc              ; BC = the number of pixels
                ld      a,6             ; to the left, for another colour
                jr      scan_paint

scanl_mc:
                call    tleftc
                ret     c               ; the row's start
                call    scan_mc_get
                jp      z,tright        ; back off the border
                inc     hl
                call    scan_mc_put
                jr      scanl_mc

; Paints the BC pixels from X = DE of row CMASK in ATRBYT, unless they all have
; that colour.
; Input    : HL, A - X and direction (SCAN_SRCH's B) to look for a pixel of
;                    another colour
; Output   : HL = BC on entry; C = $FF if painted, else 0
; Registers: AF, BC, HL; DE = $0054 if the row's edge ended the search
scan_paint:
                push    bc
                ld      b,a
                ld      a,(ATRBYT)
                call    scan_srch
                pop     bc
                jr      nc,scan_paint_edge
                and     a
                sbc     hl,de
                sbc     hl,bc
                ld      h,b
                ld      l,c
                ld      c,0
                ret     nc              ; found beyond the run
        IF VDP = V9958
                call    yae_check
                jr      nz,scan_paint_one
                ld      a,(ATRBYT)      ; SCREEN 10: clear all but the low bits,
                push    af              ; then set the colour's
                ld      a,7
                ld      (ATRBYT),a
                ld      a,$81           ; LMMV, AND
                call    scan_paint_cmd
                pop     af
                push    af
                scf
                call    yae_shift
                and     $F8             ; not the colour's bits above 15
                ld      (ATRBYT),a
                ld      a,$82           ; LMMV, OR
                call    scan_paint_cmd
                pop     af
                ld      (ATRBYT),a
                ld      a,$82
                ret
        ENDIF
scan_paint_one:
                ld      a,(SCRMOD)
                cp      8
                ld      a,$80           ; LMMV
                jr      c,scan_paint_cmd
                ld      a,$C0           ; HMMV: a pixel is a byte
; Gives command A for HL pixels from X = DE.
; Output   : C = $FF
; Registers: BC
scan_paint_cmd:
                push    af
                call    scan_cmd
                ld      a,36
                call    scan_r17
                out     (c),e           ; DX
                out     (c),d
                call    scan_row        ; DY
                out     (c),l           ; NX
                out     (c),h
                ld      a,1
                out     (c),a           ; NY
                xor     a
                out     (c),a
                ld      a,(ATRBYT)
                out     (c),a           ; CLR
                xor     a
                out     (c),a           ; ARG
                pop     af
                out     (c),a
                ld      c,$FF
                ei
                ret
scan_paint_edge:
                ld      h,b
                ld      l,c
                ld      c,0
                ld      de,$0054        ; what the references leave there
                ret

; Searches row CMASK of page ACPAGE by the VDP's SRCH command.
; Input    : HL - X to start from, A - colour, B - ARG: 0 for this colour, 2
;            for another one, plus 4 to search to the left
; Output   : C-flag set: found, HL = X; clear: not found
; Registers: AF, BC, HL
scan_srch:
                push    af
        IF VDP = V9958
                call    yae_check
                jp      z,yae_srch
        ENDIF
                call    scan_cmd
                ld      a,32
                call    scan_r17
                out     (c),l           ; SX
                out     (c),h
                call    scan_row        ; SY
                pop     af
                out     (VDP_ADDR),a
                ld      a,$80 + 44      ; CLR
                out     (VDP_ADDR),a
                ld      a,b
                out     (VDP_ADDR),a
                ld      a,$80 + 45      ; ARG
                out     (VDP_ADDR),a
                ld      a,$60           ; SRCH
                out     (VDP_ADDR),a
                ld      a,$80 + 46
                out     (VDP_ADDR),a
                ei
scan_srch_wait:
                ld      a,2
                call    vdpsta
                rra
                jr      c,scan_srch_wait
                and     $08             ; BD: found
                ret     z
                ld      a,8
                call    vdpsta
                ld      l,a
                ld      a,9
                call    vdpsta
                and     1
                ld      h,a
                scf
                ret

        IF VDP = V9958
; A := the colour A shifted to the high nibble; bit 3 is the C-flag.
; Registers: AF
yae_shift:
                rla
                rla
                rla
                rla
                ret

; Called first by a routine that draws in ATRBYT (and BAKCLR) with LOGOPR.
; Outside SCREEN 10 it only returns. In SCREEN 10 it does the routine's work, by
; running the code after the CALL with other values in those cells, and returns
; to the routine's caller:
;   LOGOPR 0   : AND 7, then OR the shifted colour with bit 3 set
;   others     : the operation with the shifted colour, bit 3 clear
; Output   : in SCREEN 10 A = LOGOPR, F = the flags of "and a"
yae_draw:
                call    yae_check
                ret     nz
                ex      (sp),ix         ; IX = the code after the CALL
                ld      a,(BAKCLR)
                push    af
                ld      a,(LOGOPR)
                push    af
                cp      1               ; C-flag: operation 0
                ld      a,(ATRBYT)
                push    af
                call    yae_shift
                ld      (ATRBYT),a
                pop     af
                push    af
                ld      a,(BAKCLR)
                call    yae_shift
                ld      (BAKCLR),a
                pop     af
                push    af
                jr      nc,yae_draw_last
                ld      a,(ATRBYT)
                push    af
                ld      a,(BAKCLR)
                push    af
                ld      a,7
                ld      (ATRBYT),a
                ld      (BAKCLR),a
                ld      a,1             ; AND
                ld      (LOGOPR),a
                push    hl
                push    de
                push    bc
                call    yae_draw_ix
                pop     bc
                pop     de
                pop     hl
                pop     af
                ld      (BAKCLR),a
                pop     af
                ld      (ATRBYT),a
                ld      a,2             ; OR
                ld      (LOGOPR),a
yae_draw_last:
                call    yae_draw_ix
                pop     af
                ld      (ATRBYT),a
                pop     af
                ld      (LOGOPR),a
                pop     af
                ld      (BAKCLR),a
                pop     ix
                ld      a,(LOGOPR)
                and     a
                ret
yae_draw_ix:
                jp      (ix)

; SCAN_SRCH for SCREEN 10; the colour (as AF) is on the stack.
yae_srch:
                pop     af
                scf
                call    yae_shift
                and     $F8
                ld      c,a
                ld      a,(CMASK)
                ld      h,a
yae_srch_lp:
                call    nrdvrm
                and     $F8
                sub     c
                sub     1               ; C-flag: it has the colour
                sbc     a,a             ; $FF if so, else 0
                xor     b
                and     2
                xor     2
                jr      z,yae_srch_found
                bit     2,b
                jr      nz,yae_srch_left
                inc     l
                jr      nz,yae_srch_lp
                ret                     ; C-flag clear: XOR above
yae_srch_left:
                ld      a,l
                dec     l
                or      a
                jr      nz,yae_srch_lp
                ret
yae_srch_found:
                ld      h,0
                scf
                ret
        ENDIF

setc_sub:
        IF VDP = V9958
                call    yae_draw
        ENDIF
                jp      setc

; The colour of a YJK pixel is $FF.
readc_sub:
        IF VDP = V9958
                call    readc
                push    af
                call    yae_check
                jr      nz,readc_end
                pop     af
                bit     3,a
                jr      z,readc_yjk
                rrca
                rrca
                rrca
                rrca
                and     $0F
                ret
readc_yjk:
                ld      a,$FF
                ret
readc_end:
                pop     af
                ret
        ELSE
                jp      readc
        ENDIF

; SCREEN 10 has 16 colours, as SCREEN 5.
setatr_sub:
        IF VDP = V9958
                push    af
                call    yae_check
                jr      nz,setatr_end
                pop     af
                cp      16
                ccf
                ret     c
                ld      (ATRBYT),a
                ret
setatr_end:
                pop     af
        ENDIF
                jp      setatr

; Waits for the VDP to be ready for a command and turns interrupts off.
; Registers: AF
scan_cmd:
                call    wait_ce
                di
                ret

; Sets R#17 to A, for writes from that register on through port C.
; Registers: A, C
scan_r17:
                out     (VDP_ADDR),a
                ld      a,$80 + 17
                out     (VDP_ADDR),a
                ld      c,VDP_REGS
                ret

; Sends row CMASK, page ACPAGE to port C.
; Registers: AF
scan_row:
                ld      a,(CMASK)
                out     (c),a
                ld      a,(ACPAGE)
                out     (c),a
                ret

; Reads the graphics cursor's block of the multicolour grid.
; Output   : B - its colour; Z if that is the border colour
; Registers: AF, B
scan_mc_get:
                push    hl
                ld      hl,(CLOC)
                call    setrd
                ex      (sp),hl
                ex      (sp),hl
                pop     hl
                ld      a,(CMASK)
                rla                     ; C: the left block
                in      a,(VDP_DATA)
                jr      nc,scan_mc_right
                rrca
                rrca
                rrca
                rrca
scan_mc_right:
                and     $0F
                ld      b,a
                ld      a,(BRDATR)
                cp      b
                ret

; Sets the graphics cursor's block to ATRBYT, if it has another colour.
; Input    : B - its colour
; Output   : C - not 0 if set, else kept
; Registers: AF, B
scan_mc_put:
                ld      a,(ATRBYT)
                cp      b
                ret     z
                push    hl
                ld      hl,(CLOC)
                call    setrd
                ld      a,(CMASK)
                ld      c,a             ; the block's bits
                rla
                ld      a,(ATRBYT)
                jr      nc,scan_mc_bits
                rlca
                rlca
                rlca
                rlca
scan_mc_bits:
                ld      b,a             ; all of ATRBYT, as SETC
                ld      a,c
                cpl
                ld      c,a
                in      a,(VDP_DATA)
                and     c
                or      b
                push    af
                call    setwrt
                pop     af
                out     (VDP_DATA),a
                ld      c,1
                pop     hl
                ret

;-------------------------------------
; $00C9 NVBXLN
; Function : Draws the outline of a rectangle
; Input    : BC, DE         - X and Y of one corner
;            GXPOS, GYPOS   - X and Y of the opposite one
;            ATRBYT, LOGOPR - colour and logical operation
; Output   : GXPOS, GYPOS   - the end of the last line drawn
; Registers: AF, BC, DE, HL
; Remark   : Both corners are clipped as SCALXY does and are part of the
;            figure. Each side is a DOGRPH line and no pixel is drawn twice,
;            unless the rectangle is two pixels high.
nvbxln:
                call    scalxy_sub
                push    bc
                push    de
                ld      bc,(GXPOS)
                ld      de,(GYPOS)
                call    scalxy_sub
                ld      (GXPOS),bc
                ld      (GYPOS),de
                pop     de
                pop     bc
                ld      hl,(GXPOS)
                and     a
                sbc     hl,bc
                jp      z,dogrph        ; one pixel wide: a line
                jr      nc,nvbxln_y
                ld      hl,(GXPOS)
                ld      (GXPOS),bc
                ld      b,h
                ld      c,l
nvbxln_y:                               ; BC = the left side, GXPOS the right
                ld      hl,GYPOS
                ld      a,(hl)
                cp      e
                jp      z,dogrph        ; one pixel high: a line
                jr      nc,nvbxln_draw
                ld      (hl),e
                ld      e,a
nvbxln_draw:                            ; DE = the top, GYPOS the bottom
                ld      hl,(GYPOS)
                ex      de,hl
                call    dogrph          ; the bottom
                ex      de,hl
                ld      (GYPOS),de
                call    dogrph          ; the top
                inc     e
                dec     l
                ld      (GYPOS),hl
                push    bc
                ld      bc,(GXPOS)
                call    dogrph          ; the right side, between the two
                pop     bc
                ld      (GXPOS),bc
                jp      dogrph          ; the left side

;-------------------------------------
; $00CD NVBXFL
; Function : Draws a filled rectangle
; Input    : BC, DE         - X and Y of one corner
;            GXPOS, GYPOS   - X and Y of the opposite one
;            ATRBYT, LOGOPR - colour and logical operation
; Output   : GXPOS, GYPOS   - clipped as SCALXY does
; Registers: AF, BC, DE, HL
; Remark   : Both corners are clipped and are part of the figure. Returns when
;            the VDP has finished.
nvbxfl:
        IF VDP = V9958
                call    yae_draw
        ENDIF
                call    scalxy_sub
                push    bc
                push    de
                ld      bc,(GXPOS)
                ld      de,(GYPOS)
                call    scalxy_sub
                ld      (GXPOS),bc
                ld      (GYPOS),de
                pop     de
                pop     bc
                ld      a,(GYPOS)
                sub     e
                ld      d,0             ; ARG: to the right and down
                jr      nc,nvbxfl_ny
                neg
                ld      d,8             ; DIY: up
nvbxfl_ny:
                inc     a
                ld      l,a
                ld      h,0
                push    hl              ; the height
                ld      hl,(GXPOS)
                and     a
                sbc     hl,bc
                jr      nc,nvbxfl_nx
                ld      a,l
                cpl
                ld      l,a
                ld      a,h
                cpl
                ld      h,a
                inc     hl
                set     2,d             ; DIX: to the left
nvbxfl_nx:
                inc     hl              ; the width
                push    bc
                call    scan_cmd
                ld      a,36
                call    scan_r17
                ex      (sp),hl
                out     (c),l           ; DX
                out     (c),h
                out     (c),e           ; DY
                ld      a,(ACPAGE)
                out     (c),a
                pop     hl
                out     (c),l           ; NX
                out     (c),h
                pop     hl
                out     (c),l           ; NY
                out     (c),h
                ld      a,d
                out     (VDP_ADDR),a
                ld      a,$80 + 45      ; ARG
                out     (VDP_ADDR),a
                ld      a,(ATRBYT)
                out     (VDP_ADDR),a
                ld      a,$80 + 44      ; CLR
                out     (VDP_ADDR),a
                ld      a,(LOGOPR)
                and     $0F
                or      $80             ; LMMV
                out     (VDP_ADDR),a
                ld      a,$80 + 46
                out     (VDP_ADDR),a
                ei
                call    wait_ce
                xor     a               ; A = 0, F = $54
                and     a
                ret

;-------------------------------------
; $0115 CLS
; Function : Clears the screen of the mode in SCRMOD; in SCREEN 0 and 1 also
;            draws the function key line if it is on
; Input    : BAKCLR
; Registers: All
; Remark   : In SCREEN 0 and 1 without the key line the interrupt state stays
;            as it was; else interrupts are on afterwards.
cls_sub:
                ld      a,(SCRMOD)
                cp      2
                jr      c,clrtxt        ; SCREEN 0 and 1: the same as CLRTXT
                ei
                push    bc
                push    af
                call    cls
                pop     af
                pop     bc
                cp      5
                ret     nc              ; SCREEN 2-4: the border colour too
                ld      a,(BDRCLR)
                ld      b,a
                ld      c,7
                jp      wrtvdp

;-------------------------------------
; $0119 CLRTXT
; Function : Writes spaces over 24 rows at NAMBAS in the active page, whatever
;            the screen mode, puts the cursor home, resets LINTTB and shows the
;            function key line if it is on
; Input    : NAMBAS, ACPAGE, CNSDFG; in SCREEN 0 LINLEN (80 columns above 40)
; Output   : Without the key line: A = 0, F = $54, BC = 0, HL = LINTTB + 24
; Registers: AF, BC, HL, IX; with the key line also DE
; Remark   : The interrupt state stays as it was; with the key line on an MSX2
;            interrupts are on afterwards, on an MSX2+ as they were.
clrtxt:
                ld      a,i             ; P/V: interrupts on
                jp      pe,clrtxt_clear
                ld      a,i             ; again: an NMOS Z80 reads P/V 0 when
clrtxt_clear:                           ; an interrupt comes during LD A,I
                push    af
                ld      bc,32*24
                ld      a,(SCRMOD)
                or      a
                jr      nz,clrtxt_fill
                ld      bc,40*24
                ld      a,(LINLEN)
                cp      41
                jr      c,clrtxt_fill
                ld      bc,80*24
clrtxt_fill:
                ld      hl,(NAMBAS)
                ld      a,$20
                call    bigfil
                ld      hl,$0101
                ld      (CSRY),hl
                ld      hl,LINTTB       ; 24, 23, ..., 1 down the rows
                ld      b,24
clrtxt_linttb:
                ld      (hl),b
                inc     hl
                djnz    clrtxt_linttb
                ld      c,b
                ld      a,(CNSDFG)
                or      a
                jr      z,clrtxt_kept
                call    dspfnk
        IF VDP != V9958
                pop     af
                ei
                ret
        ENDIF
clrtxt_kept:
                pop     af
                jp      pe,clrtxt_on
                di
                jr      clrtxt_end
clrtxt_on:
                ei
clrtxt_end:
                ld      a,0
                and     a
                ret

;-------------------------------------
; $0121 DELLNO
; Function : Deletes a screen row: the rows below it move up, the bottom text
;            row becomes blank. LINTTB moves along and FSTPOS goes down by one.
; Input    : L - the row, counted from 1
; Output   : As EOL for the bottom text row. With L below that row nothing is
;            done and A = the bottom text row - L, C-flag set.
; Registers: AF, BC, DE, HL, IX
; Remark   : The bottom text row is CRTCNT + CNSDFG. Rows are copied in the
;            active page; EOL blanks its row in the first 16 KB of VRAM.
;            Interrupts are on afterwards, but on an MSX2+ as they were when
;            a row was cleared.
dellno:
                call    line_count
                jr      c,line_none
                ld      e,a             ; the rows to move
        IF VDP = V9958
                call    line_exit
        ENDIF
                ld      a,e
                or      a
                jr      z,line_clear
                push    hl
                ld      h,0
                ld      bc,LINTTB-1
                add     hl,bc
                ld      c,e
                ld      b,0
                ld      d,h
                ld      e,l             ; DE = the row's entry in LINTTB
                inc     hl
                ldir
                ld      hl,FSTPOS
                dec     (hl)
                pop     hl
                ld      b,a
                dec     l               ; rows from 0
dellno_loop:
                ld      e,l
                inc     l
                ld      d,l
                call    line_copy
                djnz    dellno_loop
                inc     l
line_moved:
                ld      c,VDP_DATA      ; BC = $0098, as the MSX2s return it
; Blanks row L with the main ROM's EOL.
line_clear:
                ld      h,1
                push    iy
                ld      iy,(EXPTBL-1)
                ld      ix,$0168        ; EOL in the main ROM
                call    calslt
                pop     iy
line_none:
                ei
                ret

;-------------------------------------
; $0125 INSLNO
; Function : Inserts a blank screen row: the row and those below it move down,
;            the bottom text row is lost. LINTTB moves along.
; Input    : L - the row, counted from 1
; Output   : As EOL for row L. With L below the bottom text row nothing is
;            done and A = the bottom text row - L, H = the bottom text row,
;            C-flag set.
; Registers: AF, BC, DE, HL, IX
; Remark   : As DELLNO's.
inslno:
                call    line_count
                add     a,l             ; A = the bottom text row again
                ld      h,a
                sub     l
                jr      c,line_none
                ld      e,a             ; the rows to move
        IF VDP = V9958
                call    line_exit
        ENDIF
                ld      a,e
                or      a
                jr      z,line_clear
                push    hl
                ld      l,h
                ld      h,0
                ld      bc,LINTTB-1
                add     hl,bc
                push    hl
                ld      c,e
                ld      b,0
                ld      d,h
                ld      e,l             ; DE = the bottom text row's entry
                dec     hl
                lddr
                pop     hl
                ld      (hl),h          ; its line ends there: $FB
                pop     hl
                ld      b,a
                push    hl
                ld      l,h
                dec     l               ; rows from 0
inslno_loop:
                ld      e,l
                dec     l
                ld      d,l
                call    line_copy
                djnz    inslno_loop
                pop     hl
                jr      line_moved

; Output   : A = the rows below row L in the text area, C-flag: L is not in it
; Changes  : AF
line_count:
                push    bc
                ld      a,(CNSDFG)
                ld      b,a
                ld      a,(CRTCNT)
                add     a,b
                pop     bc
                sub     l
                ret

        IF VDP = V9958
; On an MSX2+ entered with interrupts off: makes the caller end with them off.
; Changes  : AF, D, IX
line_exit:
                pop     ix
                ld      a,i             ; P/V: interrupts on
                jp      pe,line_exit_done
                ld      a,i             ; again: an NMOS Z80 reads P/V 0 when
                jp      pe,line_exit_done ; an interrupt comes during LD A,I
                push    hl
                ld      hl,line_di
                ex      (sp),hl         ; returned to after the caller's RET
line_exit_done:
                jp      (ix)
line_di:
                di
                ret
        ENDIF

; Copies the text window of row D to row E (from 0), in the active page.
; Changes  : AF, DE
line_copy:
                push    hl
                push    bc
                push    de
                ld      a,d
                call    line_addr
                pop     de
                push    hl
                ld      a,e
                call    line_addr
                ex      de,hl           ; DE = to
                pop     hl              ; HL = from
                ld      a,(LINLEN)
line_copy_part:
                ld      b,40            ; LINWRK's size
                cp      b
                jr      nc,line_copy_size
                ld      b,a
line_copy_size:
                sub     b
                push    af              ; the cells after this part
                push    de
                push    hl
                call    nsetrd
                ld      c,VDP_DATA
                ld      hl,LINWRK
                push    hl
                push    bc
                ex      (sp),hl         ; time for the VDP
                ex      (sp),hl
line_copy_in:
                ini
                jp      nz,line_copy_in
                pop     bc
                ex      de,hl
                call    nsetwr
                pop     de              ; LINWRK
                ex      de,hl
line_copy_out:
                outi
                jp      nz,line_copy_out
                ld      a,l
                sub     LINWRK % 256
                ld      c,a             ; BC = the part's size
                pop     hl
                pop     de
                add     hl,bc
                ex      de,hl
                add     hl,bc
                ex      de,hl
                pop     af
                jr      nz,line_copy_part
                pop     bc
                pop     hl
                ret

;-------------------------------------
; $0129 PUTVRM
; Function : Writes a byte to the name table cell at (H, L) of the text window,
;            in the active page
; Input    : C - the byte
;            H - the column, L - the row, both from 1
; Output   : A = C, DE = the cell's offset from NAMBAS
; Registers: AF, DE
putvrm:
                push    hl
                push    bc
                ld      d,h
                ld      a,l
                dec     a
                call    line_addr
                ld      e,d
                dec     e
                ld      d,0
                add     hl,de
                push    hl
                ld      bc,(NAMBAS)
                or      a
                sbc     hl,bc
                ex      de,hl
                pop     hl
                call    nsetwr
                pop     bc
                pop     hl
                ld      a,c
                out     (VDP_DATA),a
                ret

;-------------------------------------
; $0139 PUTCHR
; Function : Puts a character in the key buffer, as if it had been typed
; Input    : A - the character
; Output   : HL = the next place in the buffer, Z-flag: the buffer was full and
;            the character is lost
; Registers: AF, HL
; Remark   : Only on a Japanese machine; elsewhere it returns at once.
putchr:
                call    japanese_only
                di
                ld      hl,(PUTPNT)
                ld      (hl),a
                inc     hl
                ld      a,l
                cp      (KEYBUF + 40) % 256
                jr      nz,putchr_next
                ld      hl,KEYBUF
putchr_next:
                ld      a,(GETPNT)
                cp      l
                jr      z,putchr_full
                ld      (PUTPNT),hl
putchr_full:
                ei
                ret

;-------------------------------------
; $0135 KYKLOK
; Function : Switches the kana lock and its lamp. With bit 0 of MODE set it
;            clears that bit and puts the lamp out instead.
; Input    : KANAST, MODE, PSG register 15
; Output   : A = PSG register 15, F = its flags, B = its low seven bits,
;            HL = MODE
; Registers: AF, B, HL
; Remark   : Only on a Japanese machine; elsewhere it returns at once.
kyklok:
                call    japanese_only
                di
                ld      a,15
                out     (PSG_REGS),a
                in      a,(PSG_STAT)
                and     $7F             ; bit 7 clear: the lamp is on
                ld      b,a
                ld      hl,MODE
                bit     0,(hl)
                res     0,(hl)
                jr      nz,kyklok_off
                ld      a,(KANAST)
                inc     a               ; $FF is on
                jr      z,kyklok_new
                ld      a,$FF
kyklok_new:
                ld      (KANAST),a
                or      a
                jr      z,kyklok_off
                ld      a,b
                or      a
                jr      kyklok_lamp
kyklok_off:
                ld      a,b
                or      $80
kyklok_lamp:
                out     (PSG_DATA),a
                ei
                ret

; Returns from the caller, with everything as it was, unless the main ROM's
; character set (the low nibble of $002B) is the Japanese one.
; Changes  : none
japanese_only:
                push    af
                push    bc
                push    de
                push    hl
                ld      a,i             ; P/V: interrupts on
                jp      pe,japanese_only_read
                ld      a,i             ; again: an NMOS Z80 reads P/V 0 when
japanese_only_read:                     ; an interrupt comes during LD A,I
                push    af
                ld      hl,$002B
                ld      a,(EXPTBL)
                call    rdslt
                and     $0F
                ld      l,a
                pop     af
                jp      po,japanese_only_test
                ei
japanese_only_test:
                ld      a,l
                or      a
                pop     hl
                pop     de
                pop     bc
                jr      z,japanese_only_yes
                pop     af
                inc     sp              ; drop the caller's return point
                inc     sp
                ret
japanese_only_yes:
                pop     af
                ret

; Input    : A = a row, from 0
; Output   : HL = the VRAM address of the text window's first cell in it
; Changes  : AF, BC
line_addr:
                ld      bc,32
                ld      l,a
                ld      a,(SCRMOD)
                or      a
                jr      nz,line_addr_width
                ld      c,40
                ld      a,(LINLEN)
                cp      41
                jr      c,line_addr_width
                ld      c,80
line_addr_width:
                ld      a,(LINLEN)
                neg
                add     a,c
                inc     a
                srl     a               ; the left margin, rounded up
                push    de
                ld      e,a
                ld      d,b
                ld      a,l
                ld      hl,(NAMBAS)
                add     hl,de
                ex      de,hl
                ld      l,c
                ld      h,b
                ld      b,8             ; HL = DE + A * HL
                ex      de,hl
line_addr_mult:
                rrca
                jr      nc,line_addr_skip
                add     hl,de
line_addr_skip:
                sla     e
                rl      d
                djnz    line_addr_mult
                pop     de
                ret

;-------------------------------------
; $013D SETPAG
; Function:  Switches to display page DPPAGE (every register copy is made to
;            fit SCRMOD and the page, then all are sent to the VDP)
; Input:     DPPAGE, ACPAGE (unused), SCRMOD, LINLEN (SCREEN 0: over 40 is the
;            80 column mode), the table bases
; Output:    A = SCRMOD; interrupts enabled
; Registers: A
; A page is $8000 bytes in SCREEN 5 and 6, $10000 in 7 and 8, $4000 in 1-4,
; $2000 in SCREEN 0 with 80 columns and $1000 with 40. SCREEN 0-4 take their
; bases from the mode's own cells (TXTNAM to MLTPAT), but for two: SCREEN 4's
; sprite attributes are at ATRBAS, SCREEN 0's 80 column characters at CGPBAS.
; R#9's 212 line bit goes with SCRMOD too. With SCRMOD over 8 nothing is
; changed.
setpag:
                push    af
                push    hl
                push    de
                push    bc
                push    ix
                di
                ld      a,(DPPAGE)
                ld      c,a
                ld      a,(SCRMOD)
                cp      9
                call    c,setmode
                pop     ix
                pop     bc
                pop     de
                pop     hl
                pop     af
                ld      a,(SCRMOD)
                ei
                ret

;-------------------------------------
; $00D1 CHGMOD, $00D5 INITXT, $00D9 INIT32, $00DD INIGRP, $00E1 INIMLT
; Output   : A = 0, F = Z only; the interrupt state is kept. CHGMOD with a
;            mode over 8 only enables the interrupts.
; Registers: All but IY
; Called with interrupts disabled, the VDP is kept from raising any while the
; mode is set up, as the routines used for that enable them.
chgmod_entry:
                cp      9
                jr      c,chgmod_valid
                ei
                ret
chgmod_valid:
                ld      hl,chgmod
                jr      initmode
initxt_entry:
                ld      hl,initxt
                jr      initmode
init32_entry:
                ld      hl,init32
                jr      initmode
inigrp_entry:
                ld      hl,inigrp
                jr      initmode
inimlt_entry:
                ld      hl,inimlt
initmode:
                ld      c,a
                ld      a,i             ; P/V = IFF2; read again if it is 0, as
                jp      pe,initmode_on  ; an interrupt taken during LD A,I
                ld      a,i             ; reads 0
                jp      pe,initmode_on
                ld      a,(RG0SAV)
                ld      b,a
                and     $CF             ; no line and light pen interrupts
                ld      (RG0SAV),a
                push    bc
                ld      b,a
                ld      c,0
                call    initmode_send
                ld      a,(RG1SAV)
                and     $DF             ; no frame interrupts
                ld      (RG1SAV),a
                ld      b,a
                inc     c
                call    initmode_send
                pop     bc
                push    bc
                ld      a,c
                call    initmode_call
                di
                pop     bc
                ld      a,b
                and     $30             ; the two bits of R#0 back
                ld      b,a
                ld      a,(RG0SAV)
                or      b
                ld      (RG0SAV),a
                ld      b,a
                ld      c,0
                call    initmode_send
                jr      initmode_end
initmode_on:
                ld      a,c
                call    initmode_call
                ei
initmode_end:
                ld      a,0
                add     a,a             ; F = Z only
                ret
initmode_call:
                call    leave_yjk
                call    initmode_jump
                ld      a,(SCRMOD)
                cp      2
                ret     nc
                push    iy              ; the text modes: the function key
                ld      iy,(EXPTBL-1)   ; line, FNKSB in the main ROM
                ld      ix,$00C9
                call    calslt
                pop     iy
                ret
initmode_jump:
                jp      (hl)

; SCREEN 10-12 is SCREEN 8 with bits set in R#25, so on an MSX2+ a mode call
; clears them (YJK, YAE), and the sideways scroll: SP2 and MSK there, R#26 and
; R#27. SETTXT, SETT32, SETGRP and SETMLT leave all three alone. Interrupts are
; on afterwards.
; Registers: F
leave_yjk:
        IF VDP = V9958
                push    af
                push    bc
                ld      a,(RG25SAV)
                and     $E4
                ld      b,a
                ld      c,25
                call    wrtvdp
                ld      b,0             ; R#26 and R#27: no scroll
                inc     c
                call    wrtvdp
                inc     c
                call    wrtvdp
                pop     bc
                pop     af
        ENDIF
                ei
                ret

; R#C := B; interrupts disabled
initmode_send:
                ld      a,b
                out     (VDP_ADDR),a
                ld      a,c
                or      $80
                out     (VDP_ADDR),a
                ret

;-------------------------------------
; $00E5 SETTXT, $00E9 SETT32, $00ED SETGRP, $00F1 SETMLT
; Function : Switch the VDP, not the work area, to SCREEN 0, 1, 2 or 3
; Input    : the mode's table addresses (TXTNAM ... MLTPAT) and the copies of
;            the registers; SETTXT: LINLEN above 40 selects 80 columns, with
;            the characters at CGPBAS
; Output   : A = 0; F as `or a` on 0, SETTXT with 40 columns: on R#2
; Registers: All but IX and IY; interrupts enabled
settxt:
                xor     a
                call    setmode_page0
                ld      a,(LINLEN)
                cp      41
                ld      a,(RG2SAV)
                jr      c,settxt_40
                xor     a
settxt_40:
                or      a
                ld      a,0
                ret
sett32:
                ld      a,1
                jr      setmode_page0
setgrp:
                ld      a,2
                jr      setmode_page0
setmlt:
                ld      a,3
setmode_page0:
                push    ix
                ld      c,0
                di
                call    setmode
                pop     ix
                xor     a
                ei
                ret

; The registers for a screen mode and page: into the copies, then all copies
; to the VDP.
; Input  : A = the mode (0-8), C = the page; interrupts disabled
; Changes: AF, BC, DE, HL, IX
setmode:
                ld      ixl,a
                ; R#0, R#1: the mode bits
                add     a,a
                ld      e,a
                ld      d,0
                ld      hl,setmode_modes
                add     hl,de
                ld      a,(RG0SAV)
                and     $F1
                or      (hl)
                ld      (RG0SAV),a
                inc     hl
                ld      a,(RG1SAV)
                and     $E7
                or      (hl)
                ld      (RG1SAV),a

                ; R#9 bit 7: 212 lines in SCREEN 5 and up, 192 below
                ld      hl,RG8SAV + 1
                res     7,(hl)
                ld      d,c
                ld      e,0                     ; DE = page * $4000 / 64
                ld      a,ixl
                cp      5
                jp      nc,setmode_bitmap
                or      a
                jp      z,setmode_text

                ; SCREEN 1-4
                ld      bc,T32NAM
                dec     a
                jr      z,setmode_tiles
                ld      bc,MLTNAM
                cp      2
                jr      z,setmode_tiles
                ld      bc,GRPNAM
setmode_tiles:
                call    setmode_r2
                call    setmode_base             ; colours
                ld      a,ixl
                cp      3
                jr      z,setmode_nocol
                rrca
                ld      a,$7F
                call    nc,setmode_orl           ; SCREEN 2 and 4
                call    setmode_r3
setmode_nocol:
                call    setmode_base             ; characters
                ld      a,5
                call    setmode_shift
                ld      a,ixl
                rrca
                ld      a,3
                call    nc,setmode_orl
                ld      a,l
                ld      (RG4SAV),a
                ld      a,ixl
                cp      4
                jr      z,setmode_atr4
                call    setmode_base             ; sprite attributes
                call    setmode_r5
                jr      setmode_pat
setmode_atr4:
                ld      bc,ATRBAS
                call    setmode_base
                ld      a,$06
                call    setmode_orl
                call    setmode_r5
                ld      bc,GRPPAT
setmode_pat:
                call    setmode_base             ; sprite patterns
                ld      a,5
                call    setmode_shift
                ld      a,l
                ld      (RG6SAV),a
                jr      setmode_send

setmode_text:
                srl     d
                rr      e                       ; page * $2000 / 64
                ld      bc,TXTNAM
                ld      a,(LINLEN)
                cp      41
                jr      nc,setmode_text80
                srl     d
                rr      e                       ; page * $1000 / 64
                call    setmode_r2
                ld      bc,TXTCGP
                jr      setmode_textchr
setmode_text80:
                ld      hl,RG0SAV
                set     2,(hl)
                call    setmode_r2
                ld      hl,RG2SAV
                ld      a,(hl)
                or      3
                ld      (hl),a
                call    setmode_base             ; TXTCOL
                ld      a,7
                call    setmode_orl
                call    setmode_r3
                ld      bc,CGPBAS
setmode_textchr:
                call    setmode_base
                ld      a,5
                call    setmode_shift
                ld      a,l
                ld      (RG4SAV),a
                jr      setmode_send

setmode_bitmap:
                set     7,(hl)
                ld      e,d                     ; E = page in steps of $8000
                cp      7
                jr      c,setmode_step
                sla     e
setmode_step:
                ld      a,d
                rrca
                rrca
                rrca
                or      $1F
                ld      (RG2SAV),a
                ld      hl,(ATRBAS)
                add     hl,hl                   ; H = base / 128, carry = A15
                ld      a,e
                adc     a,0
                ld      (RG8SAV + 3),a
                ld      a,h
                or      3
                ld      (RG5SAV),a
                ld      a,e
                add     a,a
                add     a,a
                add     a,a
                add     a,a
                ld      e,a                     ; page * step / $800
                ld      a,(PATBAS+1)
                rrca
                rrca
                rrca
                and     $1F
                add     a,e
                ld      (RG6SAV),a

setmode_send:
                xor     a                       ; R#17 := 0, counting up
                call    setmode_index
                ld      c,VDP_REGS
                ld      hl,RG0SAV
                ld      b,8
                otir
                ld      hl,RG8SAV
                ld      b,16
                otir
        IF VDP = V9958
                ld      a,25
                call    setmode_index
                ld      hl,RG25SAV
                ld      bc,$0300 + VDP_REGS
                otir
        ENDIF
                ret

; R#17 := A
setmode_index:
                out     (VDP_ADDR),a
                ld      a,17 + $80
                out     (VDP_ADDR),a
                ret

; HL := the cell at BC / 64 + DE; BC to the next cell
setmode_base:
                ld      a,(bc)
                inc     bc
                ld      l,a
                ld      a,(bc)
                inc     bc
                ld      h,a
                xor     a
                add     hl,hl
                rla
                add     hl,hl
                rla
                ld      l,h
                ld      h,a
                add     hl,de
                ret

; HL := HL >> A
setmode_shift:
                srl     h
                rr      l
                dec     a
                jr      nz,setmode_shift
                ret

; L := L OR A
setmode_orl:
                or      l
                ld      l,a
                ret

; the name table's cell at BC to R#2
setmode_r2:
                call    setmode_base
                ld      a,4
                call    setmode_shift
                ld      a,l
                ld      (RG2SAV),a
                ret

; the colour table HL * 64 to R#3 and R#10
setmode_r3:
                ld      a,l
                ld      (RG3SAV),a
                ld      a,h
                ld      (RG8SAV + 2),a
                ret

; the sprite attribute table HL * 64 to R#5 and R#11
setmode_r5:
                srl     h
                rr      l
                ld      a,l
                ld      (RG5SAV),a
                ld      a,h
                ld      (RG8SAV + 3),a
                ret

; the mode bits of R#0 and R#1, SCREEN 0 (40 columns) to 8
setmode_modes:
                db      $00,$10, $00,$00, $02,$00, $00,$08, $04,$00
                db      $06,$00, $08,$00, $0A,$00, $0E,$00

;-------------------------------------
; $0141 INIPLT
; Function:  Initialises the palette (current palette is saved in VRAM)
; Registers: AF, BC, DE
iniplt:
                push    hl
                push    bc
                call    palette_vram
                call    nsetwr
                ld      bc,16
                call    wrtvdp          ; set palette index
                ld      b,32
                ld      hl,palette_vram_init
iniplt_loop:    ld      a,(hl)
                out     (VDP_DATA),a
                inc     hl
                out     (VDP_PALT),a
                djnz    iniplt_loop
                pop     bc
                ld      b,0
                pop     hl
                ld      de,$1007
                ld      a,$08
                add     a,$ff           ; A = 7, F = $11
                ret

;-------------------------------------
; $0145 RSTPLT
; Function:  Restore palette from VRAM
; Registers: AF, BC, DE
rstplt:
                push    hl
                call    palette_vram
                call    nsetrd
                pop     hl
                ld      bc,16
                call    wrtvdp          ; set palette index
                ld      b,32
rstplt_loop:    in      a,(VDP_DATA)
                out     (VDP_PALT),a
                djnz    rstplt_loop
                ld      d,b
                ret

;-------------------------------------
; $0149 GETPLT
; Function:  Obtains the colorcodes from the palette
; Input:     A  - Colorcode
; Output:    B  - RRRRBBBB
;            C  - xxxxGGGG
; Registers: AF,BC,DE
getplt:
                push    hl
                push    af
                call    palette_vram
                pop     af
                ld      d,a
                ld      c,a
                ld      b,0
                add     hl,bc           ; numbers above 15 read past the table
                add     hl,bc
                call    nsetrd
                in      a,(VDP_DATA)
                ld      b,a
                ex      (sp),hl         ; the VDP needs time between two reads
                ex      (sp),hl
                in      a,(VDP_DATA)
                ld      c,a
                pop     hl
                ret

;-------------------------------------
; $014D SETPLT
; Sets a palette index to a given RGB value.
; Input:   D = palette index
;          E = xxxxxGGG
;          A = xRRRxBBB
; Changes: AF
setplt:
                push    af
                push    bc
                push    hl
                call    palette_vram
                ld      c,d
                ld      b,0
                add     hl,bc           ; numbers above 15 write past the table
                add     hl,bc
                call    nsetwr
                pop     hl
                ld      b,d
                ld      c,16
                call    wrtvdp          ; set palette index
                pop     bc
                pop     af
                out     (VDP_PALT),a    ; set red and blue
                out     (VDP_DATA),a
                ld      a,e
                out     (VDP_PALT),a    ; set green
                out     (VDP_DATA),a
                ret
;
; internal - get palette base address from screen mode
; in : SCRMOD; in SCREEN 0 LINLEN: up to 40 the WIDTH 40 table
; out: HL = base address
;
palette_vram:
                ld      a,(SCRMOD)
                or      a
                call    z,palette_width
                inc     a
                ld      hl,palette_vram_table
                add     a,a
                add     a,l
                ld      l,a
                ld      a,h
                adc     a,0
                ld      h,a
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ret

palette_width:
                ld      h,a
                ld      a,(LINLEN)
                cp      41
                ld      a,h
                ret     nc
                dec     a
                ret

palette_vram_table:
                dw      $0400           ; SCREEN 0 - WIDTH 40
                dw      $0f00           ; SCREEN 0 - WIDTH 80
                dw      $2020           ; SCREEN 1
                dw      $1b80           ; SCREEN 2
                dw      $2020           ; SCREEN 3
                dw      $1b80           ; SCREEN 4
                dw      $7680           ; SCREEN 5
                dw      $7680           ; SCREEN 6
                dw      $fa80           ; SCREEN 7
                dw      $fa80           ; SCREEN 8

palette_vram_init:
                dw      $000,$000,$611,$733,$117,$327,$151,$627
                dw      $171,$373,$661,$664,$411,$265,$555,$777

;-------------------------------------
; $017D BEEP
; Function:  Plays the sound that SET BEEP stored in the clock chip (block 2,
;            register 10: bits 3-2 the sound, bits 1-0 the volume), then
;            GICINI: the PSG silent and PLAY's state reset
; Registers: All but IY
; NOTE: interrupts are on afterwards; an MSX2+ returns them as they came.
beep:
                ld      a,i             ; P/V: interrupts on
                jp      pe,beep_iff
                ld      a,i             ; again: an NMOS Z80 reads P/V 0 when
beep_iff:                               ; an interrupt comes during LD A,I
                push    af
                push    iy
                di
                ld      a,13
                out     (RTC_ADDR),a
                in      a,(RTC_DATA)    ; MODE: put back below
                and     $0F
                ld      d,a
                ld      c,$2A
                call    redclk
                ld      b,a
                ld      a,13
                out     (RTC_ADDR),a
                ld      a,d
                out     (RTC_DATA),a
                ei
                ld      a,b
                and     3
                ld      e,a
                ld      d,0
                ld      hl,beep_levels
                add     hl,de
                ld      c,(hl)          ; C = volume
                ld      hl,beep_long
                add     hl,de
                add     hl,de           ; HL = where the steps' length is
                ld      a,b
                and     $0C
                jr      z,beep_single
                cp      $08
                jr      c,beep_chord
                push    af
                ld      de,$07BE        ; tone A only
                call    beep_psg
                pop     af
                ld      de,beep_two
                jr      z,beep_tones
                ld      de,beep_short - beep_long
                add     hl,de
                ld      de,beep_three
beep_tones:
                ld      a,(de)
                or      a
                jr      z,beep_end
                push    de
                ld      e,a
                ld      d,0
                call    beep_psg        ; R0
                ld      de,$0100
                call    beep_psg
                call    beep_decay
                pop     de
                inc     de
                jr      beep_tones

beep_single:
                ld      de,$0055
                call    beep_psg
                ld      de,$0100
                call    beep_psg
                ld      de,$07BE
                call    beep_psg
                ld      d,8
                ld      e,c
                call    beep_psg
                ld      hl,BEEP_SINGLE_LEN
                call    beep_wait
                jr      beep_end

beep_chord:
                push    hl
                ld      hl,beep_chord_regs
                ld      b,7
beep_chord_lp:
                ld      d,(hl)
                inc     hl
                ld      e,(hl)
                inc     hl
                call    beep_psg
                djnz    beep_chord_lp
                pop     hl
                call    beep_decay
beep_end:
                ld      ix,$0090        ; GICINI
                ld      iy,(EXPTBL - 1)
                call    calslt
                ei
                pop     iy
                pop     af
        IF VDP = V9958
                ret     pe
                di
        ENDIF
                ret

; Channels A, B and C from volume C down to 1.
; Input:   HL = where the length of a step is
; Changes: AF, B, DE
beep_decay:
                push    bc
                push    hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
beep_decay_lp:
                ld      e,c
                ld      d,8
                call    beep_psg
                inc     d
                call    beep_psg
                inc     d
                call    beep_psg
                push    hl
                call    beep_wait
                pop     hl
                dec     c
                jr      nz,beep_decay_lp
                pop     hl
                pop     bc
                ret

; Waits HL times 30 cycles. Changes: AF, HL
beep_wait:
                dec     hl
                ld      a,h
                or      l
                jr      nz,beep_wait
                ret

; PSG register D := E; the interrupt routine selects registers too.
; Changes: A
beep_psg:
                di
                ld      a,d
                out     (PSG_REGS),a
                ld      a,e
                out     (PSG_DATA),a
                ei
                ret

BEEP_SINGLE_LEN: equ    4785            ; about 43 ms
beep_levels:    db      4,7,10,15
beep_long:      dw      10081,5760,4032,2688    ; volume steps of 365 ms in all
beep_short:     dw      3360,1920,1344,896      ; and of 122 ms
beep_two:       db      $2A,$35,0
beep_three:     db      $6B,$47,$55,0
beep_chord_regs:
                db      7,$B8, 2,$A7, 3,0, 4,$A8, 5,0, 0,$A6, 1,0

;-------------------------------------
; $0181 PROMPT
; Function:  Prints the prompt that SET PROMPT stored in the clock chip (block
;            3: the ID 2, then up to 6 characters, low nibble first), or "Ok";
;            then a new line
; Registers: All but IY; interrupts are on afterwards
prompt:
                ld      c,$30
                call    redclk
                cp      2
                ld      hl,prompt_ok
                jr      nz,print_line
                ld      b,6
prompt_lp:
                inc     c
                call    redclk
                ld      l,a
                inc     c
                call    redclk
                rlca
                rlca
                rlca
                rlca
                or      l
                jr      z,prompt_end
                call    chput_main
                djnz    prompt_lp
prompt_end:
                ld      hl,prompt_none
; Prints the string at HL, up to a 0 or two spaces, and a new line.
print_line:
                ld      a,(hl)
                or      a
                jr      z,print_line_end
                inc     hl
                cp      $20
                jr      nz,print_line_chr
                cp      (hl)
                jr      z,print_line_end
print_line_chr:
                call    chput_main
                jr      print_line
print_line_end:
                ld      a,$0D
                call    chput_main
                ld      a,$0A
                call    chput_main
                ei
                ret
prompt_ok:      db      "Ok"
prompt_none:    db      0

; CHPUT in the main ROM. Registers: AF
chput_main:
                push    ix
                push    iy
                ld      ix,$00A2
                ld      iy,(EXPTBL - 1)
                call    calslt
                pop     iy
                pop     ix
                ret

;-------------------------------------
; $0185 SDFSCR
; Function:  Applies the clock chip's settings (block 2, whatever its ID):
;            screen mode, interlace, width, colours, key click, printer type
;            and cassette speed. The function key line is off afterwards.
; Registers: All but IY; interrupts are on after a switch to 80 columns and
;            otherwise as they were
sdfscr:
                ld      c,$29           ; the switches
                call    redclk
                ld      b,a
                and     2
                neg
                sbc     a,a             ; $FF if the bit is set
                ld      (CLIKSW),a
                ld      a,b
                and     4
                neg
                sbc     a,a
                ld      (NTMSXP),a
                ld      hl,CS120
                bit     3,b
                jr      z,sdfscr_tape
                ld      hl,CS240        ; 2400 baud
sdfscr_tape:
                ld      de,LOW_
                ld      bc,5
                ldir
                xor     a
                ld      (CNSDFG),a
                ld      hl,FORCLR       ; then BAKCLR and BDRCLR
                ld      bc,$0326
sdfscr_colours:
                call    redclk
                ld      (hl),a
                inc     hl
                inc     c
                djnz    sdfscr_colours
                ld      c,$24           ; the width, low nibble first
                call    redclk
                ld      e,a
                inc     c
                call    redclk
                rlca
                rlca
                rlca
                rlca
                or      e
                ld      e,a
                ld      c,$23
                call    redclk
                ld      hl,RG8SAV+9-8
                res     3,(hl)
                bit     1,a
                jr      z,sdfscr_mode
                set     3,(hl)          ; interlace
sdfscr_mode:
                ld      d,a
                ld      a,e             ; CLMLST: the last multiple of 14 in the
sdfscr_columns: sub     14              ; width, less 14
                jr      nc,sdfscr_columns
                add     a,14            ; the width modulo 14
                cpl
                add     a,e             ; width - modulo - 1
                sub     13
                ld      (CLMLST),a
                ld      a,e
                bit     0,d
                jr      nz,sdfscr_screen1
                ld      (LINL40),a
                ld      hl,RG0SAV
                ld      a,(hl)
                push    af
                call    $00D5           ; INITXT
                pop     af
                cpl
                ld      hl,RG0SAV
                and     (hl)
                and     4
                ret     z
                ei                      ; now 80 columns, and it was not before
                ret
sdfscr_screen1:
                ld      (LINL32),a
                jp      $00D9           ; INIT32

;-------------------------------------
; $0189 SETSCR
; Function:  SDFSCR, then the function key line if the settings have it on, and
;            the version
; Registers: All but IY; interrupts are on afterwards
setscr:
                call    sdfscr
                ld      c,$29
                call    redclk
                rra
                call    c,dspfnk
                ld      hl,setscr_text
                jp      print_line
setscr_text:
                include "../derived/asm/version.asm"
                db      0

;
; internal, wait for VDP command to end and execute the next one
;
exec_cmd:
                ld      a,2
                call    vdpsta
                rra
                jr      c,exec_cmd

                di
                ld      a,32
                out     (VDP_ADDR),a
                ld      a,128+ 17
                out     (VDP_ADDR),a

                ld      bc,14 *256+ VDP_REGS
                ld      hl,SX
                otir
                ret

blt_clip:
                ld      a,b
                or      c
                scf
                ret     z

                ld      a,d
                or      e
                scf
                ret     z

                push    hl
                ld      hl,256
                ld      a,(SCRMOD)
                and     6                       ; SCREEN 6 or 7
                cp      6
                ld      a,(SCRMOD)
                jr      nz,blt_clip_x           ; SCREEN 5 or 8 => X-max = 256
                inc     h                       ; x-max = 512
blt_clip_x:
                or      a
                sbc     hl,bc
                pop     hl
                ret     c

                push    hl
                ld      hl,212
                or      a
                sbc     hl,de
                pop     hl
                ret

;-------------------------------------
; $0191 BLTVV
; Function:  Copy from VRAM to VRAM
; Input:     SX, SY, DX, DY, NX, NY, ARG_, L_OP
; Registers: All
bltvv:
                ld      bc,(NX)
                ld      de,(NY)
                call    blt_clip
                ret     c

                call    exec_cmd

                ld      a,(hl)
                and     15
                or      $90                     ; LMMM
                out     (c),a
                ei
                or      a
                ret

;-------------------------------------
; $0195 BLTVM
; Function:  Copy from RAM to VRAM
; Input:     SX = address of screen data in RAM: NX, NY (words), the dots
;            DX, DY, ARG_, L_OP
; Output:    NX, NY as in the screen data
;            C-flag set, and nothing done, if NX or NY is 0 or more than the
;            screen has
; Registers: All
bltvm:
                ld      hl,(SX)
                ld      ix,blt_ram_in
; From HL; the routine at IX gives the bytes after NX and NY.
bltvm_from:
                ld      c,(hl)                  ; read NX from screen data to BC
                inc     hl
                ld      b,(hl)
                inc     hl

                ld      e,(hl)                  ; read NY from screen data to DE
                inc     hl
                ld      d,(hl)
                inc     hl

                call    blt_clip
                ret     c
                ld      (NX),bc
                ld      (NY),de

                ; E = a dot's bits; D has a 1 for each dot that needs a new byte
                ld      a,(SCRMOD)
                ld      de,$FFFF
                cp      8
                jr      z,bltvm_first
                ld      de,$1103
                cp      6
                jr      z,bltvm_first
                ld      de,$550F
bltvm_first:
                call    bltvm_byte
                push    bc
                push    hl
                ld      hl,CDUMMY
                ld      b,(hl)
                push    bc
                ld      (hl),a                  ; the first dot goes with the command
                call    exec_cmd
                pop     af
                ld      (CDUMMY),a

                ld      a,(hl)
                and     15
                or      $b0                     ; LMMC
                out     (c),a
                ld      a,$80 + 44
                call    scan_r17
                ei
                pop     hl
                pop     bc
                ld      a,(NY)
                ld      b,a                     ; 212 rows at most

                ; DE' = minus the dots between X and the screen's edge
                exx
                ld      de,(DX)
                ld      a,(ARG_)
                and     4                       ; DIX
                jr      z,bltvm_right
                ld      a,e
                cpl
                ld      e,a
                ld      a,d
                cpl
                ld      d,a
bltvm_right:
                ld      a,(SCRMOD)
                sub     6
                cp      2
                sbc     a,a
                cpl
                or      $FE                     ; SCREEN 6 and 7: X has 9 bits
                or      d
                ld      d,a
                ; HL' = a row's dots past the edge, DE' = those before it
                ld      hl,(NX)
                add     hl,de
                jr      c,bltvm_clipped
                ld      hl,0
                ld      de,(NX)
                jr      bltvm_counts
bltvm_clipped:
                xor     a
                sub     e
                ld      e,a
                sbc     a,a
                sub     d
                ld      d,a
bltvm_counts:
                call    bltvm_count
                ex      de,hl
                call    bltvm_count
                ex      de,hl
                ld      b,d
                ld      c,e
                jr      bltvm_sent              ; the first dot went with the command

; The VDP takes a dot in less time than this loop needs for one, so there is no
; wait for TR.
bltvm_row:
                ld      b,d
                ld      c,e
bltvm_loop:
                exx
                call    bltvm_get
                exx
                out     (VDP_REGS),a
bltvm_sent:
                djnz    bltvm_loop
                dec     c
                jr      nz,bltvm_loop
                ld      b,h
                ld      c,l
                inc     c
                jr      bltvm_past
bltvm_skip:
                exx                             ; past the edge: the VDP is at the
                call    bltvm_get               ; next row already
                exx
                djnz    bltvm_skip
bltvm_past:
                dec     c
                jr      nz,bltvm_skip
                exx
                dec     b                       ; the rows
                exx
                jr      nz,bltvm_row
                call    wait_ce
                xor     a
                ret

; A number of dots for a loop with DJNZ and DEC C: D and E for B and C
; Input:     DE = the number; 0 gives E = 0
; Registers: AF, DE
bltvm_count:
                dec     de
                ld      a,e
                inc     a
                ld      e,d
                ld      d,a
                inc     e
                ret

; A = the next dot of the screen data
; Input:     C = the current byte, HL = the next one, D and E: see above
; Registers: AF, C, D, HL
bltvm_get:
                rlc     d
                jr      nc,bltvm_dot
bltvm_byte:
                call    blt_ix
bltvm_dot:
                ld      a,c
                bit     7,e
                ret     nz                      ; SCREEN 8
                rlca
                rlca
                bit     2,e
                jr      z,bltvm_mask            ; SCREEN 6
                rlca
                rlca
bltvm_mask:
                ld      c,a
                and     e
                ret

blt_ix:
                jp      (ix)
blt_ram_in:
                ld      c,(hl)
                inc     hl
                ret
blt_ram_out:
                ld      (hl),a
                inc     hl
                ret

;-------------------------------------
; $0199 BLTMV
; Function:  Copy from VRAM to RAM
; Input:     SX, SY, NX, NY, ARG_
;            DX = address of screen data in RAM
; Output:    the screen data: NX, NY (words), then the dots row by row, the
;            first in a byte's highest bits, without a gap between rows; the
;            rest of the last byte is 0
;            C-flag set if NX or NY is 0
; Registers: All
; Remark:    Always writes NX x NY dots: when the source runs off the screen
;            the VDP stops early and the last dot it gave is repeated.
bltmv:
                ld      hl,(DX)
                ld      ix,blt_ram_out
; To HL; the routine at IX takes the bytes after NX and NY.
bltmv_to:
                ld      bc,(NX)
                ld      de,(NY)
                ld      (hl),c                  ; write NX to screen data
                inc     hl
                ld      (hl),b
                inc     hl
                ld      (hl),e                  ; write NY to screen data
                inc     hl
                ld      (hl),d
                inc     hl
                ld      a,b
                or      c
                scf
                ret     z
                ld      a,d
                or      e
                scf
                ret     z

                push    hl
                call    exec_cmd
                ld      a,$A0                   ; LMCM
                out     (c),a
                ei
                pop     hl

                ld      a,(SCRMOD)              ; B = 1 shifted left by 8 minus the
                ld      b,$01                   ; bits in a dot
                cp      8
                jr      z,bltmv_bits
                ld      b,$40
                cp      6
                jr      z,bltmv_bits
                ld      b,$10
bltmv_bits:
                ld      c,1                     ; the byte being filled; the 1
                                                ; leaves it when it is full
                ld      de,(NY)
bltmv_wait:                                     ; for the first dot; each later one is
                ld      a,2                     ; there long before the loop comes back
                call    vdpsta
                and     $81                     ; TR: a dot is ready, CE: busy
                dec     a
                jr      z,bltmv_wait            ; not ready, but busy
bltmv_row:
                push    de
                ld      de,(NX)
bltmv_dot:
                ld      a,b
                cp      1
                jr      nz,bltmv_shift
                ld      c,0                     ; SCREEN 8: a dot is a byte
                jr      bltmv_read
bltmv_shift:
                sla     c                       ; make room for the dot
                rla
                jr      nc,bltmv_shift
bltmv_read:
                push    af                      ; A = 1: the byte is full, else 0
                ld      a,7
                call    vdpsta
                or      c
                ld      c,a
                pop     af
                dec     a
                jr      nz,bltmv_next
                ld      a,c
                call    blt_ix
                ld      c,1
bltmv_next:
                dec     de
                ld      a,d
                or      e
                jr      nz,bltmv_dot
                pop     de
                dec     de
                ld      a,d
                or      e
                jr      nz,bltmv_row
                ld      a,c
                dec     a
                ret     z                       ; no byte is left half filled
                ld      a,c
bltmv_fill:
                add     a,a
                jr      nc,bltmv_fill
                call    blt_ix
                or      a
                ret

;-------------------------------------
; The disk forms of the block transfers. The file calls are in the main ROM
; (blt_file), since a disk ROM needs that in page 0. On the stack is a frame:
; the FCB, then a buffer. The word after the block, which the references also
; write, points to it during the call.
; A file error goes to H.ERRO with the BASIC error number in E.
BLT_FILE:       equ     $3B00                   ; blt_file in the main ROM
BLT_PTR:        equ     SX+15
BLT_FCB:        equ     37
BLT_BUF:        equ     128
BLT_FRAME:      equ     BLT_FCB+BLT_BUF
BLT_DONE:       equ     $8003                   ; what the references leave in the
                                                ; name's field and after the block
; Input:     A = 0 open, 1 create, 2 read, 3 write, 4 close; HL = the frame
;            DE = the name (open, create) or the bytes (read, write)
;            BC = how many
; Registers: AF, BC
blt_file:
                push    ix
                push    iy
                ld      ix,BLT_FILE
                ld      iy,(EXPTBL - 1)
                call    calslt
                pop     iy
                pop     ix
                ret

;-------------------------------------
; $019D BLTVD
; Function:  Copy from a disk file to VRAM
; Input:     SX = address of the file's name, in quotes, then a 0
;            DX, DY, ARG_, L_OP
; Output:    NX, NY as in the file, which is screen data as BLTVM's
; Registers: All
bltvd:
                ld      de,(SX)
                ld      hl,-BLT_FRAME
                add     hl,sp
                ld      sp,hl
                xor     a
                call    blt_file
                ld      (BLT_PTR),hl
                ld      hl,BLT_DONE
                ld      (SX),hl
                call    blt_fill
                ld      ix,blt_in
                call    bltvm_from
                sbc     a,a
blt_free:
                ld      hl,(BLT_PTR)
                ld      de,BLT_FRAME
                add     hl,de
                ld      sp,hl
                ld      hl,BLT_DONE
                ld      (BLT_PTR),hl
                add     a,a
                ret

; C = the next byte of the file; HL = its place in the buffer, and the next
; Registers: C, HL
blt_in:
                ld      c,(hl)
                inc     hl
                push    af
                call    blt_at_end
                jr      nz,blt_in_end
                exx                             ; BLTVM's counts
                push    bc
                push    de
                push    hl
                exx
                call    blt_fill
                exx
                pop     hl
                pop     de
                pop     bc
                exx
blt_in_end:
                pop     af
                ret

; Z if HL is at the buffer's end. Registers: F
blt_at_end:
                push    de
                push    hl
                ld      de,(BLT_PTR)
                and     a
                sbc     hl,de
                ld      de,BLT_FRAME
                sbc     hl,de
                pop     hl
                pop     de
                ret

; HL = the frame, DE = its buffer. Registers: F
blt_buffer:
                ld      hl,(BLT_PTR)
                ld      de,BLT_FCB
                add     hl,de
                ex      de,hl
                ld      hl,(BLT_PTR)
                ret

; Fills the buffer from the file; HL = the buffer. Registers: AF, HL
blt_fill:
                push    bc
                push    de
                call    blt_buffer
                ld      bc,BLT_BUF
                ld      a,2
                jr      blt_buffer_file

; Writes the buffer's bytes before HL to the file; HL = the buffer
; Registers: AF, HL
blt_flush:
                push    bc
                push    de
                push    hl
                call    blt_buffer
                ex      (sp),hl
                and     a
                sbc     hl,de
                ld      b,h
                ld      c,l
                pop     hl
                ld      a,3
blt_buffer_file:
                call    blt_file
                ex      de,hl
                pop     de
                pop     bc
                ret

;-------------------------------------
; $01A1 BLTDV
; Function:  Copy from VRAM to a disk file
; Input:     SX, SY, NX, NY, ARG_
;            DX = address of the file's name, in quotes, then a 0
; Output:    the file: screen data as BLTMV's
; Registers: All
bltdv:
                ld      de,(DX)
                ld      hl,-BLT_FRAME
                add     hl,sp
                ld      sp,hl
                ld      a,1
                call    blt_file
                ld      (BLT_PTR),hl
                ld      de,BLT_DONE
                ld      (DX),de
                ld      de,BLT_FCB
                add     hl,de
                ld      ix,blt_out
                call    bltmv_to
                sbc     a,a
                push    af
                call    blt_flush
                ld      hl,(BLT_PTR)
                ld      a,4
                call    blt_file
                pop     af
                jp      blt_free

; Puts A in the buffer at HL, and writes the buffer when it is full.
; Registers: AF, HL
blt_out:
                ld      (hl),a
                inc     hl
                call    blt_at_end
                ret     nz
                jr      blt_flush

;-------------------------------------
; $01A5 BLTMD
; Function:  Copy from a disk file to RAM
; Input:     HL = the block: the address of the file's name (in quotes, then a
;                 0), a word not used, the first and the last address in RAM
; Registers: All
; Remark:    Reads up to the file's end. A last address just before the first
;            reads nothing.
bltmd:
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                inc     hl
                inc     hl
                ld      c,(hl)
                inc     hl
                ld      b,(hl)
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                xor     a
                jr      blt_ram

;-------------------------------------
; $01A9 BLTDM
; Function:  Copy from RAM to a disk file
; Input:     HL = the block: the first and the last address in RAM, and the
;                 address of the file's name, in quotes, then a 0
; Registers: All
bltdm:
                ld      c,(hl)
                inc     hl
                ld      b,(hl)
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ex      de,hl
                ld      a,1

; BC = the first address, HL = the last, DE = the name, A = 0 to read, 1 to write
blt_ram:
                push    af
                and     a
                sbc     hl,bc
                inc     hl
                pop     af
                push    hl                      ; how many
                push    bc
                push    af
                ld      hl,-BLT_FCB
                add     hl,sp
                ld      sp,hl
                call    blt_file
                push    hl
                ld      de,BLT_FCB+1
                add     hl,de
                ld      a,(hl)                  ; A as it came
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                ld      c,(hl)
                inc     hl
                ld      b,(hl)
                pop     hl
                add     a,2
                call    blt_file
                ld      a,4
                call    blt_file
                ld      de,BLT_FCB
                add     hl,de
                ld      sp,hl
                pop     af
                pop     de
                pop     hl
                ld      a,h
                or      l
                jr      nz,blt_ram_end
                ld      de,BLT_DONE
blt_ram_end:
                ld      (BLT_PTR),de
                xor     a
                ret

;-------------------------------------
; $0131 VDPSTA
; Input:   A - status register
; Output:  A - its value; interrupts off
; Changes: F
vdpsta_sub:
                call    vdpsta
                di
                ret

;-------------------------------------
; $01AD NEWPAD
; Function:  Reads a light pen, mouse or trackball; GTPAD calls it for 8-19
; Input:     A  - 8: light pen: not supported, $00
;                 9: X (XSAVE), 10: Y (YSAVE), 11: pen switch: $00
;                 12-15: mouse or trackball in port 1, 16-19: in port 2
;                 +0: read the device, store X and Y, $FF
;                 +1: X offset (XSAVE)
;                 +2: Y offset (YSAVE)
;                 +3: $00
;                 other numbers: as 12 + their low two bits, but 0 is +1
; Output:    A  - value; interrupts on
; Registers: All
; Remark:    Each flip of pin 8 makes a mouse show the next 4 bits of its
;            offsets on pins 1-4: X high, X low, Y high, Y low, then a second
;            round in which the offsets are 0. A trackball shows its X offset
;            + 8 while pin 8 is low and Y + 8 while it is high. Read 6, the
;            first of the second round, is 7-9 only for a trackball.
newpad:
        IF DEFINED SUB_MSXTR
                cp      12              ; a turbo R has no touch pad or light pen
                jr      nc,newpad_mouse
                xor     a
                ret
newpad_mouse:
        ENDIF
                ld      b,a
                sub     8
                ret     z               ; 8: no light pen: A = $00
                sub     4
                jr      z,newpad_fetch  ; 12
                sub     4
                jr      z,newpad_fetch  ; 16
                ld      a,b             ; the others go by their low two bits
                and     3
                xor     3
                ret     z               ; 11, 15, 19: A = $00
                ld      hl,YSAVE
                dec     a
                jr      z,newpad_read   ; Y
                ld      hl,XSAVE
newpad_read:
                ld      a,(hl)
                ret

newpad_fetch:
                di
                ld      a,15
                out     (PSG_REGS),a
                in      a,(PSG_STAT)
                and     $80             ; keep the kana lamp
                or      $0F             ; pins 6 and 7 high, pin 8 low
                ld      d,$10           ; D = pin 8: R15 bit 4 for port 1
                bit     4,b
                jr      z,newpad_port1
                or      $40             ; port 2
                ld      d,$20           ;   pin 8: bit 5
newpad_port1:
                ld      c,0
                call    newpad_io       ; read 1: trackball X
                ld      e,a
                ld      b,4
newpad_xy:
                ld      a,d
                call    newpad_io       ; reads 2-5: mouse X and Y, 2: trackball Y
                add     hl,hl
                add     hl,hl
                add     hl,hl
                add     hl,hl
                or      l
                ld      l,a             ; H = mouse X, L = mouse Y
                djnz    newpad_xy
                ld      a,d
                call    newpad_io       ; read 6
                push    af
                ld      b,3
newpad_end:
                ld      a,d
                call    newpad_io       ; pin 8 back low
                djnz    newpad_end
                pop     af
                sub     7
                cp      3
                jr      c,newpad_trackball
                xor     a
                sub     h
                ld      (XSAVE),a       ; the mouse counts the other way
                xor     a
                sub     l
                jr      newpad_y
newpad_trackball:
                ld      a,e
                sub     8
                ld      (XSAVE),a
                ld      a,h
                rrca
                rrca
                rrca
                rrca
                and     $0F
                sub     8
newpad_y:
                ld      (YSAVE),a
                ld      a,$FF
                ei
                ret

; Flip the R15 bits in A, write R15, wait and read pins 1-4.
; Input:   C = R15
; Output:  A = pins 1-4, C = new R15
; Changes: F
newpad_io:
                xor     c
                ld      c,a
                ld      a,15
                out     (PSG_REGS),a
                ld      a,c
                out     (PSG_DATA),a
                ld      a,14
                out     (PSG_REGS),a
                push    bc
                ld      b,24            ; about 400 cycles for the device
newpad_wait:
                djnz    newpad_wait
                pop     bc
                in      a,(PSG_STAT)
                and     $0F
                ret

;-------------------------------------
; $01B5 CHGMDP
; Input:   A = screen mode
; Changes: all
chgmdp:
                cp      9
                call    c,leave_yjk
                call    chgmod
                call    iniplt
                and     a               ; F = $10
                ret

;-------------------------------------
; $01BD KNJPRT
; Function:  Draws a character of the kanji ROM at the graphics accumulator, in
;            SCREEN 5 and up, and moves the accumulator 16 to the right
; Input:     BC - JIS code: B $21-$27 or $30-$4F, on an MSX2+ also $50-$74;
;                 C $21-$7E. Nothing is done for another code
;            A  - 0: 16 x 16; 1: the even rows only, as 8 lines; other: the
;                 odd rows
;            GRPACX, GRPACY for the position
;            ATRBYT, BAKCLR for the colours
;            LOGOPR for logical operator
; Registers: F, IX
; Remark:    Without a kanji ROM the character is a solid block. It is drawn in
;            cells of 8 x 8. A cell that starts right of the screen goes to
;            the start of the next cell line instead. Interrupts are on
;            afterwards.
knjprt:
                push    hl
                push    de
                push    bc
                push    af
                call    knj_number
                jr      c,knj_done
                ld      a,(SCRMOD)
                cp      5
                jr      c,knj_drawn
                push    hl
                call    screen_width
                ld      hl,(GRPACX)
                and     a
                sbc     hl,de
                pop     hl
                jr      nc,knj_drawn
                pop     af
                push    af
                call    knj_draw
knj_drawn:
                ld      hl,(GRPACX)
                ld      de,16
                add     hl,de
                ld      (GRPACX),hl
knj_done:
                pop     af
                pop     bc
                pop     de
                pop     hl
                ei
                ret

; HL = the number in the kanji ROM of the character BC; C-flag set if it has none
; Registers: AF, BC, DE
knj_number:
                ld      a,c
                sub     $21
                cp      $7F - $21
                ccf
                ret     c
                ld      a,b
                cp      $21
                ret     c
                ld      de,$20                  ; rows of 96, from $2020
                cp      $28
                jr      c,knj_row
                cp      $30
                ret     c
                ld      de,$220                 ; no characters for $28-$2F
                cp      $50
                jr      c,knj_row
        IF VDP = V9958
                cp      $75
                ccf
                ret     c
        ELSE
                scf                             ; level 2 is for the MSX2+
                ret
        ENDIF
knj_row:
                ld      a,b
                sub     $20
                ld      l,a
                ld      h,0
                ld      b,h                     ; BC = the cell
                push    de
                ld      d,h
                ld      e,l
                add     hl,hl
                add     hl,de
                pop     de
                add     hl,hl
                add     hl,hl
                add     hl,hl
                add     hl,hl
                add     hl,hl                   ; x 96
                add     hl,bc
                and     a
                sbc     hl,de
                and     a
                ret

; Draws character HL in mode A at the graphics accumulator
; Registers: AF, BC, DE, HL
knj_draw:
                ex      de,hl
                ld      hl,-32
                add     hl,sp
                ld      sp,hl
                push    af
                ld      c,$D8                   ; the ports of characters 0-$FFF
                bit     4,d
                jr      z,knj_port
                ld      c,$DA                   ; and of $1000-$1FFF
knj_port:
                ld      a,e
                and     $3F
                out     (c),a
                inc     c
                ex      de,hl
                add     hl,hl
                add     hl,hl
                ld      a,h
                and     $3F
                out     (c),a
                ex      de,hl
                push    hl
                ld      b,32                    ; four cells: the upper left, the
                inir                            ; upper right, the two below
                pop     hl
                pop     af
                ld      c,a
                and     a
                jr      z,knj_full
                dec     a
                jr      z,knj_rows
                inc     hl
knj_rows:
                call    knj_pair
                jr      knj_drop
knj_full:
                call    knj_pair
                ld      de,16
                add     hl,de
                ld      de,(GRPACY)
                push    de
                push    hl
                ld      hl,8
                add     hl,de
                ld      (GRPACY),hl
                pop     hl
                call    knj_pair
                pop     hl
                ld      (GRPACY),hl
knj_drop:
                ld      hl,32
                add     hl,sp
                ld      sp,hl
                ret

; Draws the cell at HL at the accumulator and the one 8 bytes on to its right,
; or neither if the accumulator is above or below the screen
; Input:     C = 0: a cell is 8 bytes; other: every second byte of these 8 and
;            of the 8 bytes 16 on
; Registers: AF, B, DE
knj_pair:
                push    hl
                call    knj_cell
                pop     hl
                ret     c                       ; the left one is below the screen
                push    hl
                ld      hl,(GRPACY)
                push    hl
                ld      hl,(GRPACX)
                push    hl
                ld      de,8
                add     hl,de
                ld      (GRPACX),hl
                call    screen_width
                and     a
                sbc     hl,de
                call    nc,grpsub_newline
                pop     de
                pop     hl
                ex      (sp),hl
                push    de
                push    hl
                ld      de,8
                add     hl,de
                call    knj_cell
                pop     hl
                pop     de
                ld      (GRPACX),de
                pop     de
                ld      (GRPACY),de
                ret

; Draws the cell at HL at the accumulator. Input: C as knj_pair
; Output:    C-flag set if the accumulator is above or below the screen
; Registers: AF, B, DE, HL
knj_cell:
                ld      de,PATWRK
                ld      b,8
knj_byte:
                ld      a,(hl)
                ld      (de),a
                inc     de
                inc     hl
                ld      a,c
                and     a
                jr      z,knj_next
                inc     hl
                ld      a,b
                cp      5
                jr      nz,knj_next
                push    de
                ld      de,8
                add     hl,de
                pop     de
knj_next:
                djnz    knj_byte
                call    grpsub_lines
                ret     c
                push    bc
                call    grpsub_cell
                pop     bc
                and     a
                ret

;-------------------------------------
; $01F5 REDCLK
; Function:  Read clock-RAM
; Input:     C  - clock-RAM address
;                 xxBBAAAA
;                   ||++++-- address
;                   ++------ Block-number
; Output:    A  - Read value in lowest four bits
; Registers: F
redclk:
                push    bc
                ld      a,13
                out     (RTC_ADDR),a
                ld      a,c
                rrca
                rrca
                rrca
                rrca
                and     3
                ld      b,a
                in      a,(RTC_DATA)
                and     $0C             ; keep the timer and alarm enables
                or      b
                pop     bc
                out     (RTC_DATA),a
                ld      a,c
                and     15
                out     (RTC_ADDR),a
                in      a,(RTC_DATA)
                and     15
                ret

;-------------------------------------
; $01F9 WRTCLK
; Function:  Write clock-RAM
; Input:     C  - clock-RAM address
;                 xxBBAAAA
;                   ||++++-- address
;                   ++------ Block-number
;            A  - Value to write
; Registers: F
wrtclk:
                push    bc
                ld      b,a
                push    bc
                ld      a,13
                out     (RTC_ADDR),a
                ld      a,c
                rrca
                rrca
                rrca
                rrca
                and     3
                ld      b,a
                in      a,(RTC_DATA)
                and     $0C             ; keep the timer and alarm enables
                or      b
                pop     bc
                out     (RTC_DATA),a
                ld      a,c
                and     15
                out     (RTC_ADDR),a
                ld      a,b
                and     15
                out     (RTC_DATA),a
                pop     bc
                ret

; Empty space until end of page.
                ds      $4000 - $

; vim:ts=8:expandtab:filetype=z8a:syntax=z8a:
