#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 1b, the CR LF (2026-12-04, scratchpad/AE_1b_vg.out): $7D31 leaves the cursor after "Bytes free",
and our line ran on the same row. The references print CR LF before their line (H.CHPU $0D, $0A at 12.1776 s,
scratchpad/AE_banner_stkr_ref.out). The CR LF that ends our banner text gets a label and is printed first. 6 B.
Anchored; refuses on a missing or non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
K = os.path.join(REPO, "disk/kernel.asm")
s = open(K).read()
for old, new in [
    ("""                call    CALBAS              ; BASIC's version line (+ "Bytes free" on MSX1), and back
                call    disk_show_banner    ; ours, under it
""", """                call    CALBAS              ; BASIC's version line (+ "Bytes free" on MSX1), and back
                ld      hl, disk_crlf
                call    hke_pr              ; CR LF first, as the references (the cursor is after "Bytes free")
                call    disk_show_banner    ; ours, under it
"""),
    ("""disk_banner:
                db      "zerobas Disk BASIC",13,10,0
""", """disk_banner:
                db      "zerobas Disk BASIC"
disk_crlf:      db      13,10,0             ; (also the hand-over's CR LF, hrunc_tail)
"""),
]:
    if s.count(old) != 1:
        sys.exit(f"REFUSED: anchor x{s.count(old)}: {old[:80]!r}")
    s = s.replace(old, new)
open(K, "w").write(s)
print("edited disk/kernel.asm")
