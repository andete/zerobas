; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; K5604.COM -- what the disk ROM's $5604 and $402D entries do when a program calls them directly
; (CALSLT, the disk interface's slot from $FB22). MSXDOS.SYS calls both; neither is published, so
; each is a black box: the registers it returns and the RAM it writes.
;   1 $5604 HL = "abcdefghtxt!", DE = 12 bytes of $EE
;   2 $5604 HL = "a{`~@[Z?*", $7F, $E1, "!", DE = 12 bytes of $EE (the case rule's edges)
;   3 $402D HL = `trap` (a routine that marks it was run), DE = $1234, BC = $5678, A = $9A
;   4 $402D HL = $0000, DE = $0000, BC = $0000, A = $00
; Captured per row at $0210 + 32 n: A, F, B, C, D, E, H, L, then whether `trap` ran ($01 if so), then
; for $5604 rows the 12 target bytes (12 bytes of $EE untouched). Self-loop at `done`.
;
; CLEAN-ROOM: 100% own code; both entries are called as black boxes: only the registers they return,
; this program's own RAM and the trap flag are read. No ROM byte is read.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm k5604.asm --dos-disk <disk>

                org     $0100

CALSLT          equ     $001C
DSKSLT          equ     $FB22

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      hl, outp
                ld      (optr), hl
                ld      hl, src1
                call    row5604                 ; 1
                ld      hl, src2
                call    row5604                 ; 2
                ld      hl, trap
                ld      de, $1234
                ld      bc, $5678
                ld      a, $9A
                call    row402d                 ; 3
                ld      hl, 0
                ld      de, 0
                ld      bc, 0
                xor     a
                call    row402d                 ; 4
                ld      a, $A5
                ld      (fin), a
                jp      done

; row5604: the target := 12 x $EE, then $5604 with HL as given, DE = the target
row5604:
                push    hl
                ld      hl, tgt
                ld      b, 12
r56f:
                ld      (hl), $EE
                inc     hl
                djnz    r56f
                pop     hl
                ld      de, tgt
                ld      ix, $5604
                call    callit
                ld      hl, tgt
                ld      bc, 12
                ldir                            ; the target, after the registers
                ld      (optr), de
                ret

; row402d: $402D with A, BC, DE, HL as given
row402d:
                ld      ix, $402D
                call    callit
                ld      (optr), de
                ret

; callit: clear the trap flag, call IX in the disk slot, record A F B C D E H L and the flag;
; out: DE = the next byte of the row
callit:
                push    af
                xor     a
                ld      (tflag), a
                ld      a, (DSKSLT)
                ld      iyh, a
                pop     af
                call    CALSLT
                ld      (sv_hl), hl
                push    af
                pop     hl
                ld      (sv_af), hl
                ld      hl, (optr)
                ld      a, (sv_af + 1)
                ld      (hl), a                 ; A
                inc     hl
                ld      a, (sv_af)
                ld      (hl), a                 ; F
                inc     hl
                ld      (hl), b
                inc     hl
                ld      (hl), c
                inc     hl
                ld      (hl), d
                inc     hl
                ld      (hl), e
                inc     hl
                ld      a, (sv_hl + 1)
                ld      (hl), a
                inc     hl
                ld      a, (sv_hl)
                ld      (hl), a
                inc     hl
                ld      a, (tflag)
                ld      (hl), a
                inc     hl
                ex      de, hl
                ld      hl, (optr)
                ld      bc, 32
                add     hl, bc
                ld      (optr), hl              ; the next row starts 32 bytes on
                ret

trap:
                ld      a, 1
                ld      (tflag), a
                ret

optr:           dw      0
sv_hl:          dw      0
sv_af:          dw      0
tflag:          db      0
src1:           db      "abcdefghtxt!"
src2:           db      "a{`~@[Z?*", $7F, $E1, "!"
tgt:            ds      12, $EE

                ds      $0200 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0200

                ds      $0210 - $, $00
outp:           ds      4 * 32, $EE
fin:            db      $EE                     ; $0290
