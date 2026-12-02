; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; BDOSXW.COM -- D-DISKCONTRACT gap 2 (2026-12-02): WRITE-PROTECT on the FILE writes, as an MSX-DOS
; program sees it through the BDOS. BDOSXE covers FMAKE / WRABS / RDABS; this one opens a file the
; protected disk ALREADY holds (WPFILE.DAT, 1024 B, put there by build_bdosxw_disk.py) and writes to it:
;   record 0: $0F FOPEN  "WPFILE  DAT"     -- a read: no error expected
;   record 1: $15 WRSEQ  128 B from wrpat, `wrseq_n` times (--wrseq-n) -- may only fill a buffer
;   record 2: $26 WRBLK  512 B (record size 1, random record 0)
;   record 3: $10 FCLOSE                   -- the directory write-back
; The handler is BDOSXE's (its entry registers per call, the answer from `answers`, default Ignore).
; We do not posit what either side does: the capture is diffed against the stock CF-3300 byte for byte.
;
; CLEAN-ROOM: 100% own code; DISKVE and the BDOS functions are the published MSX-DOS 1 interface.
;
; Build: pasmo --bin bdosxw.asm bdosxw.com bdosxw.sym

                org     $0100

BDOS            equ     $0005
DISKVE          equ     $F323

start:
                ; D-DISKVE (2026-11-17): what MSX-DOS left in DISKVE before we install ours --
                ; the pointer, and the handler address it points to
                ld      hl, (DISKVE)
                ld      (dv0), hl
                ld      a, (hl)
                ld      (dv0+2), a
                inc     hl
                ld      a, (hl)
                ld      (dv0+3), a
                call    build_wrpat
                ld      hl, hcell
                ld      (DISKVE), hl            ; our handler, through the published cell

                ld      a, (steps+0)        ; the builder can drop a record (--steps)
                or      a
                jr      z, skip0
                ; --- record 0: $0F FOPEN the file the protected disk holds ---
                ld      hl, name_wpfile
                call    fillfcb_named
                ld      c, $0F
                ld      de, fcb
                ld      ix, regs+0*8
                ld      a, c
                ld      (curfn), a
                push    ix
                call    BDOS
                pop     ix
                ld      (ix+0), $0F
                call    snap
skip0:
                ld      a, (steps+1)        ; the builder can drop a record (--steps)
                or      a
                jr      z, skip1
                ; --- record 1: $15 WRSEQ 128 B from wrpat ---
                ld      de, wrpat
                ld      c, $1A                  ; SETDTA
                call    BDOS
wsq_again:                                      ; D-WPFILE (a): WRSEQ `wrseq_n` times (--wrseq-n; default 1)
                ld      c, $15
                ld      de, fcb
                ld      ix, regs+1*8
                ld      a, c
                ld      (curfn), a
                push    ix
                call    BDOS
                pop     ix
                ld      (ix+0), $15
                call    snap
                ld      hl, wrseq_n
                dec     (hl)
                jr      nz, wsq_again           ; record 1 keeps the LAST WRSEQ's return
skip1:
                ld      a, (steps+2)        ; the builder can drop a record (--steps)
                or      a
                jr      z, skip2
                ; --- record 2: $26 WRBLK 512 B, record size 1, random record 0 -- or, D-WPFILE (a)'s flush
                ; points, ANY BDOS call: `op2` (the function), `op2de` / `op2hl` (DE / HL), builder-patched (--op2) ---
                ld      a, (waitkey)        ; D-DISKCONTRACT gap 2 (2026-12-02): --waitkey -- CONIN first, so the
                or      a                   ; harness can EMPTY the drive (disk_probe_diff --swap-image eject) before
                jr      z, op2_nowait       ; record 2's call
                ld      c, $01
                call    BDOS
op2_nowait:
                ld      a, (op2)
                cp      $26
                jr      nz, op2_gen
                ld      hl, 1
                ld      (fcb+14), hl            ; record size
                ld      hl, 0
                ld      (fcb+33), hl            ; random record
                ld      (fcb+35), hl
                ld      hl, 512
                ld      c, $26
                ld      de, fcb
                jr      op2_go
op2_gen:
                ld      hl, op2pre              ; D-WPFILE (a): FOPEN fcb2 first (--op2pre: two files in turn)
                dec     (hl)
                jr      nz, op2_nopre
                push    af
                ld      de, fcb2
                ld      c, $0F
                call    BDOS
                pop     af
op2_nopre:
                push    af                      ; D-F37DDTA (2026-12-02): --op2dta -- a SETDTA first when nonzero
                ld      de, (op2dta)
                ld      a, d
                or      e
                ld      c, $1A
                call    nz, BDOS
                pop     af
                ld      c, a
                ld      de, (op2de)
                ld      hl, (op2hl)
op2_go:
                ld      ix, regs+2*8
                ld      a, c
                ld      (curfn), a
                push    ix
                call    BDOS
op2_ret:                                        ; D-DISKCONTRACT gap 6: a capture anchor right after the call (F)
                pop     ix
                push    af
                ld      a, (curfn)
                ld      (ix+0), a               ; the function that ran
                pop     af
                call    snap
skip2:
                ld      a, (steps+3)        ; the builder can drop a record (--steps)
                or      a
                jr      z, skip3
                ; --- record 3: $10 FCLOSE ---
                ld      c, $10
                ld      de, fcb
                ld      ix, regs+3*8
                ld      a, c
                ld      (curfn), a
                push    ix
                call    BDOS
                pop     ix
                ld      (ix+0), $10
                call    snap
skip3:
done:
                jr      done                    ; self-loop; capture --at <done>

; ---------------------------------------------------------------------------
; handler -- the disk-error handler DISKVE names. Records A B C D E H L into the
; next 8-byte slot of `hrec` (slot +7 = the call's index), counts the call, and
; answers C = 0 (Ignore). After 6 calls it answers C = 2 (Abort) instead, so a
; side that retried for ever could not hang the run: the anchor would then be
; missed, which the harness reports, rather than looping silently.
; ---------------------------------------------------------------------------
handler:
                ld      (hsave), hl
                push    af                      ; D-EMPTYDRV (2026-12-02): past 6 calls, COUNT without recording
                ld      a, (hcount)             ; (hrec has 6 slots) -- the guard is `hguard` now
                cp      6
                jr      nc, h_norec
                pop     af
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
                push    de
                ld      de, (hsave)
                ld      (hl), d
                inc     hl
                ld      (hl), e
                inc     hl
                pop     de
                ld      a, (curfn)
                ld      (hl), a                 ; slot +7: the BDOS function in progress (BDOSXW: the
                inc     hl                      ; slot's position already gives the call's index)
                ld      (hptr), hl
                jr      h_count
h_norec:
                pop     af
h_count:
                ld      a, (hcount)
                inc     a
                ld      (hcount), a
                ld      hl, hguard
                cp      (hl)
                jr      nc, h_abort             ; the hang guard (default 6; --hguard)
                cp      7
                jr      c, h_tab
                ld      c, 0                    ; past the answers table: Ignore
                ld      hl, (hsave)
                ret
h_tab:
                ld      hl, answers-1
                push    de
                ld      e, a
                ld      d, 0
                add     hl, de                  ; answers[call index] (B, D, E kept)
                pop     de
                ld      c, (hl)
                ld      a, c
                cp      2
                jr      nz, h_ret
                ; D-DISKVE (2026-11-17): an Abort answer -- where does the BDOS go? $F325's
                ; value before, then $F325 -> our landing cell (abcell holds abland; abcell's
                ; own bytes, run as code, are `nop / dec b` into abland -- direct or indirect).
                ; MEASURED: the CF-3300 never lands there -- Abort is a warm boot to
                ; COMMAND.COM's prompt (scratchpad/XE4_stock.out, XE4_scr_stock.out).
                ld      hl, ($F325)
                ld      (bv0), hl
                ld      hl, abcell
                ld      ($F325), hl
h_ret:
                ld      hl, (hsave)
                ret
h_abort:        ld      hl, (hsave)
                ld      c, 2                    ; Abort (the hang guard)
                ret

; ---------------------------------------------------------------------------
; build_wrpat -- byte[i] = (i*3 + 1) & $FF, i = 0..511 (a sector's worth).
; ---------------------------------------------------------------------------
build_wrpat:
                ld      hl, wrpat
                ld      bc, 512
                ld      a, 1
bw_loop:
                ld      (hl), a
                inc     hl
                add     a, 3
                dec     bc
                ld      e, a
                ld      a, b
                or      c
                ld      a, e
                jr      nz, bw_loop
                ret

; fillfcb_named -- zero the 37-byte FCB, copy the 8.3 name at HL to +1.
fillfcb_named:
                push    hl
                ld      hl, fcb
                ld      b, 37
                xor     a
ffn_zero:
                ld      (hl), a
                inc     hl
                djnz    ffn_zero
                pop     hl
                ld      de, fcb+1
                ld      bc, 11
                ldir
                ret

; snap -- A B C D E H L into (ix+1)..(ix+7); (ix+0) is the function number.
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
; data -- regs, hrec and hcount are CONTIGUOUS: one capture block (4*8 + 6*8 + 1 B)
; ---------------------------------------------------------------------------
name_wpfile:    db      "WPFILE  DAT"
hcell:          dw      handler
hptr:           dw      hrec
hsave:          dw      0
curfn:          db      0                       ; the BDOS function a record is calling (handler slot +7)
wrseq_n:        db      1                       ; WRSEQs in record 1 (builder-patched, --wrseq-n)
steps:          db      1, 1, 1, 1               ; per record: 0 = skip it (builder-patched, --steps)
answers:        db      0, 0, 0, 0, 0, 0        ; per call: 0 Ignore, 1 Retry (builder-patched)
fcb:            ds      37
regs:           ds      4*8
hrec:           ds      6*8
hcount:         db      0
dv0:            ds      4                       ; ($F323) on entry, and the word it points to
bv0:            ds      2                       ; ($F325) when an Abort was answered
abmark:         ds      1                       ; $AB: the Abort landed in abland
absp:           ds      2                       ; SP there
                ds      $04FE - $, $00
abcell:         dw      abland                  ; = $0500: bytes 00 05 = nop / dec b
abland:
                ld      (absp), sp
                ld      a, $AB
                ld      (abmark), a
                jp      done
; D-WPFILE (a)'s record-2 parameters -- after abland, past the $0500 pin, outside the capture block
hguard:         db      6                       ; Abort from this call on (builder-patched, --hguard; max 255)
waitkey:        db      0                       ; 1 = CONIN before record 2 (builder-patched, --waitkey)
op2pre:         db      0                       ; 1 = FOPEN fcb2 before op2 (builder-patched, --op2pre)
op2dta:         dw      0                       ; a SETDTA address before op2, 0 = none (builder-patched, --op2dta)
op2:            db      $26                     ; record 2's BDOS function (builder-patched, --op2)
op2de:          dw      fcb2                    ; its DE
op2hl:          dw      0                       ; its HL
fcb2:           db      0, "COMMAND COM"        ; another file the disk holds (FOPEN / SFIRST as op2)
                ds      25
wrpat:          ds      512           ; (past the $0500 pin since D-WPFILE (a)'s op2: position free, not captured)
