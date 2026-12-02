#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DRVBIMAGE step 1 (2026-12-02): drive B's loaded FAT image is VALID too (IMG_ST bit 0), so mnt_keep's 2-second
keep serves B as it serves A -- a `DIR B:` stops reloading B's FAT at every mount. The image span is the CURRENT
drive's: every change of DSK_CURDRV after INIT is a swap prompt that flushes and invalidates it first (dsel_bdos,
dsl_prompt), and dpb_geo reads the current drive's DPB (dpb_ptr). B still writes through (fwe_b); mnt_if keeps B's
rule. il_kept loses its B refusal (`ret nz`, and the DSK_CURDRV load), keeping the `or a` that clears the dirty
path's Cy. -4 B. Anchored; a real build, the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:60]!r}")
    open(p, "w").write(s.replace(old, new))


before = carve_apply.pads() if carve_apply.build() else {}
edit("basic/fat-prim-body.inc", """il_kept:
                ld      a, (DSK_CURDRV)
                or      a                   ; Cy = 0
                ret     nz                  ; B: not cached (IMG_ST stays 0)
                ld      hl, IMG_ST
                set     0, (hl)             ; D-COPYSLOW step 3 S2: A's image loaded and valid
""", """il_kept:
                or      a                   ; Cy = 0 (the dirty path arrives with Cy = 1)
                ld      hl, IMG_ST
                set     0, (hl)             ; D-COPYSLOW step 3 S2: the image loaded and valid -- D-DRVBIMAGE step 1
                                            ; (2026-12-02): drive B's too; the span is the current drive's
""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): (before.get(k), p.get(k)) for k in p if before.get(k) != p.get(k)})
