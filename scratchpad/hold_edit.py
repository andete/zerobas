#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-BLKIOPERCALL (2026-12-02): WRBLK holds a PART-written sector across calls and writes a WHOLE one in the call --
the CF-3300's rule, separated by five FDC-sequence rows (todo/open/D-BLKIOPERCALL.md). dbuf_flush keeps BC now.
Anchored; refuses on a missing / non-unique anchor; a real build, the pad printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

K = "disk/kernel.asm"
EDITS = [
    ("""dbuf_flush:
                push    hl
                push    de
""", """dbuf_flush:
                push    hl
                push    de
                push    bc                  ; (D-BLKIOPERCALL: WRBLK's loop keeps its chunk in BC across it)
"""),
    ("""                call    write_sector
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
"""),
    ("""                push    bc                  ; [chunk]
                call    dta_chunk           ; SECTOR_BUF + within := the caller's bytes
                ld      (BDOS_DTA), hl
                call    rrnd_sector         ; DE = absolute logical sector to persist
                call    wr_sbuf
                pop     bc                  ; chunk (pop leaves the flags alone)
                jr      c, wrblk_ioerr
""", """                push    bc                  ; [chunk]
                bit     1, b                ; 🔨 D-BLKIOPERCALL (2026-12-02): B = 2 -- a WHOLE sector (512). Nothing
                call    nz, dbuf_flush      ; read it in, so a HELD sector still sits in the buffer: out first
                call    dta_chunk           ; SECTOR_BUF + within := the caller's bytes
                ld      (BDOS_DTA), hl
                call    rrnd_sector         ; DE = absolute logical sector to persist
                ld      (DBUF_DIRTY), de    ; HELD -- a sector a call writes only PART of waits (dbuf_chk writes it
                pop     bc                  ; when another sector is read, FCLOSE at the latest); chunk
                or      a                   ; (Cy = 0: the test below sees only the write's)
                bit     1, b
                call    nz, dbuf_flush      ; a WHOLE sector is written in the call -- the CF-3300's
                jr      c, wrblk_ioerr      ; (scratchpad/AE_fdcseq_xgs1.out / xgs2.out / AE_fdcseq_partial.out)
"""),
]
s = open(os.path.join(carve_apply.REPO, K)).read()
for old, new in EDITS:
    if s.count(old) != 1:
        sys.exit(f"REFUSED: anchor x{s.count(old)}: {old[:60]!r}")
    s = s.replace(old, new)
open(os.path.join(carve_apply.REPO, K), "w").write(s)
ok = carve_apply.build()
print("build", "ok" if ok else "FAILED", carve_apply.pads().get(0x75A5) if ok else "")
