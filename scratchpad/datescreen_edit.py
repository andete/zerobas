#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC (2026-12-04, Joost: "ask in the host start-up screen makes total sense"): the date prompt asks in the
screen the host's start-up routine (main ROM $7D2F, called by hrunc_h just before) left -- cleared with CHR$(12), no
mode or width of its own. Measured (scratchpad/AE_1b_cf2000_cellw_*.out): on the National CF-2000 both ROMs' $7D2F call
sets SCREEN 1 / LINLEN 29; the NMS 1200 never writes SCRMOD again, ours wrote SCREEN 0 / 37 at the prompt (INITXT with
LINL40 := 37). On the VG-8020 the start-up screen IS TEXT1 37 -- the width Joost's 2026-09-04 ruling keeps.
Anchored; refuses on a missing or non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = os.path.join(REPO, "disk/fat.asm")
s = open(F).read()
for old, new in [
    ("""                ; The VG-8020 + NMS 1200 asks at WIDTH 37 (LINL40 = 37, measured: the
                ; prompt starts one column further in than at C-BIOS's default 39; the
                ; CF-3300 asks at 39 -- a style split, the VG-8020's wins, Joost
                ; 2026-09-04). zerobas BASIC sets its own width when it starts, after.
                ld      a, 37
                ld      (BD_LINL40), a
""", """                ; 🧭 IN THE HOST'S START-UP SCREEN (Joost 2026-12-04: "ask in the host start-up
                ; screen makes total sense"): the screen main ROM $7D2F's routine left (hrunc_h
                ; calls it just before), cleared -- no mode or width of our own. The VG-8020 +
                ; NMS 1200 asks at WIDTH 37: its start-up screen (Joost's 2026-09-04 ruling: the
                ; VG-8020's width); on the National CF-2000 the NMS 1200 asks in SCREEN 1 and never
                ; writes SCRMOD -- ours switched to SCREEN 0 / 37 here (INITXT, LINL40 := 37), and
                ; Disk BASIC came up there once the hand-over left the screen alone
                ; (scratchpad/AE_1b_cf2000_cellw_*.out).
"""),
    ("""                call    BIOS_INITXT         ; a cleared SCREEN 0, the cursor home
                ld      hl, bd_prompt
""", """                ld      a, 12
                call    bd_out              ; CHR$(12): cleared, the cursor home, the mode kept
                ld      hl, bd_prompt
"""),
]:
    if s.count(old) != 1:
        sys.exit(f"REFUSED: anchor x{s.count(old)}: {old[:80]!r}")
    s = s.replace(old, new)
open(F, "w").write(s)
print("edited disk/fat.asm")
