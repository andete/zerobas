#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-BLKIOPERCALL (2026-12-03), build attempt 3: WRBLK holds a PART-written sector across calls and writes a WHOLE
one in the call (the CF-3300's rule, five FDC-sequence rows), and before a whole-sector copy a held sector that IS the
target is DROPPED (the write covers it) while any other is written first (wh_pre) -- attempt 2's one moved row
(BDOSXW: WRSEQ's held sector 0 written again before WRBLK wrote it whole). dbuf_flush keeps BC. 33 B before $75A5
(carve_hold1.py's room). Anchored; a real build, the pad printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

K = "disk/kernel.asm"


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


edit(K, """dbuf_flush:
                push    hl
                push    de
""", """dbuf_flush:
                push    hl
                push    de
                push    bc                  ; (D-BLKIOPERCALL: WRBLK's loop keeps its chunk in BC across it)
""")
edit(K, """                call    write_sector
dbf_out:
                pop     de
                pop     hl
                ret
""", """                call    write_sector
dbf_out:
                pop     bc
                pop     de
                pop     hl
                ret
""")
edit(K, """                push    bc                  ; [chunk]
                call    dta_chunk           ; SECTOR_BUF + within := the caller's bytes
                ld      (BDOS_DTA), hl
                call    rrnd_sector         ; DE = absolute logical sector to persist
                call    wr_sbuf
                pop     bc                  ; chunk (pop leaves the flags alone)
                jr      c, wrblk_ioerr
""", """                push    bc                  ; [chunk]
                bit     1, b                ; 🔨 D-BLKIOPERCALL (2026-12-03): B = 2 -- a WHOLE sector (512), copied
                call    nz, wh_pre          ; over a buffer nothing read in: a held OTHER sector goes out first
                call    dta_chunk           ; SECTOR_BUF + within := the caller's bytes
                ld      (BDOS_DTA), hl
                call    rrnd_sector         ; DE = absolute logical sector to persist (Cy = 0: clus_sec's add)
                ld      (DBUF_DIRTY), de    ; HELD -- a sector a call writes only PART of waits (dbuf_chk writes it
                pop     bc                  ; when another sector is read; FCLOSE's img_flush at the latest); chunk
                bit     1, b
                call    nz, dbuf_flush      ; a WHOLE sector is written in the call -- the CF-3300's
                jr      c, wrblk_ioerr      ; (scratchpad/AE_fdcseq_xgs1.out / xgs2.out / AE_fdcseq_partial.out)
""")
edit(K, """bnr_out:
                ld      a, $FF
                ret
""", """bnr_out:
                ld      a, $FF
                ret
; wh_pre -- D-BLKIOPERCALL (2026-12-03): WRBLK's whole-sector chunk, before its copy: a held sector that IS the
; target is dropped (the write covers it -- BDOSXW: WRSEQ's record 0 held in sector 0, then a WRBLK of sector 0
; whole; the CF-3300 writes it once), any other held sector is written first (nothing read the buffer in, so it
; would be overwritten). Keeps HL, BC. Cy = 0 for the sbc: rrnd_sector's clus_sec ends in an `add` that does not
; carry for a data sector, and `ld` keeps it. A failed flush is dropped, as dbuf_chk's.
wh_pre:
                push    hl
                push    bc
                call    rrnd_sector         ; DE = the target
                ld      hl, (DBUF_DIRTY)
                sbc     hl, de
                call    z, dbuf_drop        ; the target itself: dropped (then dbuf_flush finds nothing)
                call    dbuf_flush          ; another one: written (keeps BC, DE, HL)
                pop     bc
                pop     hl
                ret
""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): p.get(k) for k in (0x75A5,)})
