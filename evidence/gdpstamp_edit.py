#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DSKCHGTIME's GETDPB half (2026-12-03): a GETDPB through $4016 does not restart DSKCHG's count -- both references
read again at the DSKCHG right after one (XE3 7, scratchpad/XDENT3_run1.out / XDENT3_cf3300.out); zerobas's GETDPB
reads the boot sector, and every sector command stamps DSK_STAMP (fdc_prep). gdp_ext, the $4016 entry, keeps the stamp
across getdpb; DSKCHG's own read (dc_unk -> getdpb) still restarts it. 14 B in front of $7F7C. Anchored; a real build."""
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


edit("disk/init.asm", "                jp      getdpb          ; +$16  build DPB from BPB   ($4016)\n",
     "                jp      gdp_ext         ; +$16  build DPB from BPB   ($4016; the stamp kept: D-DSKCHGTIME)\n")
edit("disk/runtime.asm", """                dec     b                   ; B $FF, changed
                or      a                   ; Cy = 0 (a media byte is never 0)
                ret
""", """                dec     b                   ; B $FF, changed
                or      a                   ; Cy = 0 (a media byte is never 0)
                ret
; gdp_ext -- the $4016 GETDPB entry: getdpb with DSK_STAMP kept. D-DSKCHGTIME (2026-12-03): a GETDPB does not restart
; DSKCHG's count on either reference (XE3 7: the DSKCHG right after one reads); getdpb's boot-sector read stamps it
; (fdc_prep). Every register and flag getdpb returns is returned (ex (sp) / ld / pop keep F).
gdp_ext:
                push    hl
                ld      hl, (DSK_STAMP)
                ex      (sp), hl            ; [the stamp], HL = the caller's
                call    getdpb
                ex      (sp), hl            ; HL = the stamp, [getdpb's HL]
                ld      (DSK_STAMP), hl
                pop     hl
                ret
""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): p.get(k) for k in (0x7F7C,)})
