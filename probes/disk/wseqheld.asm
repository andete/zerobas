; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; WSEQHELD.COM -- where the disk ROM keeps "a data sector written by WRSEQ, not yet on the disk". FMAKE WSH.TMP,
; one WRSEQ record (the sector is held, unwritten), then a copy of the disk work area $F195-$F37F to $0400; FCLOSE
; (the sector goes out), then the same copy to $0600. The cells that differ between the two copies, and their
; values, show what the held state looks like. Then $A5 at $0210. Self-loop at `done`.
;
; CLEAN-ROOM: 100% own code; the published MSX-DOS 1 function list (SETDTA $1A, FMAKE $16, WRSEQ $15, FCLOSE $10)
; and work-area RAM read as data. No ROM byte is read.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm wseqheld.asm --dos-disk <disk>

                org     $0100

BDOS            equ     $0005
AREA            equ     $F195
AREALEN         equ     $F380 - $F195

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      de, rec
                ld      c, $1A                  ; SETDTA
                call    BDOS
                ld      de, fcb
                ld      c, $16                  ; FMAKE
                call    BDOS
                ld      de, fcb
                ld      c, $15                  ; WRSEQ one record: held
                call    BDOS
                ld      hl, AREA
                ld      de, $0400
                ld      bc, AREALEN
                ldir
                ld      de, fcb
                ld      c, $10                  ; FCLOSE: written
                call    BDOS
                ld      hl, AREA
                ld      de, $0600
                ld      bc, AREALEN
                ldir
                ld      a, $A5
                ld      ($0210), a
                jp      done

fcb:            db      0, "WSH     TMP"
                ds      25, 0

                ds      $0200 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0200

                ds      $0280 - $, $00
rec:            ds      128, $5A
