; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; DEVNX5.COM -- what a record write to a device does to the FCB's record fields, and how many bytes
; WRBLK sends. All on PRN, with a printer logger plugged in; each record starts with a tag and ends at a ^Z.
;   1 FOPEN PRN
;   2 WRSEQ "S1"                        (current record +32 advances?)
;   3 CR := 127, EX := 0; WRSEQ "S2"    (CR rolls over into the extent +12?)
;   4 RR := 7; WRRND "R7"               (RR kept, CR / EX set from it?)
;   5 RR := 3, record size 5; WRBLK HL = 2, DTA "QRSTUVWXYZ"   (10 bytes or 2? RR += 2?)
;   6 record size 0; WRBLK HL = 1, DTA 128 digits             (0 taken as 128?)
;   7 record size 5; WRBLK HL = 0       (nothing sent? RR kept?)
;   8 RR := 0; WRZER "W"                (as WRRND? RR 0: no zero records before it)
;   9 FCLOSE
; Captured after each call: A, H, L (outv, 3 B a call) and the FCB's +12..+35 (24 B a call).
; Self-loop at `done`.
;
; CLEAN-ROOM: 100% own code; the published MSX-DOS 1 function list (FOPEN $0F, FCLOSE $10, WRSEQ $15,
; SETDTA $1A, WRRND $22, WRBLK $26, WRZER $28). No kernel byte is read.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm devnx5.asm --dos-disk <disk>

                org     $0100

BDOS            equ     $0005

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      hl, outp
                ld      (optr), hl
                ld      hl, snaps
                ld      (sptr), hl
                ld      c, $0F                  ; 1 FOPEN PRN
                call    call_a
                ld      de, recs1
                ld      c, $15                  ; 2 WRSEQ
                call    dta_call
                ld      a, 127
                ld      (fprn+32), a
                xor     a
                ld      (fprn+12), a
                ld      de, recs2
                ld      c, $15                  ; 3 WRSEQ at CR 127
                call    dta_call
                ld      a, 7
                ld      (fprn+33), a
                ld      de, recr7
                ld      c, $22                  ; 4 WRRND at RR 7
                call    dta_call
                ld      a, 3
                ld      (fprn+33), a
                ld      a, 5
                ld      (fprn+14), a            ; record size 5
                ld      de, recq
                ld      hl, 2
                ld      c, $26                  ; 5 WRBLK of 2 records
                call    dta_call
                xor     a
                ld      (fprn+14), a            ; record size 0
                ld      de, recd
                ld      hl, 1
                ld      c, $26                  ; 6 WRBLK of 1 record
                call    dta_call
                ld      a, 5
                ld      (fprn+14), a
                ld      de, recq
                ld      hl, 0
                ld      c, $26                  ; 7 WRBLK of 0 records
                call    dta_call
                xor     a
                ld      (fprn+33), a
                ld      de, recw
                ld      c, $28                  ; 8 WRZER at RR 0
                call    dta_call
                ld      c, $10                  ; 9 FCLOSE
                call    call_a
                ld      a, $A5
                ld      (fin), a                ; the run finished
                jp      done

; dta_call: SETDTA DE, then the call in C on the PRN FCB with HL
dta_call:
                push    hl
                push    bc
                ld      c, $1A
                call    BDOS                    ; SETDTA
                pop     bc
                pop     hl
; call_a: the BDOS call in C on the PRN FCB; A, H, L appended to outv, the FCB's +12..+35 to snaps
call_a:
                ld      de, fprn
                call    BDOS
                ex      de, hl
                ld      hl, (optr)
                ld      (hl), a
                inc     hl
                ld      (hl), d
                inc     hl
                ld      (hl), e
                inc     hl
                ld      (optr), hl
                ld      hl, fprn+12
                ld      de, (sptr)
                ld      bc, 24
                ldir
                ld      (sptr), de
                ret

optr:           dw      0
sptr:           dw      0

                ds      $0200 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0200

                ds      $0210 - $, $00
outp:           ds      27, $EE                 ; each call's A, H, L, in order
                ds      $0230 - $, $EE
snaps:          ds      9*24, $EE               ; the FCB's +12..+35 after each call
fin:            db      $EE                     ; $0308
fprn:           db      0, "PRN        "
                ds      25, 0
recs1:          db      "S1", $1A
recs2:          db      "S2", $1A
recr7:          db      "R7", $1A
recq:           db      "QRSTUVWXYZ", $1A
recw:           db      "W", $1A
recd:           db      "01234567890123456789012345678901234567890123456789012345678901234"
                db      "567890123456789012345678901234567890123456789012345678901234567"
