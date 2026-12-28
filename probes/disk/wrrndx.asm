; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; WRRNDX.COM -- when a random write reaches the disk, and what it leaves in the FCB. Each step sets the
; phase byte first, so a trace of the FDC's commands (evidence/wrrnd_fdc_trace.py@75c35e018) can tell which call
; issued each one.
;   1  FMAKE RR.DAT, WRSEQ three records ("A", "B", "C" x 128), FCLOSE: a 384-byte file in one cluster
;   2  FOPEN
;   3  WRRND record 1 ("X" x 128): inside the file
;   4  WRRND record 5 ("Y" x 128): past the end, its sector already in the file's cluster
;   5  WRRND record 9 ("Z" x 128): past the end, in a cluster the chain does not have yet
;   6  RDRND record 0
;   7  FCLOSE
;   8  done
; Captured: each call's A, and the FCB's +12..+35 after steps 2..7 (24 B each).
;
; CLEAN-ROOM: 100% own code; the published MSX-DOS 1 function list (FOPEN $0F, FCLOSE $10, WRSEQ $15,
; FMAKE $16, SETDTA $1A, RDRND $21, WRRND $22). No kernel byte is read.
;
; Build: python3 probes/disk/build_wrrndx_disk.py --dos-disk <disk>

                org     $0100

BDOS            equ     $0005

start:
                jr      begin                   ; $0102 = $5D: the resident-program signature
                db      $5D
begin:
                ld      hl, outv
                ld      (optr), hl
                ld      hl, snaps
                ld      (sptr), hl
                ld      a, 1
                ld      (phase), a
                ld      de, fcb
                ld      c, $16                  ; FMAKE
                call    call_a
                ld      a, 'A'
                call    fill
                ld      c, $15                  ; WRSEQ
                call    call_f
                ld      a, 'B'
                call    fill
                ld      c, $15
                call    call_f
                ld      a, 'C'
                call    fill
                ld      c, $15
                call    call_f
                ld      c, $10                  ; FCLOSE
                call    call_f
                ld      a, 2
                ld      (phase), a
                call    clr_fcb
                ld      c, $0F                  ; FOPEN
                call    call_f
                call    snap
                ld      a, 3
                ld      (phase), a
                ld      a, 'X'
                ld      hl, 1
                ld      c, $22                  ; WRRND record 1
                call    rnd
                ld      a, 4
                ld      (phase), a
                ld      a, 'Y'
                ld      hl, 5
                ld      c, $22                  ; WRRND record 5
                call    rnd
                ld      a, 5
                ld      (phase), a
                ld      a, 'Z'
                ld      hl, 9
                ld      c, $22                  ; WRRND record 9
                call    rnd
                ld      a, 6
                ld      (phase), a
                ld      a, '.'
                ld      hl, 0
                ld      c, $21                  ; RDRND record 0
                call    rnd
                ld      a, 7
                ld      (phase), a
                ld      c, $10                  ; FCLOSE
                call    call_f
                call    snap
                ld      a, 8
                ld      (phase), a
                ld      a, $A5
                ld      (fin), a
                jp      done

; rnd: the DTA filled with A, RR := HL, then the call in C; A appended, the FCB snapped
rnd:
                push    bc
                push    hl
                call    fill
                pop     hl
                ld      (fcb+33), hl
                xor     a
                ld      (fcb+35), a
                pop     bc
                call    call_f
                jp      snap
; fill: the 128-byte buffer := A, and SETDTA to it
fill:
                ld      hl, buf
                ld      b, 128
fl_lp:
                ld      (hl), a
                inc     hl
                djnz    fl_lp
                ld      de, buf
                ld      c, $1A
                jp      BDOS
; clr_fcb: the FCB past its name := 0, for the FOPEN
clr_fcb:
                ld      hl, fcb+12
                ld      b, 25
cf_lp:
                ld      (hl), 0
                inc     hl
                djnz    cf_lp
                ret
; snap: the FCB's +12..+35 appended to snaps
snap:
                ld      hl, fcb+12
                ld      de, (sptr)
                ld      bc, 24
                ldir
                ld      (sptr), de
                ret
; call_f: the call in C on the FCB; call_a: with DE as given. A appended to outv.
call_f:
                ld      de, fcb
call_a:
                call    BDOS
                ld      hl, (optr)
                ld      (hl), a
                inc     hl
                ld      (optr), hl
                ret

optr:           dw      0
sptr:           dw      0

                ds      $0280 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0280

                ds      $0290 - $, $00
phase:          db      0                       ; $0290: the step in progress
fin:            db      $EE
outv:           ds      14, $EE                 ; each call's A
snaps:          ds      6*24, $EE               ; the FCB's +12..+35 after steps 2..7
fcb:            db      1, "RR      DAT"
                ds      25, 0
buf:            ds      128, 0
