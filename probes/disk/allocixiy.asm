; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; ALLOCIXIY.COM -- what BDOS $1B (ALLOC) returns in every register, IX and IY included, for each
; drive E names, through $0005 and through $F37D. IX = $1111 and IY = $2222 before each call, so a
; register the call leaves shows as such. A space waits in the BIOS key buffer before each call:
; on a one-drive machine a call for the other drive asks for its diskette and waits for a key.
;   1 $0005 E=0 (the current drive)    5 $F37D E=0
;   2 $0005 E=1 (A:)                   6 $F37D E=2
;   3 $0005 E=2 (B:)                   7 $F37D E=1
;   4 $0005 E=1 (A: again)
; Captured per row (16 bytes at $0210 + 16 n): A, B, C, D, E, H, L, IX (high, low), IY (high, low),
; then the RAM at IX (+0, +1) and at IY (+0..+2): a DPB starts with its drive and media bytes, a
; FAT with its media byte and two $FF. Self-loop at `done`.
;
; CLEAN-ROOM: 100% own code; BDOS $1B is published (MSX2 Technical Handbook ch.3: IX the DPB, IY
; the FAT buffer), called as a black box: only its registers and the RAM they point at are read.
; No ROM byte is read.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm allocixiy.asm --dos-disk <disk>

                org     $0100

BDOS            equ     $0005
F37D            equ     $F37D
PUTPNT          equ     $F3F8
GETPNT          equ     $F3FA
KEYBUF          equ     $FBF0

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      hl, outp
                ld      (optr), hl
                ld      hl, BDOS
                ld      (via), hl
                ld      e, 0
                call    row                     ; 1
                ld      e, 1
                call    row                     ; 2
                ld      e, 2
                call    row                     ; 3
                ld      e, 1
                call    row                     ; 4
                ld      hl, F37D
                ld      (via), hl
                ld      e, 0
                call    row                     ; 5
                ld      e, 2
                call    row                     ; 6
                ld      e, 1
                call    row                     ; 7
                ld      a, $A5
                ld      (fin), a
                jp      done

; row: a space in the key buffer, then ALLOC for drive E through (via), all registers recorded
row:
                di
                ld      hl, KEYBUF
                ld      (GETPNT), hl
                ld      (hl), ' '
                inc     hl
                ld      (PUTPNT), hl
                ei
                ld      c, $1B
                ld      ix, $1111
                ld      iy, $2222
                ld      hl, rret
                push    hl
                ld      hl, (via)
                push    hl
                ret                             ; call (via)
rret:
                ld      (sv_hl), hl
                ld      hl, (optr)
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
                ld      de, (sv_hl)
                ld      (hl), d
                inc     hl
                ld      (hl), e
                inc     hl
                push    ix
                pop     de
                ld      (hl), d
                inc     hl
                ld      (hl), e
                inc     hl
                push    iy
                pop     de
                ld      (hl), d
                inc     hl
                ld      (hl), e
                inc     hl
                ld      a, (ix+0)
                ld      (hl), a
                inc     hl
                ld      a, (ix+1)
                ld      (hl), a
                inc     hl
                ld      a, (iy+0)
                ld      (hl), a
                inc     hl
                ld      a, (iy+1)
                ld      (hl), a
                inc     hl
                ld      a, (iy+2)
                ld      (hl), a
                inc     hl
                ld      (optr), hl
                ret

optr:           dw      0
via:            dw      0
sv_hl:          dw      0

                ds      $0200 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0200

                ds      $0210 - $, $00
outp:           ds      7 * 16, $EE             ; per row: A B C D E H L IXh IXl IYh IYl (IX+0,1) (IY+0..2)
fin:            db      $EE                     ; $0280
