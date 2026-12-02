#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DSKFMTWP (2026-12-02): fmt_track's wait for BUSY also leaves on WP -- plus its 3 B of room before $75A5
(hk_copy's push / pop af around hkc_swap: the swap keeps the flags; fmt_track's second fmt_buf as a pop).
Anchored; refuses on a missing / non-unique anchor; a real build, the pad printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

K = "disk/kernel.asm"
for old, new in [
    ("""                call    hkk_open_check      ; same 9 bytes (D-DISKREREAD 2026-11-26, 9 B)
                push    af                  ; (the source)
                call    hkc_swap            ; DISK_FCB_NAME = the destination again
                pop     af
                jr      c,hkn_open
""", """                call    hkk_open_check      ; same 9 bytes (D-DISKREREAD 2026-11-26, 9 B)
                call    hkc_swap            ; DISK_FCB_NAME = the destination again (D-DISKCARVE 2026-12-02: no
                jr      c,hkn_open          ; push / pop af -- the swap's loads, 16-bit incs and djnz keep Cy, 2 B)
"""),
    ("""                call    fmt_buf
                ld      bc, 146 + 16
                add     hl, bc              ; sector 1's ID field
""", """                call    fmt_buf
                push    hl                  ; the image again for Write Track (D-DISKCARVE 2026-12-02: not a
                ld      bc, 146 + 16        ; second fmt_buf -- BC is dead below, 1 B)
                add     hl, bc              ; sector 1's ID field
"""),
    ("""                call    fmt_buf
                ld      a, $F0              ; WD2793 Write Track
                ld      (FDC_STATUS), a
ftk_busy:
                ld      a, (FDC_STATUS)
                rrca
                jr      nc, ftk_busy        ; until BUSY
""", """                pop     hl                  ; the image
                ld      a, $F0              ; WD2793 Write Track
                ld      (FDC_STATUS), a
ftk_busy:
                ld      a, (FDC_STATUS)
                bit     6, a                ; 🔨 D-DSKFMTWP (2026-12-02): WP -- a protected disk refuses Write Track at
                jr      nz, ftk_loop        ; once and BUSY never shows; ftk_loop answers it (A 0, Cy 1). It hung here.
                rrca
                jr      nc, ftk_busy        ; until BUSY
"""),
]:
    p = os.path.join(carve_apply.REPO, K)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED: anchor x{s.count(old)}: {old[:60]!r}")
    open(p, "w").write(s.replace(old, new))
ok = carve_apply.build()
print("build", "ok" if ok else "FAILED", carve_apply.pads().get(0x75A5) if ok else "")
