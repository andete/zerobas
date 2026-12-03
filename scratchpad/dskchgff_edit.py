#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DSKCHGFF + D-DSKCHGREGS (2026-12-03): DSKCHG's reading answer (R-DC-READ, docs/disk/DSKCHG.md) -- A = the disk's
media byte, C as entered, B $FF ("changed") when that media byte differs from C, else B 0; DE = the entry HL + 19 was
dpb_copy's already. dc_unk (6 B, driver.asm's $4462 region) moves in front of $7F7C (carve_782b.py's room) as 18 B.
Anchored; a real build, the pads printed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carve_apply  # noqa: E402


def edit(path, old, new):
    p = os.path.join(carve_apply.REPO, path)
    s = open(p).read()
    if s.count(old) != 1:
        sys.exit(f"REFUSED {path}: anchor x{s.count(old)}: {old[:70]!r}")
    open(p, "w").write(s.replace(old, new))


before = carve_apply.pads() if carve_apply.build() else {}
edit("disk/driver.asm", """; dc_unk -- dskchg_body's "unknown" path (D-DSKCHG; here for room): as the CF-3300 does,
; bring the DPB at HL up to date (getdpb reads the boot sector), then B = 0. Cy / A are
; getdpb's (an unreadable disk answers its error).
dc_unk:
                call    getdpb
                ld      b, 0
                ret
""", """; (dc_unk moved in front of $7F7C, D-DSKCHGFF 2026-12-03: it grew)
""")
edit("disk/runtime.asm", """to_wrbytes:
                ld      de, BDOS_WRBYTES
copy4:
                ld      bc, 4
                ldir
                ret
""", """to_wrbytes:
                ld      de, BDOS_WRBYTES
copy4:
                ld      bc, 4
                ldir
                ret
; dc_unk -- dskchg_body's reading answer (D-DSKCHG; R-DC-READ, docs/disk/DSKCHG.md): the DPB at HL brought up to date
; (getdpb reads the boot sector; DE = the entry HL + 19, dpb_copy's ldir), then A = the disk's media byte, C as
; entered, and B $FF -- CHANGED -- when that media byte differs from C, else B 0. 🔨 D-DSKCHGFF / D-DSKCHGREGS
; (2026-12-03): it answered B 0 and A / C working values; both references (the VG-8020 + NMS 1200, the CF-3300:
; scratchpad/XDENT3_run1.out, XDENT3_cf3300.out XE3 0) answer B $FF for C $F8 on the $F9 disk. An unreadable disk:
; getdpb's Cy / A, B 0. (HL: the DPB's media cell; the references' HL is a working value of their own.)
dc_unk:
                push    bc
                call    getdpb
                pop     bc                  ; C = the entry's
                ld      b, 0
                ret     c
                ld      hl, -18
                add     hl, de              ; HL = the entry HL + 1: the DPB's media byte
                ld      a, (hl)
                cp      c
                ret     z                   ; the same: B 0, unknown (Z: Cy = 0)
                dec     b                   ; B $FF, changed
                or      a                   ; Cy = 0 (a media byte is never 0)
                ret
""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): (before.get(k), p.get(k)) for k in p if before.get(k) != p.get(k)})
