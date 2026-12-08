; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; BDOSX8.COM -- differential for the FCB position write-back of WRSEQ ($15)
; (spec-diskbasic-option-closure.md, item 5). Stock MSX-DOS-1 advances the
; caller-visible FCB position (+32 CR / +12 EX / +28,29 cluster / +30) after
; each sequential write as well as each read; this exerciser captures that
; position byte-for-byte against the stock oracle.
;
; Lifecycle: FMAKE a fresh scratch file, set the DTA, WRSEQ the same 128-byte
; pattern 12 times. 12 records = 1536 B, which on a 1024-byte-cluster fixture
; (8 records per cluster) crosses one cluster boundary, so +28/29 and +30 are
; exercised, not just CR/EX. 12 is a multiple of RECPERSEC (4), so every record
; is flushed at capture time and the write iterator's BDOS_WRCLUS equals the
; logical current cluster. Then the post-WRSEQ FCB is copied to `fcbsnap`
; before FCLOSE can mutate it, and the file is closed. The differential
; compares the frozen post-WRSEQ FCB and the post-FCLOSE live FCB to stock.
;
; Not exercised: $24 SETRND. Ours deliberately differs from stock on its +33..35
; output (stock writes the constant rr=1; ours computes the true random
; position), which would add a known delta to the WRSEQ signal, so the run
; stops at FCLOSE.
;
; Every call's outward registers land in `regs`, the frozen FCB in `fcbsnap`,
; then the program self-loops at `done`, the anchor for disk_probe_diff.py's
; `capture --at <done> --mem ...`. Same skeleton as bdosx4.asm (WRSEQ loop) and
; bdosx6.asm (frozen-FCB snapshot).
;
; CLEAN-ROOM: 100% own code. BDOS function contracts = published
; map.grauw.nl MSX-DOS function reference (DOS-1 subset) + CP/M 2.2 FCB layout
; (CR +32, EX +12, cluster +28..29, record-in-cluster +30), cited in
; disk/PROVENANCE.md; no stock/kernel bytes decoded.
;
; Build: pasmo --bin bdosx8.asm bdosx8.com bdosx8.sym

                org     $0100

BDOS            equ     $0005

start:
                call    build_wrpat

                ; --- record 0: $16 FMAKE (fresh FCB "WSEQPOS DAT") ---
                ld      hl, name_wseqpos_dat
                call    fillfcb_named
                ld      c, $16
                ld      de, fcb
                call    BDOS
                ld      ix, regs+0*8
                ld      (ix+0), $16
                call    snap

                ; --- set DTA -> wrpat (once for the whole WRSEQ run) ---
                ld      de, wrpat
                ld      c, $1A
                call    BDOS

                ; --- records 1..12: $15 WRSEQ; crosses a cluster boundary ---
                ; IX walks regs+1*8..; after 12 iterations it points at
                ; regs+13*8, the slot reused for FCLOSE.
                ld      ix, regs+1*8
wr_loop:
                ld      c, $15
                ld      de, fcb
                push    ix                      ; the kernel returns with IX clobbered
                call    BDOS                    ; (to $F195); keep the record walk
                pop     ix
                ld      (ix+0), $15
                call    snap                    ; snap sees the true BDOS return regs
                ld      de, 8
                add     ix, de                  ; next 8-byte record slot
                ld      hl, wr_count
                dec     (hl)
                jr      nz, wr_loop

                ; --- freeze the post-WRSEQ FCB (position fields live here) ------
                ; Copy the whole 37-byte FCB to fcbsnap before FCLOSE can touch it.
                ld      hl, fcb
                ld      de, fcbsnap
                ld      bc, 37
                ldir

                ; --- record 13: $10 FCLOSE (IX already at regs+13*8) -----------
                ld      c, $10
                ld      de, fcb
                push    ix
                call    BDOS
                pop     ix
                ld      (ix+0), $10
                call    snap

done:
                jr      done                    ; self-loop; capture --at <done>

; ---------------------------------------------------------------------------
; build_wrpat -- fill `wrpat` with byte[i] = (i*3 + 1) & $FF, i=0..127 (same
; pattern as bdosx3.asm/bdosx4.asm). Clobbers AF/B/HL.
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
; fillfcb_named -- zero the 37-byte FCB (drive 0 = default), copy the 11-byte
; 8.3 name at HL into +1. Clobbers AF/BC/DE/HL.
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
; already put the BDOS function number in (ix+0).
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
wr_count:        db     12                      ; WRSEQ attempts
name_wseqpos_dat: db    "WSEQPOS DAT"           ; scratch file, 12 records written

; fcb, regs and fcbsnap are contiguous so one --mem region (fcb..fcbsnap+37)
; covers the live post-FCLOSE FCB, every return code and the frozen FCB.
fcb:            ds      37                      ; 37-byte FCB
regs:           ds      16*8                    ; 16 records x 8 B (14 used)
fcbsnap:        ds      37                      ; frozen post-WRSEQ FCB
wrpat:          ds      128                     ; write pattern
