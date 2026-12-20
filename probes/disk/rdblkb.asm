; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; RDBLKB.COM -- when a read on drive B reads the disk's FAT again. One physical drive: B is the same drive behind
; the swap prompt. The step number is kept at `step` ($0220) while each step runs, so a log of DSKIO calls can be
; split by step.
;   1 FOPEN B:COMMAND.COM, RDBLK of one 128-byte record
;   2 FOPEN A:MSXDOS.SYS, RDBLK of one record (drive A: a swap)
;   3 RDBLK of B's next record (back to B: a swap)
;   4 RDBLK of B's next record again, at once (no swap)
; Captured: each RDBLK's A ($0210..$0213), then $A5. Self-loop at `done`.
;
; CLEAN-ROOM: 100% own code; the published MSX-DOS 1 function list (FOPEN $0F, SETDTA $1A, RDBLK $27).
;
; Build: python3 probes/disk/build_devnx_disk.py --asm rdblkb.asm --dos-disk <disk>

                org     $0100

BDOS            equ     $0005

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      de, buf
                ld      c, $1A
                call    BDOS
                ld      a, 1
                ld      (step), a
                ld      de, fcbb
                call    open
                ld      de, fcbb
                call    rd
                ld      (outp), a
                ld      a, 2
                ld      (step), a
                ld      de, fcba
                call    open
                ld      de, fcba
                call    rd
                ld      (outp + 1), a
                ld      a, 3
                ld      (step), a
                ld      de, fcbb
                call    rd
                ld      (outp + 2), a
                ld      a, 4
                ld      (step), a
                ld      de, fcbb
                call    rd
                ld      (outp + 3), a
                xor     a
                ld      (step), a
                ld      a, $A5
                ld      (fin), a
                jp      done

; open: FOPEN the FCB at DE, then its record size := 128
open:
                push    de
                ld      c, $0F
                call    BDOS
                pop     hl
                ld      de, 14
                add     hl, de
                ld      (hl), 128
                inc     hl
                ld      (hl), 0
                ret
; rd: RDBLK one record from the FCB at DE
rd:
                ld      hl, 1
                ld      c, $27
                jp      BDOS

fcbb:           db      2, "COMMAND COM"
                ds      25, 0
fcba:           db      1, "MSXDOS  SYS"
                ds      25, 0
                ds      $0200 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0200

                ds      $0210 - $, $00
outp:           ds      4, $EE                  ; each RDBLK's A
fin:            db      $EE                     ; $0214
                ds      $0220 - $, $00
step:           db      0                       ; $0220: the step running
                ds      $0280 - $, $00
buf:            ds      128, 0                  ; the DTA
