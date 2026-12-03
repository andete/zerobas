#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 1a (2026-12-03): NEWSTT at its published address $4601 (MSX2 TH ch.2). A Disk BASIC handler
leaves a statement by SP := (SAVSTK), HL := past it, `jp $4601` (measured on the VG-8020). zerobas's statement driver
ends a line with `ret z` to the run loop (exec_stmt), so the entry CALLs it -- the end-of-line `ret` comes back here --
and goes on where rp_run goes on after its own `call exec` (rp_ran: run mode and direct mode alike, both pass through
rp_run with SP = SAVSTK). Anchored; refuses on a missing / non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(path, old, new):
    p = os.path.join(REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


edit("basic/program.asm", """rp_run:
                call    exec                ; run line (may set flags or hand off)
                ld      a,(ENDFLAG)""", """rp_run:
                call    exec                ; run line (may set flags or hand off)
rp_ran:                                     ; (NEWSTT $4601 goes on here too: basic/vars.asm)
                ld      a,(ENDFLAG)""")
edit("basic/vars.asm", """; --- var_name_key: parse a variable name at (HL) -> key in BC ---------------""",
     """; --- NEWSTT ($4601, MSX2 TH ch.2): the next statement, for code outside BASIC -------------------------------
; D-FOREIGNBASIC step 1a (2026-12-03): a Disk BASIC handler leaves a statement by SP := (SAVSTK), HL := past the
; statement (its ':' or the line's end), `jp $4601` -- measured on the VG-8020 (scratchpad/AE_fbsavstk_vg.out: a FOR
; loop across FILES intact). zerobas's SAVSTK is the SP rp_run makes its `call exec` at (direct and run mode), and
; exec_stmt ends a line by `ret z`: so CALL it, and go on at rp_ran as rp_run does. CLEAN-ROOM: the address and the
; contract are the TH's and the black-box measurement's; own code.
                ds      $4601 - $, $00
newstt:
                call    exec_stmt           ; HL on ':' -> the next statement; on the end -> back here
                jp      rp_ran              ; basic/program.asm: as after rp_run's own `call exec`

; --- var_name_key: parse a variable name at (HL) -> key in BC ---------------""")
print("edited")
