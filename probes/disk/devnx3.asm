; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; DEVNX3.COM -- D-FCBDEVNAMES, SFIRST / SNEXT on a device name. COMMAND.COM's COPY CON X
; first searches for its source with SFIRST, and only then opens what the search found:
; so a device name must be found by SFIRST too. This program searches for CON, then SNEXT;
; NUL; CON.TXT; PRN on drive A:; and the wildcard CO? (not a device name as typed). Each
; search has its own DTA, filled with $EE first, so the bytes a search writes show.
; Captured: every call's A, the search FCBs after their call (37 B each), the DTAs (40 B
; each). Self-loop at `done`, the capture anchor.
;
; CLEAN-ROOM: 100% own code; the published MSX-DOS 1 function list (SFIRST $11, SNEXT $12,
; SETDTA $1A). No kernel byte is read.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm devnx3.asm --dos-disk <disk>

                org     $0100

BDOS            equ     $0005

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      de, d1
                ld      hl, f1
                ld      c, $11                  ; SFIRST CON
                call    search
                ld      (outv+0), a
                ld      de, d2
                ld      hl, f1
                ld      c, $12                  ; SNEXT after it
                call    search
                ld      (outv+1), a
                ld      de, d3
                ld      hl, f3
                ld      c, $11                  ; SFIRST NUL
                call    search
                ld      (outv+2), a
                ld      de, d4
                ld      hl, f4
                ld      c, $11                  ; SFIRST CON.TXT
                call    search
                ld      (outv+3), a
                ld      de, d5
                ld      hl, f5
                ld      c, $11                  ; SFIRST A:PRN
                call    search
                ld      (outv+4), a
                ld      de, d6
                ld      hl, f6
                ld      c, $11                  ; SFIRST CO?
                call    search
                ld      (outv+5), a
                ld      a, $A5
                ld      (outv+31), a            ; the run finished
                jp      done

; search: DE = the DTA, HL = the FCB, C = the function
search:
                push    hl
                push    bc
                ld      c, $1A                  ; SETDTA
                call    BDOS
                pop     bc
                pop     de
                jp      BDOS

                ds      $0300 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0300

; ---------------------------------------------------------------------------
; captured block from $0310: results (32 B), the search FCBs (37 B each), the DTAs (40 B each)
; ---------------------------------------------------------------------------
                ds      $0310 - $, $00
outv:           ds      32, $EE                 ; +0 SFIRST CON; +1 SNEXT; +2 SFIRST NUL;
                                                ; +3 SFIRST CON.TXT; +4 SFIRST A:PRN; +5 SFIRST CO?;
                                                ; +31 $A5
f1:             db      0, "CON        "        ; $0330
                ds      25, 0
f3:             db      0, "NUL        "        ; $0355
                ds      25, 0
f4:             db      0, "CON     TXT"        ; $037A
                ds      25, 0
f5:             db      1, "PRN        "        ; $039F
                ds      25, 0
f6:             db      0, "CO?        "        ; $03C4
                ds      25, 0
d1:             ds      40, $EE                 ; $03E9
d2:             ds      40, $EE                 ; $0411
d3:             ds      40, $EE                 ; $0439
d4:             ds      40, $EE                 ; $0461
d5:             ds      40, $EE                 ; $0489
d6:             ds      40, $EE                 ; $04B1
resend:
