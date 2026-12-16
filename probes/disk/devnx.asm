; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; DEVNX.COM -- D-FCBDEVNAMES: the FCB functions on device names. MSX-DOS 1's FCB calls
; know five devices, CON, PRN, LST, AUX and NUL; COPY X CON prints a file on the CF-3300.
; This program FOPENs each name (FCB drive 0, no extension), FMAKEs "NUL", then on two
; FCBs opened as NUL and CON sets the record size to 1 and does a 3-byte WRBLK ("XYZ")
; and a 3-byte RDBLK. The harness types "AB" + Return after the program has loaded
; (--keys2), for the RDBLK from CON. Nothing is written to PRN / LST / AUX.
; Captured: every call's A (and HL after the block calls), each FCB after its call (37 B),
; the RDBLK buffers, then the screen read back through the VDP's ports (the echo and
; whatever the WRBLK to CON printed). Self-loop at `done`, the capture anchor.
;
; CLEAN-ROOM: 100% own code; the published MSX-DOS 1 function list (FOPEN $0F, FMAKE
; $16, SETDTA $1A, WRBLK $26, RDBLK $27). No kernel byte is read.
;
; Build: pasmo --bin devnx.asm devnx.com devnx.sym

                org     $0100

BDOS            equ     $0005
NAMBAS          equ     $F922

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      e, 12                   ; clear the screen
                ld      c, $02
                call    BDOS
                ld      de, fcon
                call    fopen
                ld      (outv+0), a
                ld      de, fprn
                call    fopen
                ld      (outv+1), a
                ld      de, flst
                call    fopen
                ld      (outv+2), a
                ld      de, faux
                call    fopen
                ld      (outv+3), a
                ld      de, fnul
                call    fopen
                ld      (outv+4), a
                ld      de, fmk
                ld      c, $16                  ; FMAKE "NUL"
                call    BDOS
                ld      (outv+5), a
                ; NUL: write "XYZ", then read 3 into nbuf
                ld      ix, fnul
                call    recsz1
                ld      de, xyz
                ld      c, $1A
                call    BDOS
                ld      de, fnul
                ld      hl, 3
                ld      c, $26                  ; WRBLK
                call    BDOS
                ld      (outv+6), a
                ld      (outv+7), hl
                ld      ix, fnul
                call    recsz1
                ld      de, nbuf
                ld      c, $1A
                call    BDOS
                ld      de, fnul
                ld      hl, 3
                ld      c, $27                  ; RDBLK
                call    BDOS
                ld      (outv+9), a
                ld      (outv+10), hl
                ; CON: write "XYZ", then read 3 (the typed "AB" + Return) into cbuf
                ld      ix, fcon
                call    recsz1
                ld      de, xyz
                ld      c, $1A
                call    BDOS
                ld      de, fcon
                ld      hl, 3
                ld      c, $26
                call    BDOS
                ld      (outv+12), a
                ld      (outv+13), hl
                ld      ix, fcon
                call    recsz1
                ld      de, cbuf
                ld      c, $1A
                call    BDOS
                ld      de, fcon
                ld      hl, 3
                ld      c, $27
                call    BDOS
                ld      (outv+15), a
                ld      (outv+16), hl
                ; the screen into RAM through the VDP's own ports
                di
                ld      hl, (NAMBAS)
                ld      a, l
                out     ($99), a
                ld      a, h
                and     $3F
                out     ($99), a
                ld      hl, screen
                ld      bc, 960
vread:
                in      a, ($98)
                ld      (hl), a
                inc     hl
                dec     bc
                ld      a, b
                or      c
                jr      nz, vread
                ei
                ld      a, $A5
                ld      (outv+31), a             ; the run finished
                jp      done

fopen:
                ld      c, $0F
                jp      BDOS

; recsz1: IX = an FCB: record size (+14) := 1, random record (+33..+36) := 0
recsz1:
                ld      (ix+14), 1
                ld      (ix+15), 0
                xor     a
                ld      (ix+33), a
                ld      (ix+34), a
                ld      (ix+35), a
                ld      (ix+36), a
                ret

xyz:            db      "XYZ"

                ds      $0300 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0300

; ---------------------------------------------------------------------------
; captured block from $0310: results (32 B), the six FCBs (37 B each), the two read
; buffers (4 B each), the screen (960 B)
; ---------------------------------------------------------------------------
                ds      $0310 - $, $00
outv:           ds      32, $EE                 ; +0..4 FOPEN CON PRN LST AUX NUL; +5 FMAKE NUL;
                                                ; +6 / +7 NUL WRBLK A / HL; +9 / +10 NUL RDBLK;
                                                ; +12 / +13 CON WRBLK; +15 / +16 CON RDBLK; +31 $A5
fcon:           db      0, "CON        "
                ds      25, 0
fprn:           db      0, "PRN        "
                ds      25, 0
flst:           db      0, "LST        "
                ds      25, 0
faux:           db      0, "AUX        "
                ds      25, 0
fnul:           db      0, "NUL        "
                ds      25, 0
fmk:            db      0, "NUL        "
                ds      25, 0
nbuf:           ds      4, $EE
cbuf:           ds      4, $EE
screen:         ds      960
resend:
