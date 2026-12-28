; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; ROWR.COM -- D-ROWRITE: do the FCB write functions honour the read-only attribute (01h)? Each line prints the
; results (A, as hex) of one case, every FCB with drive byte 00h:
;   R1.TXT: FOPEN, WRSEQ (one 128-byte record), FCLOSE
;   R2.TXT: FMAKE over the name, WRSEQ, FCLOSE
;   R3.TXT: FREN to R5.TXT
;   R4.TXT: FOPEN, WRRND at record 0, FCLOSE
; then every R?.TXT (SFIRST / SNEXT, drive byte 80h) with its attribute byte. `ROWR L` prints only that listing.
; Our own code, run as a black box on both machines (evidence/rowrite_probe.py@75c35e018).
                org     0100h
start:          ld      de, data
                ld      c, 1Ah              ; SETDTA
                call    5
                ld      a, (80h)            ; the command tail's length: an argument -> the listing only
                or      a
                jr      nz, list
                ld      hl, n_r1
                call    setfcb
                ld      c, 0Fh
                call    fcbcall
                ld      c, 15h
                call    fcbcall
                ld      c, 10h
                call    fcbcall
                call    eol
                ld      hl, n_r2
                call    setfcb
                ld      c, 16h
                call    fcbcall
                ld      c, 15h
                call    fcbcall
                ld      c, 10h
                call    fcbcall
                call    eol
                ld      hl, n_r3
                call    setfcb
                ld      hl, n_r5
                ld      de, fcb + 17
                ld      bc, 11
                ldir
                ld      c, 17h
                call    fcbcall
                call    eol
                ld      hl, n_r4
                call    setfcb
                ld      c, 0Fh
                call    fcbcall
                ld      hl, 0
                ld      (fcb + 33), hl
                ld      (fcb + 35), hl
                ld      c, 22h
                call    fcbcall
                ld      c, 10h
                call    fcbcall
                call    eol
list:           ld      hl, n_all
                call    setfcb
                ld      a, 80h
                ld      (fcb), a
                ld      c, 11h              ; SFIRST
lst:            ld      de, fcb
                call    5
                or      a
                ret     nz
                ld      hl, data + 1
                ld      b, 8
name:           ld      e, (hl)
                push    hl
                push    bc
                ld      c, 2
                call    5
                pop     bc
                pop     hl
                inc     hl
                djnz    name
                ld      a, (data + 13)      ; the attribute byte (the DTA: drive, name, extent, attribute)
                call    hex
                call    eol
                ld      c, 12h              ; SNEXT
                jr      lst
setfcb:         push    hl
                ld      hl, fcb
                ld      b, 37
zero:           ld      (hl), 0
                inc     hl
                djnz    zero
                pop     hl
                ld      de, fcb + 1
                ld      bc, 11
                ldir
                ret
fcbcall:        ld      de, fcb
                call    5
hex:            push    af
                rrca
                rrca
                rrca
                rrca
                call    nib
                pop     af
                call    nib
                ld      e, ' '
                ld      c, 2
                jp      5
nib:            and     0Fh
                add     a, 90h
                daa
                adc     a, 40h
                daa
                ld      e, a
                ld      c, 2
                jp      5
eol:            ld      de, crlf
                ld      c, 9
                jp      5
n_r1:           db      "R1      TXT"
n_r2:           db      "R2      TXT"
n_r3:           db      "R3      TXT"
n_r4:           db      "R4      TXT"
n_r5:           db      "R5      TXT"
n_all:          db      "R?      TXT"
crlf:           db      13, 10, "$"
data:           db      "WRITTEN", 13, 10
                ds      119, 1Ah
fcb:            ds      37
