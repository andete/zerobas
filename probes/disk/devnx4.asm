; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; DEVNX4.COM -- D-DEVPRNOUT: record writes to the printer devices through an FCB. What reaches
; the printer port, measured with a logger plugged in, and what each call answers.
;   PRN: FOPEN; WRSEQ of a record holding "PA" CR LF, a ^Z, then "pb" and 121 bytes of '.'
;        (does the write stop at the ^Z?); WRSEQ of 128 bytes "0".."9" repeated, no ^Z (all 128?);
;        then record size 1 and WRBLK of 10 records, "QRSTUVWXYZ"; FCLOSE.
;   LST: FOPEN; WRSEQ of "LA" CR LF, a ^Z, then "lb..."; FCLOSE.
;   AUX: FOPEN; WRSEQ of "XA" CR LF, a ^Z, then "xb..."; FCLOSE. (MSX has no AUX device: does it
;        reach the printer, or go nowhere?)
; Captured: every call's A (outv), and the PRN FCB after its calls (37 B). Self-loop at `done`.
;
; CLEAN-ROOM: 100% own code; the published MSX-DOS 1 function list (FOPEN $0F, FCLOSE $10,
; WRSEQ $15, SETDTA $1A, WRBLK $26). No kernel byte is read.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm devnx4.asm --dos-disk <disk>

                org     $0100

BDOS            equ     $0005

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      hl, outp
                ld      (optr), hl
                ld      de, fprn
                ld      c, $0F                  ; FOPEN PRN
                call    call_a
                ld      de, rec1
                call    wrseq                   ; "PA" CR LF ^Z "pb" ...
                ld      de, rec2
                call    wrseq                   ; 128 digits, no ^Z
                ld      hl, 1
                ld      (fprn+14), hl           ; record size 1
                ld      de, rec3
                ld      c, $1A
                call    BDOS                    ; SETDTA
                ld      de, fprn
                ld      hl, 10
                ld      c, $26                  ; WRBLK 10 records
                call    call_a
                ld      de, fprn
                ld      c, $10                  ; FCLOSE
                call    call_a
                ld      hl, fprn
                ld      de, fprn_after
                ld      bc, 37
                ldir
                ld      de, flst
                ld      c, $0F                  ; FOPEN LST
                call    call_a
                ld      de, rec4
                ld      ix, flst
                call    wrseq_ix
                ld      de, flst
                ld      c, $10
                call    call_a
                ld      de, faux
                ld      c, $0F                  ; FOPEN AUX
                call    call_a
                ld      de, rec5
                ld      ix, faux
                call    wrseq_ix
                ld      de, faux
                ld      c, $10
                call    call_a
                ld      a, $A5
                ld      (fin), a                ; the run finished
                jp      done

; wrseq: SETDTA DE, then WRSEQ on the PRN FCB; wrseq_ix: on the FCB at IX
wrseq:
                ld      ix, fprn
wrseq_ix:
                push    ix
                ld      c, $1A
                call    BDOS                    ; SETDTA
                pop     de
                ld      c, $15                  ; WRSEQ
; call_a: the BDOS call in C with DE; A appended to outv
call_a:
                call    BDOS
                ld      hl, (optr)
                ld      (hl), a
                inc     hl
                ld      (optr), hl
                ret

optr:           dw      0

                ds      $0200 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0200

                ds      $0210 - $, $00
outp:           ds      16, $EE                 ; each call's A, in order
fin:            db      $EE
fprn_after:     ds      37, $EE                 ; the PRN FCB after its FCLOSE
fprn:           db      0, "PRN        "
                ds      25, 0
flst:           db      0, "LST        "
                ds      25, 0
faux:           db      0, "AUX        "
                ds      25, 0
rec1:           db      "PA", 13, 10, $1A, "pb"
                ds      121, '.'
rec2:           db      "01234567890123456789012345678901234567890123456789012345678901234"
                db      "567890123456789012345678901234567890123456789012345678901234567"
rec3:           db      "QRSTUVWXYZ"
rec4:           db      "LA", 13, 10, $1A, "lb"
                ds      121, '.'
rec5:           db      "XA", 13, 10, $1A, "xb"
                ds      121, '.'
