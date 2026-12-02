#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DOSDRVBX2 (2) (2026-12-02): GETALLOC selects the drive its E names (the swap prompt for B, as the CF-3300) --
and its room before $7F7C: cinl_key gone, its five callers call innoe_body (the same DI / CHGET / EI, BC DE HL kept;
no caller reads B as the key -- D-DISKCARVE ledger row A#1, re-read here). Anchored; a real build, the pad printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

def edit(path, old, new, count=1):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != count:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)} (want {count}): {old[:60]!r}")
    open(p, "w").write(s.replace(old, new))

edit("disk/runtime.asm", """; cinl_key -- one key through CHGET ($009F), the BIOS paged in and out around it. Out: A = B = the key.
cinl_key:
                di                          ; no interrupt while the BIOS is half-mapped
                call    br_mainin_tmpl
                call    $009F               ; CHGET - wait for + return a char in A
                ld      b, a                ; B = the char (pg0_mainrom_out clobbers A)
                call    pg0_mainrom_out     ; restore page 0
                ei
                ld      a, b
                ret
""", """; (cinl_key -- one key through CHGET -- went with D-DOSDRVBX2 (2), 2026-12-02: innoe_body does the same and keeps
; BC / DE / HL; no caller read B as the key. 14 B.)
""")
edit("disk/runtime.asm", "                call    cinl_key            ; A = the key read\n",
     "                call    innoe_body          ; A = the key read\n")
edit("disk/kernel.asm", "                call    cinl_key            ; take the ^S (cinl_key: CHGET, the BIOS paged in; B := the key)\n",
     "                call    innoe_body          ; take the ^S (CHGET, the BIOS paged in)\n")
edit("disk/kernel.asm", "                call    cinl_key            ; wait for the next key; it is eaten\n",
     "                call    innoe_body          ; wait for the next key; it is eaten\n")
edit("disk/kernel.asm", "                call    cinl_key            ; take the ^C\n",
     "                call    innoe_body          ; take the ^C\n")
edit("disk/kernel.asm", "cc_skip:        call    cinl_key            ; ^X: the next key goes too\n",
     "cc_skip:        call    innoe_body          ; ^X: the next key goes too\n")
edit("disk/kernel.asm", """getalloc_body:
                call    fat_mount               ; geometry -> FAT_* scratch, the FAT -> its image
""", """getalloc_body:
                ld      a, e                    ; D-DOSDRVBX2 (2) (2026-12-02): the drive E names (0 the current,
                call    dsel_bdos               ; 1 A, 2 B) -- on one drive the CF-3300 asks for B's diskette
                                                ; (scratchpad/AE_getalloc_b_scr.out); 4 B
                call    fat_mount               ; geometry -> FAT_* scratch, the FAT -> its image
""")
ok = carve_apply.build()
print("build", "ok" if ok else "FAILED", carve_apply.pads().get(0x7F7C) if ok else "")
