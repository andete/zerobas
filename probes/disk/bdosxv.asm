; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; BDOSXV.COM -- D-DISKVEWINDOW: what the disk-error handler is entered with, and whether a
; Retry answer comes back after the handler has called the BIOS's console. Microsoft's
; MSXDOS.SYS handler prints its question and reads the key through CALSLT; this one does
; the same in miniature: it records the primary slot register ($A8) on entry, prints one
; character ('Q') with CALSLT -> CHPUT ($00A2) in the main ROM's slot (EXPTBL), records
; $A8 again, and answers Retry (C = 1) on an operation's first call, Ignore (C = 0) after;
; past 8 calls it answers Abort, so a side that loops cannot hang the run silently.
; The operations, on a write-protected disk (the build leaves the image read-only): WRABS
; ($30) of sector 20, FMAKE ($16) "WPTEST.TMP" (a directory write), then RDABS ($2F) of
; sector 1440, past the disk's end (a read error). Captured: per
; call A B C D E and the two $A8 values, the call count, and each BDOS return's A. Self-loop at `done`, the capture anchor.
;
; CLEAN-ROOM: 100% own code; DISKVE ($F323, the pointer to the cell holding the handler's
; address), CALSLT ($001C), CHPUT ($00A2), EXPTBL ($FCC1) and the BDOS functions are the
; published MSX interface. Nothing of the reference read.
;
; Build: pasmo --bin bdosxv.asm bdosxv.com bdosxv.sym

                org     $0100

BDOS            equ     $0005
DISKVE          equ     $F323
CALSLT          equ     $001C
CHPUT           equ     $00A2
EXPTBL          equ     $FCC1

start:
                jr      begin                   ; $0102 = $7A: the resident-program signature
                db      $7A
begin:
                ld      hl, hcell
                ld      (DISKVE), hl
                ld      de, buf
                ld      c, $1A                  ; SETDTA: the buffer WRABS writes from
                call    BDOS
                ld      de, 20                  ; sector 20
                ld      hl, $0100               ; H = 1 sector, L = drive 0 (A:)
                ld      c, $30                  ; WRABS
                call    BDOS
                ld      (ret_a), a
                xor     a
                ld      (hfirst), a             ; the next operation's first call retries too
                ld      de, fcb
                ld      c, $16                  ; FMAKE "WPTEST.TMP": a directory write
                call    BDOS
                ld      (ret_a2), a
                xor     a
                ld      (hfirst), a
                ld      de, buf
                ld      c, $1A                  ; SETDTA (FMAKE's search may have moved nothing; set again)
                call    BDOS
                ld      de, 1440                ; past the 720 KB disk's end: a READ error
                ld      hl, $0100
                ld      c, $2F                  ; RDABS
                call    BDOS
                ld      (ret_a3), a
                ld      a, $A5
                ld      (fin), a                ; the BDOS came back
                jp      done

hcell:          dw      handler

; handler: a slot of 8 B per call: A B C D E, $A8 on entry, $A8 after the CHPUT, the index
handler:
                push    hl
                push    de
                push    bc
                push    af
                ld      hl, (hptr)
                ld      (hl), a
                inc     hl
                ld      (hl), b
                inc     hl
                ld      (hl), c
                inc     hl
                ld      (hl), d
                inc     hl
                ld      (hl), e
                inc     hl
                in      a, ($A8)
                ld      (hl), a                 ; $A8 on entry
                inc     hl
                ld      (hptr), hl
                ld      a, 'Q'
                ld      iy, (EXPTBL-1)          ; IYH = the main ROM's slot
                ld      ix, CHPUT
                call    CALSLT
                ld      hl, (hptr)
                in      a, ($A8)
                ld      (hl), a                 ; $A8 after the nested BIOS call
                inc     hl
                ld      a, (hcount)
                ld      (hl), a
                inc     hl
                ld      (hptr), hl
                inc     a
                ld      (hcount), a
                pop     af
                pop     bc
                pop     de
                pop     hl
                ld      c, 2                    ; Abort: the hang guard
                ld      a, (hcount)
                cp      9
                ret     nc
                ld      a, (hfirst)
                or      a
                ld      c, 0                    ; Ignore, after an operation's first call
                ret     nz
                inc     a
                ld      (hfirst), a
                inc     c                       ; an operation's first call: Retry
                ret

hptr:           dw      hrec

                ds      $0200 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0200

                ds      $0210 - $, $00
hrec:           ds      9*8, $EE                ; nine handler slots
hcount:         db      0
ret_a:          db      $EE                     ; WRABS's A
ret_a2:         db      $EE                     ; FMAKE's A
ret_a3:         db      $EE                     ; RDABS's A
fin:            db      $EE
hfirst:         db      0
fcb:            db      0, "WPTEST  TMP"
                ds      25, 0
reclen          equ     $ - hrec
buf:            ds      512, $5A
