; C-BIOS video routines
;
; Copyright (c) 2002-2005 BouKiCHi.  All rights reserved.
; Copyright (c) 2003 Reikan.  All rights reserved.
; Copyright (c) 2004-2006 Maarten ter Huurne.  All rights reserved.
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

;--------------------------------
; 0047$ WRTVDP
; Function : write data in the VDP-register
; Input    : B  - data to write
;            C  - number of the register
; Output   : RG0SAV(F3DF)-RG7SAV(F3E6), RG8SAV(FFE7)-RG23SAV(FFF6) and, with
;            a V9958, RG25SAV(FFFA)-RG27SAV(FFFC)
; Registers: AF, BC
; C is kept. The VDP sees only the low bits of C, so a register number with
; bit 7 set (High Way Star writes $80-$87) still writes registers 0-7, but
; leaves RG0SAV-RG7SAV alone: on MSX1 B is stored at RG0SAV + C, past them;
; on MSX2 only registers below $80 have a copy in RAM.
; On MSX2 the sub-ROM's WRTVDP returns A = 0 and keeps B. The main ROM's does
; so from R#8 on, and for R#0 when bit 0 (digitize) changes; for the rest of
; R#0-R#7 it returns A = the data and B = 0, as on MSX1.
wrtvdp:
                ld      a,c
                or      a
                jr      nz,wrtvdp_not0
                ld      a,(RG0SAV)
                xor     b
                rrca                            ; Cy: bit 0 changes
                call    c,wrtvdp_digit
                jr      nc,wrtvdp_msx1
                jr      wrtvdp_ext
wrtvdp_not0:
                cp      8
                jr      c,wrtvdp_msx1
wrtvdp_ext:
                push    hl
                push    bc
                call    wrtvdp_out
                ld      a,c
                ld      hl,RG0SAV
                cp      8
                jr      c,wrtvdp_sav
                ld      hl,RG8SAV - 8
                cp      24
                jr      c,wrtvdp_sav
        IF VDP = V9958
                jr      z,wrtvdp_nosav
                ld      hl,RG25SAV - 25
                cp      28
                jr      c,wrtvdp_sav
        ENDIF
                jr      wrtvdp_nosav
wrtvdp_sav:
                ld      a,b
                ld      b,0
                add     hl,bc
                ld      (hl),a
wrtvdp_nosav:
                pop     bc
                pop     hl
                xor     a
                ret

wrtvdp_msx1:
                call    wrtvdp_out
                push    hl
                ld      hl,RG0SAV
                ld      a,b
                ld      b,0
                add     hl,bc
                ld      (hl),a
                pop     hl
                ret

;--------------------------------
; $0056 FILVRM
; Function : fill VRAM with value
; Input    : A  - data byte
;            BC - length of the area to be written
;            HL - start address:
;                 * SCREEN 0..4 -> 14-bit address
;                 * SCREEN 5+ -> 17-bit address (uses ACPAGE)
;                 Using 14-bit address for SCREEN4 doesn't really make sense,
;                 but that's what we have to follow to be compatible.
; Registers: AF, BC
; The published FILVRM. In SCREEN 0-4 with ACPAGE not 0 it fills from
; ACPAGE * $100 + the fill byte, as on the MSX2 machines (see nset_addr).
filvrm_entry:
                push    af
                ld      a,(ACPAGE)
                or      a
                jr      z,filvrm_page0
                pop     af
                push    af
                push    de
                ld      e,a
                call    nsetwr
                pop     de
                jr      filvrm_cont
filvrm_page0:
                pop     af
filvrm:
                push    af
                ld      a,(SCRMOD)
                cp      5
                jr      nc,filvrm_new
                call    setwrt
                jr      filvrm_cont
filvrm_new:
                call    nsetwr
filvrm_cont:
                dec     bc
                inc     c
                ld      a,b
                ld      b,c
                ld      c,a
                inc     c
                pop     af
                ; Note: Interrupts should be enabled here.
                ;       Penguin Adventure can hang on boot if the interrupt
                ;       comes just after our RET, which is certain if the
                ;       memory block written is large enough.
                scf                     ; MSX2 returns F = $43: Z, N and C
filvrm_lp:
                out     (VDP_DATA),a
                djnz    filvrm_lp
                dec     c
                jr      nz,filvrm_lp
                ret

;----------------------------------
; $005F CHGMOD  Changes screen mode
; Function : Switches to given screenmode
; Input    : A  - screen mode
; Registers: All
chgmod:
                cp      9
                ret     nc              ; no such screen mode: nothing
                push    ix
                ld      ix,$00d1
                jp      init_text_sub

;--------------------------------
; $0069 CLRSPR
; Function : Initialises all sprites
; Input    : SCRMOD
; Registers: All
clrspr:
                push    ix
                ld      ix,$00F5
                jp      subrom

;--------------------------------
; Clear sprite attribute table.

;--------------------------------
; $006C INITXT
; Function : Switch to SCREEN 0
; Input    : TXTNAM, TXTCGP
; Output   : NAMBAS, CGPBAS, LINLEN, SCRMOD, OLDSCR
; Registers: All
initxt:
                push    ix
                ld      ix,$00d5 ; INIT
                jr      init_text_sub

;--------------------------------
; $006F INIT32
; Function : Switches to SCREEN 1 (text screen with 32*24 characters)
; Input    : T32NAM, T32CGP, T32COL, T32ATR, T32PAT
; Output   : NAMBAS, CGPBAS, LINLEN, SCRMOD, OLDSCR
; Registers: All
init32:
                push    ix
                ld      ix,$00d9
; INITXT, INIT32 and CHGMOD on MSX2: the sub-ROM sets the mode up; then, in
; SCREEN 0 and 1, the function key line is drawn when it is on.
init_text_sub:
                call    extrom
                pop     ix
                ret

;--------------------------------
; $0072 INIGRP
; Function : Switches to SCREEN 2 (high resolution screen with 256*192 pixels)
; Input    : GRPNAM, GRPCGP, GRPCOL, GRPATR, GRPPAT
; Output   : PATBAS, ATRBAS, SCRMOD; on MSX2 also NAMBAS, CGPBAS
; Registers: All
inigrp:
                push    ix
                ld      ix,$00dd
                jp      subrom

;------------------------------
; $0075 INIMLT
; Function : Switches to SCREEN 3 (multi-color screen 64*48 pixels)
; Input    : MLTNAM, MLTCGP, MLTCOL, MLTATR, MLTPAT
; Output   : PATBAS, ATRBAS, SCRMOD; on MSX2 also NAMBAS, CGPBAS
; Registers: All
inimlt:
                push    ix
                ld      ix,$00e1
                jp      subrom

;------------------------------
; $0078 SETTXT, $007B SETT32, $007E SETGRP, $0081 SETMLT: the sub-ROM's
settxt:
                push    ix
                ld      ix,$00E5
                jp      subrom
sett32:
                push    ix
                ld      ix,$00E9
                jp      subrom
setgrp:
                push    ix
                ld      ix,$00ED
                jp      subrom
setmlt:
                push    ix
                ld      ix,$00F1
                jp      subrom

grpprt_sc5:
                pop     bc
                pop     de
                pop     hl
                pop     af
                push    ix
                ld      ix,$0089
                jp      subrom

; The published CHKNEW keeps A.
chknew_entry:
                push    bc
                ld      b,a
                call    chknew
                ld      a,b
                pop     bc
                ret

;--------------------------------
; 016Eh NSETRD
; Set VRAM address and read mode.
; Like SETRD, but supports 128K of VRAM.
; Input:   HL = VRAM address
;    (ACPAGE) = active VRAM page
; Changes: AF
; Note: See nset_addr for the pages.
nsetrd:
                call    nset_addr
                out     (VDP_ADDR),a    ; A13..A8
                ei
                ret

;--------------------------------
; 0171h NSETWR
; Set VRAM address and write mode.
; Like SETWRT, but supports 128K of VRAM.
; Input:   HL = VRAM address
;    (ACPAGE) = active VRAM page
; Changes: AF
; Note: See nset_addr for the pages.
nsetwr:
                call    nset_addr
                or      $40
                out     (VDP_ADDR),a    ; A13..A8
                ei
                ret

; Sets the address but for its last byte, as the main ROM of the MSX2 machines
; does. ACPAGE is not checked: bits above the page number are added to H, and
; the 16-bit sum wraps within its 64K.
;   SCREEN 0-4       : HL, but if ACPAGE is not 0, ACPAGE * $100 + E
;   SCREEN 5, 6      : bit 0 is A15, bit 1 is A16, bits 7-2 add to H
;   SCREEN 7 and up  : bit 0 is A16, bits 7-1 add to H
; SCRMOD 10 goes with SCREEN 5 and 6.
; Input  : HL = VRAM address, E
; Output : A = A13..A8, not sent yet; interrupts disabled
; Changes: AF
nset_addr:
                push    hl
                ld      a,(SCRMOD)
                cp      5
                jr      nc,nset_bitmap
                ld      a,(ACPAGE)
                or      a               ; C-flag clear: A16
                jr      z,nset_send
                ld      h,a
                ld      l,e
                jr      nset_send
nset_bitmap:
                cp      10
                jr      z,nset_32k
                cp      7
                ld      a,(ACPAGE)
                jr      nc,nset_64k
nset_32k:
                ld      a,(ACPAGE)
                rrca
                and     $80
                add     a,h
                ld      h,a
                ld      a,(ACPAGE)
                srl     a
nset_64k:
                srl     a               ; C-flag: A16
                push    af
                add     a,h
                ld      h,a
                pop     af
nset_send:
                ld      a,h
                rla
                rla
                rla
                and     7               ; A16 A15 A14
                di
                out     (VDP_ADDR),a
                ld      a,$8E
                out     (VDP_ADDR),a    ; R#14
                ld      a,l
                out     (VDP_ADDR),a    ; A7..A0
                ld      a,h
                pop     hl
                and     $3F
                ret

;--------------------
;Initializes VDP routine
;--------------------

init_vdp:
                in      a,(VDP_STAT)    ; reset latch

                ld      bc,$0000        ; R#0
                call    wrtvdp
                ld      bc,$E001        ; R#1
                call    wrtvdp
                ld      bc,$0002        ; R#2
                call    wrtvdp
                ld      bc,$8003        ; R#3
                call    wrtvdp
                ld      bc,$0104        ; R#4
                call    wrtvdp
                ld      bc,$0808        ; R#8
                call    wrtvdp

                ld      a,1
                ld      (CSRY),a
                ld      (CSRX),a
                call    cls_screen1

                ld      a ,$00
                ld      hl,$0800
                ld      bc,$0800
                call    filvrm

                ; for screen 1 color table
                ld      a ,$F5
                ld      hl,$2000
                ld      bc,$0020
                call    filvrm

; PatGenTbl
;        76543210 76543210
;        00000100 00000000
;             04h      00h

                ld      bc,$F507        ; R#7
                call    wrtvdp

        IF COMPILE_FONT != NO
                ld      hl,B_Font
                ld      de,$0800
                ld      bc,$0800
                call    ldirvm
        ENDIF

                ; Write colour burst settings.
                ld      bc,$0014        ; B = $00, C = 20
                call    wrtvdp          ; VDP R#20
                ld      bc,$3B15        ; B = $3B, C = 21
                call    wrtvdp          ; VDP R#21
                ld      bc,$0516        ; B = $05, C = 22
                call    wrtvdp          ; VDP R#22

                ret

;--------------------------------
; $00C3 CLS
; Clears the screen.
; Input:   BAKCLR; with Z clear it does nothing
; The sub-ROM's CLS does the work, as on the MSX2 machines.
cls_z:
                ret     nz
cls:
                push    hl              ; the sub-ROM's CLS changes it
                call    cls_go
                pop     hl
                ret
cls_go:
                push    ix
                ld      ix,$0115
                jp      subrom

; Clears SCREEN 1 at a cold start.
cls_screen1:
                ld      bc,32*24
                ld      hl,(NAMBAS)
                ld      a,$20
                call    cls_fill

                ld      hl,LINTTB       ; 24, 23, ..., 1 down the rows
                ld      b,24
cls_linttb:     ld      (hl),b
                inc     hl
                djnz    cls_linttb
                jp      chput_ctrl_home

;--------------------------------
; The graphics cursor: RIGHTC, LEFTC, UPC, DOWNC, TUPC and TDOWNC
;
; CLOC and CMASK hold the cursor (see MAPXYC):
;   SCREEN 2, 4: CLOC = the pattern byte, CMASK = the pixel's bit
;   SCREEN 3:    CLOC = the pattern byte, CMASK = $F0 (left block) or $0F
;   SCREEN 5-8:  CLOC = X, CMASK = Y
; In a pattern table, the 8 rows of a cell are 8 bytes in a row; the next
; cell to the right is 8 bytes on, the next cell row is $100 bytes on.
; So one pixel up or down is CLOC -/+ 1 within a cell, -/+ $F9 across a
; cell's top or bottom row. RIGHTC, LEFTC, UPC and DOWNC do just that in
; every mode, also in SCREEN 5-8; only TUPC and TDOWNC know about the
; bitmap modes, where they step Y.
;
; The main ROM knows SCREEN 2 and 4; gc_sub passes the other modes on to the
; sub-ROM, as the MSX2 machines do.
;
; All six save HL and DE and end in one shared tail:
;   gc_rot:  A -> CMASK; on C continue at gc_move, else at gc_done
;   gc_move: CLOC += DE
;   gc_done: flags as after "and a" on A, restore DE and HL
; RIGHTC/LEFTC enter at gc_rot with A = the new mask, C = moving to the
; next/previous byte, DE = +/-8. UPC/DOWNC enter at gc_move with A = the
; row (0-7, so "and a" gives the flags of "and 7"), DE = the step.
; TUPC falls into UPC and TDOWNC into gc_edge: keep this order.

; In SCREEN 2 and 4: returns, and the caller goes on. In any other mode the
; caller is left, and the sub-ROM's entry is called: its low byte is the
; operand of the LD A,n that follows the call.
; Changes: AF
gc_sub:
                ld      a,(SCRMOD)
                xor     2
                ret     z
                cp      6               ; SCREEN 4
                ret     z
                ex      (sp),hl
                inc     hl
                ld      a,(hl)
                pop     hl              ; HL as it was, the caller's address gone
gc_sub_a:                               ; the sub-ROM's entry $00nn, nn = A
                push    ix
                ld      ix,0
                ld      ixl,a
                jp      subrom

;--------------------------------
; $00FC RIGHTC
; Function : Moves the graphics cursor one pixel to the right
; Output   : A - CMASK
; Registers: AF
rightc:
                call    gc_sub
                ld      a,$A5
                push    hl
                push    de
                ld      de,8
                ld      a,(CMASK)
                rrca                    ; C set: on to the next byte
gc_rot:
                ld      (CMASK),a
                jr      nc,gc_done
gc_move:
                ld      hl,(CLOC)
                add     hl,de
                ld      (CLOC),hl
gc_done:
                and     a
                pop     de
                pop     hl
                ret

;--------------------------------
; $00FF LEFTC
; Function : Moves the graphics cursor one pixel to the left
; Output   : A - CMASK
; Registers: AF
leftc:
                call    gc_sub
                ld      a,$AD
                push    hl
                push    de
                ld      de,-8
                ld      a,(CMASK)
                rlca                    ; C set: back to the previous byte
                jr      gc_rot

;--------------------------------
; $0105 TUPC
; Function : Moves the graphics cursor one pixel up, unless it is on the top
;            row; SCREEN 5-8: decrements Y (CMASK)
; Output   : C set on the top row; the cursor stays, A = 0
;            Else as UPC; SCREEN 5-8: A = Y
; Registers: AF
tupc:
                call    gc_sub
                ld      a,$B9
                ld      a,(CLOC)
                and     7
                jr      nz,upc          ; not the cell's top row
                call    gc_row
                jp      z,gc_edge       ; the top cell row
                                        ; else on into UPC

;--------------------------------
; $0102 UPC
; Function : Moves the graphics cursor one pixel up
; Output   : A - the row in the cell (0-7) before the move
; Registers: AF
upc:
                call    gc_sub
                ld      a,$BD
                push    hl
                push    de
                ld      de,-1
                ld      a,(CLOC)
                and     7
                jr      nz,gc_move      ; within the cell: CLOC - 1
                ld      e,7             ; DE = $FF07 = -$F9: row 7 of the
                jr      gc_move         ; cell above; A = 0

;--------------------------------
; $0108 DOWNC
; Function : Moves the graphics cursor one pixel down
; Output   : A - the row in the cell (0-7) after the move
; Registers: AF
downc:
                call    gc_sub
                ld      a,$B5
                push    hl
                push    de
                ld      de,1
                ld      a,(CLOC)
                inc     a
                and     7
                jr      nz,gc_move      ; within the cell: CLOC + 1
                ld      e,$F9           ; DE = $F9: row 0 of the cell below;
                jr      gc_move         ; A = 0

;--------------------------------
; $010B TDOWNC
; Function : Moves the graphics cursor one pixel down, unless it is on the
;            bottom row; SCREEN 5-8: increments Y (CMASK) up to 211
; Output   : C set on the bottom row; the cursor stays, A = 0 (SCREEN 5-8:
;            A = Y)
;            Else as DOWNC; SCREEN 5-8: A = Y
; Registers: AF
tdownc:
                call    gc_sub
                ld      a,$B1
                ld      a,(CLOC)
                inc     a
                and     7
                jr      nz,downc        ; not the cell's bottom row
                call    gc_row
                jr      nc,downc        ; not the bottom cell row
gc_edge:                                ; TUPC and TDOWNC at the screen's edge
                xor     a
                scf
                ret

; Output : C set if the graphics cursor is on or beyond the last cell row of
;          the pattern table, 24 rows from GRPCGP. Z set if it is on the first one
;          or above the table; both unsigned, so $FF00 is neither
; Changes: AF
gc_row:
                push    hl
                push    de
                ld      de,(GRPCGP)
                ld      a,$16           ; the last cell row - 1
                and     a               ; clears C for the sbc
                ld      hl,(CLOC)
                sbc     hl,de           ; H = the cursor's cell row
                jr      c,gc_row_above
                cp      h               ; C if H > the last cell row - 1
                inc     h
                dec     h               ; Z if H is 0
                db      $3E             ; ld a,n: skips the xor
gc_row_above:
                xor     a               ; above the table: Z, never the bottom
                pop     de
                pop     hl
                ret

;--------------------------------
; $0111 MAPXYC
; Function : Places the graphics cursor at a coordinate
; Input    : BC - X, DE - Y; in SCREEN 3 in blocks of 4x4 pixels, as SCALXY
;            leaves them
; Output   : CLOC, HL - SCREEN 2-4: the address of the pattern byte
;                       SCREEN 5-8: X
;            CMASK    - SCREEN 2, 4: the pixel's bit
;                       SCREEN 3: $F0 for an even X, $0F for an odd X
;                       SCREEN 5-8: Y
;            A        - SCREEN 2, 4: L; D = X
;                       SCREEN 3: H, without the pattern table's base
;                       SCREEN 5-8: Y
; Registers: AF, D, HL
mapxy:
                ld      a,(SCRMOD)
                cp      5
                jr      nc,mapxy_bitmap
                cp      3
                ld      a,$91
                jp      z,gc_sub_a      ; SCREEN 3: the sub-ROM's MAPXYC
                ld      a,c
                and     7
                inc     a
                ld      d,a
                ld      a,1
mapxy_bit:
                rrca
                dec     d
                jr      nz,mapxy_bit
                ld      (CMASK),a       ; $80 >> (X AND 7)
                ld      a,e
                rrca
                rrca
                rrca
                and     $1F
                ld      h,a             ; (Y AND $F8) * 32
                ld      d,c
                ld      a,c
                xor     e
                and     $F8
                xor     e
                ld      l,a             ; + (X AND $F8) + (Y AND 7)
                push    de
                ld      de,(GRPCGP)
                add     hl,de
                pop     de
                ld      (CLOC),hl
                ret

mapxy_bitmap:
                ld      h,b
                ld      l,c             ; CLOC = X
                ld      a,e             ; CMASK = Y

;--------------------------------
; $0117 STOREC
; Function : Sets the graphics cursor
; Input    : HL - CLOC, A - CMASK
storec:
                ld      (CLOC),hl
                ld      (CMASK),a
                ret

;--------------------------------
; $011D READC
; Function : Reads the colour of the pixel at the graphics cursor
; Output   : A  - the colour
; Registers: AF
;            SCREEN 2 and 4 here; other modes: the sub-ROM's READC
readc:
                call    gc_sub
                ld      a,$95
                push    hl
                push    bc
                call    fetchc
                push    af
                call    gc_cell
                pop     af
                and     b
                ld      a,c
                jr      z,readc_bg      ; the bit is clear: the background
                rrca
                rrca
                rrca
                rrca
readc_bg:
                and     $0F
                jr      setc_pop

;--------------------------------
; $0120 SETC
; Function : Sets the pixel at the graphics cursor to the colour ATRBYT
; Output   : A  - the pattern byte written, or the colour byte if that changed
;                 SCREEN 3: the pattern byte; SCREEN 5-8: $50
; Registers: AF; SCREEN 5-8: HL = CLOC
; Remark   : SCREEN 3 and 10: the sub-ROM's SETC. SCREEN 5-8: the VDP's PSET here,
;            whatever LOGOPR is
; Remark   : SCREEN 2 and 4 hold two colours per 8 pixels: the bit of a pixel
;            in the pattern byte picks the colour byte's foreground (set) or
;            background (clear). SETC clears the bit if ATRBYT is the
;            background and sets it if it is the foreground. Else ATRBYT
;            becomes the foreground, and the bit is set; unless that would
;            set all 8 bits: then it becomes the background, and the bit is
;            cleared, which leaves the other 7 pixels as they were.
;            F: S, Z and P/V follow A. Measured on a VG-8020 and an NMS
;            8250, flag bits 3 and 5 are 0 when A is the pattern byte; here
;            they follow A.
setc:
                ld      a,(SCRMOD)
                cp      3
                jr      z,setc_multi
                cp      5
                jr      nc,setc_bitmap
                push    hl
                call    fetchc          ; HL = CLOC, A = CMASK
                jr      setc_cell

; Sets the pixels of mask A in the pattern byte at HL, as SETC sets one.
; SCREEN 2 and 4 only. Registers: AF
setc_hl:
                push    hl
setc_cell:
                push    bc
                push    de
                push    hl              ; the pattern byte's address
                ld      d,a             ; D = the mask
                call    gc_cell
                ld      a,(ATRBYT)
                ld      e,a
                ld      a,b
                or      d
                ld      b,a             ; B = the pattern byte with the bit set
                xor     d
                ld      d,a             ; D = the pattern byte with the bit cleared
                ld      a,c
                and     $0F
                xor     e
                jr      z,setc_clear    ; ATRBYT, the whole byte, is the background
                ld      a,e
                rlca
                rlca
                rlca
                rlca
                xor     c
                and     $F0             ; A = the change for foreground := ATRBYT
                jr      z,setc_set      ; ATRBYT's low nibble is the foreground
                inc     b
                jr      z,setc_full     ; all 8 bits would be set
                dec     b
                or      a               ; NZ: the colour byte changes
                jr      setc_set
setc_full:
                ld      a,c
                and     $F0
                or      e               ; the new colour byte: ATRBYT ORed in whole
                xor     c               ; A = the change to it
setc_clear:
                ld      b,d             ; the bit cleared instead
setc_set:
                ld      e,a             ; E = the change to the colour byte, 0: none
                ld      a,b
                ex      (sp),hl         ; HL = the pattern byte's address
                call    wrtvrm          ; the pattern byte; F is kept
                pop     hl              ; the colour byte's address
                jr      z,setc_done
                ld      a,e
                xor     c
                call    wrtvrm          ; the colour byte
setc_done:
                or      a
                pop     de
setc_pop:
                pop     bc
                pop     hl
                ret
setc_multi:
                ld      a,$9D
                jp      gc_sub_a

; X = CLOC, Y = CMASK on page ACPAGE, colour ATRBYT.
setc_bitmap:
        IF VDP = V9958
                ld      a,(SCRMOD)      ; SCREEN 10 (SCREEN 8 with YJK and YAE,
                cp      8               ; and bit 5 of MODE clear): the sub-ROM's
                jr      nz,setc_pset
                ld      a,(RG25SAV)
                cpl
                and     $18
                jr      nz,setc_pset
                ld      a,(MODE)
                and     $20
                jr      nz,setc_pset
                ld      a,(LOGOPR)      ; not used here, as in the other modes
                push    af
                xor     a
                ld      (LOGOPR),a
                call    setc_multi
                ex      (sp),hl
                push    af
                ld      a,h
                ld      (LOGOPR),a
                pop     af
                pop     hl
                ret
setc_pset:
        ENDIF
                call    wait_ce
                di
                ld      a,36
                call    setc_reg        ; R#36 and up
                ld      hl,(CLOC)
                ld      a,l
                out     (VDP_REGS),a    ; DX
                ld      a,h
                out     (VDP_REGS),a
                ld      a,(CMASK)
                out     (VDP_REGS),a    ; DY
                ld      a,(ACPAGE)
                out     (VDP_REGS),a
                ld      a,44
                call    setc_reg
                ld      a,(ATRBYT)
                out     (VDP_REGS),a    ; the colour
                xor     a
                out     (VDP_REGS),a    ; the argument
                ld      a,$50
                out     (VDP_REGS),a    ; PSET
                ei
                ret
; Selects VDP register A for writes to VDP_REGS, which counts up.
setc_reg:
                out     (VDP_ADDR),a
                ld      a,$80 + 17
                out     (VDP_ADDR),a
                ret

; Input  : HL = the address of a pattern byte
; Output : B = the pattern byte, C = the colour byte for it, HL = its
;          address
; Changes: AF
gc_cell:
                call    rdvrm
                ld      b,a
                ld      a,h
                xor     $20             ; the colour byte is $2000 away
                ld      h,a
                call    rdvrm           ; C reset
                ld      c,a
                ret

;--------------------------------
; $0123 NSETCX
; Function : Sets a row of pixels from the graphics cursor rightward to the
;            colour ATRBYT
; Input    : HL - the number of pixels; other modes than SCREEN 2 and 4
;                 only use L, with 0 as 256
; Registers: All
; Remark   : SCREEN 2 and 4: a byte at a time, and the cursor stays. A byte
;            with only some of its pixels in the row is set as SETC sets one
;            pixel, with all those pixels at once; also the first byte when
;            HL is 0 (none of its pixels), unless the row starts at the
;            byte's left edge. Every byte with all 8 pixels in the row gets
;            pattern $00 and colour byte ATRBYT. The registers it leaves
;            differ from those a VG-8020 or NMS 8250 leaves.
;            Other modes: SETC and RIGHTC for each pixel; the cursor ends
;            after the row. In SCREEN 5-8 that is of little use, as RIGHTC
;            there moves the cursor as in SCREEN 3.
nsetcx:
                ld      a,(SCRMOD)
                xor     2
                jr      z,nsetcx_bits
                cp      6               ; SCREEN 4
                jr      nz,nsetcx_px
nsetcx_bits:
                ; Per byte: C = its pixels from the row's start rightward, B =
                ; the same shifted right once per pixel counted off DE; then
                ; C - B are the pixels in the row (B = 0: all of C).
                ex      de,hl           ; DE = the count
                call    fetchc          ; HL = the byte's address
                add     a,a
                dec     a               ; the cursor's bit and all right of it
nsetcx_byte:
                ld      c,a
                ld      b,a
nsetcx_count:
                ld      a,d
                or      e
                jr      z,nsetcx_mask   ; no pixels left
                dec     de
                srl     b
                jr      nz,nsetcx_count ; the byte has more pixels
nsetcx_mask:
                ld      a,c
                sub     b               ; A = the byte's pixels in the row
                inc     b
                ret     z               ; none left at a byte's left edge: done
                inc     a
                jr      nz,nsetcx_setc  ; not all 8
                ; All 8: make the colour byte ATRBYT; then ATRBYT is its
                ; background, and SETC with mask $FF clears the pattern byte.
                push    hl
                ld      a,h
                xor     $20
                ld      h,a
                ld      a,(ATRBYT)
                call    wrtvrm
                pop     hl
                xor     a
nsetcx_setc:
                dec     a
                call    setc_hl
                ld      bc,8
                add     hl,bc           ; the next byte
                ld      a,$FF
                jr      nsetcx_byte

; Other modes: a pixel at a time; only L counts, 0 as 256.
nsetcx_px:
                push    hl
                call    setc
                call    rightc
                pop     hl
                dec     l
                jr      nz,nsetcx_px
                ret

;--------------------------------
; $0129 PNTINI
; Function : Sets the colour PAINT stops at, BRDATR
; Input    : A - the colour; not used in SCREEN 2 (and 4), where PAINT
;                stops at the paint colour itself, ATRBYT
; Output   : SCREEN 2, 4: A = ATRBYT, F as AND A
;            otherwise:   A kept, C set for a colour of 16 or more
; Registers: AF
pntini:
                push    af
                ld      a,(SCRMOD)
                cp      2
                jr      z,pntini_atrbyt
                cp      4
                jr      z,pntini_atrbyt
                pop     af
                ld      (BRDATR),a
                cp      $10
                ccf
                ret
pntini_atrbyt:
                pop     af
                ld      a,(ATRBYT)
                ld      (BRDATR),a
                and     a
                ret

;--------------------------------
; $012C SCANR
; Function : PAINT's scan to the right along the graphics cursor's pixel row:
;            skips border pixels (BRDATR), then counts the run of other pixels
;            up to the next border pixel or the row's end, and paints it in
;            ATRBYT
; Input    : B  - paint the run when not 0
;            DE - the most border pixels to skip
; Output   : HL - the run's length; 0 when DE ran out in the skip, or the
;                 skip reached the row's end (DE is then 0)
;            DE - counted down once for each border pixel skipped
;            CLOC, CMASK - the pixel it stopped on: the border pixel after
;                 the run, or the row's last pixel
;            CSAVEA, CSAVEM - the run's first pixel
;            FILNAM+1 - the run's length, for SCANL
; Registers: AF, BC, DE, HL
; Remark   : The run is painted as NSETCX sets pixels. Nothing is painted or
;            saved when the skip ends the call. Interrupts are on afterwards.
;            SCREEN 2 and 4 here; other modes: the sub-ROM's SCANR
scanr:
                call    gc_sub
                ld      a,$C1
                ld      hl,0
scanr_skip:
                call    scan_border
                jr      nz,scanr_run
                dec     de
                ld      a,d
                or      e
                jr      z,scanr_end     ; DE ran out
                call    scan_last
                call    nc,rightc       ; RIGHTC returns NC
                jr      nc,scanr_skip
                ld      d,h
                ld      e,l             ; the row's end: DE = 0
                jr      scanr_end
scanr_run:
                push    hl              ; 0
                call    fetchc
                ld      (CSAVEA),hl
                ld      (CSAVEM),a
                pop     hl
scanr_count:
                inc     hl
                call    scan_last
                jr      c,scanr_paint   ; counted the row's last pixel
                call    rightc
                call    scan_border
                jr      nz,scanr_count
scanr_paint:
                ld      (FILNAM+1),hl
                inc     b
                dec     b
                jr      z,scanr_end
                ex      de,hl           ; DE = the run's length
                push    hl
                push    de
                call    fetchc
                push    hl
                push    af              ; the pixel it stopped on
                ld      hl,(CSAVEA)
                ld      a,(CSAVEM)
                call    storec          ; from the run's first pixel
                ex      de,hl
                call    nsetcx
                pop     af
                pop     hl
                call    storec
                pop     hl
                pop     de
scanr_end:
                ei
                ret

;--------------------------------
; $012F SCANL
; Function : PAINT's scan to the left along the graphics cursor's pixel row:
;            counts the pixels left of the cursor up to the next border pixel
;            (BRDATR) or the row's start, and paints them in ATRBYT
; Output   : HL - the number of pixels counted
;            CLOC, CMASK - the leftmost pixel counted, or the start
; Registers: AF, BC, DE, HL
; Remark   : Paints HL + K pixels, as NSETCX sets them, with K the run length
;            of the last SCANR (FILNAM+1), so that one painted run reaches from
;            the left border to the right one. Interrupts are on afterwards.
;            SCREEN 2 and 4 here; other modes: the sub-ROM's SCANL
scanl:
                call    gc_sub
                ld      a,$C5
                ld      de,0
scanl_count:
                call    leftc
                call    scan_last       ; stepped off the row's start onto
                jr      c,scanl_back    ; the last pixel of the row above
                call    scan_border
                jr      z,scanl_back
                inc     de
                jr      scanl_count
scanl_back:
                call    rightc
                push    de
                ld      hl,(FILNAM+1)
                add     hl,de           ; HL + K pixels
                call    nsetcx          ; the cursor stays
                pop     hl
                ei
                ret

; vim:ts=8:expandtab:filetype=z8a:syntax=z8a:
