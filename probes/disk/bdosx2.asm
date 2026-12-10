; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; BDOSX2.COM -- Tier-2 BDOS exerciser, console tier + misc non-destructive. See
; docs/archive/disk/tier2-bdos-remaining-spec.md SS5.1. Calls a fixed sequence of
; console/clock/flag/drive BDOS functions, records every call's outward registers
; into a fixed RAM buffer, then self-loops at `done`, the anchor for
; disk_probe_diff.py's `capture --at <done> --mem ...` differential. Needs a
; second, later-timed keystroke burst (harness --keys2/--keys2-at) staged after
; this program's own disk load (SS3 of the spec).
; --keys2/--keys2-at) staged after this program's own disk load is done --
; see SS3 of the spec for why (ours drops type-ahead typed during disk I/O).
;
; CLEAN-ROOM: 100% own code. BDOS function contracts are the published
; map.grauw.nl MSX-DOS 2 function spec (documents this DOS-1-compatible
; subset verbatim) + MSX2 Technical Handbook Chapter 3, cross-checked live
; during this spec's implementation for CONST/DIRIO/CPMVER/GTIME/STIME/
; LOGIN/DSKRST/VERIFY. No stock/kernel bytes decoded.
;
; Build: pasmo -s bdosx2.sym --bin bdosx2.asm bdosx2.com

                org     $0100

BDOS            equ     $0005

; ---------------------------------------------------------------------------
; entry: CPMVER -> LOGIN -> STIME -> GTIME -> VERIFY(on) -> VERIFY(off) ->
;        DSKRST -> CONST(poll-until-ready) -> CONIN -> DIRIN -> INNOE ->
;        DIRIO(in,drained) -> CONST(drained) -> DIRIO(out)
; Each call is followed by a snapshot of A/B/C/D/E/H/L into the matching `regs`
; record via IX. Records 8-10 (CONIN/DIRIN/INNOE) consume the staged --keys2 chars
; in order; record 7's poll loop is what the burst lands during, so records 8-10
; never block and records 11-12 see a drained queue.
; ---------------------------------------------------------------------------
start:
                ; --- record 0: $0C CPMVER (bare) ---
                ld      c, $0C
                call    BDOS
                ld      ix, regs+0*8
                ld      (ix+0), $0C
                call    snap

                ; --- record 1: $18 LOGIN (bare) ---
                ld      c, $18
                call    BDOS
                ld      ix, regs+1*8
                ld      (ix+0), $18
                call    snap

                ; --- record 2: $2D STIME (H=12 L=34 D=56 E=0) ---
                ld      h, 12
                ld      l, 34
                ld      d, 56
                ld      e, 0
                ld      c, $2D
                call    BDOS
                ld      ix, regs+2*8
                ld      (ix+0), $2D
                call    snap

                ; --- record 3: $2C GTIME (immediately after STIME) ---
                ld      c, $2C
                call    BDOS
                ld      ix, regs+3*8
                ld      (ix+0), $2C
                call    snap

                ; --- record 4: $2E VERIFY on (E=1) ---
                ld      e, 1
                ld      c, $2E
                call    BDOS
                ld      ix, regs+4*8
                ld      (ix+0), $2E
                call    snap

                ; --- record 5: $2E VERIFY off (E=0, leave default state) ---
                ld      e, 0
                ld      c, $2E
                call    BDOS
                ld      ix, regs+5*8
                ld      (ix+0), $2E
                call    snap

                ; --- record 6: $0D DSKRST (bare; sets DTA to $0080, so it is the last misc record) ---
                ld      c, $0D
                call    BDOS
                ld      ix, regs+6*8
                ld      (ix+0), $0D
                call    snap

                ; --- record 7: $0B CONST, poll until a key is ready. Doubles as the
                ;     --keys2 delivery test: if chars are lost, this loop never exits and the
                ;     alignment guard fails loudly rather than feeding garbage to the diff. ---
const_poll:
                ld      c, $0B
                call    BDOS
                or      a
                jr      z, const_poll
                ld      ix, regs+7*8
                ld      (ix+0), $0B
                call    snap

                ; --- record 8: $01 CONIN (consumes staged char 1, echoes) ---
                ld      c, $01
                call    BDOS
                ld      ix, regs+8*8
                ld      (ix+0), $01
                call    snap

                ; --- record 9: $07 DIRIN (consumes staged char 2, no echo) ---
                ld      c, $07
                call    BDOS
                ld      ix, regs+9*8
                ld      (ix+0), $07
                call    snap

                ; --- record 10: $08 INNOE (consumes staged char 3, no echo) ---
                ld      c, $08
                call    BDOS
                ld      ix, regs+10*8
                ld      (ix+0), $08
                call    snap

                ; --- record 11: $06 DIRIO input (E=$FF) with a key waiting: the 4th staged
                ;     char ('w'), left by records 8-10 -- the usual key poll of a game or .COM
                ;     program. Polled until non-zero: DIRIO input does not wait, and a single
                ;     call agreed on both machines with A = 0 because 'w' (typed after 'z')
                ;     was not there yet. ---
                ; Evidence: scratchpad/DK_ours.out.
dirio_poll:
                ld      e, $FF
                ld      c, $06
                call    BDOS
                or      a
                jr      z, dirio_poll
                ld      ix, regs+11*8
                ld      (ix+0), $06
                call    snap

                ; --- record 12: $0B CONST (drained -> deterministic A=$00) ---
                ld      c, $0B
                call    BDOS
                ld      ix, regs+12*8
                ld      (ix+0), $0B
                call    snap

                ; --- record 13: $06 DIRIO output direction (E='!', visible) ---
                ld      e, '!'
                ld      c, $06
                call    BDOS
                ld      ix, regs+13*8
                ld      (ix+0), $06
                call    snap

                ; --- record 14: $06 DIRIO input, now drained -> A = $00 ---
                ld      e, $FF
                ld      c, $06
                call    BDOS
                ld      ix, regs+14*8
                ld      (ix+0), $06
                call    snap
                jp      done                    ; `done` sits at a fixed $0330 (below)

; `done` is pinned high: at a low address the stock CF-3300 passed through it during
; boot (its own code, with $0102 matching) and the capture read boot RAM.
; The capture anchor (`capture --at <done> --arm-check-val`) is armed only once $0102
; equals BDOSX2.COM's own 3rd byte, i.e. once BDOSX2.COM is the resident program,
; not COMMAND.COM's busy-poll loop.

; ---------------------------------------------------------------------------
; snap -- store A, B, C, D, E, H, L into (ix+1)..(ix+7). (ix+0) is pre-filled by the
; caller with the literal BDOS function number. Clobbers nothing live.
; ---------------------------------------------------------------------------
; Evidence: scratchpad/DK_stock.out.
snap:
                ld      (ix+1), a
                ld      (ix+2), b
                ld      (ix+3), c
                ld      (ix+4), d
                ld      (ix+5), e
                ld      (ix+6), h
                ld      (ix+7), l
                ret

; ---------------------------------------------------------------------------
; regs (15 records x 8 B); no FCB or data buffer is needed.
; ---------------------------------------------------------------------------
                ds      $0330 - $, $00
done:
                jr      done                    ; the capture anchor, pinned at $0330
                ds      $0340 - $, $00
regs:           ds      15*8                    ; $0340-$03B7
