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

; The same in the main ROM and the sub-ROM. The rest of the video routines:
; video_msx1.asm, video_msx2.asm and video_main.asm in the main ROM,
; video_sub.asm in the sub-ROM.

;--------------------------------
; $0041 DISSCR
; Function : inhibits the screen display
; Registers: AF, BC
disscr:
                ld      a,(RG1SAV)
                and     $BF
                jr      wrtvdp_r1

;--------------------------------
; $0044 ENASCR
; Function : displays the screen
; Registers: AF, BC
enascr:
                ld      a,(RG1SAV)
                or      $40
wrtvdp_r1:                              ; VDP R#1 := A
                ld      b,a
                ld      c,1
                jp      wrtvdp

;--------------------------------
; $004D WRTVRM
; Function : Writes data in VRAM
; Input    : HL - address write
;            A  - value write
; Registers: AF
wrtvrm:
                push    af
                call    setwrt
                pop     af
                out     (VDP_DATA),a
                ret

;------------------------------
; $0087 CALATR
; Returns the address of a sprite in the sprite attribute table.
; Input:     A  = sprite number
; Output:    HL = address
;            DE = offset of the sprite in the table
; Changes:   F, DE, HL
calatr:
                ld      l,a
                ld      h,0
                add     hl,hl
                add     hl,hl
                ex      de,hl
                ld      hl,(ATRBAS)
                add     hl,de
                ret

;------------------------------
; $008A GSPSIZ
; Returns the current sprite-size in bytes.
; Output:    A  = sprite-size in bytes
;            CF = set when size is 16x16, otherwise reset
; Changes:   AF
gspsiz:
                ld      a,(RG1SAV)
                rrca
                rrca
                ld      a,8
                ret     nc
                ld      a,32
                ret

; $0105 GETPAT
; Function : Returns current pattern of a character
; Input    : A  - ASCII code of character
; Output   : Pattern in PATWRK starting from address #FC40
; Registers: All
; Remark   : Same as routine in MSX1-BIOS, but there it doesn't exist as
;            a BIOS-call
getpat:
                ld      bc,(CGPNT+1)
                ld      l,a
                ld      h,0
                add     hl,hl
                add     hl,hl
                add     hl,hl
                add     hl,bc
                ld      b,8
                ld      de,PATWRK
getpat_loop:
                call    font_byte
                ld      (de),a
                inc     de
                inc     hl
                djnz    getpat_loop
                ret

;--------------------------------
; $0114 FETCHC
; Function : Gets current cursor addresses mask pattern
; Output   : HL - Cursor address
;            A  - Mask pattern
fetchc:
                ld      a,(CMASK)
                ld      hl,(CLOC)
                ret

        IF VDP != TMS99X8
; From here on MSX2 and up only.

; Bit 0 of R#0 (digitize) becomes bit 0 of B: R#9 goes along (bit 4 the same,
; bit 5 clear), and so does the AV control port (bit 7 set, bit 6 the inverse).
; Returns with the carry set.
; Registers: AF
wrtvdp_digit:
                push    hl
                push    bc
                ld      hl,RG8SAV + 1   ; R#9
                ld      a,(hl)
                and     $CF
                bit     0,b
                jr      z,wrtvdp_digit_r9
                or      $10
wrtvdp_digit_r9:
                ld      (hl),a
                push    bc
                ld      b,a
                ld      c,9
                call    wrtvdp_out
                pop     bc
                ld      hl,AVCSAV
                ld      a,(hl)
                or      $C0
                bit     0,b
                jr      z,wrtvdp_digit_av
                and     $BF
wrtvdp_digit_av:
                ld      (hl),a
                out     ($F7),a
                pop     bc
                pop     hl
                scf
                ret

; Sends B to VDP register C; interrupts are on afterwards.
; Registers: AF
wrtvdp_out:
                di
                ld      a,b
                out     (VDP_ADDR),a
                ld      a,c
                or      $80
                out     (VDP_ADDR),a
                ei
                ret

;--------------------------------
; $004A RDVRM
; Function : Reads the content of VRAM
; Input    : HL - address read
; Output   : A  - value which was read
; Registers: AF
rdvrm:
                call    setrd
                in      a,(VDP_DATA)
                ret

;--------------------------------
; $0050 SETRD
; Function : Enable VDP to read
; Input    : HL - for VRAM-address
; Registers: AF
setrd:
                di
                xor     a
                out     (VDP_ADDR),a
                ld      a,128+14
                out     (VDP_ADDR),a

                ld      a,l
                out     (VDP_ADDR),a
                ld      a,h
                and     $3F
                out     (VDP_ADDR),a
ei_ret:                                 ; also CALSLT's conditional EI
                ei
                ret

;--------------------------------
; $0053 SETWRT
; Function : Enable VDP to write
; Input    : HL - Address
; Registers: AF
setwrt:
                di
                xor     a
                out     (VDP_ADDR),a
                ld      a,128+14
                out     (VDP_ADDR),a

                ld      a,l
                out     (VDP_ADDR),a
                ld      a,h
                and     $3F
                or      $40
                out     (VDP_ADDR),a
                ei
                ret

;--------------------------------
; $0059 LDIRMV
; Function : Block transfer from VRAM to memory
; Input    : BC - blocklength
;            DE - Start address of memory
;            HL - Start address of VRAM
; Output   : DE - end address of memory + 1
;            BC - 0 in SCREEN 0-3, $0098 in SCREEN 4-8 (as on MSX)
;            F  - SCREEN 0-3: Z and P/V set, the rest clear (A is 0)
;                 SCREEN 4-8: Z and N set, the rest clear
; Registers: AF BC DE
; Note     : the function doesn't destroy HL
; Note     : the routine doesn't change IM
ldirmv:
                ld      a,(SCRMOD)
                cp      4
                jr      nc,ldirmv_new
                call    setrd
                call    ldirmv_cont
                jr      ldir_sc03

ldirmv_new:
                call    nsetrd
ldirmv_cont:
                ex      de,hl
                dec     bc
                inc     c
                ld      a,b
                ld      b,c
                inc     a
                ld      c,VDP_DATA
ldirmv_lp:
                inir
                dec     a
                jr      nz,ldirmv_lp
                ex      de,hl           ; HL := VRAM start, DE := memory end
                ret

;--------------------------------
; $005C LDIRVM
; Function : Block transfer from memory to VRAM
; Input    : BC - blocklength
;            DE - Start address of VRAM
;            HL - Start address of memory
; Output   : DE - end address of memory + 1
;            HL - start address of VRAM
;            BC - 0 in SCREEN 0-3, $0098 in SCREEN 4-8 (as on MSX)
;            F  - SCREEN 0-3: Z and P/V set, the rest clear (A is 0)
;                 SCREEN 4-8: Z and N set, the rest clear
; Note     : the routine doesn't change IM
; Registers: All
ldirvm:
                ex      de,hl
                ld      a,(SCRMOD)
                cp      4
                jr      nc,ldirvm_new
                call    setwrt
                call    ldirvm_cont
ldir_sc03:      ld      c,b             ; SCREEN 0-3: BC := 0, as on MSX
                or      a               ; F: Z and P/V (A is 0 here)
                ret

ldirvm_new:
                call    nsetwr
ldirvm_cont:
                ex      de,hl
                dec     bc
                inc     c
                ld      a,b
                ld      b,c
                inc     a
                ld      c,VDP_DATA
ldirvm_lp:
                otir
                dec     a
                jr      nz,ldirvm_lp
                ; Note: Without this, Quinpl shows glitches.
                ; TODO: Investigate why.
                ex      de,hl
                ret

;------------------------------
; $0084 CALPAT
; Returns the address of a sprite pattern in the sprite pattern table.
; Input:     A  = pattern number
; Output:    HL = address
;            DE = offset of the pattern in the table
;            A  = the pattern size in bytes (8 or 32)
;            Z-flag set for 8x8 sprites
; Changes:   AF, DE, HL
calpat:
                ld      h,0
                ld      l,a
                add     hl,hl
                add     hl,hl
                add     hl,hl
                call    gspsiz
                jr      nc,calpat_8
                add     hl,hl
                add     hl,hl
calpat_8:       ex      de,hl
                ld      hl,(PATBAS)
                cp      8               ; Z: 8x8 sprites (A = 8 or 32); S, P/V clear
                add     hl,de           ; H, C and bits 3 and 5 from the add
                ret

;------------------------------
; $008D GRPPRT
; Function : Draws a character on a graphics screen at GRPACX, GRPACY in
;            FORCLR, and moves GRPACX on; CR moves to the next text line
; Input    : A - the character
; Registers: none
; Remark   : A glyph pixel is drawn as SETC sets one, moving with RIGHTC,
;            and down with TDOWNC after each line; it is a pixel where
;            MAPXYC takes pixels (SCREEN 2 and 4; on MSX2 also 0 and 1),
;            else a 4x4 block, and GRPACX then moves on by 32 instead of 8.
;            Pixels past the right edge are not drawn, and drawing stops
;            where TDOWNC stops. A start outside the screen draws nothing.
;            CLOC and CMASK end at the glyph's left column, where the last
;            TDOWNC left it. ATRBYT becomes FORCLR; interrupts are on.
;            A control code leaves interrupts as they are. SCREEN 5-8: the
;            sub-ROM's GRPPRT.
grpprt:
                push    af
                push    hl
                push    de
                push    bc
                cp      $20
                jr      nc,grpprt_char
                cp      $0D
                jr      nz,grpprt_end   ; other control codes do nothing
                ld      hl,GRPACX
; CR, and a character past the right edge: a line feed to X 0, on the low
; bytes of GRPACX and GRPACY only: Y goes on by the step, to 0 past 191 (not
; in SCREEN 5-8).
grpprt_cr:
                ld      (hl),0
                inc     hl
                inc     hl              ; HL = GRPACY
                call    grpprt_step
                add     a,(hl)
                ld      (hl),a
                cp      192
                jr      c,grpprt_end
                call    chknew
                jr      nc,grpprt_end
                ld      (hl),0
grpprt_end:
                pop     bc
                pop     de
                pop     hl
                pop     af
                ret

grpprt_char:
                ld      c,a
                call    chknew
                jp      nc,grpprt_sc5
                ld      a,c
                call    getpat          ; PATWRK = the glyph; RDSLT leaves
                ei                      ; interrupts off
                ld      a,(FORCLR)
                ld      (ATRBYT),a
                ld      bc,(GRPACX)
                ld      de,(GRPACY)
                call    scalxy
                jr      nc,grpprt_end   ; outside the screen
                call    mapxy           ; CLOC, CMASK = the glyph's top left
                ld      de,PATWRK
                ld      c,8             ; lines
grpprt_line:
                call    fetchc
                push    af              ; HL, CMASK = the line's left end
                ld      a,(de)
                ld      b,a
grpprt_pixel:
                sla     b
                call    c,setc
                inc     b
                dec     b
                jr      z,grpprt_line_end ; no more pixels to set
                call    rightc          ; CLOC + 8 for each next byte, so it
                ld      a,(CLOC)        ; drops below the line's left end L
                cp      l               ; only when it wraps past the right
                jr      nc,grpprt_pixel ; edge
grpprt_line_end:
                pop     af
                call    storec
                call    tdownc
                jr      c,grpprt_move   ; the bottom
                inc     de
                dec     c
                jr      nz,grpprt_line
grpprt_move:
                call    grpprt_step
                ld      hl,GRPACX
                add     a,(hl)
                ld      (hl),a
                jr      c,grpprt_cr     ; past X 255
                jr      grpprt_end

; Output   : A - the step of GRPPRT: 8 in SCREEN 2 and 4-8, 32 in SCREEN 0, 1
;                and 3, where a glyph pixel is a 4x4 block
; Registers: AF
grpprt_step:
                ld      a,(SCRMOD)
                xor     2
                dec     a               ; SCREEN 0, 1, 3: 1, 2, 0
                cp      3
                ld      a,8
                ret     nc
                ld      a,32
                ret

;--------------------------------
; 0165h CHKNEW
; Is the current screen mode a bitmap mode?
; Output:  Carry flag set if current screen mode is SCREEN 5 or higher.
; Changes: AF
chknew:
                ld      a,(SCRMOD)
                cp      5
                ret

;--------------------------------
; 016Bh BIGFIL
; Fills VRAM with a fixed value.
; Like FILVRM, but supports 128K of VRAM.
; Input:   HL = VRAM start address
;    (ACPAGE) = active VRAM page
;          BC = number of bytes to fill
;          A  = value to fill VRAM with
; Changes: AF, BC
bigfil:
                push    af
                call    nsetwr
                dec     bc
                inc     c
                ld      a,b
                ld      b,c
                ld      c,a
                inc     c
                pop     af
                di
bigfil_lp:
                out     (VDP_DATA),a
                djnz    bigfil_lp
                dec     c
                jr      nz,bigfil_lp
                ei
                ret

; Set the VRAM address but for its last byte, in page ACPAGE of any mode.
; Input  : HL = VRAM address
; Output : A = A13..A8, not sent yet; interrupts disabled
; Changes: AF
page_addr:
                push    hl
                ld      a,(ACPAGE)
                or      a
                call    nz,nset_page
                rlca
                rlca
                rlca
                rlca                    ; A = A15..A12 of the base, 0 0 0 A16
                ld      l,a
                and     $F0
                add     a,h
                ld      h,a
                ld      a,l
                rrca                    ; CF = A16
                ld      a,h
                rla
                rla
                rla
                and     7               ; A16 A15 A14
                di
                out     (VDP_ADDR),a
                ld      a,$8E
                out     (VDP_ADDR),a    ; R#14
                ld      a,h
                pop     hl
                push    af
                ld      a,l
                out     (VDP_ADDR),a    ; A7..A0
                pop     af
                and     $3F
                ret

; Output : A = the base of page A, in units of $1000
nset_page:
                push    bc
                ld      c,a
                ld      b,1             ; times 2 to the power of B - 1
                ld      a,(SCRMOD)
                or      a
                jr      nz,nset_page_n0
                ld      a,(LINLEN)
                cp      41
                jr      c,nset_page_shift
                inc     b
                jr      nset_page_shift

nset_page_n0:
                ld      b,3
                cp      5
                jr      c,nset_page_shift
                inc     b
                cp      7
                jr      c,nset_page_shift
                inc     b
nset_page_shift:
                ld      a,c
                jr      nset_page_next

nset_page_double:
                add     a,a
nset_page_next:
                djnz    nset_page_double
                pop     bc
                ret

;--------------------------------
; 0174h NRDVRM
; Read a byte from VRAM.
; Leaves the VRAM in read mode at the byte after the one read.
; Like RDVRM, but supports 128K of VRAM.
; Input:   HL = VRAM address
;    (ACPAGE) = active VRAM page
; Output:   A = the byte read
nrdvrm:
                call    nsetrd
                in      a,(VDP_DATA)
                ret

;--------------------------------
; 0177h NWRVRM
; Write a byte to VRAM.
; Leaves the VRAM in write mode at the byte after the one written.
; Like WRTVRM, but supports 128K of VRAM.
; Input:   HL = VRAM address
;    (ACPAGE) = active VRAM page
;           A = the byte to write
nwrvrm:
                push    af
                call    nsetwr
                pop     af
                out     (VDP_DATA),a
                ret

; VDP routines which only exist in sub rom, but are useful for C-BIOS internal
; use as well:

;-------------------------------------
; $0131(sub) VDPSTA
; Read VDP status register.
; Input:   A = number of status register
; Output:  A = value read
; Changes: F
vdpsta:
                di
                ; Select desired status register.
                out     (VDP_ADDR),a
                ld      a,$80 + 15
                out     (VDP_ADDR),a
                ; Read status register.
                in      a,(VDP_STAT)
                push    af
                ; Restore status register 0.
                xor     a
                out     (VDP_ADDR),a
                ld      a,$80 + 15
                out     (VDP_ADDR),a
                ei
                pop     af
                ret

; FILVRM for SCREEN 0-4 in page ACPAGE.
cls_fill:
                push    af
                call    page_addr
                or      $40
                out     (VDP_ADDR),a
                ei
                jp      filvrm_cont

wait_ce:
                ld      a,2
                call    vdpsta
                rra
                jr      c,wait_ce
                ret

;--------------------------------
; $010E SCALXY
; Function : Clips a coordinate to the screen
; Input    : BC - X, DE - Y
; Output   : BC, DE - the coordinate; a negative one becomes 0, one beyond
;                     the last pixel becomes that pixel: X 255 (SCREEN 6, 7:
;                     511), Y 191 (SCREEN 5-8: 211); in SCREEN 3 both are
;                     then divided by 4, into blocks of 4x4 pixels
;            A      - $80 if nothing was clipped, else 0; C set likewise
; Registers: AF, BC, DE
scalxy:
                push    hl
                ld      h,1             ; nothing clipped yet
                ld      a,(SCRMOD)
                cp      5
                ld      a,191
                jr      c,scalxy_y
                ld      a,211
scalxy_y:
                inc     d
                dec     d
                jr      nz,scalxy_yclip ; negative, or beyond 255
                cp      e
                jr      nc,scalxy_x     ; up to the last row
scalxy_yclip:
                bit     7,d
                ld      d,0
                ld      h,d             ; clipped
                ld      e,a
                jr      z,scalxy_x
                ld      e,d             ; negative: 0
scalxy_x:
                ld      a,(SCRMOD)
                sub     6
                cp      2
                sbc     a,a
                neg                     ; A = 1 in SCREEN 6 and 7, else 0
                cp      b
                jr      nc,scalxy_scale ; B up to the last X's high byte
                bit     7,b
                ld      b,a
                ld      c,$FF           ; the last X
                ld      h,0             ; clipped
                jr      z,scalxy_scale
                ld      b,h
                ld      c,h             ; negative: 0
scalxy_scale:
                ; F is part of the result: S, Z and P/V from here
                ld      a,(SCRMOD)
                cp      3
                jr      nz,scalxy_done
                srl     c
                srl     c
                srl     e
                srl     e
scalxy_done:
                ld      a,h
                pop     hl
                rrca                    ; $80 and C: nothing clipped
                ret

;--------------------------------
; $011A SETATR
; Function : Sets the colour for SETC and NSETCX (ATRBYT)
; Input    : A  - the colour, 0-15
;                 SCREEN 8: 0-255
;                 SCREEN 6: 0-31; 0-15 become their 2-bit colour in both
;                 halves of the nibble, (A AND 3) * 5, 16-31 become A AND 15
; Output   : C set if the colour is out of range; ATRBYT then stays
; Registers: AF
setatr:
                push    af
                ld      a,(SCRMOD)
                cp      6
                jr      z,setatr_sc6
                cp      8
                jr      z,setatr_sc8
                pop     af
                cp      16
                ccf
                ret     c
setatr_set:
                ld      (ATRBYT),a
                ret

setatr_sc8:
                pop     af
                and     a
                jr      setatr_set

setatr_sc6:
                pop     af
                cp      32
                ccf
                ret     c
                cp      16
                jr      c,setatr_sc6_low
                and     15
                jr      setatr_set

setatr_sc6_low:
                push    hl
                and     3
                ld      l,a
                add     a,a
                add     a,a
                add     a,l
                pop     hl
                jr      setatr_set

        ENDIF
