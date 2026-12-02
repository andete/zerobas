#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-FULLWRITE (4) (2026-12-02): WRBLK with HL = 0 growing a file (wzp_grow) checks the clusters first, through
wrblk_fits' sector entry (wf_sec), as the record path does. Anchored; refuses on a missing / non-unique anchor."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

for path, old, new in [
    ("disk/kernel.asm", """                rr      l                   ; HL = its sector in the file
                ld      a, (FAT_SECPERCLUS)
""", """                rr      l                   ; HL = its sector in the file
wf_sec:                                     ; (in: HL = the last sector in the file -- wzp_grow's entry)
                ld      a, (FAT_SECPERCLUS)
"""),
    ("disk/fat.asm", """                ld      a, (WRBLK_MULACC)
                sub     1                   ; Cy = the low byte borrows
                jr      nc, wzg_nb
                dec     hl                  ; HL = (size - 1) >> 8
wzg_nb:
                srl     h
                rr      l                   ; HL = (size - 1) >> 9
                ld      b, h
                ld      c, l
                jp      wzg_pos
""", """                ld      a, (WRBLK_MULACC)
                or      a                   ; the low byte 0: size - 1 borrows (D-DISKCARVE: was `sub 1` /
                jr      nz, wzg_nb          ; `jr nc`, 1 B -- A is dead below)
                dec     hl                  ; HL = (size - 1) >> 8
wzg_nb:
                srl     h
                rr      l                   ; HL = (size - 1) >> 9
                push    hl                  ; 🔨 D-FULLWRITE (4) (2026-12-02): every cluster the new size needs,
                call    wf_sec              ; checked BEFORE the walk extends -- the CF-3300 claims none when they
                pop     bc                  ; do not all fit (scratchpad/AE_fw_grow_img.out); Cy -> wrblk_full
                ret     c
                jp      wzg_pos
"""),
]:
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}")
    open(p, "w").write(s.replace(old, new))
ok = carve_apply.build()
print("build", "ok" if ok else "FAILED", carve_apply.pads().get(0x4C29) if ok else "")
