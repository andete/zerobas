; Reading the font at CGPNT for C-BIOS
;
; Copyright (c) 2026 Joost Yervante Damad.  All rights reserved.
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

;-------------------------------------
; Reads a byte of the font CGPNT points at.
; Input  : HL - its address, in CGPNT's slot
; Output : A  - the byte there; interrupts disabled
; Changes: AF
font_byte:
                push    bc
                push    de
                ld      a,(CGPNT)
                call    rdslt                   ; keeps HL
                pop     de
                pop     bc
                ret

; Copies BC bytes of that font, from HL, to VRAM address DE.
; Changes: AF, BC, DE, HL
font_copy:
                call    font_byte
                ex      de,hl
                call    wrtvrm
                ex      de,hl
                inc     de
                cpi                             ; only for HL + 1, BC - 1
                jp      pe,font_copy            ; BC is not 0
                ret
