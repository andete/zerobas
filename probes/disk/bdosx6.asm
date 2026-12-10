; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; BDOSX6.COM -- past-EOF random-record I/O ($21 RDRND / $22 WRRND); see
; docs/archive/disk/tier2-tierC-spec.md "Candidate cases" #4. The happy-path round trip is
; byte-identical to stock in BDOSX3 records 18-20; this one is the adversarial corner.
; Positions the FCB
; random-record field past the file's end, issues RDRND (must report an
; EOF/unwritten-record code and deliver no valid data), then WRRND at the same
; position (must extend the file; record 5 of a 128-byte-record file is offset
; 640, inside the fixture's single 1024-byte cluster, so no second cluster).
;
; Fixture: a 256-byte "SHORT   .DAT" (2 records of 128 B, one data cluster).
; Sequence: FOPEN, set record size 128, set random record 5, RDRND, set record 5
; again, WRRND (fixed pattern), FCLOSE. Each call's outward registers land in the
; buffer `regs`, then the program self-loops at `done`, the anchor for
; disk_probe_diff.py's `capture --at <done> --mem ...`.
;
; CLEAN-ROOM: 100% own code; BDOS function contracts = published
; map.grauw.nl MSX-DOS function reference (DOS-1 subset) + CP/M 2.2 FCB
; layout (random-record field +33..35, record-size field +14..15), cited in
; disk/PROVENANCE.md; no stock/kernel bytes decoded.
;
; Build: pasmo --bin bdosx6.asm bdosx6.com bdosx6.sym

                org     $0100

BDOS            equ     $0005

start:
                call    build_wrpat

                ; --- record 0: $0F FOPEN "SHORT   DAT" ---
                ld      hl, name_short_dat
                call    fillfcb_named
                ld      c, $0F
                ld      de, fcb
                push    ix                      ; FCB calls return with IX clobbered;
                call    BDOS                    ; keep the `regs` pointer across them
                pop     ix
                ld      ix, regs+0*8
                ld      (ix+0), $0F
                call    snap

                ; --- set FCB+14..15 = 128 (record size, word), AFTER open ---
                ld      hl, 128
                ld      (fcb+14), hl

                ; --- record 1: $21 RDRND, r0=5 (past EOF; file has 0,1) -> rdbuf ---
                xor     a
                ld      (fcb+33), a             ; r0
                ld      (fcb+34), a             ; r1
                ld      (fcb+35), a             ; r2
                ld      a, 5
                ld      (fcb+33), a             ; r0 = 5
                ld      de, rdbuf
                ld      c, $1A
                call    BDOS
                ld      c, $21
                ld      de, fcb
                push    ix
                call    BDOS
                pop     ix
                ld      ix, regs+1*8
                ld      (ix+0), $21
                call    snap

                ; --- record 2: $22 WRRND, r0=5 again -> wrpat (extends the file) ---
                xor     a
                ld      (fcb+33), a
                ld      (fcb+34), a
                ld      (fcb+35), a
                ld      a, 5
                ld      (fcb+33), a             ; r0 = 5
                ld      de, wrpat
                ld      c, $1A
                call    BDOS
                ld      c, $22
                ld      de, fcb
                push    ix
                call    BDOS
                pop     ix
                ld      ix, regs+2*8
                ld      (ix+0), $22
                call    snap

                ; --- record 3: $10 FCLOSE ---
                ld      c, $10
                ld      de, fcb
                push    ix
                call    BDOS
                pop     ix
                ld      ix, regs+3*8
                ld      (ix+0), $10
                call    snap

                ; --- save the FCB size (fcb+16..19) after WRRND/FCLOSE into wrsize ---
                ; (the in-memory FCB size, before the re-FOPEN reloads it from disk)
                ld      hl, fcb+16
                ld      de, wrsize
                ld      bc, 4
                ldir

                ; --- record 4: $0F re-FOPEN "SHORT   DAT" ---
                ; A fresh FOPEN reloads FCB+16..19 from the on-disk directory entry, so
                ; if the extension reached the directory this size reads back 768; if it
                ; was kept only in the in-memory FCB, wrsize is 768 but this reads 256.
                ld      hl, name_short_dat
                call    fillfcb_named
                ld      c, $0F
                ld      de, fcb
                push    ix
                call    BDOS
                pop     ix
                ld      ix, regs+4*8
                ld      (ix+0), $0F
                call    snap

done:
                jr      done                    ; self-loop; capture --at <done>

; ---------------------------------------------------------------------------
; build_wrpat -- fill `wrpat` with byte[i] = (i*3 + 1) & $FF, i=0..127.
; Clobbers AF/B/HL.
; ---------------------------------------------------------------------------
build_wrpat:
                ld      hl, wrpat
                ld      b, 128
                ld      a, 1
bw_loop:
                ld      (hl), a
                inc     hl
                add     a, 3
                djnz    bw_loop
                ret

; ---------------------------------------------------------------------------
; fillfcb_named -- zero the 37-byte FCB (drive 0 via the zero fill), copy the
; 11-byte name at HL into +1. Clobbers AF/BC/DE/HL.
; ---------------------------------------------------------------------------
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

; ---------------------------------------------------------------------------
; snap -- store A, B, C, D, E, H, L into (ix+1)..(ix+7); the caller has
; already stored the BDOS function number at (ix+0).
; ---------------------------------------------------------------------------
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
; data
; ---------------------------------------------------------------------------
name_short_dat: db      "SHORT   DAT"           ; fixture file: 256 B, 2 records, 1 cluster

; fcb, regs, wrsize are contiguous so one --mem capture region (fcb..wrsize+4)
; covers the reopened FCB size (fcb+16..19), every return code and wrsize.
fcb:            ds      37                      ; 37-byte FCB
regs:           ds      8*8                     ; 8 records x 8 B (5 used)
wrsize:         ds      4                       ; fcb+16..19 snapshot after WRRND (LE)
rdbuf:          ds      128                     ; RDRND read buffer
wrpat:          ds      128                     ; WRRND write pattern
