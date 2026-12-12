#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DISKCARVE for D-FULLWRITE (2026-12-02), part 4: slice C row 6 (hoc_loop), with a build-time assert."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

carve_apply.run([
    ("C6 hoc_loop's address in one page", "disk/kernel.asm",
     """                ret     nc                  ; walked them all: none open (CF=0)
                ld      hl,FCH_MODES
                ld      e,b
                ld      d,0
                add     hl,de
""", """                ret     nc                  ; walked them all: none open (CF=0)
                add     a,low FCH_MODES     ; D-DISKCARVE (2026-12-02): A = B < 7, and FCH_MODES[0..6]
                ld      l,a                 ; is in one page (disk/disk.asm asserts it); DE is dead
                ld      h,high FCH_MODES    ; (hoc_dout reloads it), 2 B
    IF (low FCH_MODES) + 6 > 255
                db      DISK_FCH_MODES_0_6_MUST_SHARE_A_PAGE
    ENDIF
"""),
])
