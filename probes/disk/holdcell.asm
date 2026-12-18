; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; HOLDCELL.COM -- where the DOS keeps the key CONST takes out of the BIOS buffer (the "held" key): the RAM in
; $C000-$FFFF is copied to $4000 (page 1 is RAM under MSX-DOS), one BDOS call runs, and every byte that changed is
; listed from $F000 up (below are the DOS's stacks). Round 0 calls nothing (the cells that change by themselves: the clock, the stack); round 1 calls CONST
; ($0B) with "Q" in the BIOS buffer; round 2 then calls DIRIO E = $FF ($06), which returns the held key.
; Per round at $0300 + $100 n: the call's A, then up to 63 entries of (address high, low, before, after), then
; $FF $FF. Self-loop at `done`.
;
; CLEAN-ROOM: 100% own code; only RAM is read (the work area as data), the BDOS called through $0005.
;
; Build: python3 probes/disk/build_devnx_disk.py --asm holdcell.asm --dos-disk <disk>

                org     $0100

BDOS            equ     $0005
PUTPNT          equ     $F3F8
GETPNT          equ     $F3FA
KEYBUF          equ     $FBF0

start:
                jr      begin                   ; $0102 = $6E: the resident-program signature
                db      $6E
begin:
                ld      hl, $0300
                ld      (optr), hl
                xor     a
                ld      (round), a
                call    snap
                call    diff                    ; round 0: nothing called
                ld      a, 1
                ld      (round), a
                ld      hl, $0400
                ld      (optr), hl
                call    keyq
                call    snap
                ld      c, $0B
                call    BDOS                    ; round 1: CONST
                ld      (ans), a
                call    diff
                ld      a, 2
                ld      (round), a
                ld      hl, $0500
                ld      (optr), hl
                call    snap
                ld      e, $FF
                ld      c, $06
                call    BDOS                    ; round 2: DIRIO E = $FF
                ld      (ans), a
                call    diff
                ld      a, $A5
                ld      ($02FF), a
                jp      done

; keyq: the BIOS buffer := "Q"
keyq:
                di
                ld      hl, KEYBUF
                ld      (GETPNT), hl
                ld      (hl), 'Q'
                inc     hl
                ld      (PUTPNT), hl
                ei
                ret

; snap: $4000-$7FFF := $C000-$FFFF
snap:
                ld      hl, $C000
                ld      de, $4000
                ld      bc, $4000
                ldir
                ret

; diff: at (optr): the round's answer, then (high, low, before, after) per changed byte, at most 63, then $FF $FF
diff:
                ld      de, (optr)
                ld      a, (ans)
                ld      (de), a
                inc     de
                ld      hl, $F000               ; the work area above the DOS's stacks
                ld      b, 63
df_lp:
                ld      a, (hl)
                push    hl
                res     7, h                    ; the copy: $C000 + n -> $4000 + n
                cp      (hl)
                ld      c, (hl)
                pop     hl
                jr      z, df_nx
                ld      (de), a                 ; (after, kept in A) -- written last; first the address
                push    af
                ld      a, h
                ld      (de), a
                inc     de
                ld      a, l
                ld      (de), a
                inc     de
                ld      a, c
                ld      (de), a
                inc     de
                pop     af
                ld      (de), a
                inc     de
                dec     b
                jr      z, df_end
df_nx:
                inc     hl
                ld      a, h
                or      l
                jr      nz, df_lp
df_end:
                ld      a, $FF
                ld      (de), a
                inc     de
                ld      (de), a
                ret

optr:           dw      0
round:          db      0
ans:            db      0

                ds      $0200 - $, $00
done:
                jr      done
