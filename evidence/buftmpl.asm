; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; command: python3 -u evidence/buftmpl_probe.py (assembled by it with pasmo)
; D-BUFINTEMPLATE: two BUFIN ($0A) calls. The first reads a line into buf1; buf1's characters are then
; overwritten with 'Z'; the second reads into buf2, which arrives holding its own line (count 3, "QRS", CR).
; The keys typed into the second call show where its template comes from: the first line (a copy kept by the
; system), buf2's own content, or nothing. Our own program; the harness reads $0400-$047F and the screen.
                org     $0100
BDOS            equ     $0005
                ld      de, buf1
                ld      c, $0A
                call    BDOS
                ld      hl, buf1 + 2
                ld      b, 20
zfill:          ld      (hl), 'Z'
                inc     hl
                djnz    zfill
                ld      a, 1
                ld      (phase), a              ; the first call returned
                ld      de, buf2
                ld      c, $0A
                call    BDOS
                ld      a, 2
                ld      (phase), a              ; the second call returned
done:           jr      done

                ds      $0400 - $, $00
phase:          db      0
                ds      15, $EE
buf1:           db      20                      ; $0410: max 20
                ds      31, $EE
buf2:           db      20, 3, "QRS", 13        ; $0430: its own line, as a caller may leave it
                ds      26, $EE
