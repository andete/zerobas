; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; BDOSXG.COM -- D-DISKCONTRACT gap 8: what a write that RUNS THE DISK FULL leaves, in the registers, the FCB
; and (compared afterwards with probes/disk/img_cmp.py) ON THE IMAGE. build_bdosxg_disk.py leaves `--free` N
; clusters free and patches one write:
;   op 1  WRBLK ($26): FCB record size `recsz`, random record 0, HL = `count` records from the DTA
;   op 2  WRRND ($22): random record `rrec`, one 128-byte record
;   op 3  WRSEQ ($15) `count` times, stopping at the first A <> 0
;   op 5  `count2` WRBLK calls of `count` records each, RR carrying on (D-BLKIOPERCALL: when the FAT goes back);
;         ($C000) := 1 during the calls, 2 after -- the FDC log's phase marker
;   op 4  WRBLK `count` records (to fit), then -- from DTA+128, other bytes -- WRBLK `count2` records from record 0
;         (into record 3): does a WRBLK that cannot fit overwrite the clusters the file already has?
; Records (8 B: fn, A, B, C, D, E, H, L): 0 FMAKE, 1 the write (op 3: the first failing WRSEQ, or the last
; one), 2 FCLOSE; then `nok` (op 3: the WRSEQs that answered 0), then the FCB as FCLOSE left it.
; CLEAN-ROOM: own code; the BDOS function numbers and FCB layout are the published MSX-DOS 1 interface.

                org     $0100

BDOS            equ     $0005

start:
                jr      start2
                db      $5C                     ; $0102: the arm signature (a $02 here fired at boot on the CF-3300)
start2:
                ld      hl, dta                 ; the DTA: byte i = (i*3 + 1) & $FF, 4096 B
                ld      bc, 4096
                ld      a, 1
fill:           ld      (hl), a
                inc     hl
                add     a, 3
                dec     bc
                ld      d, a
                ld      a, b
                or      c
                ld      a, d
                jr      nz, fill

                ld      hl, fcb                 ; the FCB: zero, drive 0, "BDOSXG  TMP"
                ld      b, 37
                xor     a
zf:             ld      (hl), a
                inc     hl
                djnz    zf
                ld      hl, fname
                ld      de, fcb+1
                ld      bc, 11
                ldir

                ld      c, $16                  ; record 0: FMAKE
                ld      de, fcb
                call    BDOS
                ld      ix, regs+0*8
                ld      (ix+0), $16
                call    snap

                ld      c, $1A                  ; SETDTA
                ld      de, dta
                call    BDOS

                ld      a, (op)
                cp      1
                jp      z, do_wrblk
                cp      2
                jp      z, do_wrrnd
                cp      4
                jp      z, do_twice
                cp      5
                jp      z, do_calls

do_wrseq:                                       ; op 3
                ld      c, $15
                ld      de, fcb
                call    BDOS
                ld      ix, regs+1*8
                ld      (ix+0), $15
                call    snap
                or      a
                jp      nz, closeit
                ld      hl, nok
                inc     (hl)
                ld      hl, (dtap)              ; the next 128 bytes of the pattern
                ld      de, 128
                add     hl, de
                ld      (dtap), hl
                ex      de, hl
                ld      c, $1A
                call    BDOS
                ld      hl, count
                dec     (hl)
                jr      nz, do_wrseq
                jp      closeit

do_wrblk:
                call    do_wrblk_1
                jp      closeit
do_wrblk_1:
                ld      ix, regs+1*8
wrblk_at0:
                push    ix
                ld      hl, (recsz)
                ld      (fcb+14), hl
                ld      hl, (wrr)               ; the random record (0 unless --wrr)
                ld      (fcb+33), hl
                ld      hl, 0
                ld      (fcb+35), hl
wrblk_go:
                ld      c, $26
                ld      de, fcb
                ld      hl, (count)
                ld      h, 0
                call    BDOS
                pop     ix
                ld      (ix+0), $26
                jp      snap

do_calls:                                       ; op 5
                ld      a, 1
                ld      ($C000), a
                call    do_wrblk_1              ; the first call sets RR (wrr)
                ld      a, (count2)
                dec     a
                jr      z, dc_end
                ld      b, a
dc_lp:
                push    bc
                ld      ix, regs+3*8
                call    wrblk_more              ; RR as the last call left it
                pop     bc
                djnz    dc_lp
dc_end:
                ld      a, 2
                ld      ($C000), a
                jp      closeit
wrblk_more:
                push    ix
                jr      wrblk_go

do_twice:                                       ; op 4
                call    do_wrblk_1
                ld      c, $1A
                ld      de, dta+128
                call    BDOS
                ld      a, (count2)
                ld      (count), a
                ld      ix, regs+3*8
                call    wrblk_at0
                jp      closeit

do_wrrnd:
                ld      hl, (rrec)
                ld      (fcb+33), hl
                ld      hl, 0
                ld      (fcb+35), hl
                ld      c, $22
                ld      de, fcb
                call    BDOS
                ld      ix, regs+1*8
                ld      (ix+0), $22
                call    snap

closeit:
                ld      c, $10                  ; record 2: FCLOSE
                ld      de, fcb
                call    BDOS
                ld      ix, regs+2*8
                ld      (ix+0), $10
                call    snap
                ld      hl, fcb
                ld      de, fcbsnap
                ld      bc, 37
                ldir

                ld      hl, $FE18               ; `jr $` ...
                ld      (done), hl
                jp      done                    ; ... run from page 2: a page-0 anchor also fires in the
                                                ; reference's BIOS ROM ($0215 did, on the CF-3300), page 2
                                                ; is RAM for the whole run
done            equ     $9000                   ; capture --at done

snap:           ld      (ix+1), a
                ld      (ix+2), b
                ld      (ix+3), c
                ld      (ix+4), d
                ld      (ix+5), e
                ld      (ix+6), h
                ld      (ix+7), l
                ret

op:             db      1                       ; builder-patched (--op)
count:          db      8                       ; builder-patched (--count)
count2:         db      8                       ; builder-patched (--count2, op 4)
recsz:          dw      512                     ; builder-patched (--recsz)
rrec:           dw      40                      ; builder-patched (--rrec)
wrr:            dw      0                       ; builder-patched (--wrr): WRBLK's random record
dtap:           dw      dta
fname:          db      "BDOSXG  TMP"
fcb:            ds      37
regs:           ds      4*8                     ; the capture block: regs, nok, fcbsnap
nok:            db      0
fcbsnap:        ds      37
dta:                                            ; 4096 B filled at start (+ 128 B per WRSEQ past 32), not in the .COM
