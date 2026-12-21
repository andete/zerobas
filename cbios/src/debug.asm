; C-BIOS debug routines
; These routines should not be used in release builds of C-BIOS, but they can
; be useful for developers and testers.
;
; Copyright (c) 2004 Maarten ter Huurne.  All rights reserved.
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
; Print string to openMSX debug device as a separate line.
; Input:   HL = address of zero-terminated string
; Changes: HL, AF
print_debug:
                ld      a,$23
                out     (DBG_CTRL),a
                call    print_debug_asciiz
                ld      a,$00
                out     (DBG_CTRL),a
                ret

;--------------------------------
; Print string to openMSX debug device  as part of an existing line.
; Input:   HL = address of zero-terminated string
; Changes: HL, AF
print_debug_asciiz:
                ld      a,(hl)
                inc     hl
                or      a
                ret     z
                out     (DBG_DATA),a
                jr      print_debug_asciiz

; zerobas cbios-repack (D-CBIOS032): print_debug_hexnibble / _hexbyte / _hexword are cut --
; only the disk ROM's debug paths call them, and the main ROM reaches none (evidence/cbios_reach.py).
