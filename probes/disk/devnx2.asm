; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; DEVNX2.COM -- D-FCBDEVNAMES, the rows DEVNX.COM left open: a device name with an
; extension or an explicit drive, FMAKE of "CON", FCLOSE / RDSEQ / WRSEQ / RDRND / WRRND
; on a NUL FCB, WRSEQ to CON, and how an RDBLK from CON ends. The keys a CON read takes
; are put in the BIOS key buffer by this program just before the call (KEYBUF at $FBF0,
; PUTPNT / GETPNT), so each read sees known lines: "AB" Return "C" ^Z Return for a 10-byte
; read (a CON read runs on across lines until its count, run 1), then "DE" Return for a
; 2-byte read.
; Captured: every call's A (and HL after the block calls), the FCBs, the read buffers and
; the screen. Self-loop at `done`, the capture anchor.
;
; CLEAN-ROOM: 100% own code; the published MSX-DOS 1 function list (FOPEN $0F, FCLOSE $10,
; RDSEQ $14, WRSEQ $15, FMAKE $16, SETDTA $1A, RDRND $21, WRRND $22, WRBLK $26,
; RDBLK $27) and the MSX work area's published key buffer. No kernel byte is read.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm devnx2.asm --dos-disk <disk>

                org     $0100

BDOS            equ     $0005
NAMBAS          equ     $F922
PUTPNT          equ     $F3F8
GETPNT          equ     $F3FA
KEYBUF          equ     $FBF0

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      e, 12                   ; clear the screen
                ld      c, $02
                call    BDOS
                ld      de, fcx                 ; CON.TXT
                call    fopen
                ld      (outv+0), a
                ld      de, fcd                 ; A:CON (drive 1)
                call    fopen
                ld      (outv+1), a
                ld      de, fmc                 ; FMAKE CON
                ld      c, $16
                call    BDOS
                ld      (outv+2), a
                ld      de, fnul                ; NUL, then the sequential / random calls
                call    fopen
                ld      (outv+3), a
                ld      de, dta
                ld      c, $1A
                call    BDOS
                ld      de, fnul
                ld      c, $15                  ; WRSEQ
                call    BDOS
                ld      (outv+4), a
                ld      de, fnul
                ld      c, $14                  ; RDSEQ
                call    BDOS
                ld      (outv+5), a
                ld      de, fnul
                ld      c, $22                  ; WRRND
                call    BDOS
                ld      (outv+6), a
                ld      de, fnul
                ld      c, $21                  ; RDRND
                call    BDOS
                ld      (outv+7), a
                ld      de, fnul
                ld      c, $10                  ; FCLOSE
                call    BDOS
                ld      (outv+8), a
                ; CON: WRSEQ the DTA (128 B: "HELLO", ^Z, "QQ", then zeros)
                ld      de, fcon
                call    fopen
                ld      (outv+9), a
                ld      de, fcon
                ld      c, $15
                call    BDOS
                ld      (outv+10), a
                ; CON: RDBLK 10 with "AB" Return "C" ^Z Return queued
                ld      ix, fcon
                call    recsz1
                ld      de, cb1
                ld      c, $1A
                call    BDOS
                ld      hl, k1
                ld      b, 6
                call    keys
                ld      de, fcon
                ld      hl, 10
                ld      c, $27
                call    BDOS
                ld      (outv+12), a
                ld      (outv+13), hl
                ; CON: RDBLK 2, "DE" Return queued
                ld      de, cb2
                ld      c, $1A
                call    BDOS
                ld      hl, k2
                ld      b, 3
                call    keys
                ld      de, fcon
                ld      hl, 2
                ld      c, $27
                call    BDOS
                ld      (outv+15), a
                ld      (outv+16), hl
                ld      de, fcon
                ld      c, $10                  ; FCLOSE CON
                call    BDOS
                ld      (outv+18), a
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

; keys: HL = B characters: the key buffer := exactly them
keys:
                di
                ld      de, KEYBUF
                ld      (GETPNT), de
kput:
                ld      a, (hl)
                ld      (de), a
                inc     hl
                inc     de
                djnz    kput
                ld      (PUTPNT), de
                ei
                ret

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

k1:             db      "AB", 13, $1A, 13, "C"
k2:             db      "DE", 13

                ds      $0300 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0300

; ---------------------------------------------------------------------------
; captured block from $0310: results (32 B), the five FCBs (37 B each), the two CON read
; buffers (12 B each), the screen (960 B); the DTA after them is not captured
; ---------------------------------------------------------------------------
                ds      $0310 - $, $00
outv:           ds      32, $EE                 ; +0 FOPEN CON.TXT; +1 FOPEN A:CON; +2 FMAKE CON;
                                                ; +3 FOPEN NUL; +4 WRSEQ; +5 RDSEQ; +6 WRRND;
                                                ; +7 RDRND; +8 FCLOSE NUL; +9 FOPEN CON;
                                                ; +10 WRSEQ CON; +12 / +13 RDBLK 1 A / HL;
                                                ; +15 / +16 RDBLK 2 A / HL; +18 FCLOSE CON; +31 $A5
fcx:            db      0, "CON     TXT"        ; $0330
                ds      25, 0
fcd:            db      1, "CON        "        ; $0355
                ds      25, 0
fmc:            db      0, "CON        "        ; $037A
                ds      25, 0
fnul:           db      0, "NUL        "        ; $039F
                ds      25, 0
fcon:           db      0, "CON        "        ; $03C4
                ds      25, 0
cb1:            ds      12, $EE                 ; $03E9
cb2:            ds      12, $EE                 ; $03F5
screen:         ds      960                     ; $0401
dta:            db      "HELLO", $1A, "QQ"
                ds      120, 0
resend:
