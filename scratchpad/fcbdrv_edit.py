#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""D-DOSDRVBX2 (3) (2026-12-02): under MSX-DOS every FCB function selects its FCB's drive at entry (fcb_drv), so a
call that does not mount -- RDSEQ on A: after a search on B: -- asks for the diskette as the CF-3300 does.
fcb_drv's tail goes to dsel_keep (in front of $75A5): DK_FCB_DRV := A, then dsel_bdos with HL / DE / BC kept.
fcb_drv shrinks by 1 B; hcc_stamp's `jp c, dwr_fail` is a `jr c` again (scratchpad/jr_mapper_disk.py), 1 B more
before $5C11. Anchored; a real build, the pads printed."""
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


K = "disk/kernel.asm"
edit(K, "                jp      c, dwr_fail         ; (jp: dwr_fail grew past jr's reach, D-COPYSLOW step 1)\n",
     "                jr      c, dwr_fail         ; (in reach again: scratchpad/jr_mapper_disk.py, D-DISKCARVE 2026-12-02)\n")
src = next(p for p in ("disk/kernel.asm", "disk/driver.asm", "disk/fat.asm", "disk/runtime.asm")
           if "\nfcb_drv:\n" in open(os.path.join(carve_apply.REPO, p)).read())
edit(src, """                and     $7F                 ; $80 + n from the DOS kernel -> n: 0 default, 1 A:, 2 B:
                ld      (DK_FCB_DRV), a
                ret
""", """                and     $7F                 ; $80 + n from the DOS kernel -> n: 0 default, 1 A:, 2 B:
                jp      dsel_keep           ; D-DOSDRVBX2 (3) (2026-12-02): DK_FCB_DRV := it AND the drive selected
                                            ; there -- a call that does not mount asks for its drive, as the CF-3300
""")
edit(K, """bnr_out:
                ld      a, $FF
                ret
                ds      $75A5 - $, $00""", """bnr_out:
                ld      a, $FF
                ret
; dsel_keep -- D-DOSDRVBX2 (3): fcb_drv's tail under MSX-DOS -- DK_FCB_DRV := A (the FCB's drive code), then
; dsel_bdos (the swap prompt) with HL / DE / BC kept: fcb_drv's callers hold the FCB in DE. (IX: dsel_bdos's DOS
; path keeps it -- img_inval saves it; CHPUT, CHGET and innoe_body do not touch it.) Reached by `jp` from fcb_drv.
dsel_keep:
                ld      (DK_FCB_DRV), a
                push    hl
                push    de
                push    bc
                call    dsel_bdos
                pop     bc
                pop     de
                pop     hl
                ret
                ds      $75A5 - $, $00""")
ok = carve_apply.build()
p = carve_apply.pads() if ok else {}
print("build", "ok" if ok else "FAILED", {hex(k): p.get(k) for k in (0x5C11, 0x75A5)})
