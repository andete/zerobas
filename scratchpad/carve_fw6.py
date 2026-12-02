#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DISKCARVE for D-BLKIOPERCALL's held sector (2026-12-02): the second read-only reviewer's rows A1 (dskfmt_body's
"MSX_0N" byte through IX), A2 (fren_wild's 8 zero pushes as a loop: B is reloaded by fr_entry before use), A3
(wrblk_loop_done's RR top byte by `jr nc` / `inc (ix+35)`: set_rr is loads only, A / F dead after) -- each re-read here."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

K = "disk/kernel.asm"
carve_apply.run([
    ("A1 dskfmt MSX_0N via IX", K, """                pop     hl
                push    hl
                ex      de, hl
                ld      hl, fmt_boot
                ld      bc, FMT_BOOTLEN
                ldir                        ; sector 0: the template
                pop     hl
                push    hl
                ld      bc, 8
                add     hl, bc
                ld      a, (ix+0)
                add     a, '1'
                ld      (hl), a             ; "MSX_0N", N = the choice
                pop     hl
""", """                pop     de
                push    de                  ; DE = the sector (fmt_buf's HL = IX + FMT_BUF)
                ld      hl, fmt_boot
                ld      bc, FMT_BOOTLEN
                ldir                        ; sector 0: the template
                pop     hl
                ld      a, (ix+0)
                add     a, '1'
                ld      (ix+FMT_BUF+8), a   ; "MSX_0N", N = the choice (fmt_boot + 8; D-DISKCARVE 2026-12-02, 5 B)
"""),
    ("A2 fren_wild frame loop", K, """                push    hl
                push    hl
                push    hl
                push    hl
                push    hl
                push    hl                  ; the frame (12 B): SP+4 = the built name
                push    hl                  ; [cnt]
                push    hl                  ; [idx][cnt]
""", """                ld      b, 8                ; the frame (12 B, SP+4 = the built name), [cnt], [idx][cnt]: 8 x 0
fw_z:                                       ; (D-DISKCARVE 2026-12-02, 3 B: B is fr_entry's `ld b,4` before any use)
                push    hl
                djnz    fw_z
"""),
    ("A3 RR top byte", K, """                call      set_rr
                ld      a, (ix+35)
                adc     a, 0
                ld      (ix+35), a
""", """                call      set_rr            ; (loads only: the add's carry survives it)
                jr      nc, wld_nc          ; D-DISKCARVE (2026-12-02): +35 += the carry, 3 B -- A / F are
                inc     (ix+35)             ; dead after (rh_flush / wmr_core reload them)
wld_nc:
"""),
])
