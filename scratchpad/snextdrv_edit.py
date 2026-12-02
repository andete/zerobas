#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DOSDRVBX2 (1) (2026-12-02): SNEXT selects its FCB's drive too. sfirst_body's `call fcb_drv` moves to the head of
snext_body (sfirst falls into it), so SNEXT -- whose DE is the search FCB the DOS kernel kept -- selects the drive its
SFIRST named, and asks for it, as the CF-3300. 0 B. Anchored; a real build, the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:60]!r}")
    open(p, "w").write(s.replace(old, new))


edit("disk/kernel.asm", """sfirst_body:
                call    fcb_drv             ; D-DOSDRVBX (2026-12-02): the search's drive (SNEXT keeps it)
                ld      hl, 0
                ld      (BDOS_SRCHIDX), hl  ; scan cursor := entry 0
                ; falls into snext_body

; snext_body — BDOS SNEXT ($12): resume from BDOS_SRCHIDX, find the NEXT match.
;   in:  DE -> search FCB (name pattern at DE+1) ; out: A=$00 found / $FF exhausted
snext_body:
                inc     de """, """sfirst_body:
                ld      hl, 0
                ld      (BDOS_SRCHIDX), hl  ; scan cursor := entry 0
                ; falls into snext_body

; snext_body — BDOS SNEXT ($12): resume from BDOS_SRCHIDX, find the NEXT match.
;   in:  DE -> search FCB (name pattern at DE+1) ; out: A=$00 found / $FF exhausted
snext_body:
                call    fcb_drv             ; D-DOSDRVBX (2026-12-02) / D-DOSDRVBX2 (1): the search's drive -- SNEXT's
                                            ; DE is the search FCB, so it asks for SFIRST's drive again, as the CF-3300
                inc     de """)
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): p.get(k) for k in (0x5C11, 0x75A5, 0x7F7C)})
