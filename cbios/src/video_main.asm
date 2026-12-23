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

; The same in the main ROMs of the MSX1 and of the MSX2 and up; the sub-ROM does
; not have these.

;--------------------------------
; $0062 CHGCLR
; Function : Changes the screencolors
; Input    : Foregroundcolor in FORCLR
;            Backgroundcolor in BAKCLR
;            Bordercolor in BDRCLR
; Registers: All
; Remark   : The sub-ROM's CHGCLR first cuts FORCLR and BAKCLR to 4 bits,
;            except in SCREEN 8.
chgclr:
                ld      hl,FORCLR               ; FORCLR, BAKCLR, BDRCLR
                ld      a,(hl)
                add     a,a
                add     a,a
                add     a,a
                add     a,a
                inc     hl
                or      (hl)
                ld      e,a                     ; E := FORCLR*16 + BAKCLR
                ld      b,a
                ; R#7 is the text colours in SCREEN0, the border colour
                ; in all other screens. In the main ROM an invalid SCRMOD
                ; from $81 to $FF gets the text colours too.
                ld      a,(SCRMOD)
                ld      d,a
                dec     a
                rla                             ; Cy: SCRMOD 0 or $81-$FF
                jr      c,chgclr_r7
                inc     hl
                ld      b,(hl)                  ; B := BDRCLR
chgclr_r7:
                ld      c,7
                call    wrtvdp                  ; preserves DE
                dec     d
                ret     nz

                ; SCREEN1: fill the colour table
                ld      a,e
                ld      hl,(T32COL)
                ld      bc,$0020
                jp      filvrm

        IF COMPILE_FONT != NO
;------------------------------
; Initialise font.
; Uploads the font at CGPNT (slot, address) to VRAM address specified by CGPBAS.
; A font in the main ROM's page 0, the default, goes in one block; one elsewhere
; is read from its slot a byte at a time.
init_font:
                ld      hl,CGPNT
                ld      a,(EXPTBL)
                cp      (hl)
                ld      hl,(CGPNT+1)
                ld      de,(CGPBAS)
                ld      bc,$0800
                jp      nz,font_copy
                ld      a,h
                cp      $38                     ; does it end in page 0?
                jp      nc,font_copy
                jp      ldirvm
        ENDIF

;--------------------------------
; $0126 GTASPC
; Function : Gets the screen's aspect ratio, for CIRCLE
; Output   : DE - ASPCT1, HL - ASPCT2
; Registers: DE, HL
gtaspc:
                ld      de,(ASPCT1)
                ld      hl,(ASPCT2)
                ret

; Output   : Z if the pixel at the graphics cursor has the border colour
; Registers: AF, C
scan_border:
                call    readc
                ld      c,a
                ld      a,(BRDATR)
                cp      c
                ret

; Output   : C if the graphics cursor is on its row's last pixel (X 255,
;            SCREEN 3: block 63), as the pattern table starts at a multiple
;            of 256
; Registers: AF
scan_last:
                ld      a,(CLOC)
                add     a,8             ; the last column: $F8 and up
                ret     nc
                ld      a,(CMASK)
                rra                     ; SCREEN 2: $01, SCREEN 3: $0F
                ret
