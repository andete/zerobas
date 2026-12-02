#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DISKCARVE for D-FULLWRITE (3) (2026-12-02): dpb_fill, in the $4C29..$4E4B region with frl_ext."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

F = "disk/fat.asm"
carve_apply.run([
    ("A8 dpb_fill's shift: low one-bits", F,
     """                ld      b, 1                ; shift starts at 1 (Nextor: +1)
                ld      a, c
                or      a
                jr      z, gdpb_popdone
gdpb_pc_loop:
                srl     c
                jr      nc, gdpb_pc_next
                inc     b                   ; one more set bit -> +1 to the shift
gdpb_pc_next:
                ld      a, c
                or      a
                jr      nz, gdpb_pc_loop
gdpb_popdone:
""", """                ld      b, 1                ; shift starts at 1 (Nextor: +1)
gdpb_pc_loop:                               ; D-DISKCARVE (2026-12-02): the mask is spc - 1 = 2^k - 1 on a FAT
                srl     c                   ; disk (spc a power of two), so its one-bits are the low ones: count
                jr      nc, gdpb_popdone    ; them until the first 0 -- the popcount for that shape, 6 B. (A is
                inc     b                   ; reloaded before its next use.)
                jr      gdpb_pc_loop
gdpb_popdone:
"""),
    ("dpb_fill's sector size as one word", F,
     """                ld      a, (FAT_MBUF + BPB_BYTSPERSEC)
                ld      (hl), a
                inc     hl
                ld      a, (FAT_MBUF + BPB_BYTSPERSEC + 1)
                ld      (hl), a
                inc     hl                  ; HL -> DPB +4
""", """                ld      de, (FAT_MBUF + BPB_BYTSPERSEC)     ; D-DISKCARVE (2026-12-02): one word, 2 B
                ld      (hl), e
                inc     hl
                ld      (hl), d
                inc     hl                  ; HL -> DPB +4
"""),
])
