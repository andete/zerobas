#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FOREIGNBASIC step 1b (2026-12-03): ERROR at its published address $406F (MSX2 TH ch.2). A Disk BASIC handler
raises an error by page 1 := BASIC, E := the code, `jp $406F` (measured on the VG-8020: ON ERROR sees ERR / ERL,
RESUME goes on). zerobas's raise_error takes the code in A, so $406F is `jp zb_error` (`ld a,e / jp raise_error`).
$406F is inside init's straight line, 2 B before the READYR pin's region ends: init jumps over the pinned entry at
the boundary before `call init_ext_roms` ($406B), and the TXTCEIL choice (23 B) moves out of the region to init_ceil,
in the $6CF3 pin's pad (basic/files.asm), with zb_error. Anchored; refuses on a missing / non-unique anchor."""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def edit(path, old, new):
    p = os.path.join(REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


I = "basic/interp.asm"
edit(I, """                ld      sp,hl
                call    init_ext_roms       ; run the boot-scan INITs C-BIOS skips""",
     """                ld      sp,hl
                jr      ie_go               ; (over ERROR's pinned entry)
                ; D-FOREIGNBASIC step 1b (2026-12-03): ERROR, MS-BASIC's published error entry (MSX2 TH ch.2): E = the
                ; code, page 1 = BASIC. A Disk BASIC handler raises its errors through it (measured on the VG-8020:
                ; scratchpad/AE_fbkill_err.out). zerobas's raise_error takes A: zb_error (basic/files.asm) moves it.
                ds      $406F - $, $00
error_ent:      jp      zb_error            ; $406F
ie_go:
                call    init_ext_roms       ; run the boot-scan INITs C-BIOS skips""")
edit(I, """                ld      hl,TXTMAX_NODISK
                ld      de,(HIMEM)
                ld      a,d
                cp      high TXTMAX
                jr      nc,bh_store         ; HIMEM not lowered: the diskless ceiling
                ld      hl,TXTMAX           ; a disk ROM lowered it: the disk ceiling
bh_store:
                ld      (TXTCEIL),hl        ; (`ld` leaves the flags: CF still says)
                jr      nc,bh_himem         ; NC: HIMEM := the ceiling
                ex      de,hl               ; C: keep the HIMEM the disk ROM lowered
                jr      bh_himem            ; (over READYR's pinned jump)
""", """                jp      init_ceil           ; (basic/files.asm since D-FOREIGNBASIC step 1b: ERROR's pin
                                            ; at $406F needed the room) -- back at bh_himem
""")
edit("basic/files.asm", """    IF BASICINT_PINS
                ds      $6CF3 - $, $00""", """; init_ceil -- init's text-ceiling choice (MOVED here from basic/interp.asm by D-FOREIGNBASIC step 1b, 2026-12-03:
; ERROR's pinned entry at $406F needed its 23 B in front of the READYR pin). The reasons are at its old site.
init_ceil:
                ld      hl,TXTMAX_NODISK
                ld      de,(HIMEM)
                ld      a,d
                cp      high TXTMAX
                jr      nc,bh_store         ; HIMEM not lowered: the diskless ceiling
                ld      hl,TXTMAX           ; a disk ROM lowered it: the disk ceiling
bh_store:
                ld      (TXTCEIL),hl        ; (`ld` leaves the flags: CF still says)
                jp      nc,bh_himem         ; NC: HIMEM := the ceiling
                ex      de,hl               ; C: keep the HIMEM the disk ROM lowered
                jp      bh_himem
; zb_error -- ERROR ($406F, basic/interp.asm) for code outside BASIC: the code comes in E (MS-BASIC's), raise_error
; takes A. Never returns.
zb_error:
                ld      a,e
                jp      raise_error

    IF BASICINT_PINS
                ds      $6CF3 - $, $00""")
print("edited")
