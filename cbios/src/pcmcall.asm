; The turbo R's BASIC statements CALL PAUSE, CALL PCMPLAY and CALL PCMREC, in
; its music ROM.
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

;   CALL PAUSE(ms)
;   CALL PCMPLAY(source,rate) and, with a VRAM address, (source,rate,S)
;   CALL PCMREC(source,rate[,[trigger][,[compress][,S]]])
;
; The source is @first,last or an array's name,[bytes]. The forms and the errors
; are as measured on the FS-A1GT (zerobas, evidence/trcall_probe.out).
; BASIC is not in page 1 while this runs: its routines there are called with
; CALBAS, and those in page 0, which can raise an error in page 1, not at all.

BAS_ERROR:      equ     $406F           ; E = the error
BAS_FRMEVL:     equ     $4C64           ; the expression at HL to DAC
BAS_GETBYT:     equ     $521C           ; the byte at HL to E
BAS_FRMQNT:     equ     $542F           ; the address at HL to DE
BIOS_CALBAS:    equ     $0159
BIOS_PCMPLY:    equ     $0186
BIOS_PCMREC:    equ     $0189
B_DEFTBL:       equ     $F6CA           ; the type of the names from A to Z
B_ARYTAB:       equ     $F6C4           ; the arrays
B_STREND:       equ     $F6C6           ; and their end
B_VALTYP:       equ     $F663           ; 2: integer, 3: string, 4, 8: the others
B_DAC:          equ     $F7F6
B_INTFLG:       equ     $FC9B
B_PROCNM:       equ     $FD89           ; the statement's name

PCM_VRAM:       equ     7               ; the bits of the BIOS calls' A
PCM_COMPRESS:   equ     2

;--------------------------------
; The ROM header's statement entry.
; Input    : HL - the text after the name
; Output   : carry set: not one of these; else HL - the text after the statement
pcm_statement:
                push    hl
                ld      hl,pcm_names
pcm_name:
                ld      de,B_PROCNM
pcm_char:
                ld      a,(de)
                cp      (hl)
                jr      nz,pcm_other
                inc     hl
                inc     de
                or      a
                jr      nz,pcm_char
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ex      (sp),hl         ; to the routine, HL the text
                call    pcm_expect
                db      '('
                ret

; Checks for the character that follows the call, after blanks. Out: HL after it.
pcm_expect:
                call    pcm_look
                ex      (sp),hl
                cp      (hl)
                inc     hl
                ex      (sp),hl
                inc     hl
                ret     z
pcm_syntax:
                ld      e,2
                jr      pcm_error
pcm_type:
                ld      e,13
                jr      pcm_error
pcm_illegal:
                ld      e,5
pcm_error:
                ld      ix,BAS_ERROR
                jr      pcm_calbas
pcm_other:
                ld      a,(hl)          ; to the next name
                inc     hl
                or      a
                jr      nz,pcm_other
                inc     hl
                inc     hl
                ld      a,(hl)
                or      a
                jr      nz,pcm_name
                pop     hl
                scf
                ret

pcm_names:
                db      "PAUSE",0
                dw      pcm_pause
                db      "PCMPLAY",0
                dw      pcm_play
                db      "PCMREC",0
                dw      pcm_rec
                db      0

; HL to the next character that is no blank, A = it.
pcm_skip:
                inc     hl
pcm_look:
                ld      a,(hl)
                cp      ' '
                jr      z,pcm_skip
                ret

; The byte at HL to E. BC is kept.
pcm_getbyt:
                push    bc
                ld      ix,BAS_GETBYT
                call    pcm_calbas
                pop     bc
                ret
pcm_calbas:
                call    BIOS_CALBAS
                ei                      ; it comes back with interrupts off
                ret

;--------------------------------
; CALL PAUSE: the high byte of the system timer counts each 1.001 ms, on either
; CPU.
pcm_pause:
                ld      ix,BAS_FRMQNT
                call    pcm_calbas
                call    pcm_expect
                db      ')'
                in      a,(SYSTIMER + 1)
                ld      b,a
pcm_pause_lp:
                ld      a,d
                or      e
                ret     z
                in      a,(SYSTIMER + 1)
                cp      b
                jr      z,pcm_pause_lp
                inc     b
                dec     de
                jr      pcm_pause_lp

;--------------------------------
; CALL PCMPLAY
pcm_play:
                call    pcm_source
                call    pcm_video
                ld      ix,BIOS_PCMPLY
                jr      pcm_do

; CALL PCMREC
pcm_rec:
                call    pcm_source
                call    pcm_option
                jr      z,pcm_rec_do
                jr      c,pcm_no_trigger
                call    pcm_getbyt
                bit     7,e
                jp      nz,pcm_illegal  ; 0-127
                ld      a,e
                and     $78
                or      b
                ld      b,a
pcm_no_trigger:
                call    pcm_option
                jr      z,pcm_rec_do
                jr      c,pcm_no_compress
                call    pcm_getbyt
                ld      a,e
                cp      2
                jp      nc,pcm_illegal
                add     a,a
                add     a,a
                or      b
                ld      b,a
pcm_no_compress:
                call    pcm_video
pcm_rec_do:
                ld      ix,BIOS_PCMREC

; Both, after pcm_source. In: B = the BIOS call's A, IX = the call.
pcm_do:
                call    pcm_expect
                db      ')'
                ld      a,b
                bit     0,c
                pop     bc              ; the first address
                pop     de
                ex      (sp),hl         ; [the text], HL = the length less 1
                push    bc              ; [the first address]
                jr      nz,pcm_length   ; an array is in RAM
                bit     7,a
                jr      nz,pcm_length   ; any VRAM address will do
                inc     e
                dec     e
                jr      nz,pcm_past     ; RAM ends at $FFFF
                inc     d
                dec     d
pcm_past:
                jp      nz,pcm_illegal
                push    hl
                add     hl,bc
                pop     hl
                jp      c,pcm_illegal
pcm_length:
                inc     hl
                ld      b,h
                ld      c,l
                inc     b
                djnz    pcm_go
                inc     c
                dec     c
                jr      nz,pcm_go
                inc     d
pcm_go:
                pop     hl
                call    pcm_ix
                pop     hl
                ret     nc
                cp      2
                jp      nz,pcm_illegal  ; the fastest rate, without DRAM mode
                inc     a               ; the STOP key: a break after this statement
                ld      (B_INTFLG),a
                or      a
                ret
pcm_ix:
                jp      (ix)

; A comma and S: the address is one in VRAM.
pcm_video:
                call    pcm_look
                cp      ','
                ret     nz
                inc     hl
                call    pcm_expect
                db      'S'
                bit     0,c
                jp      nz,pcm_syntax   ; not for an array
                set     7,b
                ret

; The next option of PCMREC. Out: Z: no more; C: left out, HL on the next comma;
; else HL on it.
pcm_option:
                call    pcm_look
                cp      ')'
                ret     z
                call    pcm_expect
                db      ','
                call    pcm_look
                cp      ','
                jr      z,pcm_left_out
                or      a
                ret
pcm_left_out:
                or      a
                scf
                ret

;--------------------------------
; The source and the rate. Out: B = the rate, C = 1 for an array; on the stack
; the first address, then bits 16 up of it (low byte) and of the length less 1
; (high byte), then the length less 1.
pcm_source:
                call    pcm_look
                cp      '@'
                jr      nz,pcm_array
                inc     hl
                call    pcm_address
                push    af
                push    de
                call    pcm_expect
                db      ','
                call    pcm_address
                ex      de,hl           ; A and HL = the last address, DE = the text
                pop     bc
                pop     ix              ; IXH = the first one's bits 16 up
                or      a
                sbc     hl,bc
                sbc     a,ixh
                jp      c,pcm_illegal
                pop     iy
                push    hl
                ld      h,a
                ld      a,ixh
                ld      l,a
                push    hl
                push    bc
                ex      de,hl
                ld      c,0
pcm_rate:
                push    iy
                call    pcm_expect
                db      ','
                call    pcm_getbyt
                ld      a,e
                cp      4
                jp      nc,pcm_illegal
                ld      b,a
                ret

; An array's name: B = its type, E and D the first two characters.
pcm_array:
                ld      e,a
                sub     'A'
                cp      26
                jp      nc,pcm_syntax
                push    hl
                ld      c,a
                ld      b,0
                ld      hl,B_DEFTBL
                add     hl,bc
                ld      b,(hl)
                pop     hl
                ld      d,0
pcm_name_lp:
                inc     hl
                ld      a,(hl)
                call    pcm_alnum
                jr      c,pcm_suffix
                inc     d
                dec     d
                jr      nz,pcm_name_lp
                ld      d,a
                jr      pcm_name_lp
pcm_suffix:
                call    pcm_look
                ld      c,2
                cp      '%'
                jr      z,pcm_typed
                inc     c
                cp      '$'
                jr      z,pcm_typed
                inc     c
                cp      '!'
                jr      z,pcm_typed
                ld      c,8
                cp      '#'
                jr      nz,pcm_find
pcm_typed:
                ld      b,c
                inc     hl
pcm_find:
                ld      a,b
                cp      3
                jp      z,pcm_illegal   ; not of strings
                push    hl
                ld      hl,(B_ARYTAB)
pcm_find_lp:
                push    de
                ld      de,(B_STREND)
                or      a
                sbc     hl,de
                add     hl,de
                pop     de
                jp      nc,pcm_illegal  ; no such array
                ld      a,(hl)
                xor     b
                ld      c,a
                inc     hl
                ld      a,(hl)
                xor     e
                or      c
                ld      c,a
                inc     hl
                ld      a,(hl)
                xor     d
                or      c
                inc     hl
                push    de
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                jr      z,pcm_found
                add     hl,de
                pop     de
                jr      pcm_find_lp
pcm_found:                              ; HL on the number of dimensions, DE = the bytes from there
                ld      c,(hl)
                ld      b,0
                inc     hl
                add     hl,bc
                add     hl,bc
                ex      de,hl
                scf
                sbc     hl,bc
                or      a
                sbc     hl,bc           ; HL = the elements' bytes, DE = where they are
                pop     bc
                ex      (sp),hl         ; [the bytes]
                push    de              ; [the place]
                call    pcm_expect
                db      ','
                call    pcm_look
                cp      ','
                jr      z,pcm_whole
                call    pcm_address
                or      a
                jp      nz,pcm_illegal
                pop     bc
                ex      (sp),hl
                sbc     hl,de
                jp      c,pcm_illegal
                pop     hl
                jr      pcm_array_len
pcm_whole:
                pop     bc
                pop     de
pcm_array_len:                          ; BC = the place, DE = the bytes, HL = the text
                pop     iy
                ld      a,d
                or      e
                ld      a,0
                jr      nz,pcm_array_some
                dec     a               ; none
pcm_array_some:
                dec     de
                push    de
                ld      d,a
                ld      e,0
                push    de
                push    bc
                ld      c,1
                jp      pcm_rate

; Carry set: A is no letter and no digit.
pcm_alnum:
                cp      '0'
                ret     c
                cp      '9' + 1
                ccf
                ret     nc
                cp      'A'
                ret     c
                cp      'Z' + 1
                ccf
                ret

;--------------------------------
; The address at HL: -32768 to 131071. Out: A = bits 16 up, DE = the others.
pcm_address:
                ld      ix,BAS_FRMEVL
                call    pcm_calbas
                ld      a,(B_VALTYP)
                cp      3
                jp      z,pcm_type
                jr      nc,pcm_float
                xor     a
                ld      de,(B_DAC + 2)
                ret
pcm_float:
                push    hl
                ld      ix,B_DAC
                ld      a,(ix + 0)      ; the sign, and $40 + the digits before the point
                ld      iyh,a
                and     $7F
                sub     $40
                jr      nc,pcm_digits
                xor     a
pcm_digits:
                cp      7
                jp      nc,pcm_illegal
                ld      b,a
                ld      c,0
                ld      h,c
                ld      l,c
                ld      iyl,c
                inc     b
                jr      pcm_digit_next
pcm_digit:
                add     hl,hl           ; C and HL times 10
                rl      c
                ld      d,h
                ld      e,l
                ld      a,c
                add     hl,hl
                rl      c
                add     hl,hl
                rl      c
                add     hl,de
                adc     a,c
                ld      c,a
                inc     iyl
                ld      a,iyl
                rrca                    ; carry: the first of two
                ld      a,(ix + 1)      ; two digits in a byte, the high one first
                jr      nc,pcm_digit_low
                rrca
                rrca
                rrca
                rrca
                jr      pcm_digit_add
pcm_digit_low:
                inc     ix
pcm_digit_add:
                and     $0F
                ld      e,a
                ld      d,0
                add     hl,de
                jr      nc,pcm_digit_next
                inc     c
pcm_digit_next:
                djnz    pcm_digit
                ex      de,hl
                pop     hl
                ld      a,iyh
                add     a,a
                ld      a,c
                jr      c,pcm_negative
                cp      2
                ret     c
                jp      pcm_illegal
pcm_negative:                           ; as an address: 65536 less
                or      d
                or      e
                ret     z
                ld      a,c
                or      a
                jp      nz,pcm_illegal
                push    hl
                ld      h,a
                ld      l,a
                sbc     hl,de
                ex      de,hl
                pop     hl
                bit     7,d
                ret     nz
                jp      pcm_illegal
