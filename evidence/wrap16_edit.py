#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-PHYDIOWRAP16 (2026-12-03): a DSKIO / PHYDIO transfer whose LAST sector, DE + B - 1, does not fit 16 bits is refused
before any sector -- A 2, Cy, B as asked -- as the reference (docs/bios/PHYDIO.md R-PD-PAST, XDSK6 D73: 2 from $FFFF);
a 1-sector read of $FFFF works. The $4010 entry only (dskio_ext's `jp dskio` -> `jp dxe_wrap`, the same 3 B); 20 B in
front of $5C11 (carve_55ff.py's room). Anchored; a real build, the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402

K = "disk/kernel.asm"


def edit(old, new):
    p = os.path.join(carve_apply.REPO, K)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {K}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


before = carve_apply.pads() if carve_apply.build() else {}
edit("""                call    c, img_inval        ; a write: the image first
                pop     af
                jp      dskio
dxe_bad:""", """                call    c, img_inval        ; a write: the image first
                pop     af
                jp      dxe_wrap            ; D-PHYDIOWRAP16: the last sector must fit 16 bits, then dskio
dxe_bad:""")
edit("""igd_put:
                ld      (DPBLIST), hl
                pop     hl
                ret
                ds      $5C11 - $, $00""", """igd_put:
                ld      (DPBLIST), hl
                pop     hl
                ret
; dxe_wrap -- dskio_ext's tail: 🔨 D-PHYDIOWRAP16 (2026-12-03): a transfer whose last sector DE + B - 1 (B 0: 256) does not
; fit 16 bits is refused before any sector, A 2 (not ready), Cy, B as asked -- the reference's (docs/bios/PHYDIO.md
; R-PD-PAST, scratchpad/XDSK6_run1.out D73: 2 from $FFFF; 1 from $FFFF reads). It read $FFFF and went on at sector 0.
dxe_wrap:
                push    af
                push    hl
                ld      a, b
                dec     a
                ld      l, a
                ld      h, 0                ; HL = B - 1
                add     hl, de              ; Cy: the last sector is past $FFFF
                pop     hl
                jr      c, dxw_bad
                pop     af
                jp      dskio
dxw_bad:
                pop     af
                ld      a, 2
                scf
                ret
                ds      $5C11 - $, $00""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): (before.get(k), p.get(k)) for k in p if before.get(k) != p.get(k)})
