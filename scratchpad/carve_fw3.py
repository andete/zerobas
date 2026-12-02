#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DISKCARVE for D-FULLWRITE (2026-12-02), part 3: carve_fw2's B8 and C5 rows, label first."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

K = "disk/kernel.asm"
carve_apply.run([
    ("B8 freeloop joins atlast's tail", K,
     """                call    fwfe_zero ; mark it free ($000)
                ret     c                   ; I/O error, CF = 1
                ld      hl, (WRBLK_NEXTCLUS)
                jr      wshrink_freeloop
""", """                call    fwfe_zero ; mark it free ($000)
                jr      ws_next             ; D-DISKCARVE (2026-12-02): atlast's tail (`jr` keeps CF), 4 B
"""),
    ("C5b label", K,
     """                ld      a, e
                add     a, $40
                ld      e, a
                jp      conout_body
; (verify_body moved""", """                ld      a, e
                add     a, $40
                ld      e, a
ce_out:
                jp      conout_body
; (verify_body moved"""),
    ("C5 cinl_echo's jr", K,
     """cinl_echo:
                ld      a, e
                cp      $20
                jp      nc, conout_body
                cp      $09
                jp      z, conout_body
""", """cinl_echo:
                ld      a, e
                cp      $20
                jr      nc, ce_out          ; D-DISKCARVE (2026-12-02): to the `jp` below, 2 B
                cp      $09
                jr      z, ce_out
"""),
])
